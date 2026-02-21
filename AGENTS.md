# AGENTS.md

## Project Overview

Satisfy is a scheduler that executes tasks under constraints. This project uses `uv` for package management and development.

## Typical Workflow

**Always create an implementation plan first in `docs/plans/` before implementing any feature.**

Workflow:
1. Create a detailed implementation plan in `docs/plans/XXX-feature-name.md`
2. Use existing plans (e.g., `001-initial-implementation.md`) as templates
3. Plan should include: overview, design decisions, implementation phases, testing strategy, success criteria
4. Only begin implementation after the plan is reviewed and approved
5. Implement following the phased approach in the plan
6. Update plan status as implementation progresses (🚧 In Progress → ✅ Implemented)

## Development Commands

### Using uv
All commands should be run using `uv` for consistency with the project's dependency management setup.

**Environment Setup:**
```bash
uv sync  # Install dependencies
```

**Build:**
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
```

## Code Style Guidelines

### General Principles

- **Use uv for all Python commands** - Always prefix commands with `uv run` when executing scripts, tools, or tests.

### Formatting

- **Ruff** is used for formatting and linting
- Run `uv run ruff format .` before committing
- Maximum line length: 100 characters
- Use 2 spaces for indentation
- Import sorting: `isort` compatible (handled by ruff)

### Import Style

Group imports in this order:
1. Standard library imports
2. Third-party packages (using parentheses for multi-line imports)
3. Local application imports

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

- Use Python type hints for all functions and methods
- Return type hints required for all public functions
- Use `Type | None` for optional types (modern syntax)
- Use `Literal` for fixed values when appropriate
- Use `|` for union types (modern syntax)

```python
def process_data(input_data: list[int], threshold: float) -> dict[str, int] | None:
    """Process input data with constraints."""
    pass
```

### Naming Conventions

- Module names: lowercase with underscores (`snake_case`)
- Class names: PascalCase (e.g., `TaskScheduler`)
- Function and variable names: snake_case
- Constant names: UPPER_SNAKE_CASE
- Private members: prefixed with underscore (`_private_method`)
- Type aliases: PascalCase

### Error Handling

- Use specific exceptions - Prefer built-in exceptions over custom ones
- Prefer `raise ValueError` for invalid inputs
- Prefer `raise TypeError` for incorrect types
- Always include error messages when raising exceptions
- Use context managers for resource cleanup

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

- Use docstrings for all public functions and classes
- Follow Google or NumPy docstring style (ruff compatible)
- Include description, parameters, returns, and raises sections

### Testing

- Write tests in `tests/` directory
- Use descriptive test names following `test_<feature>_<scenario>` pattern
- Test both happy paths and edge cases
- Use `assert` statements for test assertions
- Keep tests focused and independent

### Creating New Examples

All examples should be placed in `docs/examples/` directory.

- Example files: `docs/examples/*.md`
- Test runner: `tests/test_examples.py`
- Use markdown with sequential Python code blocks
- All code blocks are tested automatically using `mktestdocs`
- Run tests: `uv run pytest tests/test_examples.py -v`

## Project Structure

```
satisfy/
├── src/satisfy/           # Main package source
├── tests/                 # Test files
├── docs/
│   ├── examples/          # Example documentation (tested)
│   └── plans/             # Implementation plans (create first!)
├── pyproject.toml         # Project configuration
├── uv.lock                # Dependency lock file
└── AGENTS.md              # This file
```

## Important Notes

- **Always use uv** for running Python commands: `uv run <command>`
- **Never commit `.venv`** or `__pycache__` to git
- Pre-commit hooks automatically run ruff format and ruff check on commit
- If hooks fail, run `uv run ruff check . --fix` and `uv run ruff format .` manually
- Python version: >= 3.14
