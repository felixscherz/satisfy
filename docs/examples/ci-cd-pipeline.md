# CI/CD Pipeline Scheduling

## Overview

This example demonstrates how to model a CI/CD pipeline with resource constraints using the satisfy scheduler. We'll create a build and test pipeline that optimizes for parallel execution while respecting CPU and RAM constraints.

## Problem Description

A typical CI/CD pipeline involves multiple stages that must execute in a specific order:

1. **Lint** - Quick code quality checks (low resource usage)
2. **Compile** - Build the project (high CPU, high RAM)
3. **Test Unit** - Run unit tests (medium CPU, medium RAM)
4. **Test Integration** - Run integration tests (high RAM, depends on unit tests)
5. **Package** - Create deployment artifacts (low resource usage, depends on all tests)

The pipeline has limited resources available:
- **CPU**: 4 cores for parallel builds
- **RAM**: 16 GB for compilation and testing

We want to:
- Execute tasks in parallel where possible to minimize total build time
- Respect resource constraints (don't exceed CPU or RAM limits)
- Maintain correct ordering (dependencies)

## Solution

### Step 1: Define Resources

```python
from satisfy import Graph, Resource

g = Graph()
```

```python
cpu = Resource(id="cpu", limit=4.0)
ram = Resource(id="ram", limit=16.0)
```

**Why these values?**
- CPU: 4 cores is a typical CI runner configuration
- RAM: 16 GB provides enough headroom for compilation and parallel testing
- These limits ensure tasks don't starve each other for resources

### Step 2: Create Tasks

```python
lint = g.add_task("lint", duration=1.0)
lint.uses(cpu, 1.0).uses(ram, 1.0)
```

**Lint task details:**
- Duration: 1 minute (quick static analysis)
- CPU: 1 core (linting is typically single-threaded)
- RAM: 1 GB (low memory footprint)

```python
compile = g.add_task("compile", duration=5.0)
compile.uses(cpu, 4.0).uses(ram, 8.0)
compile.depends_on(lint)
```

**Compile task details:**
- Duration: 5 minutes (build time)
- CPU: 4 cores (uses all available CPU for parallel compilation)
- RAM: 8 GB (moderate memory for compilation)
- Dependency: Must wait for lint to complete (fail fast on code quality issues)

```python
test_unit = g.add_task("test-unit", duration=3.0)
test_unit.uses(cpu, 2.0).uses(ram, 4.0)
test_unit.depends_on(compile)
```

**Unit tests details:**
- Duration: 3 minutes
- CPU: 2 cores (parallel test execution)
- RAM: 4 GB (moderate memory for test runner)
- Dependency: Must compile first

```python
test_integration = g.add_task("test-integration", duration=4.0)
test_integration.uses(cpu, 2.0).uses(ram, 12.0)
test_integration.depends_on(test_unit)
```

**Integration tests details:**
- Duration: 4 minutes (longer due to setup/teardown)
- CPU: 2 cores (can run in parallel with unit tests if resources allow)
- RAM: 12 GB (high memory - often need to spin up databases/services)
- Dependency: Must pass unit tests first (fail fast)

```python
package = g.add_task("package", duration=1.0)
package.uses(cpu, 1.0).uses(ram, 2.0)
package.depends_on(test_integration)
```

**Package task details:**
- Duration: 1 minute (simple artifact creation)
- CPU: 1 core (minimal CPU needed)
- RAM: 2 GB (low memory)
- Dependency: Must pass all tests first

### Step 3: Solve and Verify

```python
execution_graph = g.solve()
ready = execution_graph.get_ready_tasks()
assert ready == ["lint"], "Only lint should be ready initially"
```

**Expected behavior:**
- Initially, only `lint` is ready (no dependencies)
- After `lint` completes, `compile` becomes ready
- After `compile` completes, `test-unit` becomes ready
- After `test-unit` completes, `test-integration` becomes ready
- After `test-integration` completes, `package` becomes ready

### Step 4: Execute Pipeline Sequentially

```python
print(f"Ready tasks: {execution_graph.get_ready_tasks()}")  # Output: Ready tasks: ['lint']
```

```python
execution_graph.mark_complete("lint")
print(f"Ready tasks after lint: {execution_graph.get_ready_tasks()}")  # Output: Ready tasks after lint: ['compile']
```

```python
execution_graph.mark_complete("compile")
print(f"Ready tasks after compile: {execution_graph.get_ready_tasks()}")  # Output: Ready tasks after compile: ['test-unit']
```

```python
execution_graph.mark_complete("test-unit")
print(f"Ready tasks after test-unit: {execution_graph.get_ready_tasks()}")  # Output: Ready tasks after test-unit: ['test-integration']
```

```python
execution_graph.mark_complete("test-integration")
print(f"Ready tasks after test-integration: {execution_graph.get_ready_tasks()}")  # Output: Ready tasks after test-integration: ['package']
```

```python
execution_graph.mark_complete("package")
print(f"Ready tasks after package: {execution_graph.get_ready_tasks()}")  # Output: Ready tasks after package: []
```

**Execution flow:**
1. Start with only `lint` ready
2. Each completion unlocks the next task in the chain
3. Final state: no tasks remaining

### Step 5: Query Task Information

```python
compile_info = execution_graph.get_task_info("compile")
assert compile_info.id == "compile"
assert compile_info.duration == 5.0
assert compile_info.resource_requirements == {"cpu": 4.0, "ram": 8.0}
assert compile_info.dependencies == ["lint"]
```

**Why query task info?**
- Verify the task configuration is correct
- Get task details for logging/monitoring
- Useful for building dashboards or progress displays

## Key Takeaways

1. **Dependency chains**: Build a sequential pipeline using `depends_on()` - each task waits for its predecessor
2. **Resource constraints**: Define realistic limits (CPU: 4, RAM: 16) to prevent resource starvation
3. **Method chaining**: Use fluent API for cleaner code: `task.depends_on(other).uses(cpu, 2.0)`
4. **Execution tracking**: Use `get_ready_tasks()` to know what can run next
5. **State management**: Call `mark_complete()` to advance the pipeline state

## Related Concepts

- [Data Processing Workflow](data-processing-workflow.md) - Fan-out/fan-in patterns
- [Resource Allocation](cloud-resource-allocation.md) - Multiple resource types
- [API Documentation](../api.md) - Complete API reference
