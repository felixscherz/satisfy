# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Breaking Changes

- **Mutex constraints now encode ordering as additional dependencies** - Mutex constraints are now converted to explicit dependencies in the execution graph, achieving fully stateless execution. Previously, `get_ready_tasks()` could return multiple mutually exclusive tasks, requiring runtime tracking. Now, only one task from a mutex group will ever be ready at a time.

  **Migration:** Existing execution plans must be re-solved to get the new dependency structure. The solver will encode the optimal mutex ordering as additional dependencies.

  **Examples of behavioral changes:**
  - `test_mutex_tasks()`: Only one mutex task is ready initially (not both)
  - `test_complex_scenario_with_mutex_and_chain()`: Only one process task is ready after download (not both)

### Added

- `Graph._tasks_are_mutually_exclusive()` - Helper method to check if two tasks are in the same mutex group
- `Graph._extract_mutex_based_dependencies()` - Extract mutex-based ordering from solved schedule
- `Graph._extract_dependency_metadata()` - Track which constraint (resource or mutex) created each additional dependency
- `ExecutionGraph.dependency_metadata` - Dictionary tracking dependency sources for debugging and analysis
- New tests for mutex dependencies:
  - `test_mutex_three_tasks_sequential` - Three mutually exclusive tasks
  - `test_mutex_with_explicit_dependencies` - Mutex + explicit dependencies
  - `test_multiple_mutex_groups` - Independent mutex groups
  - `test_mutex_and_resource_combined` - Combined mutex and resource constraints
  - `test_dependency_metadata_mutex` - Verify mutex metadata tracking
  - `test_dependency_metadata_mixed` - Verify both resource and mutex metadata
  - `test_serialization_with_dependency_metadata` - Round-trip preserves metadata

### Changed

- `Graph.solve()` now extracts both resource-based and mutex-based dependencies, merging them into `additional_dependencies`
- `ExecutionGraph.to_dict()` and `from_dict()` now include `dependency_metadata` field
- Updated `docs/examples/microservices-deployment.md` to reflect stateless mutex behavior

### Improved

- **Fully stateless execution** achieved - No runtime mutex tracking needed, just follow the dependency graph
- Simplified `get_ready_tasks()` logic - Already checks additional_dependencies, now includes mutex ordering
- Better debugging capability - `dependency_metadata` tracks which constraint created each additional dependency
