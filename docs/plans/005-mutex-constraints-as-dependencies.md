# Mutex Constraints as Implicit Dependencies

**Status: 📝 Draft**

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

**Issue 1: Interaction with Resource Constraints**

Tasks may be ordered due to both resource conflicts AND mutex constraints.

**Question:** Should we create separate mutex deps, or combine all sources?

**Options:**
1. Create separate `resource_dependencies` and `mutex_dependencies` fields
2. Merge all into single `additional_dependencies` field (current approach)
3. Track constraint source for debugging

**Recommendation:** Merge into single `additional_dependencies` for simplicity, but could add metadata.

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

1. **Phase 1: Mutex Dependency Extraction**
   - Add `_tasks_are_mutually_exclusive()` helper
   - Add `_extract_mutex_based_dependencies()` method
   - Test with simple 2-task mutex groups

2. **Phase 2: Merge Additional Dependencies**
   - Combine resource and mutex deps in `solve()`
   - Remove duplicates
   - Test with combined scenarios

3. **Phase 3: Remove Runtime Mutex Logic**
   - Remove mutex checking from `get_ready_tasks()` (if any)
   - Update documentation
   - Test stateless execution

4. **Phase 4: Integration Testing**
   - Test complex scenarios with resources + mutexes + dependencies
   - Verify no regressions
   - Update examples

## Success Criteria

1. Mutex constraints encoded as additional dependencies
2. get_ready_tasks() never returns conflicting mutex tasks
3. No runtime mutex tracking required
4. All existing tests pass
5. No additional schedule distortion
6. Serialization includes all dependency sources

## Open Questions

1. **Dependency Tracking:**
   - Should we track which constraint created each dependency?
   - Useful for debugging, but adds complexity

2. **Backward Compatibility:**
   - Existing execution plans without mutex dependencies?
   - Migration strategy for serialized plans

3. **Performance:**
   - Additional dependency extraction adds overhead
   - Acceptable for solve-time cost?

## Decision Needed

**Should we proceed with encoding mutex constraints as implicit dependencies?**

**Pros:**
- Fully stateless execution achieved
- Consistent with resource constraint approach
- Simpler runtime logic
- Better serialization

**Cons:**
- Additional complexity in solve()
- Slightly more compute time
- Fixed ordering (same trade-off as resources)
- Another source of additional dependencies

**Recommendation:** ✅ Proceed - benefits outweigh costs, approach proven with resources
