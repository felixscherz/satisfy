# Resource Constraints as Dependencies Implementation Plan

**Status: 🚧 In Progress**

## Overview

This document outlines implementation plan for encoding resource constraints as implicit dependencies using a duration transform. This enables `ExecutionGraph.get_ready_tasks()` to return only tasks that can safely run together without runtime resource tracking, while maintaining flexibility for duration estimates.

## Problem Statement

### Current Situation

OR-Tools solver ensures resource constraints are satisfied via `AddCumulative()`:

```python
# OR-Tools guarantees: at any time, sum(demands) ≤ capacity
model.AddCumulative(
    intervals=task_intervals,
    demands=task_demands,
    capacity=capacity,
)
```

**The Solver Knows:**
- Which tasks can run together at each time point
- Optimal ordering to minimize total time (makespan)
- Complete schedule with start/end times

**But We Don't Capture:**
- Which tasks are ordered due to explicit dependencies vs. resource constraints
- The specific ordering decisions OR-Tools made

**Result:**
- `get_ready_tasks()` may return tasks that exceed resources together
- No way to distinguish explicit vs. implicit (resource-based) ordering

### Current Execution Gap

```python
# Resources: CPU limit = 2.0
task_a: uses 1.5 CPU, duration 5
task_b: uses 1.5 CPU, duration 3

# Both fit individually
task_a: 1.5 ≤ 2.0 ✅
task_b: 1.5 ≤ 2.0 ✅

# But not together
task_a + task_b: 3.0 > 2.0 ❌

# Current get_ready_tasks() returns BOTH
ready = get_ready_tasks()  # ["task-a", "task-b"]
# Execution engine must be careful not to run them together!
```

## Solution: Duration Transform for Unique End Times

### Core Insight

**If every task's end time is unique, then:**
- Any task starting at another task's end time is either:
  1. Explicit dependency (known from `task.dependencies`), OR
  2. Implicit resource dependency (can be inferred)

**Transform Requirement:**
- No duration should be representable as a sum of other durations
- This ensures unique subset sums = unique end times

### Mathematical Foundation

This is similar to binary representation where each value has a unique representation.

**Example with powers of 2:**
```
Durations: 1, 2, 4, 8, 16, 32, ...

Possible sums: 1, 1+2=3, 1+2+4=7, 1+2+4+8=15, ...
All sums are unique!
```

### Transform Options

#### Option 1: Powers of 2 (Binary Encoding)

```python
# Transform durations to powers of 2
def transform_duration_power_of_two(original_durations: list[float]) -> dict[str, float]:
    """Transform durations to powers of 2 for unique end times."""
    powers_of_two = [2**i for i in range(len(original_durations))]

    transformed = {}
    for task_id, original_duration in original_durations.items():
        transformed[task_id] = powers_of_two.pop(0)

    return transformed
```

**Example:**
```
Original: A=5, B=3, C=4, D=2
Transformed: A=1, B=2, C=4, D=8

Solved schedule: A(0-1), B(1-3), C(3-7), D(7-15)
End times: 1, 3, 7, 15 (all unique!)

Implicit dependency analysis:
- B starts at 1 (A ends at 1) → If no explicit dep → implicit!
- C starts at 3 (B ends at 3) → If no explicit dep → implicit!
- D starts at 7 (C ends at 7) → If no explicit dep → implicit!
```

**Pros:**
- Simple implementation
- Guarantees unique subset sums
- Mathematically elegant

**Cons:**
- Large duration distortion (especially for many tasks)
- Solved schedule doesn't reflect real execution

---

#### Option 2: Prime Numbers

```python
# Transform durations to primes
def transform_duration_primes(original_durations: list[float]) -> dict[str, float]:
    """Transform durations to primes for unique end times."""
    primes = generate_primes(len(original_durations))

    transformed = {}
    for task_id, original_duration in original_durations.items():
        transformed[task_id] = primes.pop(0)

    return transformed
```

**Example:**
```
Original: A=5, B=3, C=4
Transformed: A=2, B=3, C=5

Solved schedule: A(0-2), B(2-5), C(5-10)
End times: 2, 5, 10 (all unique!)
```

**Pros:**
- Mathematical elegance (fundamental theorem of arithmetic)
- Similar to powers of 2

**Cons:**
- Similar duration distortion
- Doesn't solve the real execution discrepancy

---

#### Option 3: Micro-Offset (Minimal Distortion)

```python
# Add tiny unique offsets to each task
def transform_duration_micro_offset(original_durations: dict[str, float]) -> dict[str, float]:
    """Transform durations with minimal unique offsets."""
    epsilon = 0.001  # Tiny offset
    transformed = {}

    for i, (task_id, duration) in enumerate(original_durations.items()):
        transformed[task_id] = duration + (i * epsilon)

    return transformed
```

**Example:**
```
Original: A=5, B=3, C=4, D=2
Transformed: A=5.001, B=3.002, C=4.003, D=2.004

Solved schedule: D(0-2.004), B(2.004-5.006), C(5.006-9.009), A(9.009-14.010)
End times: 2.004, 5.006, 9.009, 14.010 (all unique!)

Implicit dependency analysis:
- B starts at 2.004 (D ends at 2.004) → If no explicit dep → implicit!
- C starts at 5.006 (B ends at 5.006) → If no explicit dep → implicit!
- A starts at 9.009 (C ends at 9.009) → If no explicit dep → implicit!
```

**Pros:**
- Minimal duration distortion (0.001 per task)
- Schedule closely resembles original
- Unique end times maintained

**Cons:**
- Still distorts schedule slightly
- Epsilon choice is arbitrary

---

## Implementation Phases

### Phase 1: Duration Transform Implementation

**File:** `src/satisfy/graph.py`

**1.1 Add Transform Method**

```python
def _transform_durations(self) -> dict[str, float]:
    """Transform durations to ensure unique end times.

    Uses micro-offset approach for minimal distortion.
    Each task gets a tiny unique offset to ensure
    no duration is representable as sum of others.

    Returns:
        Dictionary mapping task_id to transformed duration
    """
    epsilon = 0.001
    transformed = {}

    for i, (task_id, task) in enumerate(self.tasks.items()):
        transformed[task_id] = task.duration + (i * epsilon)

    return transformed
```

**1.2 Modify solve() to Use Transformed Durations**

```python
# In solve() method, after Step 3 (scale values):

# Step 4.1: Transform durations for unique end times
transformed_durations = self._transform_durations()

# Step 4.2: Create interval variables with transformed durations
for task in self.tasks.values():
    duration_scaled = int(transformed_durations[task.id] * SCALING_FACTOR)
    max_time = int(
        sum(transformed_durations.values()) * SCALING_FACTOR
    )

    start_var = model.NewIntVar(0, max_time, f"start_{task.id}")
    end_var = model.NewIntVar(0, max_time + duration_scaled, f"end_{task.id}")

    interval_var = model.NewIntervalVar(
        start=start_var,
        size=duration_scaled,
        end=end_var,
        name=f"interval_{task.id}",
    )

    intervals[task.id] = interval_var
    task_ends[task.id] = end_var
```

---

### Phase 2: Extract Implicit Dependencies

**File:** `src/satisfy/graph.py`

**2.1 Add Method to Analyze Solved Schedule**

```python
def _extract_implicit_dependencies(self, solver, intervals, task_ends) -> dict[str, list[str]]:
    """Extract implicit resource dependencies from solved schedule.

    Analyzes OR-Tools solution to find tasks that are ordered
    due to resource constraints (not explicit dependencies).

    Args:
        solver: OR-Tools CpSolver instance
        intervals: Dictionary of task_id to IntervalVar
        task_ends: Dictionary of task_id to end variable

    Returns:
        Dictionary mapping task_id to list of implicit dependencies
    """
    implicit_deps: dict[str, list[str]] = {}

    # Get solved start and end times
    task_start_times = {
        task_id: solver.Value(interval.StartExpr())
        for task_id, interval in intervals.items()
    }
    task_end_times = {
        task_id: solver.Value(task_end)
        for task_id, task_end in task_ends.items()
    }

    # Find implicit dependencies
    for task_id in self.tasks:
        deps = []

        for potential_dep_id in self.tasks:
            if task_id == potential_dep_id:
                continue

            # Check if task starts when potential_dep ends
            task_start = task_start_times[task_id]
            potential_end = task_end_times[potential_dep_id]

            # Allow small floating point tolerance
            if abs(task_start - potential_end) < 0.002:  # epsilon * 2
                # Task starts when potential_dep ends
                # Check if it's an explicit dependency
                if potential_dep_id not in self.tasks[task_id].dependencies:
                    # This is an implicit resource dependency!
                    deps.append(potential_dep_id)

        if deps:
            implicit_deps[task_id] = deps

    return implicit_deps
```

**2.2 Update solve() to Extract and Store**

```python
# In solve() method, after Step 10 (validate status):

# Step 11: Extract implicit dependencies
implicit_dependencies = self._extract_implicit_dependencies(
    solver, intervals, task_ends
)

# Step 12: Build and return ExecutionGraph
return ExecutionGraph(
    tasks=self.tasks,
    resources=self.resources,
    mutex_groups=self.mutex_groups,
    implicit_dependencies=implicit_dependencies
)
```

---

### Phase 3: Update ExecutionGraph

**File:** `src/satisfy/execution_graph.py`

**3.1 Add Implicit Dependencies Storage**

```python
def __init__(
    self,
    tasks: dict[str, Task],
    resources: dict[str, Resource],
    mutex_groups: dict[int, list[str]] | None = None,
    implicit_dependencies: dict[str, list[str]] | None = None,
):
    """Initialize an execution graph from solved schedule.

    Args:
        tasks: Reference to original tasks
        resources: Resources available
        mutex_groups: Mutex constraint groups
        implicit_dependencies: Resource-based ordering from solver
    """
    self.tasks = tasks
    self.resources = resources
    self.mutex_groups = mutex_groups or {}
    self.implicit_dependencies = implicit_dependencies or {}
    self.completed_tasks: set[str] = set()
    self.resource_usage_by_task: dict[str, dict[str, float]] = {
        task_id: task.resource_usage for task_id, task in tasks.items()
    }
```

**3.2 Update get_ready_tasks() to Check Implicit Dependencies**

```python
def get_ready_tasks(self) -> list[str]:
    """Get tasks that can start now.

    Returns:
        List of task IDs that:
        1. Have all explicit dependencies satisfied (completed)
        2. Have all implicit resource dependencies satisfied
    """
    ready = []

    for task_id, task in self.tasks.items():
        if task_id in self.completed_tasks:
            continue

        # Check explicit dependencies
        deps_met = all(
            dep_id in self.completed_tasks for dep_id in task.dependencies
        )
        if not deps_met:
            continue

        # Check implicit resource dependencies
        implicit_deps_met = all(
            dep_id in self.completed_tasks
            for dep_id in self.implicit_dependencies.get(task_id, [])
        )
        if not implicit_deps_met:
            continue

        # Check resource availability (individual task vs limit)
        if self._has_sufficient_resources(task):
            ready.append(task_id)

    return ready
```

---

### Phase 4: Serialization Updates

**File:** `src/satisfy/execution_graph.py`

**4.1 Update to_dict() to Include Implicit Dependencies**

```python
def to_dict(self) -> dict:
    """Convert execution graph to a serializable dictionary."""
    return {
        "version": "1.0",
        "resources": {
            resource_id: {"limit": resource.limit}
            for resource_id, resource in self.resources.items()
        },
        "tasks": {
            task_id: {
                "duration": task.duration,
                "dependencies": task.dependencies.copy(),
                "resource_usage": task.resource_usage.copy(),
            }
            for task_id, task in self.tasks.items()
        },
        "mutex_groups": list(self.mutex_groups.values()),
        "implicit_dependencies": self.implicit_dependencies,
    }
```

**4.2 Update from_dict() to Restore Implicit Dependencies**

```python
@classmethod
def from_dict(cls, data: dict) -> "ExecutionGraph":
    """Create an ExecutionGraph from a serialized dictionary."""
    # ... existing validation and resource/task reconstruction ...

    # Restore implicit dependencies
    implicit_dependencies = data.get("implicit_dependencies", {})

    return cls(
        tasks=tasks,
        resources=resources,
        mutex_groups=mutex_groups,
        implicit_dependencies=implicit_dependencies
    )
```

---

## Design Decisions

### Duration Transform Choice

**Decision: Micro-offset approach**

| Approach | Chosen | Reason |
|----------|---------|--------|
| Powers of 2 | ❌ | Too much duration distortion |
| Primes | ❌ | Similar distortion, no benefit |
| Micro-offsets | ✅ | Minimal distortion, preserves schedule similarity |

**Rationale:**
- Micro-offsets (0.001 per task) preserve original schedule structure
- Unique end times achieved with minimal change
- Solved schedule remains meaningful (not completely distorted)

### Tolerance for Floating Point

**Tolerance: 0.002 (2 * epsilon)**

```python
if abs(task_start - potential_end) < 0.002:
    # Consider as "starts when ends"
```

**Rationale:**
- Accounts for floating point precision in solver
- Allows for OR-Tools' internal rounding
- Still distinguishes genuine ordering from coincidental timing

---

## Testing Strategy

### Unit Tests

**File:** `tests/test_resource_dependencies.py`

**Test Categories:**

1. **Duration Transform Tests**
   - `test_transform_micro_offset_unique`: Ensures all transformed durations are unique
   - `test_transform_preserves_order`: Order relationship maintained after transform
   - `test_transform_minimal_distortion`: Max distortion is small

2. **Implicit Dependency Detection Tests**
   - `test_implicit_deps_from_resources`: Detects resource-based ordering
   - `test_implicit_deps_no_false_positives`: Doesn't create deps from explicit constraints
   - `test_implicit_deps_multiple_resources`: Works with multiple resource types
   - `test_implicit_deps_complex`: Complex scenario with both dep types

3. **get_ready_tasks() Tests**
   - `test_ready_tasks_respects_implicit_deps`: Won't return tasks with unresolved implicit deps
   - `test_ready_tasks_allows_parallel_safe`: Returns tasks that CAN run together
   - `test_ready_tasks_block_on_resource`: Blocks tasks due to implicit resource deps

4. **Serialization Tests**
   - `test_serialization_includes_implicit_deps`: Implicit deps in JSON
   - `test_deserialization_restores_implicit_deps`: Implicit deps restored correctly
   - `test_round_trip_preserves_implicit_deps`: Round-trip maintains all deps

5. **Integration Tests**
   - `test_end_to_end_resource_scheduling`: Full workflow with resources
   - `test_no_runtime_resource_tracking_needed`: Can execute without tracking

---

## Implementation Order

1. **Phase 1**: Duration transform implementation
   - Add `_transform_durations()` method
   - Modify `solve()` to use transformed durations
   - Test transformation logic

2. **Phase 2**: Implicit dependency extraction
   - Add `_extract_implicit_dependencies()` method
   - Extract and analyze OR-Tools solution
   - Test extraction logic

3. **Phase 3**: ExecutionGraph updates
   - Add `implicit_dependencies` parameter to `__init__()`
   - Update `get_ready_tasks()` to check implicit deps
   - Test ready task behavior

4. **Phase 4**: Serialization updates
   - Update `to_dict()` to include implicit deps
   - Update `from_dict()` to restore implicit deps
   - Test serialization round-trip

5. **Phase 5**: Integration and testing
   - Write comprehensive test suite
   - Run all existing tests (no regressions)
   - Test end-to-end scenarios

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Duration transform affects schedule quality | Use minimal micro-offsets (0.001) - negligible impact |
| Implicit deps don't match real execution | Document limitation; this is based on estimates |
| False positive implicit deps | High tolerance (0.002) to avoid floating point errors |
| Floating point precision issues | Use small epsilon, check within tolerance |
| Schedule distortion makes execution worse | Document that this trades some accuracy for stateless execution |
| Multiple valid schedules produce different implicit deps | OR-Tools is deterministic; we get one valid ordering |

---

## Known Limitations

1. **Based on Duration Estimates**: Implicit dependencies are derived from estimated durations, not actual execution
2. **Schedule Distortion**: Small distortion (0.001 * N total) from micro-offsets
3. **Fixed Ordering**: Implicit dependencies lock in a specific ordering, even if actual execution differs
4. **No Runtime Adaptation**: If actual durations vary significantly from estimates, ordering may be suboptimal
5. **Heuristic**: This is a heuristic approach; doesn't guarantee optimal execution under real conditions

## Trade-offs

| Aspect | Before | After | Trade-off |
|---------|---------|------------|
| **get_ready_tasks() accuracy** | May return conflicting tasks | Returns only safe tasks | ✅ Improved accuracy |
| **Runtime state** | Could track resources manually | No tracking needed | ✅ Stateless |
| **Schedule accuracy** | N/A (no schedule stored) | Based on estimated durations | ⚠️ Small distortion |
| **Execution flexibility** | High (no ordering constraints) | Medium (implicit deps lock ordering) | ⚠️ Less flexible |
| **Complexity** | Simple API | More complex implementation | ⚠️ More complex |

## Estimated Timeline

| Phase | Duration | Dependencies |
|-------|-----------|---------------|
| Phase 1: Duration Transform | 1 hour | None |
| Phase 2: Implicit Dependency Extraction | 2 hours | Phase 1 |
| Phase 3: ExecutionGraph Updates | 1.5 hours | Phase 2 |
| Phase 4: Serialization Updates | 1 hour | Phase 3 |
| Phase 5: Integration & Testing | 2.5 hours | Phase 4 |

**Total Estimated Time:** 8 hours

---

## Success Criteria

The implementation will be considered complete when:

1. ✅ Duration transform implemented (micro-offset approach)
2. ✅ All task end times are unique in solved schedule
3. ✅ Implicit dependencies correctly extracted from solver solution
4. ✅ get_ready_tasks() respects both explicit and implicit dependencies
5. ✅ Serialization includes implicit dependencies
6. ✅ No runtime resource tracking required (stateless execution)
7. ✅ Comprehensive test suite with 20+ tests
8. ✅ All existing tests still pass (no regressions)
9. ✅ Code passes linting and formatting checks
10. ✅ Documentation updated with resource dependency explanation

---

## References

- **Initial Implementation**: `docs/plans/001-initial-implementation.md`
- **Serialization**: `docs/plans/003-execution-plan-serialization.md`
- **OR-Tools Documentation**: https://developers.google.com/optimization/reference/python/sat/overview
- **Development Guidelines**: `AGENTS.md`
- **Current Resource Handling**: `src/satisfy/graph.py` (AddCumulative constraints)
