# Initial Implementation Plan

**Status: ✅ Implemented**

## Overview

This document outlines the implementation plan for the satisfy scheduling library. The implementation follows the API design specified in `docs/002-api-design.md` and integrates with Google OR-Tools CP-SAT solver as described in `docs/003-solvers.md`.

## Design Principles

- **Fluent Interface**: All constraint methods return `self` for method chaining
- **Deferred Validation**: No validation during graph construction; all validation happens at `solve()` time
- **Task Creation**: Use `Graph.add_task()` pattern (similar to asyncio)
- **Immutable Solution**: Once solved, `ExecutionGraph` is immutable
- **Resource Flexibility**: `Resource.limit` is mutable - users can adjust before calling `solve()`

## Implementation Phases

### Phase 1: Core Data Structures

#### 1.1 Resource Class (`src/satisfy/resource.py`)
- **Purpose**: Represents a limited resource with capacity limit
- **Interface**:
  ```python
  class Resource:
      def __init__(self, id: str, limit: float):
          """Initialize a resource with a capacity limit.

          Args:
              id: Unique identifier for this resource (e.g., 'cpu', 'ram')
              limit: Total available amount. Users can adjust this value before solving.
          """
  ```
- **Key Points**:
  - `limit` is mutable (users can adjust before `solve()`)
  - No validation on `limit` values - trusts the user
  - Simple class with minimal logic

#### 1.2 TaskInfo Dataclass (`src/satisfy/task_info.py`)
- **Purpose**: Immutable snapshot of task metadata
- **Interface**:
  ```python
  @dataclass(frozen=True)
  class TaskInfo:
      id: str
      duration: float
      resource_requirements: dict[Resource, float]
      dependencies: list[str]  # Task IDs
  ```
- **Key Points**:
  - Frozen (immutable) - prevents modification of solved schedule
  - Returned by `ExecutionGraph.get_task_info()`
  - Contains all task metadata needed for execution

#### 1.3 SchedulerError Exception (`src/satisfy/exceptions.py`)
- **Purpose**: Custom exception for scheduling failures
- **Interface**:
  ```python
  class SchedulerError(Exception):
      """Raised when no feasible schedule exists given the constraints."""
      pass
  ```
- **Key Points**:
  - Distinct from `ValueError` (for invalid inputs)
  - Used when solver cannot find a feasible solution

---

### Phase 2: Task Implementation

#### 2.1 Task Class (`src/satisfy/task.py`)
- **Purpose**: Represents a unit of work with duration, dependencies, and resource requirements
- **Interface**:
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
- **Internal State**:
  - `id`: str - task identifier
  - `duration`: float - execution duration
  - `graph`: Graph - reference to parent graph
  - `dependencies`: list[str] - list of task IDs this task depends on
  - `mutex_groups`: list[int] - list of mutex group IDs this task belongs to
  - `resource_usage`: dict[str, float] - resource ID to amount mapping
- **Key Points**:
  - Fluent interface - all constraint methods return `self`
  - No immediate validation
  - Uses task IDs (strings) for dependencies internally

---

### Phase 3: Graph Implementation

#### 3.1 Graph Class - Task Registration (`src/satisfy/graph.py`)
- **Interface**:
  ```python
  class Graph:
      def __init__(self):
          """Initialize an empty constraint graph."""

      def add_task(self, id: str, duration: float) -> Task:
          """Create and register a new task.

          Args:
              id: Unique identifier for the task
              duration: How long the task takes to execute

          Returns:
              Task object for further constraint definition

          Raises:
              ValueError: If task ID already exists
          """
  ```
- **Internal State**:
  - `tasks`: dict[str, Task] - task registry
  - `resources`: dict[str, Resource] - resource registry (discovered from tasks)
  - `mutex_groups`: dict[int, list[str]] - mutex group registry (group ID to task IDs)
  - `_next_mutex_group_id`: int - counter for assigning mutex group IDs

---

### Phase 4: ExecutionGraph Implementation

#### 4.1 ExecutionGraph Class (`src/satisfy/execution_graph.py`)
- **Purpose**: Represents the solution - a schedule that an execution engine can follow
- **Interface**:
  ```python
  class ExecutionGraph:
      def get_ready_tasks(self) -> list[str]:
          """Get tasks that can start now.

          Returns:
              List of task IDs that:
              1. Have all dependencies satisfied (completed)
              2. Have sufficient resources available

          Note:
              Resource availability is tracked based on completed tasks.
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

          Raises:
              ValueError: If task_id is not found
          """
  ```
- **Internal State**:
  - `tasks`: dict[str, Task] - reference to original tasks
  - `completed_tasks`: set[str] - set of completed task IDs
  - `resource_usage_by_task`: dict[str, dict[str, float]] - task ID to resource usage mapping
- **Key Points**:
  - Stateful - tracks which tasks are completed
  - Designed for iterative execution by an external engine
  - Thread-safety is the responsibility of the caller

---

### Phase 5: Solver Integration

#### 5.1 Graph.solve() Method (`src/satisfy/graph.py`)
- **Interface**:
  ```python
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
          RuntimeError: If circular dependencies are detected
      """
  ```
- **Implementation Steps**:

  **Step 1: Pre-validation**
  - Discover all resources from tasks
  - Validate resource limits (no task requests more than resource.limit)
  - Detect circular dependencies using topological sort or DFS

  **Step 2: Initialize OR-Tools model**
  ```python
  from ortools.sat.python import cp_model
  model = cp_model.CpModel()
  ```

  **Step 3: Scale values to integers**
  ```python
  SCALING_FACTOR = 100  # 0.01 precision
  ```

  **Step 4: Create interval variables for each task**
  ```python
  intervals = {}
  for task in self.tasks.values():
      duration_scaled = int(task.duration * SCALING_FACTOR)
      interval = model.NewIntVar(
          lower_bound=0,
          upper_bound=sum(task.duration for task in self.tasks.values()) * SCALING_FACTOR,
          name=f"start_{task.id}"
      )
      intervals[task.id] = interval
  ```

  **Step 5: Add precedence constraints (dependencies)**
  ```python
  for task in self.tasks.values():
      for dep_id in task.dependencies:
          dep_task = self.tasks[dep_id]
          duration_scaled = int(dep_task.duration * SCALING_FACTOR)
          model.Add(intervals[task.id] >= intervals[dep_id] + duration_scaled)
  ```

  **Step 6: Add no-overlap constraints (mutexes)**
  ```python
  for mutex_group in self.mutex_groups.values():
      intervals_in_group = [intervals[task_id] for task_id in mutex_group]
      model.AddNoOverlap(intervals_in_group)
  ```

  **Step 7: Add cumulative constraints (resources)**
  ```python
  for resource in self.resources.values():
      task_intervals = []
      task_demands = []

      for task in self.tasks.values():
          if resource.id in task.resource_usage:
              task_intervals.append(intervals[task.id])
              demand_scaled = int(task.resource_usage[resource.id] * SCALING_FACTOR)
              task_demands.append(demand_scaled)

      if task_intervals:
          capacity_scaled = int(resource.limit * SCALING_FACTOR)
          model.AddCumulative(
              intervals=task_intervals,
              demands=task_demands,
              capacity=capacity_scaled
          )
  ```

  **Step 8: Set objective (minimize makespan)**
  ```python
  latest_start = model.NewIntVar(0, 1000000, "latest_start")
  all_starts = [intervals[task_id] for task_id in self.tasks]
  model.AddMaxEquality(latest_start, all_starts)
  model.Minimize(latest_start)
  ```

  **Step 9: Solve the model**
  ```python
  solver = cp_model.CpSolver()
  status = solver.Solve(model)
  ```

  **Step 10: Validate solver status**
  ```python
  if status not in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
      raise SchedulerError(f"Cannot schedule tasks: {solver.StatusName(status)}")
  ```

  **Step 11: Build and return ExecutionGraph**
  ```python
  execution_graph = ExecutionGraph(
      tasks=self.tasks,
      solver=solver,
      intervals=intervals
  )
  return execution_graph
  ```

- **Key Points**:
  - All float values are scaled by 100 for integer requirements
  - Uses OR-Tools CP-SAT solver (constraint programming)
  - Minimizes makespan (total execution time)
  - Raises clear errors for infeasible schedules

---

### Phase 6: Exports

#### 6.1 Update `src/satisfy/__init__.py`
- Export public API:
  ```python
  from satisfy.graph import Graph
  from satisfy.task import Task
  from satisfy.resource import Resource
  from satisfy.task_info import TaskInfo
  from satisfy.exceptions import SchedulerError

  __all__ = [
      "Graph",
      "Task",
      "Resource",
      "TaskInfo",
      "SchedulerError",
  ]
  ```

---

### Phase 7: Dependency Management

#### 7.1 Add OR-Tools to `pyproject.toml`
```toml
[dependency-groups]
dev = [
    "pytest>=9.0.2",
    "ruff>=0.15.0",
]
dependencies = [
    "ortools>=10.0.0",
]
```

---

## Implementation Order

The implementation should follow this sequence to enable incremental testing:

1. **Phase 1**: Core data structures (Resource, TaskInfo, SchedulerError)
   - Can write simple tests immediately
   - No dependencies

2. **Phase 2**: Task class with fluent interface
   - Depends on Resource from Phase 1
   - Can test method chaining and state storage

3. **Phase 3**: Graph.add_task() method
   - Depends on Task from Phase 2
   - Can test task registration and uniqueness

4. **Phase 4**: ExecutionGraph (without solver)
   - Can test get_ready_tasks, mark_complete, get_task_info with mock data
   - Depends on TaskInfo from Phase 1

5. **Phase 7**: Add OR-Tools dependency
   - Run `uv add ortools`

6. **Phase 5**: Complete Graph.solve() with OR-Tools integration
   - Integrate all phases
   - Run full test suite

7. **Phase 6**: Exports
   - Update __init__.py
   - Verify imports work correctly

---

## Testing Strategy

### Incremental Testing
- Test each phase independently before moving to the next
- Use existing tests in `tests/test_basic_functionality.py` as validation
- Create additional unit tests as needed

### Test Categories
1. **Core data structures**: Test Resource, TaskInfo, exceptions
2. **Fluent interface**: Test method chaining on Task
3. **Task registration**: Test Graph.add_task() uniqueness and storage
4. **Execution graph**: Test get_ready_tasks, mark_complete, get_task_info
5. **Solver integration**: Test end-to-end scheduling with OR-Tools
6. **Error handling**: Test circular dependencies, resource limit errors, infeasible schedules

### Running Tests
```bash
# Run all tests
uv run pytest

# Run specific test file
uv run pytest tests/test_basic_functionality.py

# Run with verbose output
uv run pytest -v
```

---

## Notes

### Scaling Strategy
- **Scaling Factor**: 100 (default)
- **Precision**: 0.01 units (e.g., 0.01 CPU cores, 0.01 GB RAM)
- **Performance**: Higher precision (larger scaling factor) can make solving 2-10x slower
- **Range**: With factor 100, can represent durations up to ~10^17 units

### Integer Overflow Considerations
- OR-Tools uses 64-bit integers: range ±9.2 × 10^18
- Validate at solve time and raise `ValueError` if scaling would overflow

### Error Messages
- **ValueError**: Invalid inputs (e.g., task requests more than resource limit)
- **RuntimeError**: Runtime errors (e.g., circular dependencies)
- **SchedulerError**: Scheduling failures (e.g., no feasible schedule exists)

### Code Style
- Follow guidelines in `AGENTS.md`
- Use `uv run ruff check . --fix` for auto-fixing
- Use `uv run ruff format .` for formatting
- Always use type hints

---

## Future Enhancements (Out of Scope for Initial Implementation)

1. Task groups with shared constraints
2. Time windows for task execution
3. Task priorities for resource contention
4. Task preemption (pause and resume)
5. Schedule visualization (Gantt charts)
6. Custom objective functions (cost, latency, etc.)
7. Parallel task execution tracking
8. Schedule export/import for distributed systems

---

## Results

### Implementation Summary

The initial implementation of the satisfy scheduling library has been completed successfully. All seven phases of the implementation plan have been executed and tested.

### Completed Components

1. **Core Data Structures** (`src/satisfy/resource.py`, `src/satisfy/task_info.py`, `src/satisfy/exceptions.py`)
   - Resource class with mutable limit
   - TaskInfo frozen dataclass for immutable task metadata
   - SchedulerError exception for scheduling failures

2. **Task Class** (`src/satisfy/task.py`)
   - Fluent interface with method chaining
   - Support for dependencies (`depends_on`)
   - Support for mutex constraints (`mutually_exclusive_with`)
   - Resource usage declaration (`uses`)
   - No immediate validation as per design

3. **Graph Class** (`src/satisfy/graph.py`)
   - Task registration with `add_task()`
   - Internal resource discovery and registration
   - Mutex group management
   - Full solver integration with OR-Tools CP-SAT

4. **ExecutionGraph Class** (`src/satisfy/execution_graph.py`)
   - Ready task query (`get_ready_tasks`)
   - Task completion tracking (`mark_complete`)
   - Task information retrieval (`get_task_info`)
   - Stateful execution engine interface

5. **Solver Integration** (`src/satisfy/graph.py`)
   - Pre-validation (resource limits, circular dependencies)
   - Float-to-integer scaling (factor: 100)
   - OR-Tools interval variables
   - Precedence constraints (dependencies)
   - No-overlap constraints (mutexes)
   - Cumulative constraints (resources)
   - Makespan minimization objective
   - Empty graph handling

6. **Public API** (`src/satisfy/__init__.py`)
   - Clean exports: Graph, Task, Resource, TaskInfo, SchedulerError, ExecutionGraph

7. **Dependencies** (`pyproject.toml`)
   - OR-Tools version 9.0+ (constraint programming solver)

### Test Results

All 15 tests in `tests/test_basic_functionality.py` pass successfully:

- ✅ Basic dependency (two tasks)
- ✅ Dependency chain (A → B → C)
- ✅ Fluent interface returns self
- ✅ Resource constraints (insufficient capacity)
- ✅ Resource constraints (sufficient capacity)
- ✅ Mutex tasks
- ✅ Complex scenario (download → process_a | process_b)
- ✅ Get task info
- ✅ Mark complete with dependencies
- ✅ Circular dependencies detection
- ✅ Resource limit exceeded
- ✅ Empty graph
- ✅ Single task
- ✅ Multiple resources
- ✅ Complex nested dependencies

### Code Quality

- ✅ All linting checks pass (`uv run ruff check .`)
- ✅ Code properly formatted (`uv run ruff format .`)
- ✅ Type hints used throughout
- ✅ Follows project guidelines in `AGENTS.md`

### Design Decisions Followed

1. **Fluent Interface**: All constraint methods return `self` ✓
2. **Deferred Validation**: No validation during graph construction; all validation at `solve()` time ✓
3. **Task Creation**: `Graph.add_task()` pattern ✓
4. **Resource Flexibility**: `Resource.limit` is mutable ✓
5. **Scaling Strategy**: Float values scaled by 100 for OR-Tools integer solver ✓

### Implementation Notes

- Used OR-Tools CP-SAT solver (version 9.15.6755)
- Scaling factor of 100 provides 0.01 precision for durations and resources
- Circular dependency detection uses DFS with three-color marking
- Resource limit validation happens before solver invocation
- Empty graphs are handled gracefully
- Mutex constraints implemented using `AddNoOverlap`
- Resource constraints implemented using `AddCumulative`

### Files Created/Modified

**Created:**
- `src/satisfy/resource.py`
- `src/satisfy/task_info.py`
- `src/satisfy/exceptions.py`
- `src/satisfy/task.py`
- `src/satisfy/graph.py`
- `src/satisfy/execution_graph.py`

**Modified:**
- `src/satisfy/__init__.py` (exports)
- `pyproject.toml` (OR-Tools dependency)

---

## References

- API Design: `docs/002-api-design.md`
- Solver Integration: `docs/003-solvers.md`
- Development Guidelines: `AGENTS.md`
- Test Suite: `tests/test_basic_functionality.py`
