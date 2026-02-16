# Data Processing Workflow

## Overview

This example demonstrates how to model an ETL (Extract, Transform, Load) data pipeline with fan-out/fan-in patterns using the satisfy scheduler. We'll process data from multiple sources in parallel, then merge results for final output.

## Problem Description

A data processing workflow often involves:

1. **Extract Phase**: Read data from multiple sources (databases, APIs, files) in parallel
2. **Transform Phase**: Process and clean each dataset independently
3. **Merge Phase**: Combine all processed datasets into a unified result
4. **Load Phase**: Write the final result to a data warehouse

The system has limited resources:
- **CPU**: For data transformation
- **RAM**: For in-memory processing
- **Disk I/O**: For reading/writing data

We want to:
- Extract from multiple sources in parallel (fan-out)
- Transform each dataset independently
- Merge results only after all transformations complete (fan-in)
- Respect I/O bandwidth limits during read/write operations

## Solution

### Step 1: Define Resources

```python
from satisfy import Graph, Resource

g = Graph()
```

```python
cpu = Resource(id="cpu", limit=4.0)
ram = Resource(id="ram", limit=32.0)
disk_io = Resource(id="disk_io", limit=100.0)
```

**Why these values?**
- CPU: 4 cores for parallel transformation
- RAM: 32 GB to hold multiple datasets in memory
- Disk I/O: 100 MB/s bandwidth limit for disk operations

### Step 2: Create Extract Tasks (Fan-Out)

```python
extract_source_a = g.add_task("extract-a", duration=3.0)
extract_source_a.uses(cpu, 1.0).uses(ram, 4.0).uses(disk_io, 50.0)
```

**Extract Source A details:**
- Duration: 3 minutes (reading from database)
- CPU: 1 core (sequential read)
- RAM: 4 GB (buffer for incoming data)
- Disk I/O: 50 MB/s (half of available bandwidth)

```python
extract_source_b = g.add_task("extract-b", duration=4.0)
extract_source_b.uses(cpu, 1.0).uses(ram, 6.0).uses(disk_io, 50.0)
```

**Extract Source B details:**
- Duration: 4 minutes (reading from API)
- CPU: 1 core (sequential processing)
- RAM: 6 GB (larger dataset)
- Disk I/O: 50 MB/s (half of available bandwidth)
- **Parallel with extract-a**: Both can run simultaneously

**Why fan-out?**
- Multiple data sources can be read independently
- Parallel extraction reduces total wait time
- Both tasks respect the disk_io limit (50 + 50 = 100 MB/s total)

### Step 3: Create Transform Tasks

```python
transform_a = g.add_task("transform-a", duration=5.0)
transform_a.uses(cpu, 2.0).uses(ram, 8.0)
transform_a.depends_on(extract_source_a)
```

**Transform A details:**
- Duration: 5 minutes (data cleaning and transformation)
- CPU: 2 cores (parallel processing)
- RAM: 8 GB (larger memory for transformations)
- Dependency: Must wait for extraction to complete

```python
transform_b = g.add_task("transform-b", duration=6.0)
transform_b.uses(cpu, 2.0).uses(ram, 12.0)
transform_b.depends_on(extract_source_b)
```

**Transform B details:**
- Duration: 6 minutes (complex transformations)
- CPU: 2 cores (parallel processing)
- RAM: 12 GB (complex transformations need more memory)
- Dependency: Must wait for extraction to complete
- **Parallel with transform-a**: Both can run simultaneously if resources allow

**Resource planning:**
- CPU: transform-a (2) + transform-b (2) = 4 cores (fits within limit)
- RAM: transform-a (8) + transform-b (12) = 20 GB (fits within 32 GB limit)
- No disk I/O used during transformation

### Step 4: Create Merge Task (Fan-In)

```python
merge_data = g.add_task("merge", duration=2.0)
merge_data.uses(cpu, 2.0).uses(ram, 16.0)
merge_data.depends_on(transform_a)
merge_data.depends_on(transform_b)
```

**Merge task details:**
- Duration: 2 minutes (combining datasets)
- CPU: 2 cores (parallel merge operations)
- RAM: 16 GB (holds combined dataset)
- Dependencies: Must wait for **both** transformations to complete
- **Fan-in point**: Converges from parallel streams to single output

**Why fan-in?**
- Need all transformed data before merging
- Ensures data consistency
- Allows parallel transformations to complete independently

### Step 5: Create Load Task

```python
load_result = g.add_task("load", duration=3.0)
load_result.uses(cpu, 1.0).uses(ram, 4.0).uses(disk_io, 100.0)
load_result.depends_on(merge_data)
```

**Load task details:**
- Duration: 3 minutes (writing to data warehouse)
- CPU: 1 core (sequential write)
- RAM: 4 GB (buffer for writes)
- Disk I/O: 100 MB/s (use full bandwidth for final write)
- Dependency: Must wait for merge to complete

### Step 6: Solve and Verify Initial State

```python
execution_graph = g.solve()
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"extract-a", "extract-b"}, "Both extract tasks should be ready"
```

**Expected behavior:**
- Initially, both `extract-a` and `extract-b` are ready (parallel fan-out)
- They can execute simultaneously because resources allow it
- Neither depends on the other

### Step 7: Execute Extract Phase

```python
print(f"Ready tasks: {execution_graph.get_ready_tasks()}")  # Output: Ready tasks: ['extract-a', 'extract-b']
```

```python
execution_graph.mark_complete("extract-a")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"extract-b", "transform-a"}, "extract-b and transform-a should be ready"
```
```

```python
execution_graph.mark_complete("extract-b")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"transform-a", "transform-b"}, "Both transform tasks should be ready"
```

**After extract phase:**
- Both `transform-a` and `transform-b` become ready
- They can execute in parallel

### Step 8: Execute Transform Phase

```python
execution_graph.mark_complete("transform-a")
ready = execution_graph.get_ready_tasks()
assert "transform-b" in ready, "transform-b still running"
assert "merge" not in ready, "merge waits for both transforms"
```

```python
execution_graph.mark_complete("transform-b")
ready = execution_graph.get_ready_tasks()
assert ready == ["merge"], "Only merge should be ready"
```

**After transform phase:**
- `merge` becomes ready (fan-in complete)
- Only one task ready at this point

### Step 9: Execute Merge and Load Phases

```python
execution_graph.mark_complete("merge")
ready = execution_graph.get_ready_tasks()
assert ready == ["load"], "Only load should be ready"
```

```python
execution_graph.mark_complete("load")
ready = execution_graph.get_ready_tasks()
assert ready == [], "All tasks completed"
```

**Final state:**
- All tasks completed successfully
- No tasks remaining

## Key Takeaways

1. **Fan-out pattern**: Multiple tasks (`extract-a`, `extract-b`) start simultaneously, independent of each other
2. **Fan-in pattern**: Multiple dependencies converge (`merge` waits for both `transform-a` and `transform-b`)
3. **Parallel execution**: Independent tasks run in parallel when resources allow
4. **Multiple resource types**: Balance CPU, RAM, and I/O constraints
5. **Resource planning**: Verify that parallel tasks don't exceed resource limits

## Visualizing the Flow

```
extract-a ──→ transform-a ──┐
                               ├─→ merge ──→ load
extract-b ──→ transform-b ──┘
```

- **Fan-out**: Two parallel streams from extract
- **Parallel transforms**: Both transform tasks can run simultaneously
- **Fan-in**: Merge waits for both transforms to complete
- **Sequential load**: Final output depends on merge

## Related Concepts

- [CI/CD Pipeline](ci-cd-pipeline.md) - Sequential pipeline without fan-out
- [Cloud Resource Allocation](cloud-resource-allocation.md) - Multi-tenant resource sharing
- [API Documentation](../api.md) - Complete API reference
