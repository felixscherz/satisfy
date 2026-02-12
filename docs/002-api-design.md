# API Design

This document specifies the API design for the satisfy scheduling library, focusing on the interface that users will interact with.

## Overview

The satisfy library provides a task scheduling system that optimizes execution time while respecting:
- Dependency constraints (task ordering)
- Mutex constraints (mutual exclusion)
- Resource constraints (limited resource capacity)

## Core Classes

### Resource

Represents a limited resource that tasks can consume (e.g., CPU, RAM, GPU).

```python
class Resource:
    def __init__(self, id: str, limit: float):
        """Initialize a resource with a capacity limit.

        Args:
            id: Unique identifier for this resource (e.g., 'cpu', 'ram')
            limit: Total available amount. Users can adjust this value before solving.
        """
```

**Key Points:**
- Uses simple floats for resource amounts (user manages units)
- `limit` is mutable - users can adjust it before calling `solve()`
- No validation on `limit` values - trusts the user

**Example:**
```python
cpu = Resource(id='cpu', limit=2.0)  # 2 CPU cores
ram = Resource(id='ram', limit=16.0)  # 16 GB RAM

# Later, user can adjust the limit
cpu.limit = 4.0  # Upgrade to 4 cores
```

---

### Task

Represents a unit of work with duration, dependencies, and resource requirements.

```python
class Task:
    def __init__(self, graph: Graph, id: str, duration: float):
        """Initialize a task.

        Args:
            graph: The Graph this task belongs to
            id: Unique identifier for this task
            duration: How long the task takes to execute
        """

    def depends_on(self, task: Task) -> Task:
        """Add a dependency constraint.

        This task cannot start until `task` completes.
        Returns self for method chaining.
        """

    def mutually_exclusive_with(self, task: Task) -> Task:
        """Add a mutex constraint.

        This task and `task` cannot run at the same time.
        Returns self for method chaining.
        """

    def uses(self, resource: Resource, amount: float) -> Task:
        """Declare resource usage.

        This task consumes `amount` of `resource` while running.
        The resource is released when the task completes.
        No validation happens here - validation occurs at solve time.
        Returns self for method chaining.
        """
```

**Key Points:**
- Uses fluent interface pattern - all constraint methods return `self`
- No immediate validation - users can freely define constraints
- Duration is in the same time unit across all tasks (user's responsibility)
- Multiple resources can be used: chain `.uses()` calls or call multiple times

**Example:**
```python
g = Graph()

t1 = Task(g, id='task-1', duration=5.0)
t1.uses(cpu, 1.0)
t1.uses(ram, 4.0)

t2 = Task(g, id='task-2', duration=3.0)
t2.uses(cpu, 1.5)
t2.depends_on(t1)
```

---

### Graph

Container for tasks and constraints, and entry point for the solver.

```python
class Graph:
    def __init__(self):
        """Initialize an empty constraint graph."""

    def solve(self) -> ExecutionGraph:
        """Compute an optimal schedule.

        Finds a schedule that:
        1. Satisfies all dependency constraints
        2. Satisfies all mutex constraints
        3. Satisfies all resource constraints
        4. Minimizes total execution duration

        Returns:
            ExecutionGraph that can be queried during execution

        Raises:
            ValueError: If a task requests more than resource.limit
            SchedulerError: If no feasible schedule exists
        """
```

**Key Points:**
- Resources are automatically discovered from tasks via `.uses()` calls
- No explicit `add_resource()` or `add_task()` methods needed
- ALL validation happens at solve time
- Solves for minimum total duration (makespan)

**Example:**
```python
g = Graph()

# Define tasks and constraints...
# (see Task examples above)

# Solve the problem
execution_graph = g.solve()
```

---

### ExecutionGraph

Represents the solution - a schedule that an execution engine can follow.

```python
class ExecutionGraph:
    def get_ready_tasks(self) -> list[str]:
        """Get tasks that can start now.

        Returns:
            List of task IDs that:
            1. Have all dependencies satisfied
            2. Have sufficient resources available
        """

    def mark_complete(self, task_id: str) -> None:
        """Mark a task as completed.

        Frees the resources consumed by the task and unlocks
        dependent tasks.

        Args:
            task_id: The ID of the task to mark complete

        Raises:
            ValueError: If task_id is not found
            RuntimeError: If task has dependencies not completed
        """

    def get_task_info(self, task_id: str) -> TaskInfo:
        """Get information about a task.

        Args:
            task_id: The ID of the task

        Returns:
            TaskInfo with details (duration, resources, etc.)
        """
```

**Key Points:**
- Stateful: tracks which tasks are completed
- Designed for iterative execution by an external engine
- Thread-safety is the responsibility of the caller

**Example:**
```python
execution_graph = g.solve()

# Execute tasks iteratively
while True:
    ready = execution_graph.get_ready_tasks()
    if not ready:
        break

    # Execute first ready task (or run in parallel)
    task_id = ready[0]
    # ... execute task externally ...

    # Mark as complete
    execution_graph.mark_complete(task_id)
```

---

### TaskInfo

Immutable snapshot of task metadata (returned by `ExecutionGraph.get_task_info`).

```python
@dataclass(frozen=True)
class TaskInfo:
    id: str
    duration: float
    resource_requirements: dict[Resource, float]
    dependencies: list[str]  # Task IDs
```

---

## Validation Strategy

### During Graph Construction (Flexible)
- **No validation errors are raised**
- Users can:
  - Set any resource amounts in `.uses()`
  - Adjust `resource.limit` at any time
  - Add any dependencies or mutexes
- This allows experimentation with different configurations

### At Solve Time (Strict)
- **All validation happens here**
- Validates:
  1. No task requests more than `resource.limit`
  2. A feasible schedule exists given all constraints
- Raises errors if constraints cannot be satisfied
- Once solved, the `ExecutionGraph` is immutable

**Example showing flexibility:**
```python
# Experiment with different hardware configurations
cpu = Resource(id='cpu', limit=2.0)  # Start small

g = Graph()
t1 = Task(g, id='task-1', duration=5.0)
t1.uses(cpu, 2.0)

t2 = Task(g, id='task-2', duration=5.0)
t2.uses(cpu, 2.0)

# Try to solve - this will fail
# execution_graph = g.solve()  # SchedulerError: impossible schedule

# Upgrade CPU and try again
cpu.limit = 4.0
execution_graph = g.solve()  # Success - tasks can run in parallel
```

---

## Complete Usage Example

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

process_a = Task(g, id='process-a', duration=8.0)
process_a.uses(cpu, 1.0)
process_a.uses(ram, 4.0)
process_a.depends_on(download)

process_b = Task(g, id='process-b', duration=6.0)
process_b.uses(cpu, 1.0)
process_b.uses(ram, 8.0)
process_b.depends_on(download)

# Mutually exclusive - cannot run in parallel
process_a.mutually_exclusive_with(process_b)

# Solve
execution_graph = g.solve()

# Execute
ready = execution_graph.get_ready_tasks()
print(f"Ready to start: {ready}")  # ['download']

execution_graph.mark_complete('download')

ready = execution_graph.get_ready_tasks()
print(f"Ready to start: {ready}")  # ['process-a', 'process-b']
# But they can't run together due to mutex

# Choose one to execute
execution_graph.mark_complete('process-a')

ready = execution_graph.get_ready_tasks()
print(f"Ready to start: {ready}")  # ['process-b']
```

---

## Design Decisions and Rationale

### Why No Immediate Validation?

**Problem:** If we validate immediately when `.uses()` is called, users cannot:
- Test different hardware configurations
- Change resource limits after declaring tasks
- Build constraints incrementally

**Solution:** Defer all validation to `solve()` time. This provides maximum flexibility while ensuring correctness before execution.

### Why Fluent Interface?

**Problem:** Task definitions can get verbose with many constraints.

**Solution:** Return `self` from constraint methods (`depends_on()`, `mutually_exclusive_with()`, `uses()`), allowing method chaining:
```python
task.depends_on(t1).mutually_exclusive_with(t2).uses(cpu, 1.0)
```

### Why Separate Graph and ExecutionGraph?

**Problem:** Mixing problem definition with solution tracking creates confusion.

**Solution:**
- `Graph` = Problem definition (what to do)
- `ExecutionGraph` = Solution representation (how to do it)
- Clear separation of concerns

### Why ExecutionGraph Uses Task IDs Instead of Task Objects?

**Problem:** Returning Task objects would allow mutation of the solved schedule.

**Solution:** Use string IDs. This:
- Prevents accidental mutation
- Simplifies serialization (for distributed systems)
- Makes API clearer about what's happening

### Why Resources Are Just Floats?

**Problem:** Different resources have different units (cores, GB, MB, etc.).

**Solution:** Use floats and let users manage units. This:
- Avoids complexity of unit conversion
- Allows users to define custom units
- Keeps the library simple and focused

### How Floats Map to Internal Integer Solver?

**Problem:** OR-Tools CP-SAT solver (our underlying optimization engine) requires all values to be integers. However, forcing users to work with integers would make the API less intuitive (e.g., expressing 0.5 CPU cores as 50 units).

**Solution:** Accept floats in the API and scale them to integers internally before passing to OR-Tools.

**How scaling works:**
```python
# User provides floats
cpu = Resource(id='cpu', limit=2.0)
task.uses(cpu, 0.5)  # 0.5 CPU cores

# Internally, library scales to integers
SCALING_FACTOR = 100
cpu_scaled = 2.0 * 100 = 200  # internal value
demand_scaled = 0.5 * 100 = 50  # internal value
```

**Key points:**
- All float values are multiplied by a scaling factor (default: 100) to convert to integers
- Scaling happens transparently during `solve()` - users never see the integers
- Results are converted back to floats before being returned to users
- This gives users natural float API while satisfying OR-Tools' integer requirement

**Performance vs. precision trade-off:**

The scaling factor balances two competing goals:

| Scaling Factor | User Precision | Example Usage | Solver Performance |
|----------------|-----------------|----------------|-------------------|
| 10 | 0.1 units | 2.3 GB, 0.7 cores | Best |
| 100 | 0.01 units | 2.34 GB, 0.75 cores | Good |
| 1000 | 0.001 units | 2.345 GB, 0.750 cores | Slower |

**Recommendations:**
- Default scaling factor of 100 provides good balance for most use cases
- Higher precision (larger scaling factor) can make solving 2-10x slower
- For typical scheduling (seconds/minutes, CPU cores, GB RAM), factor 100 is sufficient

**Integer overflow considerations:**
- OR-Tools uses 64-bit integers: range ±9.2 × 10^18
- With scaling factor 100, you can represent durations up to ~10^17 units
- In practice: months of scheduling with millisecond precision, or years with second precision
- The library validates at solve time and raises `ValueError` if scaling would overflow

**Example showing internal transformation:**
```python
# User code
g = Graph()
cpu = Resource(id='cpu', limit=4.0)
t1 = Task(g, id='task-1', duration=5.5)
t1.uses(cpu, 1.25)
execution_graph = g.solve()

# What happens inside solve():
# 1. Scale all values to integers
cpu_limit_int = 400      # 4.0 * 100
duration_int = 550         # 5.5 * 100
demand_int = 125          # 1.25 * 100

# 2. Build OR-Tools model with integers
model.AddCumulative(intervals=[t1_interval], demands=[125], capacity=400)

# 3. Solve using CP-SAT integer solver
# 4. Convert solution back to floats
# User sees original float values in ExecutionGraph
```

---

## Future Considerations

### Potential Enhancements

1. **Task Groups**: Define groups of tasks with shared constraints
2. **Time Windows**: Tasks must run within specific time ranges
3. **Priorities**: Prefer some tasks over others when resources are tight
4. **Preemption**: Allow tasks to be paused and resumed
5. **Parallel Execution Graph**: Support querying multiple ready tasks for batch execution
6. **Schedule Visualization**: Export schedule as timeline or Gantt chart

### Extensibility

The design allows for:
- Custom constraint types (beyond dependencies, mutexes, resources)
- Alternative solver strategies (e.g., optimize for cost, not just time)
- Pluggable resource allocation policies

---

## Notes

- All durations are in the same time unit (user's choice: seconds, minutes, etc.)
- All resource amounts are in the same unit per resource type (user's choice)
- The library is not thread-safe - external synchronization is needed for concurrent access
- Circular dependencies are detected and rejected at solve time
