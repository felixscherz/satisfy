# AGENTS.md

## Project Overview

Satisfy is a scheduler that executes tasks under constraints. This project uses `uv` for package management and development.

## Development Commands

### Using uv
All commands should be run using `uv` for consistency with the project's dependency management setup.

**Environment Setup:**
```bash
uv sync  # Install dependencies
```

**Build Commands:**
```bash
uv build  # Build the package
```

**Linting:**
```bash
uv run ruff check .  # Check for linting issues
uv run ruff check . --fix  # Auto-fix linting issues
uv run ruff format .  # Format code
```

**Testing:**
```bash
uv run pytest  # Run all tests
uv run pytest tests/test_example.py  # Run a specific test file
uv run pytest tests/test_example.py::test_example  # Run a specific test
uv run pytest -v  # Verbose output
uv run pytest --cov=satisfy  # Run with coverage (if available)
```

## Code Style Guidelines

### General Principles

- **Use uv for all Python commands** - The project uses `uv` for dependency management and environment isolation. Always prefix commands with `uv run` when executing scripts, tools, or tests.

### Formatting

- **Ruff** is used for formatting and linting
- Run `uv run ruff format .` before committing to ensure consistent formatting
- Files should be formatted as:
  - Maximum line length: 100 characters (ruff default)
  - Use 2 spaces for indentation
  - Import sorting: `isort` compatible (handled by ruff)
  - No trailing whitespace
  - No blank lines at end of file

### Import Style

- **Group imports** in this order:
  1. Standard library imports
  2. Third-party packages (using parentheses for multi-line imports)
  3. Local application imports

Example:
```python
# Standard library
from typing import Optional
from dataclasses import dataclass

# Third-party
import numpy as np

# Local
from satisfy.scheduler import TaskScheduler
```

### Type Hints

- **Use Python type hints for all functions and methods**
- Return type hints are required for all public functions
- Use `Optional[Type]` instead of `Type | None`
- Use `Literal` for fixed values when appropriate
- Use `Union` for multiple types instead of `|` operator

```python
def process_data(input_data: list[int], threshold: float) -> Optional[dict[str, int]]:
    """Process input data with constraints."""
    pass
```

### Naming Conventions

- **Module names**: lowercase with underscores (`snake_case`)
- **Class names**: PascalCase (e.g., `TaskScheduler`)
- **Function and variable names**: snake_case
- **Constant names**: UPPER_SNAKE_CASE
- **Private members**: prefixed with underscore (`_private_method`)
- **Type aliases**: PascalCase

```python
class TaskScheduler:
    MAX_RETRY_ATTEMPTS = 3

    def execute_task(self, task_id: str) -> None:
        """Execute a task with retry logic."""
        pass

    def _validate_task(self, task: dict) -> bool:
        """Internal validation method."""
        pass
```

### Error Handling

- **Use specific exceptions** - Prefer built-in exceptions over custom ones when appropriate
- **Prefer `raise ValueError` for invalid inputs**
- **Prefer `raise TypeError` for incorrect types**
- **Always include error messages** when raising exceptions
- **Context managers** for resource cleanup (e.g., `with` statements)

```python
def process_task(task_id: str, config: dict) -> None:
    """Process a task with proper error handling."""
    if not task_id:
        raise ValueError("task_id cannot be empty")

    try:
        result = self._execute(task_id)
    except Exception as e:
        raise RuntimeError(f"Failed to process task {task_id}") from e
```

### Documentation

- **Use docstrings** for all public functions and classes
- Follow Google or NumPy docstring style (ruff compatible)
- Include description, parameters, returns, and raises sections

```python
def schedule_tasks(tasks: list[Task], constraints: Constraints) -> list[TaskResult]:
    """Schedule tasks under given constraints.

    Args:
        tasks: List of tasks to schedule
        constraints: Execution constraints and limitations

    Returns:
        List of scheduled task results with execution times

    Raises:
        ValueError: If constraints are invalid
        SchedulerError: If scheduling cannot be completed
    """
    pass
```

### Testing

- **Write tests in `tests/` directory**
- Use descriptive test names following `test_<feature>_<scenario>` pattern
- Test both happy paths and edge cases
- Use `assert` statements for test assertions
- Keep tests focused and independent

```python
def test_scheduler_basic_execution():
    """Test that scheduler can execute basic tasks."""
    scheduler = TaskScheduler()
    task = Task(id="1", duration=1.0)
    result = scheduler.schedule([task], Constraints())
    assert len(result) == 1
    assert result[0].status == "completed"
```

### Creating New Examples

All examples should be placed in `docs/examples/` directory.

**Location:**
- Example files: `docs/examples/*.md`
- Test runner: `tests/test_examples.py`

**Format:**
- Use markdown with sequential Python code blocks
- All code blocks are tested automatically using `mktestdocs`
- Follow the example structure template from `docs/examples/README.md`

**Testing:**
- Examples are tested using `mktestdocs` with `memory=True` mode
- Run tests before committing: `uv run pytest tests/test_examples.py -v`
- Test specific example: `uv run pytest tests/test_examples.py::test_examples_sequential[docs/examples/your-example.md] -v`

**Guidelines:**
- Use `memory=True` for sequential code blocks that share state (default in test setup)
- Include assertions to verify correctness
- Add comments explaining expected output
- Follow project code style from this document
- Make examples realistic and educational
- Demonstrate specific satisfy features (dependencies, mutexes, resources)
- Include "Key Takeaways" section

**Example Template:**
```markdown
# [Use Case Title]

## Overview
[Brief description of the use case]

## Problem Description
[Detailed explanation of the scheduling problem]

## Solution

### Step 1: Define Resources
```python
# Resource definitions
```

### Step 2: Create Tasks
```python
# Task definitions
```

### Step 3: Add Constraints
```python
# Dependencies, mutexes, resource usage
```

### Step 4: Solve and Verify
```python
# Solve and verify results
```

## Key Takeaways
[What users should learn]
```

## Project Structure

```
satisfy/
├── src/
│   └── satisfy/           # Main package source
├── tests/                 # Test files
├── .venv/                 # Virtual environment (managed by uv)
├── pyproject.toml         # Project configuration
├── uv.lock                # Dependency lock file
└── AGENTS.md              # This file
```

## Important Notes

- **Always use uv** for running Python commands: `uv run <command>`
- **Never commit `.venv`** to git - it's in .gitignore
- **Never commit `__pycache__`** directories
- **Pre-commit hooks** are configured for formatting and linting
- **Pre-commit hooks** automatically run ruff format and ruff check on commit
- If pre-commit hooks fail, run `uv run ruff check . --fix` and `uv run ruff format .` manually
- **Python version**: >= 3.14 (check .python-version file)
