# Cloud Resource Allocation

## Overview

This example demonstrates multi-tenant workload scheduling with multiple resource types including CPU, GPU, RAM, and network bandwidth. We'll model a cloud platform where multiple tenants compete for shared resources.

## Problem Description

A cloud platform manages resources for multiple tenants running different workloads:

**Tenant 1 - Machine Learning Training:**
- Heavy GPU usage for model training
- High CPU for preprocessing
- Large RAM for batch processing
- Moderate network for data ingestion

**Tenant 2 - Data Analytics:**
- CPU-intensive query processing
- Moderate RAM for data aggregation
- Low network usage
- No GPU needed

**Tenant 3 - Web Services:**
- Light CPU for request handling
- Low RAM for caching
- High network for serving traffic
- No GPU needed

Available resources:
- **CPU**: 16 cores
- **GPU**: 2 GPUs
- **RAM**: 64 GB
- **Network**: 10 Gbps

We want to:
- Schedule tasks from multiple tenants efficiently
- Respect resource limits across all tenants
- Demonstrate GPU allocation patterns
- Handle network bandwidth constraints

## Solution

### Step 1: Define Resources

```python
from satisfy import Graph, Resource

g = Graph()
```

```python
cpu = Resource(id="cpu", limit=16.0)
gpu = Resource(id="gpu", limit=2.0)
ram = Resource(id="ram", limit=64.0)
network = Resource(id="network", limit=10.0)
```

**Why these values?**
- CPU: 16 cores for multiple parallel workloads
- GPU: 2 GPUs (scarce resource for ML workloads)
- RAM: 64 GB to accommodate multiple tenants
- Network: 10 Gbps for high-bandwidth services

### Step 2: Tenant 1 - Machine Learning Tasks

```python
ml_preprocess = g.add_task("ml-preprocess", duration=4.0)
ml_preprocess.uses(cpu, 4.0).uses(ram, 16.0).uses(network, 2.0)
```

**ML Preprocess details:**
- Duration: 4 minutes
- CPU: 4 cores (parallel data preprocessing)
- RAM: 16 GB (batch data in memory)
- Network: 2 Gbps (fetch training data)
- No GPU needed for preprocessing

```python
ml_train = g.add_task("ml-train", duration=10.0)
ml_train.uses(cpu, 8.0).uses(gpu, 2.0).uses(ram, 32.0).uses(network, 1.0)
ml_train.depends_on(ml_preprocess)
```

**ML Training details:**
- Duration: 10 minutes (long training job)
- CPU: 8 cores (intensive training)
- GPU: 2 GPUs (uses all available GPU capacity)
- RAM: 32 GB (large model in memory)
- Network: 1 Gbps (model checkpointing)
- Dependency: Must preprocess data first

**Key insight:**
- This task uses **all** GPUs (2/2)
- No other tasks requiring GPU can run simultaneously
- Demonstrates GPU contention handling

### Step 3: Tenant 2 - Data Analytics Tasks

```python
analytics_query = g.add_task("analytics-query", duration=5.0)
analytics_query.uses(cpu, 6.0).uses(ram, 12.0).uses(network, 0.5)
```

**Analytics Query details:**
- Duration: 5 minutes
- CPU: 6 cores (parallel query execution)
- RAM: 12 GB (data aggregation)
- Network: 0.5 Gbps (query results)
- No GPU needed (analytics workloads are CPU-bound)

**Can this run with ML training?**
- CPU: 6 (analytics) + 8 (ML) = 14 < 16 ✓
- RAM: 12 (analytics) + 32 (ML) = 44 < 64 ✓
- GPU: 0 (analytics) + 2 (ML) = 2 ≤ 2 ✓
- Network: 0.5 (analytics) + 1 (ML) = 1.5 < 10 ✓
- **Yes, can run in parallel!**

```python
analytics_report = g.add_task("analytics-report", duration=2.0)
analytics_report.uses(cpu, 2.0).uses(ram, 4.0).uses(network, 1.0)
analytics_report.depends_on(analytics_query)
```

**Analytics Report details:**
- Duration: 2 minutes (report generation)
- CPU: 2 cores (formatting)
- RAM: 4 GB (report buffer)
- Network: 1 Gbps (deliver report)
- Dependency: Must complete query first

### Step 4: Tenant 3 - Web Services Tasks

```python
web_deploy = g.add_task("web-deploy", duration=3.0)
web_deploy.uses(cpu, 2.0).uses(ram, 8.0).uses(network, 5.0)
```

**Web Deploy details:**
- Duration: 3 minutes
- CPU: 2 cores (container startup)
- RAM: 8 GB (service instances)
- Network: 5 Gbps (high bandwidth for serving)
- No GPU needed

**Can this run with ML training and analytics query?**
- CPU: 2 (web) + 8 (ML) + 6 (analytics) = 16 = 16 ✓ (exactly fits)
- RAM: 8 (web) + 32 (ML) + 12 (analytics) = 52 < 64 ✓
- GPU: 0 (web) + 2 (ML) + 0 (analytics) = 2 ≤ 2 ✓
- Network: 5 (web) + 1 (ML) + 0.5 (analytics) = 6.5 < 10 ✓
- **Yes, can run in parallel!**

```python
web_serve = g.add_task("web-serve", duration=15.0)
web_serve.uses(cpu, 2.0).uses(ram, 8.0).uses(network, 5.0)
web_serve.depends_on(web_deploy)
```

**Web Serve details:**
- Duration: 15 minutes (long-running service)
- CPU: 2 cores (request handling)
- RAM: 8 GB (service instances)
- Network: 5 Gbps (serving traffic)
- Dependency: Must deploy first

### Step 5: Solve and Verify Initial State

```python
execution_graph = g.solve()
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"ml-preprocess", "analytics-query", "web-deploy"}, "All tenant initial tasks should be ready"
```

**Expected behavior:**
- Three initial tasks from different tenants
- All can start simultaneously (resources allow it)
- Demonstrates multi-tenant parallel execution

### Step 6: Execute First Wave

```python
print(f"Ready tasks: {execution_graph.get_ready_tasks()}")  # Output: Ready tasks: ['ml-preprocess', 'analytics-query', 'web-deploy']
```

```python
execution_graph.mark_complete("ml-preprocess")
execution_graph.mark_complete("analytics-query")
execution_graph.mark_complete("web-deploy")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"ml-train", "analytics-report", "web-serve"}, "Second wave of tasks ready"
```

**After first wave:**
- `ml-train` ready (heavy GPU usage)
- `analytics-report` ready (light CPU, RAM)
- `web-serve` ready (high network)
- All three can run in parallel

### Step 7: Execute Second Wave

```python
execution_graph.mark_complete("ml-train")
execution_graph.mark_complete("analytics-report")
execution_graph.mark_complete("web-serve")
ready = execution_graph.get_ready_tasks()
assert ready == [], "All tasks completed"
```

**Final state:**
- All tenant workloads completed
- Resources freed
- All tasks successful

## Key Takeaways

1. **Multi-tenant scheduling**: Tasks from different tenants can run in parallel
2. **GPU allocation**: Scarce GPU resources (2 GPUs) are allocated carefully
3. **Multiple resource types**: Balance CPU, GPU, RAM, and network constraints
4. **Resource planning**: Verify that parallel tasks fit within resource limits
5. **Tenant isolation**: Each tenant's tasks are independent but share resources

## Resource Allocation Summary

**Initial tasks (parallel):**
- `ml-preprocess`: CPU 4, RAM 16, Network 2
- `analytics-query`: CPU 6, RAM 12, Network 0.5
- `web-deploy`: CPU 2, RAM 8, Network 5
- **Total**: CPU 12/16, RAM 36/64, Network 7.5/10 ✓

**Second wave (parallel):**
- `ml-train`: CPU 8, GPU 2, RAM 32, Network 1
- `analytics-report`: CPU 2, RAM 4, Network 1
- `web-serve`: CPU 2, RAM 8, Network 5
- **Total**: CPU 12/16, GPU 2/2, RAM 44/64, Network 7/10 ✓

**Peak usage**: CPU 12/16 (75%), GPU 2/2 (100%), RAM 44/64 (69%), Network 7.5/10 (75%)

## Related Concepts

- [Data Processing Workflow](data-processing-workflow.md) - Fan-out/fan-in patterns
- [Batch Job Orchestration](batch-job-orchestration.md) - Complex dependency graphs
- [API Documentation](../api.md) - Complete API reference
