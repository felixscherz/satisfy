# Mutex Constraints as Implicit Dependencies

**Status: ✅ Implemented**

## Overview

This document explores encoding mutex constraints as additional dependencies, similar to the approach taken for resource constraints in Plan 004. The goal is to achieve fully stateless execution by converting all OR-Tools constraint decisions (dependencies, resources, mutexes) into explicit dependency ordering.

## Problem Statement

### Current Situation

Mutex constraints are enforced by OR-Tools via `AddNoOverlap()`:

```python
# OR-Tools guarantees: mutex tasks never overlap
for mutex_group in self.mutex_groups.values():
    intervals_in_group = [intervals[task_id] for task_id in mutex_group]
    model.AddNoOverlap(intervals_in_group)
```

**Current Behavior:**
- `get_ready_tasks()` may return multiple tasks from the same mutex group
- Execution engine must track which tasks are currently running
- Cannot run all "ready" tasks together if some are mutually exclusive

**Result:**
- **Runtime state tracking required** for mutex constraints
- **get_ready_tasks() returns tasks that cannot run together**
- Execution engine must make scheduling decisions at runtime

### Current Execution Gap

```python
# Mutually exclusive tasks (only one can run at a time)
task_a: duration 5
task_b: duration 3
task_a.mutually_exclusive_with(task_b)

# Current get_ready_tasks() returns BOTH
ready = get_ready_tasks()  # ["task-a", "task-b"]

# PROBLEM: Execution engine must track:
# - Which tasks are in mutex groups
# - Which tasks are currently running
# - Which task to defer if both are ready
# - Cannot simply run all "ready" tasks
```

## Proposed Solution

### Core Idea

Extract mutex-based ordering from OR-Tools solution and create additional dependencies:

1. **OR-Tools determines optimal ordering** of mutex tasks
2. **Unique end times** (from duration transform) allow us to detect ordering
3. **Create additional dependencies** for mutex-based ordering
4. **Runtime execution becomes stateless** - just check dependencies

### Comparison with Resource Constraints

| Aspect | Resource Constraints (Plan 004) | Mutex Constraints (This Plan) |
|---------|----------------------------------|------------------------------|
| OR-Tools Constraint | `AddCumulative()` | `AddNoOverlap()` |
| Detection Method | Check start == end + tolerance | Check start == end + tolerance |
| Conflict Detection | `_tasks_share_resource_conflict()` | Check if tasks are in same mutex group |
| Additional Dependencies | Created for resource conflicts | Created for mutex ordering |
| Stateless Execution | ✅ Achieved | ✅ Target state |

## Design Considerations

### Phase 1: Identify Mutex-Based Ordering

Approach similar to resource constraints:

```python
def _extract_mutex_based_dependencies(
    self,
    solver,
    intervals,
    task_ends,
) -> dict[str, list[str]]:
    """Extract mutex-based ordering from solved schedule."""
    implicit_deps = {}

    for task_id in self.tasks:
        deps = []

        for potential_dep_id in self.tasks:
            if task_id == potential_dep_id:
                continue

            # Check if tasks are in same mutex group
            if not self._tasks_are_mutually_exclusive(task_id, potential_dep_id):
                continue

            # Check ordering from solver
            task_start = solver.Value(intervals[task_id].StartExpr())
            potential_end = solver.Value(task_ends[potential_dep_id])

            if abs(task_start - potential_end) < 0.002:
                if potential_dep_id not in self.tasks[task_id].dependencies:
                    deps.append(potential_dep_id)

        if deps:
            implicit_deps[task_id] = deps

    return implicit_deps
```

### Phase 2: Combine with Resource Dependencies

Merge both sources of additional dependencies:

```python
# In solve() method
resource_deps = self._extract_resource_based_dependencies(...)
mutex_deps = self._extract_mutex_based_dependencies(...)

# Merge without duplicates
additional_dependencies = {**resource_deps}
for task_id, deps in mutex_deps.items():
    if task_id not in additional_dependencies:
        additional_dependencies[task_id] = []
    additional_dependencies[task_id].extend(
        d for d in deps if d not in additional_dependencies[task_id]
    )
```

### Potential Issues

**Issue 1: Interaction with Resource Constraints** ✅ RESOLVED

Tasks may be ordered due to both resource conflicts AND mutex constraints.

**Decision:** Merge into single `additional_dependencies` field, track source in `dependency_metadata`

**Implementation:**
```python
# ExecutionGraph stores:
self.additional_dependencies: dict[str, list[str]]  # Merged deps
self.dependency_metadata: dict[str, dict[str, str]]  # Source tracking

# Example:
additional_dependencies = {
    "task-2": ["task-1"],  # task-2 waits for task-1
}
dependency_metadata = {
    "task-2": {"task-1": "resource"}  # Due to resource conflict
}
```

**Benefits:**
- Simple dependency checking (no metadata needed for execution)
- Metadata available for debugging and analysis
- Clear understanding of constraint sources

**Issue 2: Duplicate Detection**

A task may have:
- Explicit dependency on task-b
- Resource-based dependency on task-b
- Mutex-based dependency on task-b

**Solution:** Check against explicit dependencies AND existing additional dependencies when adding new ones.

**Issue 3: Complex Mutex Groups**

Mutex groups can have 3+ tasks:
- task-a, task-b, task-c all mutually exclusive
- OR-Tools picks: a → b → c

Additional dependencies:
- task-b depends on task-a
- task-c depends on task-b

This correctly enforces ordering.

## Expected Benefits

1. **Fully Stateless Execution**
   - No runtime resource tracking needed
   - No runtime mutex tracking needed
   - Just follow dependency graph

2. **Simpler get_ready_tasks()**
   - Current: Check explicit deps + resources + mutexes
   - Proposed: Check explicit deps + additional_deps

3. **Consistent Architecture**
   - All constraint types become explicit ordering
   - Execution graph captures all scheduling decisions
   - No hidden runtime logic

4. **Improved Serialization**
   - Full execution plan captured in dependencies
   - Same ordering can be reproduced without OR-Tools
   - Cross-platform execution becomes easier

## Potential Concerns

**Concern 1: Loss of Flexibility**

Mutex constraints allow OR-Tools to choose ordering at solve time. With additional dependencies, we lock in a specific ordering.

**Counter-argument:** This is the same trade-off we already accepted for resource constraints. The benefit (stateless execution) outweighs the cost (fixed ordering).

**Concern 2: Schedule Distortion**

Duration transform (0.001 per task) already causes slight distortion. Mutex-based ordering may compound this effect.

**Counter-argument:** Mutex ordering decisions are independent of duration values - they only affect sequencing, not timing.

**Concern 3: Circular Dependencies Risk**

Could mutex-based dependencies create cycles?

**Analysis:** No, because:
- OR-Tools would have found an infeasible solution first
- Mutex-based dependencies mirror a valid solver ordering
- Valid ordering cannot have cycles

## Implementation Outline

### Phase 1: Mutex Dependency Extraction
- Add `_tasks_are_mutually_exclusive()` helper method
- Add `_extract_mutex_based_dependencies()` method
- Implement metadata tracking for dependency sources
- Test with simple 2-task mutex groups
- Verify metadata correctly records `'mutex'` source

### Phase 2: Merge Additional Dependencies
- Combine resource and mutex deps in `solve()`
- Merge `dependency_metadata` for both sources
- Remove duplicate dependencies
- Test with combined scenarios
- Verify metadata distinguishes `'resource'` vs `'mutex'` sources

### Phase 3: Update ExecutionGraph
- Add `dependency_metadata` field to ExecutionGraph
- Update serialization to include metadata
- Update deserialization to restore metadata
- No changes needed to `get_ready_tasks()` (already respects additional_dependencies)
- Test round-trip serialization preserves metadata

### Phase 4: Update Tests
- **Update existing mutex tests** to expect stateless behavior (only one task ready)
- Add tests for 3+ task mutex groups
- Add tests for combined resource + mutex constraints
- Add tests for metadata tracking
- Verify no regressions in existing functionality

### Phase 5: Documentation
- Update examples to demonstrate stateless execution
- Document breaking change (old plans need re-solving)
- Update CHANGELOG.md
- Add migration notes

## Success Criteria

1. Mutex constraints encoded as additional dependencies
2. get_ready_tasks() never returns conflicting mutex tasks
3. No runtime mutex tracking required
4. **Dependency metadata tracks source (`'resource'` | `'mutex'`)**
5. **Serialization includes dependency metadata**
6. All existing tests updated and passing
7. **New tests cover pairwise, 3+ task, and combined scenarios**
8. No additional schedule distortion
9. Breaking change documented in CHANGELOG.md

## Open Questions

**All questions resolved - proceeding with implementation**

## Decisions Made

### 1. Dependency Tracking

**Decision:** Add metadata tracking for dependency sources

**Implementation:**
- Track which constraint created each dependency (`'resource'` | `'mutex'`)
- Store as additional metadata field alongside dependencies
- Useful for debugging and understanding constraint sources
- Not used for execution logic (simple dependency checking remains)

**Data Structure:**
```python
# In ExecutionGraph
self.additional_dependencies: dict[str, list[str]] = {}
self.dependency_metadata: dict[str, dict[str, str]] = {}
# Example:
# dependency_metadata = {
#     "task-2": {"task-1": "resource"},  # task-2 waits for task-1 due to resource conflict
#     "task-3": {"task-2": "mutex"},      # task-3 waits for task-2 due to mutex constraint
# }
```

### 2. Test Expectations

**Decision:** Update existing tests to reflect new behavior

**Changes Required:**
- `test_mutex_tasks()` in `test_basic_functionality.py`: Expect only ONE task ready initially, not both
- `test_complex_scenario_with_mutex_and_chain()`: Verify mutex-based ordering prevents both tasks from being ready simultaneously
- All mutex tests will now verify that `get_ready_tasks()` never returns conflicting tasks
- This ensures tests validate the stateless execution property

### 3. Test Coverage

**Decision:** Full coverage for all scenarios

**Test Categories:**
1. **Pairwise mutex groups** (2 tasks)
   - Basic mutual exclusion
   - Interaction with explicit dependencies
   - Interaction with resource constraints

2. **Complex mutex groups** (3+ tasks)
   - Sequential ordering (a → b → c)
   - Multiple tasks in same group
   - OR-Tools ordering captured in dependencies

3. **Combined scenarios**
   - Tasks with both resource-based and mutex-based dependencies
   - Complex graphs with multiple constraint types
   - Edge cases and boundary conditions

4. **Metadata tracking**
   - Verify dependency sources are correctly recorded
   - Test serialization includes metadata
   - Round-trip preserves dependency metadata

### 4. Backward Compatibility

**Decision:** Breaking change - old execution plans require re-solving

**Rationale:**
- Simpler implementation without migration logic
- Aligns with project's forward-looking approach
- Users can re-solve their graphs to get new plans
- Documentation will clearly state breaking change

**Action Items:**
- Update `CHANGELOG.md` with breaking change notice
- Add migration note to documentation
- Version bump if needed
