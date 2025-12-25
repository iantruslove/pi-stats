# pi-stats justfile
# Run `just` to see available commands

# Default recipe: show available commands
default:
    @just --list

# Install dependencies
install:
    uv sync

# Install with dev dependencies
install-dev:
    uv sync --group dev

# Run all linting and type checking
check: lint typecheck

# Run ruff linter
lint:
    uv run ruff check .

# Run ruff linter with auto-fix
lint-fix:
    uv run ruff check --fix .

# Run ruff formatter
format:
    uv run ruff format .

# Check formatting without making changes
format-check:
    uv run ruff format --check .

# Run mypy type checker
typecheck:
    uv run mypy pi_stats tests

# Run all tests
test:
    uv run pytest

# Run tests with coverage
test-cov:
    uv run pytest --cov=pi_stats --cov-report=term-missing

# Run tests in watch mode (requires pytest-watch)
test-watch:
    uv run pytest-watch

# Install pre-commit hooks
hooks-install:
    uv run pre-commit install

# Run pre-commit on all files
hooks-run:
    uv run pre-commit run --all-files

# Run weather script (dry-run)
weather-dry:
    uv run pi-stats-weather --dry-run

# Run weather script
weather:
    uv run pi-stats-weather

# Run USGS script (dry-run)
usgs-dry:
    uv run pi-stats-usgs --dry-run

# Run USGS script
usgs:
    uv run pi-stats-usgs

# Run CPU temp script (dry-run)
cpu-temp-dry:
    uv run pi-stats-cpu-temp --dry-run

# Run CPU temp script
cpu-temp:
    uv run pi-stats-cpu-temp

# Clean build artifacts
clean:
    rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov dist build *.egg-info
    find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

# Build the package
build:
    uv build
