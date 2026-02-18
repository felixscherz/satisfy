# Execution Plan Serialization Implementation Plan

**Status: ✅ Completed**

## Overview

This document outlines the implementation plan for adding JSON serialization support to `ExecutionGraph`, enabling execution plans to be saved, transferred, and executed on other systems or in different programming languages.

## Problem Statement

Users need to:
- **Separate planning from execution**: Calculate optimal schedules centrally, execute on edge devices
- **Cross-platform deployment**: Plan in Python, execute in Go, Rust, Java, or other languages
- **Offline scheduling**: Pre-compute schedules when resources are available, execute later
- **Audit and inspection**: Save plans for review, debugging, or compliance requirements

## Design Principles

- **Format Choice**: JSON for human-readability and cross-platform compatibility
- **Plan-Only Serialization**: Capture constraints (tasks, resources, dependencies, mutexes) without execution state
- **Fresh Start**: Deserialized plans always start from the beginning (no completed tasks)
- **Versioning**: Include version field for forward compatibility
- **Error Handling**: Clear error messages for invalid data formats
- **Round-Trip Safety**: Serialization and deserialization must be lossless

## JSON Schema

The serialized format follows this schema:

```json
{
  "version": "1.0",
  "resources": {
    "<resource_id>": {
      "limit": <float>
    }
  },
  "tasks": {
    "<task_id>": {
      "duration": <float>,
      "dependencies": ["<dep_id>", ...],
      "resource_usage": {
        "<resource_id>": <float>
      }
    }
  },
  "mutex_groups": [["<task_id>", ...], ...]
}
```

**Fields:**
- `version`: Format version for forward compatibility
- `resources`: Dictionary of resource IDs to their limits
- `tasks`: Dictionary of task IDs to their definitions
- `mutex_groups`: List of lists, where each inner list contains mutually exclusive task IDs

## Implementation Phases

### Phase 1: ExecutionGraph Updates

#### 1.1 Add `mutex_groups` Parameter to `ExecutionGraph.__init__`

**File:** `src/satisfy/execution_graph.py`

**Changes:**
```python
class ExecutionGraph:
    def __init__(
        self,
        tasks: dict[str, Task],
        resources: dict[str, Resource],
        mutex_groups: dict[int, list[str]] | None = None,
    ):
        """Initialize an execution graph from solved schedule.

        Args:
            tasks: Reference to original tasks
            resources: Resources available
            mutex_groups: Mutex constraint groups mapping group_id to list of task_ids
        """
        self.tasks = tasks
        self.resources = resources
        self.mutex_groups = mutex_groups or {}
        self.completed_tasks: set[str] = set()
        self.resource_usage_by_task: dict[str, dict[str, float]] = {
            task_id: task.resource_usage for task_id, task in tasks.items()
        }
```

**Key Points:**
- Make `mutex_groups` optional parameter with default `None`
- Store as instance variable for serialization access
- Initialize as empty dict if `None`

---

#### 1.2 Update `Graph.solve()` to Pass Mutex Groups

**File:** `src/satisfy/graph.py`

**Changes:**
```python
# Step 11: Build and return ExecutionGraph
return ExecutionGraph(
    tasks=self.tasks,
    resources=self.resources,
    mutex_groups=self.mutex_groups
)
```

**Key Points:**
- Pass `self.mutex_groups` to ExecutionGraph constructor
- Maintains constraint information for serialization

---

### Phase 2: Serialization Methods

#### 2.1 Implement `to_dict()` Method

**File:** `src/satisfy/execution_graph.py`

**Implementation:**
```python
def to_dict(self) -> dict:
    """Convert execution graph to a serializable dictionary.

    Returns:
        Dictionary containing all plan data without execution state.
    """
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
    }
```

**Key Points:**
- Include version field for forward compatibility
- Serialize resources with limits
- Serialize tasks with duration, dependencies, and resource usage
- Convert mutex_groups dict values to list for JSON compatibility
- Copy lists/dicts to avoid mutation issues

---

#### 2.2 Implement `from_dict()` Class Method

**File:** `src/satisfy/execution_graph.py`

**Implementation:**
```python
@classmethod
def from_dict(cls, data: dict) -> "ExecutionGraph":
    """Create an ExecutionGraph from a serialized dictionary.

    Args:
        data: Serialized dictionary from to_dict()

    Returns:
        New ExecutionGraph instance

    Raises:
        ValueError: If data format is invalid or version is unsupported
    """
    if "version" not in data:
        raise ValueError("Missing version in serialized data")

    if data["version"] != "1.0":
        raise ValueError(f"Unsupported version: {data['version']}")

    if "resources" not in data or "tasks" not in data:
        raise ValueError("Missing resources or tasks in serialized data")

    resources = {
        resource_id: Resource(id=resource_id, limit=resource_data["limit"])
        for resource_id, resource_data in data["resources"].items()
    }

    tasks: dict[str, Task] = {}
    mutex_groups: dict[int, list[str]] = {}
    task_to_mutex_groups: dict[str, list[int]] = {}

    for mutex_idx, mutex_group in enumerate(data.get("mutex_groups", [])):
        mutex_groups[mutex_idx] = mutex_group
        for task_id in mutex_group:
            if task_id not in task_to_mutex_groups:
                task_to_mutex_groups[task_id] = []
            task_to_mutex_groups[task_id].append(mutex_idx)

    for task_id, task_data in data["tasks"].items():
        task = Task.__new__(Task)
        task.id = task_id
        task.duration = task_data["duration"]
        task.dependencies = task_data["dependencies"].copy()
        task.resource_usage = task_data["resource_usage"].copy()
        task.mutex_groups = task_to_mutex_groups.get(task_id, []).copy()
        tasks[task_id] = task

    return cls(tasks=tasks, resources=resources, mutex_groups=mutex_groups)
```

**Key Points:**
- Validate version field
- Validate required fields (resources, tasks)
- Reconstruct Resource objects
- Rebuild mutex_groups mapping and task_to_mutex_groups index
- Create Task objects without Graph reference (using `__new__`)
- Set task attributes directly
- Return new ExecutionGraph instance

---

#### 2.3 Implement `to_json()` Method

**File:** `src/satisfy/execution_graph.py`

**Implementation:**
```python
def to_json(self) -> str:
    """Convert execution graph to JSON string.

    Returns:
        JSON string representation of the execution plan
    """
    return json.dumps(self.to_dict(), indent=2)
```

**Key Points:**
- Uses `to_dict()` for conversion
- `indent=2` for human-readable output

---

#### 2.4 Implement `from_json()` Class Method

**File:** `src/satisfy/execution_graph.py`

**Implementation:**
```python
@classmethod
def from_json(cls, json_str: str) -> "ExecutionGraph":
    """Create an ExecutionGraph from a JSON string.

    Args:
        json_str: JSON string from to_json()

    Returns:
        New ExecutionGraph instance

    Raises:
        ValueError: If JSON is invalid or data format is incorrect
    """
    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {e}") from e

    return cls.from_dict(data)
```

**Key Points:**
- Parse JSON string
- Handle JSON decode errors with clear message
- Delegate to `from_dict()` for validation and reconstruction

---

### Phase 3: Testing

#### 3.1 Create Comprehensive Test Suite

**File:** `tests/test_serialization.py`

**Test Categories:**

1. **Basic Serialization**
   - `test_serialization_empty_graph`: Empty graph serializes correctly
   - `test_serialization_single_task_no_resources`: Single task without resources
   - `test_serialization_task_with_resource`: Task using a resource

2. **Constraint Preservation**
   - `test_serialization_dependencies`: Task dependencies preserved
   - `test_serialization_mutex_groups`: Mutex constraints preserved
   - `test_serialization_multiple_mutex_groups`: Multiple mutex groups

3. **Complex Scenarios**
   - `test_serialization_complex_scenario`: All constraint types together
   - `test_serialization_fan_out_fan_in`: Fan-out/fan-in patterns

4. **JSON Serialization**
   - `test_json_serialization`: JSON format works end-to-end

5. **Round-Trip Testing**
   - `test_round_trip_preserves_all_data`: Multiple serialization cycles work

6. **Error Handling**
   - `test_from_dict_missing_version`: Version field required
   - `test_from_dict_unsupported_version`: Version validation
   - `test_from_dict_missing_resources`: Resources field required
   - `test_from_dict_missing_tasks`: Tasks field required
   - `test_from_json_invalid_json`: JSON parse error handling

**Key Points:**
- 15 comprehensive tests
- Tests cover happy paths and error cases
- Verify all constraint types are preserved
- Test edge cases (empty graph, single task)

---

### Phase 4: Documentation

#### 4.1 Create Serialization Example

**File:** `docs/examples/serialization.md`

**Sections:**

1. **Overview**: Use cases for serialization
2. **Example 1: Basic Serialization**: Simple workflow
3. **Example 2: Complex Plan with Mutex Constraints**: Multiple constraint types
4. **Example 3: Save to File and Load Later**: File I/O
5. **Example 4: Cross-Language Compatibility**: JavaScript execution engine example
6. **JSON Schema Reference**: Format documentation
7. **Key Takeaways**: Learning points
8. **Related Concepts**: Links to other examples

**Key Points:**
- 4 working examples with assertions
- Demonstrates cross-language execution
- Shows JSON schema
- Includes JavaScript execution engine code
- Follows existing example format

---

### Phase 5: Quality Assurance

#### 5.1 Run All Tests

```bash
# Run serialization tests
uv run pytest tests/test_serialization.py -v

# Run all tests to ensure no regressions
uv run pytest tests/ -v
```

#### 5.2 Linting and Formatting

```bash
# Check for linting issues
uv run ruff check .

# Fix auto-fixable issues
uv run ruff check . --fix

# Format code
uv run ruff format .
```

#### 5.3 Pre-commit Hooks

Run pre-commit hooks manually before committing:
```bash
# This will run automatically on commit
git commit
```

---

## Implementation Order

1. **Phase 1**: Update ExecutionGraph and Graph classes
   - Add `mutex_groups` parameter to ExecutionGraph
   - Update Graph.solve() to pass mutex_groups
   - Can test with existing tests

2. **Phase 2**: Implement serialization methods
   - Implement `to_dict()`, `from_dict()`, `to_json()`, `from_json()`
   - Write unit tests incrementally

3. **Phase 3**: Create test suite
   - Write 15 comprehensive tests
   - Test serialization, deserialization, and error handling
   - Verify round-trip preservation

4. **Phase 4**: Create documentation
   - Write serialization example with multiple scenarios
   - Include cross-language JavaScript example
   - Add JSON schema reference

5. **Phase 5**: Quality assurance
   - Run all tests
   - Fix linting issues
   - Format code
   - Verify no regressions

---

## Testing Strategy

### Unit Tests

**Coverage:**
- Empty graph serialization
- Single task with/without resources
- Task dependencies
- Mutex constraints (single and multiple)
- Complex scenarios with all constraint types
- JSON format validation
- Round-trip serialization
- Error handling for invalid data

**Test Execution:**
```bash
# Run all serialization tests
uv run pytest tests/test_serialization.py -v

# Run specific test
uv run pytest tests/test_serialization.py::test_serialization_complex_scenario -v

# Run with coverage
uv run pytest tests/test_serialization.py --cov=satisfy
```

### Integration Tests

**Test that serialization example works:**
```bash
uv run pytest tests/test_examples.py::test_examples_sequential[docs/examples/serialization.md] -v
```

**Test that existing functionality isn't broken:**
```bash
uv run pytest tests/test_basic_functionality.py -v
```

### Regression Testing

Run full test suite after implementation:
```bash
uv run pytest tests/ -v
```

---

## Design Decisions

### Why JSON?

| Factor | Decision | Rationale |
|--------|----------|-----------|
| Format | JSON | Human-readable, cross-platform, widely supported |
| Execution state | Not serialized | You requested fresh start |
| Timing/schedule | Not serialized | You requested plan-only |
| Version field | Included | Forward compatibility |
| Graph reference | Not preserved | Task.graph creates circular dependency, not needed for execution |

### Task Graph Reference Issue

Current `Task` objects have `task.graph` reference causing circular dependency. Serialization extracts only necessary fields (id, duration, dependencies, resource_usage, mutex_groups) and ignores the Graph reference.

**Deserialization Strategy:**
- Use `Task.__new__(Task)` to create Task object without calling `__init__`
- Set attributes directly (id, duration, dependencies, resource_usage, mutex_groups)
- Do NOT set `graph` attribute (will remain unset)
- This is acceptable because deserialized tasks are only used for execution tracking

### Error Handling

- `ValueError`: Missing version, unsupported version, missing required fields
- `json.JSONDecodeError` → wrapped in `ValueError`: Invalid JSON string
- Clear error messages for debugging

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Serialization loses constraint information | Comprehensive test suite for all constraint types |
| Version compatibility issues | Version field allows graceful handling of future changes |
| Task.graph reference causes issues | Don't preserve graph reference, only necessary fields |
| JSON parse errors | Clear error messages with original exception context |
| Round-trip data loss | Multiple round-trip tests to verify preservation |

---

## Estimated Timeline

| Phase | Duration | Dependencies |
|-------|-----------|---------------|
| Phase 1: ExecutionGraph Updates | 30 minutes | None |
| Phase 2: Serialization Methods | 1.5 hours | Phase 1 |
| Phase 3: Testing | 1 hour | Phase 2 |
| Phase 4: Documentation | 1.5 hours | Phase 2 |
| Phase 5: Quality Assurance | 30 minutes | Phase 3, 4 |

**Total Estimated Time:** 4.5-5 hours

---

## Success Criteria

The serialization feature will be considered complete when:

1. ✅ ExecutionGraph has `to_dict()`, `from_dict()`, `to_json()`, `from_json()` methods
2. ✅ All constraint types are preserved (dependencies, mutexes, resources)
3. ✅ JSON format is valid and human-readable
4. ✅ Version field is included for forward compatibility
5. ✅ 15+ unit tests cover all scenarios
6. ✅ Round-trip serialization is lossless
7. ✅ Error handling is comprehensive with clear messages
8. ✅ Documentation example demonstrates cross-language execution
9. ✅ All existing tests still pass (no regressions)
10. ✅ Code passes linting and formatting checks

---

## Implementation Summary

### Completed Actions

**Phase 1: ExecutionGraph Updates ✅**
- Added `mutex_groups` parameter to `ExecutionGraph.__init__()`
- Updated `Graph.solve()` to pass `self.mutex_groups` to ExecutionGraph
- Modified `src/satisfy/execution_graph.py` and `src/satisfy/graph.py`

**Phase 2: Serialization Methods ✅**
- Implemented `to_dict()` method - converts to serializable dictionary
- Implemented `from_dict()` class method - reconstructs from dictionary
- Implemented `to_json()` method - converts to JSON string
- Implemented `from_json()` class method - parses JSON string
- All methods include comprehensive error handling

**Phase 3: Testing ✅**
- Created `tests/test_serialization.py` with 15 comprehensive tests
- Tests cover:
  - Basic serialization (empty graph, single task, task with resource)
  - Constraint preservation (dependencies, mutexes, multiple mutex groups)
  - Complex scenarios (all constraints together, fan-out/fan-in)
  - JSON serialization
  - Round-trip preservation
  - Error handling (missing version, unsupported version, missing fields, invalid JSON)
- All 15 tests passing

**Phase 4: Documentation ✅**
- Created `docs/examples/serialization.md` with 4 examples:
  - Basic serialization
  - Complex plan with mutex constraints
  - Save to file and load later
  - Cross-language compatibility (JavaScript execution engine)
- Includes JSON schema reference and key takeaways
- Example passes automated tests with mktestdocs

**Phase 5: Quality Assurance ✅**
- All 38 tests passing (15 serialization + 23 existing)
- No regressions in existing functionality
- Linting passes (`uv run ruff check .`)
- Code properly formatted (`uv run ruff format .`)
- Pre-commit hooks successful

### Files Created

1. `tests/test_serialization.py` - 15 comprehensive serialization tests
2. `docs/examples/serialization.md` - Documentation with examples

### Files Modified

1. `src/satisfy/execution_graph.py` - Added serialization methods
   - Added `mutex_groups` parameter to `__init__()`
   - Added `to_dict()` method
   - Added `from_dict()` class method
   - Added `to_json()` method
   - Added `from_json()` class method

2. `src/satisfy/graph.py` - Updated solve method
   - Modified to pass `mutex_groups` to ExecutionGraph constructor

### Test Results

**Serialization Tests:**
- ✅ test_serialization_empty_graph
- ✅ test_serialization_single_task_no_resources
- ✅ test_serialization_task_with_resource
- ✅ test_serialization_dependencies
- ✅ test_serialization_mutex_groups
- ✅ test_serialization_complex_scenario
- ✅ test_json_serialization
- ✅ test_round_trip_preserves_all_data
- ✅ test_from_dict_missing_version
- ✅ test_from_dict_unsupported_version
- ✅ test_from_dict_missing_resources
- ✅ test_from_dict_missing_tasks
- ✅ test_from_json_invalid_json
- ✅ test_serialization_multiple_mutex_groups
- ✅ test_serialization_fan_out_fan_in

**All Tests:**
- 38 tests passing (15 new + 23 existing)
- No failures or errors

### API Summary

**New Methods on ExecutionGraph:**

```python
# Serialization
execution_graph.to_dict() -> dict
execution_graph.to_json() -> str

# Deserialization
ExecutionGraph.from_dict(data: dict) -> ExecutionGraph
ExecutionGraph.from_json(json_str: str) -> ExecutionGraph
```

**JSON Format:**
```json
{
  "version": "1.0",
  "resources": {"resource_id": {"limit": float}},
  "tasks": {
    "task_id": {
      "duration": float,
      "dependencies": ["dep_id", ...],
      "resource_usage": {"resource_id": float}
    }
  },
  "mutex_groups": [["task_id", ...], ...]
}
```

### Success Criteria Met

1. ✅ ExecutionGraph has `to_dict()`, `from_dict()`, `to_json()`, `from_json()` methods
2. ✅ All constraint types are preserved (dependencies, mutexes, resources)
3. ✅ JSON format is valid and human-readable
4. ✅ Version field is included for forward compatibility
5. ✅ 15 unit tests cover all scenarios
6. ✅ Round-trip serialization is lossless
7. ✅ Error handling is comprehensive with clear messages
8. ✅ Documentation example demonstrates cross-language execution
9. ✅ All existing tests still pass (no regressions)
10. ✅ Code passes linting and formatting checks

---

## Use Cases Enabled

1. **Edge Computing**: Plan on cloud, execute on edge devices with limited resources
2. **Batch Processing**: Pre-compute overnight, execute during business hours
3. **Multi-Tenant Scheduling**: Central scheduler, distributed workers in different languages
4. **Audit Trails**: Save plans for compliance, debugging, or performance analysis
5. **Plan Distribution**: Share schedules across distributed systems
6. **Language Interoperability**: Plan in Python, execute in Go, Rust, Java, etc.

---

## Future Enhancements

**Potential additions:**
- Binary serialization format (MessagePack) for better performance
- Include solved schedule/timing information option
- Support for resuming execution (serialize completed_tasks)
- Validation mode to verify plan feasibility without solving
- Schema validation with JSON Schema
- Compression for large plans
- Incremental serialization (diff-based)
- Encryption for sensitive plans

---

## References

- **Initial Implementation**: `docs/plans/001-initial-implementation.md`
- **API Design**: `docs/002-api-design.md`
- **Examples Implementation**: `docs/plans/002-examples.md`
- **Development Guidelines**: `AGENTS.md`
- **Test Suite**: `tests/test_serialization.py`
- **Documentation Example**: `docs/examples/serialization.md`
