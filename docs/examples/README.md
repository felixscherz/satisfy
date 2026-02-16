# Real-World Examples

This directory contains real-world use case examples demonstrating practical applications of the satisfy scheduling library. Each example is fully tested and executable.

## Quick Start

All examples are tested automatically. To verify all examples work correctly:

```bash
uv run pytest tests/test_examples.py -v
```

To run a specific example:

```bash
uv run pytest tests/test_examples.py::test_examples_sequential[docs/examples/ci-cd-pipeline.md] -v
```

## Prerequisites

- Python 3.14+
- `uv` package manager
- All dependencies installed via `uv sync`

## Available Examples

### [CI/CD Pipeline Scheduling](ci-cd-pipeline.md)

**Scenario:** Build and test pipeline with resource constraints

**Features demonstrated:**
- Complex dependency chains (lint → compile → test → package)
- Resource constraints for parallelization (CPU cores, RAM)
- Method chaining for fluent API usage
- Sequential execution tracking

**Resources:**
- CPU: 4 cores
- RAM: 16 GB

**Key concepts:** Dependency chains, resource constraints, method chaining

---

### [Data Processing Workflow](data-processing-workflow.md)

**Scenario:** ETL pipeline with multiple stages

**Features demonstrated:**
- Fan-out/fan-in patterns (multiple sources → transform → merge)
- Multiple resource types (CPU, RAM, Disk I/O)
- Parallel data extraction from multiple sources
- Complex data flow patterns

**Resources:**
- CPU: 4 cores
- RAM: 32 GB
- Disk I/O: 100 MB/s

**Key concepts:** Fan-out, fan-in, multiple resource types, parallel extraction

---

### [Cloud Resource Allocation](cloud-resource-allocation.md)

**Scenario:** Multi-tenant workload scheduler

**Features demonstrated:**
- Resource contention handling across tenants
- Multiple resource types simultaneously (CPU, GPU, RAM, Network)
- Large-scale scheduling scenarios
- GPU allocation patterns

**Resources:**
- CPU: 16 cores
- GPU: 2 GPUs
- RAM: 64 GB
- Network: 10 Gbps

**Key concepts:** Multi-tenant scheduling, GPU allocation, multiple resource types

---

### [Batch Job Orchestration](batch-job-orchestration.md)

**Scenario:** Nightly batch processing jobs

**Features demonstrated:**
- Large dependency graphs (20+ tasks)
- Resource pool management
- Complex job dependencies
- Sequential and parallel task execution

**Resources:**
- CPU: 8 cores
- RAM: 32 GB
- Database Connections: 20

**Key concepts:** Complex dependency graphs, resource pooling, batch workflows

---

### [Microservices Deployment](microservices-deployment.md)

**Scenario:** Rolling updates for microservices

**Features demonstrated:**
- Ordered deployment phases (database → core → business → frontend)
- Critical path identification
- Mutex constraints for database operations
- Resource limits during deployment

**Resources:**
- CPU: 4 cores
- RAM: 16 GB
- Database Connections: 10

**Key concepts:** Mutex constraints, ordered deployment phases, rolling updates

## Example Structure

Each example follows a consistent structure:

1. **Overview**: Brief description of the use case
2. **Problem Description**: Detailed explanation of the scheduling problem
3. **Solution**: Step-by-step implementation with code blocks
4. **Key Takeaways**: What users should learn from this example
5. **Related Concepts**: Links to related examples and documentation

### Code Block Format

Examples use sequential code blocks that maintain state between blocks:

```markdown
```python
from satisfy import Graph, Resource

g = Graph()
```

```python
# This block continues from the previous block's state
cpu = Resource(id="cpu", limit=4.0)
```
```

All code blocks are tested automatically using `mktestdocs` with `memory=True`.

## Creating New Examples

See [AGENTS.md](../AGENTS.md) for guidelines on creating new examples.

### Quick Reference

When creating a new example:

1. Use markdown with sequential Python code blocks
2. All code blocks are tested automatically with `mktestdocs`
3. Include assertions to verify correctness
4. Add comments explaining expected output
5. Follow project code style from [AGENTS.md](../AGENTS.md)
6. Make examples realistic and educational

## Testing

Examples are tested using `mktestdocs` to ensure all code blocks execute correctly.

### Running All Tests

```bash
uv run pytest tests/test_examples.py -v
```

### Testing a Specific Example

```bash
uv run pytest tests/test_examples.py::test_examples_sequential[docs/examples/your-example.md] -v
```

### Before Committing

Always run tests before committing any changes:

```bash
uv run pytest tests/test_examples.py -v
uv run ruff check .
uv run ruff format .
```

## Learning Path

We recommend exploring examples in this order:

1. **[CI/CD Pipeline](ci-cd-pipeline.md)** - Start here for basic dependency chains
2. **[Data Processing Workflow](data-processing-workflow.md)** - Learn fan-out/fan-in patterns
3. **[Cloud Resource Allocation](cloud-resource-allocation.md)** - Understand multi-tenant scheduling
4. **[Batch Job Orchestration](batch-job-orchestration.md)** - Explore complex dependency graphs
5. **[Microservices Deployment](microservices-deployment.md)** - Master mutex constraints

## Contributing

To contribute a new example:

1. Choose a realistic use case
2. Create a markdown file in this directory
3. Follow the example structure template
4. Ensure all code blocks execute correctly
5. Add assertions to verify correctness
6. Test with `uv run pytest tests/test_examples.py -v`
7. Update this README.md to link to your example

## Troubleshooting

### Tests Fail

If an example test fails:

1. Check the error message for specific issues
2. Verify all code blocks execute in sequence
3. Ensure assertions are correct
4. Check that dependencies are satisfied
5. Run with `-v` flag for detailed output

### State Not Maintained Between Blocks

If state is not maintained between code blocks:

1. Ensure all blocks use `memory=True` mode (default in test setup)
2. Check variable names are consistent across blocks
3. Verify no accidental variable redefinitions

## Related Documentation

- [API Documentation](../api.md) - Complete API reference
- [AGENTS.md](../AGENTS.md) - Development guidelines and code style
- [Project README](../README.md) - Project overview and quick start
