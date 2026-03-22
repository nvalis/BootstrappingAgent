---
name: python-project
description: Python project setup, tooling, and best practices
triggers: [python, pytest, uv, pip, pyproject, poetry, ruff, mypy, type hints]
---

# Python Project Skill

## Project Setup with uv (recommended)

```bash
uv init my-project            # create new project
cd my-project
uv add requests rich          # add dependencies
uv add --dev pytest ruff mypy # add dev dependencies
uv run pytest                 # run tests
uv run ruff check .           # lint
```

## pyproject.toml Structure
```toml
[project]
name = "my-project"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["requests>=2.28", "rich>=13.0"]

[project.optional-dependencies]
dev = ["pytest>=7.0", "ruff>=0.1", "mypy>=1.0"]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "UP"]   # errors, pyflakes, isort, pyupgrade

[tool.mypy]
strict = true
python_version = "3.11"

[tool.pytest.ini_options]
testpaths = ["tests"]
```

## Project Structure
```
my-project/
├── src/
│   └── my_project/
│       ├── __init__.py
│       └── main.py
├── tests/
│   ├── __init__.py
│   └── test_main.py
├── pyproject.toml
└── README.md
```

## Testing with pytest

```python
# tests/test_main.py
import pytest
from my_project.main import add

def test_add_positive():
    assert add(2, 3) == 5

def test_add_negative():
    assert add(-1, 1) == 0

@pytest.mark.parametrize("a,b,expected", [
    (1, 2, 3),
    (0, 0, 0),
    (-1, -1, -2),
])
def test_add_parametrized(a, b, expected):
    assert add(a, b) == expected
```

## Type Hints Best Practices
```python
from typing import Optional, Union
from collections.abc import Sequence

def process_items(items: Sequence[str], limit: int = 10) -> list[str]:
    return list(items[:limit])

def find_user(user_id: int) -> Optional[dict]:
    ...

# Python 3.10+: use | for unions
def parse(value: str | int | None) -> str:
    return str(value) if value is not None else ""
```

## Common Patterns

### Context Managers
```python
from contextlib import contextmanager

@contextmanager
def timer(label: str):
    import time
    start = time.perf_counter()
    yield
    elapsed = time.perf_counter() - start
    print(f"{label}: {elapsed:.3f}s")
```

### Dataclasses
```python
from dataclasses import dataclass, field

@dataclass
class Config:
    host: str = "localhost"
    port: int = 8080
    tags: list[str] = field(default_factory=list)
```

## Useful Commands
```bash
uv run pytest -xvs              # run tests, stop on first failure, verbose
uv run pytest --tb=short        # shorter tracebacks
uv run ruff check . --fix       # auto-fix lint issues
uv run mypy src/                # type-check source
uv run python -m my_project     # run as module
python -c "import my_project"   # quick import check
```
