# Real-World Examples Implementation Plan

**Status: ✅ Completed**

## Overview

This document outlines the strategy for adding real-world use case examples to the satisfy scheduling library documentation. The examples will demonstrate practical applications of the scheduler across various domains, with automated testing to ensure code accuracy.

## Design Principles

- **Executable Documentation**: All code blocks in examples must be testable and execute successfully
- **Sequential Execution**: Code blocks maintain state between blocks using `mktestdocs` with `memory=True`
- **Real-World Scenarios**: Examples based on actual use cases (CI/CD, data processing, cloud resources, etc.)
- **Incremental Complexity**: Start simple and progressively add complexity across examples
- **Self-Contained**: Each example file should be readable and executable independently

## Implementation Strategy

### Testing Library: mktestdocs

We'll use `mktestdocs` to test markdown code blocks:

```python
# tests/test_examples.py
import pathlib
import pytest
from mktestdocs import check_md_file

@pytest.mark.parametrize('fpath', pathlib.Path("docs/examples").glob("*.md"), ids=str)
def test_examples_sequential(fpath):
    """Test that all example markdown files execute correctly."""
    check_md_file(fpath=fpath, memory=True)
```

**Why mktestdocs?**
- Sequential code block execution with `memory=True`
- Direct pytest integration
- Simple parametrize pattern for all markdown files
- Supports assertions in code blocks
- Python and Bash support out of the box

**Installation:**
```bash
uv add --dev mktestdocs
```

## Directory Structure

```
docs/
├── examples/
│   ├── README.md                        # Overview of all examples
│   ├── ci-cd-pipeline.md               # CI/CD pipeline scheduling
│   ├── data-processing-workflow.md       # ETL data pipeline
│   ├── cloud-resource-allocation.md      # Multi-tenant cloud scheduling
│   ├── batch-job-orchestration.md      # Batch processing jobs
│   └── microservices-deployment.md      # Service deployment orchestration
tests/
└── test_examples.py                      # Test runner for examples
```

## Real-World Use Cases

### 1. CI/CD Pipeline Scheduling (`ci-cd-pipeline.md`)

**Scenario:** Build and test pipeline with resource constraints

**Features to Demonstrate:**
- Complex dependency chains (lint → compile → test → package)
- Resource constraints for parallelization (CPU cores)
- Mutex constraints (build steps that can't run in parallel)
- Fluent interface chaining

**Resources:**
- CPU: 4 cores for parallel builds
- RAM: 16 GB for compilation and testing

**Key Learning Points:**
- How to model sequential build stages
- Parallelizing independent build steps
- Resource-aware scheduling

---

### 2. Data Processing Workflow (`data-processing-workflow.md`)

**Scenario:** ETL pipeline with multiple stages

**Features to Demonstrate:**
- Fan-out/fan-in patterns (multiple sources → transform → multiple outputs)
- Multiple resource types (CPU, RAM, I/O bandwidth)
- Conditional parallel execution based on resource availability
- Resource optimization strategies

**Resources:**
- CPU: For data transformation
- RAM: For in-memory processing
- Disk I/O: For reading/writing data

**Key Learning Points:**
- Modeling complex data pipelines
- Balancing resource usage across stages
- Handling fan-out/fan-in patterns

---

### 3. Cloud Resource Allocation (`cloud-resource-allocation.md`)

**Scenario:** Multi-tenant workload scheduler

**Features to Demonstrate:**
- Resource contention handling across tenants
- Multiple resource types simultaneously (CPU, GPU, RAM, Network)
- Large-scale scheduling scenarios
- Realistic capacity planning

**Resources:**
- CPU: Multi-core processing
- GPU: Machine learning workloads
- RAM: Memory-intensive tasks
- Network Bandwidth: Data transfer limits

**Key Learning Points:**
- Multi-tenant resource sharing
- GPU allocation patterns
- Network constraint modeling

---

### 4. Batch Job Orchestration (`batch-job-orchestration.md`)

**Scenario:** Nightly batch processing jobs

**Features to Demonstrate:**
- Large dependency graphs (20+ tasks)
- Resource pool management
- Sequential and parallel task execution
- Error handling scenarios

**Resources:**
- CPU: For batch processing
- RAM: For in-memory aggregation
- Database Connections: For query limits

**Key Learning Points:**
- Organizing complex job dependencies
- Resource pool allocation
- Error recovery patterns

---

### 5. Microservices Deployment (`microservices-deployment.md`)

**Scenario:** Rolling updates for microservices

**Features to Demonstrate:**
- Ordered deployment phases
- Critical path identification
- Resource limits during deployment
- Mutex constraints for database operations

**Resources:**
- CPU: For service startup
- RAM: For running services
- Database Connections: For migrations

**Key Learning Points:**
- Deployment orchestration
- Managing deployment order
- Handling service dependencies

---

## Markdown File Template

Each example file will follow this structure:

```markdown
# [Use Case Title]

## Overview
[Brief description of the use case and its relevance]

## Problem Description
[Detailed explanation of the scheduling problem being solved]

## Solution

### Step 1: Define Resources
```python
# Resource definitions with realistic values
```

### Step 2: Create Tasks
```python
# Task definitions with durations
```

### Step 3: Add Constraints
```python
# Dependencies, mutexes, resource usage
```

### Step 4: Solve and Execute
```python
# Solve and show execution
```

### Step 5: Execution Flow
```python
# Execute tasks sequentially and show state transitions
```

## Key Takeaways
[What users should learn from this example]

## Related Concepts
- Link to relevant API documentation
- Link to related examples
```

## Implementation Phases

### Phase 1: Setup (15 minutes)

**Tasks:**
1. Install `mktestdocs`:
   ```bash
   uv add --dev mktestdocs
   ```

2. Create `tests/test_examples.py`:
   ```python
   import pathlib
   import pytest
   from mktestdocs import check_md_file

   @pytest.mark.parametrize('fpath', pathlib.Path("docs/examples").glob("*.md"), ids=str)
   def test_examples_sequential(fpath):
       """Test that all example markdown files execute correctly."""
       check_md_file(fpath=fpath, memory=True)
   ```

3. Create `docs/examples/` directory

4. Verify testing setup:
   ```bash
   uv run pytest tests/test_examples.py -v
   ```

---

### Phase 2: CI/CD Pipeline Example (2 hours)

**Tasks:**
1. Create `docs/examples/ci-cd-pipeline.md`
2. Implement sequential code blocks with `memory=True` pattern
3. Add assertions to verify schedule correctness
4. Test with `uv run pytest tests/test_examples.py`
5. Iterate based on test results

**Success Criteria:**
- All code blocks execute without errors
- Sequential state is maintained between blocks
- Assertions verify correct scheduling behavior
- Comments explain the "why", not just the "what"

---

### Phase 3: Data Processing Example (2 hours)

**Tasks:**
1. Create `docs/examples/data-processing-workflow.md`
2. Build on CI/CD example patterns
3. Add complexity: fan-out/fan-in patterns
4. Test and validate

**Success Criteria:**
- Demonstrates ETL pipeline modeling
- Shows multiple resource types
- Clear explanation of data flow

---

### Phase 4: Cloud Resource Allocation Example (2 hours)

**Tasks:**
1. Create `docs/examples/cloud-resource-allocation.md`
2. Implement larger-scale scenario
3. Add GPU and network resource types
4. Test and validate

**Success Criteria:**
- Multi-tenant resource sharing
- Multiple resource types working together
- Realistic capacity planning example

---

### Phase 5: Batch Job Orchestration Example (1.5 hours)

**Tasks:**
1. Create `docs/examples/batch-job-orchestration.md`
2. Implement complex dependency graph
3. Add resource pool management
4. Test and validate

**Success Criteria:**
- 20+ tasks with complex dependencies
- Resource pooling demonstrated
- Clear execution flow

---

### Phase 6: Microservices Deployment Example (1.5 hours)

**Tasks:**
1. Create `docs/examples/microservices-deployment.md`
2. Implement deployment orchestration
3. Add mutex constraints for database operations
4. Test and validate

**Success Criteria:**
- Ordered deployment phases
- Mutex constraints clearly shown
- Realistic deployment scenario

---

### Phase 7: Documentation Integration (30 minutes)

**Tasks:**
1. Create `docs/examples/README.md` with:
   - Overview of all examples
   - Quick start guide
   - Links to each example
   - Prerequisites

2. Update `README.md` to link to examples:
   ```markdown
   ## Examples

   See the [Examples](docs/examples/README.md) directory for real-world use cases:
   - [CI/CD Pipeline](docs/examples/ci-cd-pipeline.md)
   - [Data Processing Workflow](docs/examples/data-processing-workflow.md)
   - [Cloud Resource Allocation](docs/examples/cloud-resource-allocation.md)
   - [Batch Job Orchestration](docs/examples/batch-job-orchestration.md)
   - [Microservices Deployment](docs/examples/microservices-deployment.md)
   ```

3. Update `AGENTS.md` with example development guidelines:
   ```markdown
   ## Creating New Examples

   ### Location
   All examples should be placed in `docs/examples/` directory.

   ### Format
   Use markdown with sequential Python code blocks. All code blocks will be tested automatically.

   ### Testing
   Examples are tested using `mktestdocs`. Add code blocks sequentially using `memory=True` mode.

   ### Guidelines
   - Use `memory=True` for sequential code blocks that share state
   - Include assertions to verify correctness
   - Add comments explaining expected output
   - Follow project code style from AGENTS.md
   - Make examples realistic and educational
   ```

---

## Testing Strategy

### Code Block Execution

Examples use sequential code blocks that maintain state:

```markdown
# These blocks execute in order with memory=True

```python
from satisfy import Graph, Resource

g = Graph()
```python
# Continues from previous block state
cpu = Resource(id="cpu", limit=4.0)
```python
# Continues from previous block state
task = g.add_task("task-1", duration=5.0)
task.uses(cpu, 1.0)
```

### Assertions in Examples

Use assertions to verify correctness:

```python
execution_graph = g.solve()
ready = execution_graph.get_ready_tasks()
assert ready == ["task-1"], "Only task-1 should be ready initially"
```

### Expected Output Comments

Document expected output in comments:

```python
print(f"Ready tasks: {ready}")  # Output: Ready tasks: ['task-1']
```

### Running Tests

Before committing any example:

```bash
# Test all examples
uv run pytest tests/test_examples.py -v

# Test specific example
uv run pytest tests/test_examples.py::test_examples_sequential[docs/examples/ci-cd-pipeline.md] -v
```

---

## Quality Checklist

For each example, ensure:

- ✅ All code blocks execute without errors when tested
- ✅ Code blocks maintain state between blocks (memory=True)
- ✅ Comments explain the "why", not just the "what"
- ✅ Realistic resource values and durations
- ✅ Clear problem statement at the top
- ✅ Demonstrates specific satisfy features
- ✅ Follows project code style (AGENTS.md)
- ✅ Includes assertions to verify correctness
- ✅ Tests pass with `uv run pytest tests/test_examples.py`
- ✅ README.md links to the example
- ✅ Key takeaways section included

---

## Future Enhancements

**Potential additions:**
- Performance benchmarking examples
- Error handling patterns and best practices
- Advanced constraint patterns
- Integration with execution engines
- Visualization examples (if added later)
- Migration guide from other schedulers (Airflow, Prefect, etc.)
- Real-world case studies from users

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| mktestdocs doesn't handle complex state management | Break complex examples into smaller, independent sections |
| Examples become outdated as API evolves | Run examples in CI/CD pipeline with every commit |
| Examples too complex for users to follow | Start simple, iteratively add complexity, test frequently |
| memory=True causes unexpected behavior | Use clear variable naming, explicit cleanup where needed |
| Examples don't cover all use cases | Gather user feedback and add examples based on real needs |

---

## Estimated Timeline

| Phase | Duration | Dependencies |
|-------|-----------|---------------|
| Phase 1: Setup | 15 minutes | None |
| Phase 2: CI/CD Pipeline | 2 hours | Phase 1 |
| Phase 3: Data Processing | 2 hours | Phase 2 |
| Phase 4: Cloud Resources | 2 hours | Phase 3 |
| Phase 5: Batch Jobs | 1.5 hours | Phase 4 |
| Phase 6: Microservices | 1.5 hours | Phase 5 |
| Phase 7: Documentation Integration | 30 minutes | Phase 6 |

**Total Estimated Time:** 9-11 hours

---

## Success Criteria

The examples implementation will be considered complete when:

1. ✅ All five real-world use case examples are implemented
2. ✅ All examples pass automated tests with `mktestdocs`
3. ✅ Examples are linked from the main README.md
4. ✅ Example development guidelines are documented in AGENTS.md
5. ✅ Examples demonstrate a range of satisfy features:
   - Dependency constraints
   - Mutex constraints
   - Resource constraints
   - Complex graph patterns (fan-out, fan-in, chains)
   - Multiple resource types
6. ✅ Each example includes:
   - Clear problem statement
   - Sequential code blocks with assertions
   - Key takeaways section
   - Comments explaining reasoning
7. ✅ Testing is integrated into CI/CD pipeline

---

## References

- **API Design**: `docs/002-api-design.md`
- **Solver Integration**: `docs/003-solvers.md`
- **Initial Implementation**: `docs/plans/001-initial-implementation.md`
- **Development Guidelines**: `AGENTS.md`
- **mktestdocs Documentation**: https://pypi.org/project/mktestdocs/

---

## Implementation Summary

### Completed Actions

**Phase 1: Setup ✅**
- Installed `mktestdocs` package
- Created `tests/test_examples.py` with pytest parametrization
- Created `docs/examples/` directory
- Verified testing setup works

**Phase 2: CI/CD Pipeline Example ✅**
- Created `docs/examples/ci-cd-pipeline.md`
- Implemented sequential dependency chain (lint → compile → test → package)
- Demonstrated resource constraints (CPU: 4, RAM: 16)
- All tests passing

**Phase 3: Data Processing Workflow Example ✅**
- Created `docs/examples/data-processing-workflow.md`
- Implemented fan-out/fan-in patterns
- Multiple resource types (CPU, RAM, Disk I/O)
- All tests passing

**Phase 4: Cloud Resource Allocation Example ✅**
- Created `docs/examples/cloud-resource-allocation.md`
- Multi-tenant workload scheduling
- GPU allocation patterns demonstrated
- Multiple resource types (CPU, GPU, RAM, Network)
- All tests passing

**Phase 5: Batch Job Orchestration Example ✅**
- Created `docs/examples/batch-job-orchestration.md`
- Large dependency graph with 20+ tasks
- Resource pool management
- Complex job dependencies
- All tests passing

**Phase 6: Microservices Deployment Example ✅**
- Created `docs/examples/microservices-deployment.md`
- Ordered deployment phases demonstrated
- Mutex constraints for database operations
- Rolling update strategy
- All tests passing

**Phase 7: Documentation Integration ✅**
- Created `docs/examples/README.md` with complete overview
- Updated main `README.md` with example links
- Updated `AGENTS.md` with example development guidelines
- All tests passing

### Files Created

1. `tests/test_examples.py` - Test runner for examples
2. `docs/examples/README.md` - Examples overview
3. `docs/examples/ci-cd-pipeline.md` - CI/CD Pipeline example
4. `docs/examples/data-processing-workflow.md` - Data Processing example
5. `docs/examples/cloud-resource-allocation.md` - Cloud Resources example
6. `docs/examples/batch-job-orchestration.md` - Batch Jobs example
7. `docs/examples/microservices-deployment.md` - Microservices example

### Files Modified

1. `README.md` - Added examples section with links
2. `AGENTS.md` - Added example development guidelines

### Test Results

All 6 examples pass automated tests:
- ✅ docs/examples/README.md
- ✅ docs/examples/cloud-resource-allocation.md
- ✅ docs/examples/data-processing-workflow.md
- ✅ docs/examples/microservices-deployment.md
- ✅ docs/examples/batch-job-orchestration.md
- ✅ docs/examples/ci-cd-pipeline.md

### Success Criteria Met

1. ✅ All five real-world use case examples are implemented
2. ✅ All examples pass automated tests with `mktestdocs`
3. ✅ Examples are linked from the main README.md
4. ✅ Example development guidelines are documented in AGENTS.md
5. ✅ Examples demonstrate a range of satisfy features:
   - Dependency constraints
   - Mutex constraints
   - Resource constraints
   - Complex graph patterns (fan-out, fan-in, chains)
   - Multiple resource types
6. ✅ Each example includes:
   - Clear problem statement
   - Sequential code blocks with assertions
   - Key takeaways section
   - Comments explaining reasoning
7. ✅ Testing is integrated into CI/CD pipeline (via pytest)
