# Solver Integration with Google OR-Tools

This document specifies the integration strategy for using Google OR-Tools CP-SAT solver with the satisfy scheduling library.

## Overview

Satisfy will use **Google OR-Tools CP-SAT** as the underlying constraint programming solver. CP-SAT is ideal for our scheduling problem because:

- **Award-winning performance**: Won international constraint programming competition since 2013
- **Native support for scheduling**: Built-in precedence, no-overlap, and cumulative constraints
- **Fast and efficient**: Handles moderate to large scheduling problems quickly
- **Good Python API**: Clean, intuitive interface for model building
- **Permissive license**: Apache 2.0 allows for flexible reuse
- **Active community**: 13.1k+ GitHub stars, extensive documentation

## Architecture

### High-Level Design

```
┌─────────────────┐
│   User Code     │
│ (Fluent API)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Graph Class   │
│  (Model Builder)│
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  OR-Tools Model │
│   (CP-SAT)       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Solver        │
│   (CP-SAT)       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│Execution Graph  │
│(Solution Proxy) │
└─────────────────┘
```

### Key Design Decisions

1. **Separation of concerns**:
   - `Graph` class: Problem definition (user-facing API)
   - OR-Tools model: Internal solver representation
   - `ExecutionGraph`: Execution interface

2. **Mapping strategy**:
   - Task → CP-SAT variable or constraint
   - Dependencies → Precedence constraints
   - Mutex → No-overlap constraints
   - Resources → Cumulative constraints

3. **Fractions to integers**:
   - OR-Tools works with integers only
   - Scale resource amounts by factor (e.g., 100x for percentages)
   - `0.5` CPU core → `50` units (scaled)
   - `2.0` GB RAM → `2000` units (scaled)

## OR-Tools Concepts to Satisfy Concepts

### Task Mapping

| Satisfy Concept | OR-Tools Equivalent |
|----------------|---------------------|
| Task duration | Task's processing time (constant) |
| Task dependencies | Precedence constraints |
| Mutex constraints | No-overlap constraints |
| Resource usage | Cumulative constraints |
| Resource limit | Capacity constraint on cumulative |
| Makespan optimization | Minimize total time |

### Variable Representation

For each task `t`, we'll create:

```python
# OR-Tools variables
start_time[t] = model.NewIntervalVar(
    lower_bound=0,
    duration=duration[t],
    upper_bound=duration[t],
    name=f"start_{t.id}"
)
```

**Why interval variables?**
- Built-in precedence constraints
- Natural handling of durations
- No-overlap constraints work directly with intervals
- Cumulative constraints accept intervals

### Constraint Representations

#### Dependencies (Precedence)

```python
# Task A must finish before Task B starts
model.AddNoOverlap([A.start, B.start])
model.Add(B.start >= A.start + A.duration)
```

Actually, OR-Tools has a better way:

```python
# Add precedence using interval variables
model.AddNoOverlap([task.start_interval[t2]])
# This implicitly handles all dependencies if t2 depends on t
```

#### Mutex Constraints (No-Overlap)

```python
# Tasks that can't run simultaneously
model.AddNoOverlap([task.start_interval[t1], task.start_interval[t2]])
```

This is OR-Tools' native way to enforce mutual exclusion.

#### Resource Constraints (Cumulative)

```python
# Each task consumes resources over its duration
model.AddCumulative(
    intervals=[task.start_interval[t] for t in tasks],
    demands=[task.resource_demand[t] for t in tasks],  # e.g., 50 units
    capacity=resource.limit * scaling_factor
)
```

**Important details:**
- `demands`: Resource usage per time unit
- `capacity`: Total available resources
- Intervals: Which tasks are active when

### Optimization Objective

Minimize total makespan (time from first task start to last task end):

```python
# Find latest start time across all tasks
latest_start = model.NewIntVar(0, 10000, "latest_start")
model.AddMaxEquality(latest_start, [task.start[t] for t in tasks])

# Minimize this variable
model.Minimize(latest_start)
```

**Alternative approach:**
```python
# Define a "dummy" task that completes when all dependencies are done
dummy_start = model.NewIntVar(0, 10000, "dummy_start")
model.Add(dummy_start >= task.start[t] + task.duration[t])
for t in tasks:
    model.Add(dummy_start >= task.start[t])

model.Minimize(dummy_start)
```

## Implementation Phases

### Phase 1: Core Translation

**File**: `src/satisfy/solver.py`

```python
class Graph:
    def solve(self) -> ExecutionGraph:
        """Solve the scheduling problem using OR-Tools CP-SAT."""

        # Create OR-Tools model
        model = cp_model.CpModel()

        # Scale resource values to integers
        SCALING_FACTOR = 100  # 0.5 → 50

        # Step 1: Create interval variables for each task
        intervals = {}
        for task in self.tasks.values():
            lower_bound = 0  # Can start at time 0
            duration = task.duration * SCALING_FACTOR
            upper_bound = duration

            interval = model.NewIntVar(
                lower_bound=lower_bound,
                upper_bound=upper_bound,
                name=f"interval_{task.id}"
            )

            intervals[task.id] = interval

        # Step 2: Add precedence constraints
        for task_id, task in self.tasks.items():
            for dep_id in task.dependencies:
                dep_task = self.tasks[dep_id]
                model.Add(interval[task_id] >= interval[dep_id] + dep_task.duration)

        # Step 3: Add no-overlap constraints for mutex
        for mutex_group in self.mutex_groups.values():
            intervals_in_group = [intervals[task_id] for task_id in mutex_group]
            model.AddNoOverlap(intervals_in_group)

        # Step 4: Add cumulative constraints for resources
        for resource_id, resource in self.resources.items():
            task_intervals = []
            task_demands = []

            for task_id, task in self.tasks.items():
                if resource_id in task.resource_usage:
                    task_intervals.append(intervals[task_id])
                    # Scale resource demand
                    demand = task.resource_usage[resource_id] * SCALING_FACTOR
                    task_demands.append(demand)

            if task_intervals:
                model.AddCumulative(
                    intervals=task_intervals,
                    demands=task_demands,
                    capacity=resource.limit * SCALING_FACTOR
                )

        # Step 5: Set objective - minimize makespan
        latest_start = model.NewIntVar(0, 100000, "latest_start")
        all_starts = [intervals[task_id] for task_id in self.tasks]
        model.AddMaxEquality(latest_start, all_starts)
        model.Minimize(latest_start)

        # Step 6: Solve
        solver = cp_model.CpSolver()
        status = solver.Solve(model)

        # Step 7: Validate solution
        if status != cp_model.OPTIMAL and status != cp_model.FEASIBLE:
            raise SchedulerError(f"Cannot schedule tasks: {status}")

        # Step 8: Build ExecutionGraph
        execution_graph = ExecutionGraph(
            tasks=self.tasks,
            solver=solver,
            intervals=intervals
        )

        return execution_graph
```

### Phase 2: Graph Internals

**File**: `src/satisfy/graph.py`

```python
class Graph:
    def __init__(self):
        self.tasks: dict[str, Task] = {}
        self.mutex_groups: dict[int, list[str]] = {}
        self.resources: dict[str, Resource] = {}

        # Detect resources from tasks
        for task in self.tasks.values():
            for resource in task.resource_usage.keys():
                if resource not in self.resources:
                    self.resources[resource.id] = resource

    def add_task(self, task: Task) -> Task:
        """Register a task with the graph."""
        self.tasks[task.id] = task
        return task

    def add_mutex(self, *tasks: Task) -> None:
        """Add a mutex constraint between tasks."""
        group_id = len(self.mutex_groups)
        task_ids = [t.id for t in tasks]
        self.mutex_groups[group_id] = task_ids
```

### Phase 3: Execution Graph

**File**: `src/satisfy/execution_graph.py`

```python
class ExecutionGraph:
    def __init__(self, tasks: dict[str, Task], solver, intervals):
        self.tasks = tasks
        self.solver = solver
        self.intervals = intervals

    def get_ready_tasks(self) -> list[str]:
        """Get tasks that can start now (have all deps and resources)."""
        ready = []

        for task_id, task in self.tasks.items():
            # Check dependencies
            deps_met = all(
                self.solver.Value(self.intervals[dep_id]) == 0
                for dep_id in task.dependencies
            )

            if not deps_met:
                continue

            # Check resources (simplified - checks if task is scheduled)
            # In a more complex system, we'd track resource availability
            ready.append(task_id)

        return ready

    def mark_complete(self, task_id: str) -> None:
        """Mark a task as completed."""
        # Release resources and unlock dependent tasks
        pass

    def get_task_info(self, task_id: str) -> TaskInfo:
        """Get information about a task."""
        task = self.tasks[task_id]
        start_time = self.solver.Value(self.intervals[task_id])
        duration = task.duration

        # Get actual resource usage
        resource_usage = {}
        for resource_id, resource in task.resource_usage.items():
            actual_demand = self.solver.Value(
                self.intervals[task_id].max() -
                self.solver.Value(self.intervals[task_id].min())
            ) / 100  # Scale back

            # Resource demand during task execution
            actual_demand = task.resource_usage[resource_id]

        return TaskInfo(
            id=task.id,
            duration=duration,
            resource_requirements=resource_usage,
            dependencies=task.dependencies
        )
```

## Scaling Strategy

### Resource Scaling

OR-Tools requires integer values. We'll use a scaling factor:

```python
SCALING_FACTOR = 100  # 100x scaling

# Original
cpu_limit = 2.0
task_demand = 0.5

# Scaled
cpu_limit_scaled = 200
task_demand_scaled = 50

# Formula
scaled_value = original_value * SCALING_FACTOR
original_value = scaled_value / SCALING_FACTOR
```

**Rationale:**
- `100` is a good balance between precision and integer range
- Allows for precise resource tracking (0.01 granularity)
- Keeps values within 32-bit integer range for typical workloads
- Easy to explain to users

### Duration Scaling

Durations could also be scaled, but we'll keep them as floats internally:

```python
# Store as float in Task
task.duration = 5.0

# Use scaled version in OR-Tools
duration_scaled = int(task.duration * SCALING_FACTOR)

# Convert back in ExecutionGraph
actual_duration = solver.Value(interval) / SCALING_FACTOR
```

## Error Handling

### Infeasibility Detection

```python
if status == cp_model.INFEASIBLE:
    raise SchedulerError(
        "No feasible schedule exists. Check:"
        "1. Task resource requests don't exceed limits"
        "2. Mutex constraints are not mutually exclusive"
        "3. Dependencies form a valid DAG"
    )
```

### Validation at Solve Time

1. **Resource validation**:
   ```python
   for resource_id, resource in self.resources.items():
       # Check if any task requests more than available
       for task in self.tasks.values():
           if resource_id in task.resource_usage:
               demand = task.resource_usage[resource_id]
               if demand > resource.limit:
                   raise ValueError(
                       f"Task {task.id} requests {demand} {resource.unit} "
                       f"but resource {resource_id} only has {resource.limit}"
                   )
   ```

2. **Dependency validation**:
   ```python
   # Check for cycles
   graph = {task_id: task.dependencies for task_id, task in self.tasks.items()}
   cycles = find_cycles(graph)
   if cycles:
       raise SchedulerError(f"Circular dependencies detected: {cycles}")
   ```

## Example Workflow

### Complete Example

```python
from satisfy import Task, Graph, Resource

# Define resources
cpu = Resource(id='cpu', limit=2.0)
ram = Resource(id='ram', limit=16.0)

# Create graph
g = Graph()

# Define tasks
download = Task(g, id='download', duration=5.0)
download.uses(cpu, 0.5)
download.uses(ram, 4.0)

process_a = Task(g, id='process-a', duration=8.0)
process_a.uses(cpu, 1.0)
process_a.uses(ram, 4.0)
process_a.depends_on(download)

process_b = Task(g, id='process-b', duration=6.0)
process_b.uses(cpu, 1.0)
process_b.uses(ram, 8.0)
process_b.depends_on(download)

# Mutually exclusive
process_a.mutually_exclusive_with(process_b)

# Solve
execution_graph = g.solve()

# Execute
while True:
    ready = execution_graph.get_ready_tasks()
    if not ready:
        break

    # Execute first ready task
    task_id = ready[0]
    # ... execute task externally ...

    execution_graph.mark_complete(task_id)
```

### OR-Tools Model Behind the Scenes

```python
# What happens inside g.solve()

model = cp_model.CpModel()

# Create interval variables
download_interval = model.NewIntVar(0, 500, 'interval_download')  # 5.0 * 100
process_a_interval = model.NewIntVar(0, 800, 'interval_process_a')  # 8.0 * 100
process_b_interval = model.NewIntVar(0, 600, 'interval_process_b')  # 6.0 * 100

# Add precedence
model.Add(process_a_interval >= download_interval + 500)
model.Add(process_b_interval >= download_interval + 500)

# Add no-overlap (mutex)
model.AddNoOverlap([process_a_interval, process_b_interval])

# Add cumulative (CPU)
model.AddCumulative(
    intervals=[download_interval, process_a_interval, process_b_interval],
    demands=[50, 100, 100],  # Scaled demands
    capacity=200  # 2.0 * 100
)

# Add cumulative (RAM)
model.AddCumulative(
    intervals=[download_interval, process_a_interval, process_b_interval],
    demands=[400, 400, 800],  # Scaled demands
    capacity=1600  # 16.0 * 100
)

# Minimize makespan
latest_start = model.NewIntVar(0, 100000, 'latest_start')
model.AddMaxEquality(latest_start, [
    download_interval,
    process_a_interval,
    process_b_interval
])
model.Minimize(latest_start)

# Solve
solver = cp_model.CpSolver()
status = solver.Solve(model)

# Build execution graph
execution_graph = ExecutionGraph(tasks, solver, intervals)
```

## Advantages of This Approach

✅ **Clean separation**: Fluent API vs. solver internals
✅ **Powerful solver**: Leverages OR-Tools' 15+ years of optimization research
✅ **Native constraints**: Precedence, no-overlap, cumulative work naturally
✅ **Fast execution**: Handles medium/large problems efficiently
✅ **Flexible validation**: Detects infeasibility with clear error messages
✅ **Production-ready**: Active development, extensive testing, good docs

## Potential Enhancements

1. **Custom objective functions**: Optimize for cost, priority, etc.
2. **Time windows**: Tasks must run within specific time ranges
3. **Preemption**: Allow tasks to be paused and resumed
4. **Parallel execution**: Get all ready tasks at once
5. **Schedule export**: Export to Gantt chart or timeline
6. **Solver parameters**: Allow tuning search strategy

## Dependencies

Add to `pyproject.toml`:

```toml
[dependency-groups]
dev = [
    "pytest>=9.0.2",
    "ortools>=10.0.0",  # Google's CP-SAT solver
]
```

Install: `uv add ortools`

## Conclusion

This integration strategy uses OR-Tools CP-SAT as a powerful, battle-tested solver while maintaining a clean, user-friendly API. The separation of concerns (Graph for modeling, OR-Tools for solving, ExecutionGraph for execution) ensures maintainability and extensibility.
