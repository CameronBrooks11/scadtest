# scadtest task runner

set dotenv-load := false

# Show available recipes
default:
    @just --list

# Install dependencies and set up the environment
setup:
    uv sync

# Format code (mutates the working tree)
fmt:
    uv run ruff format .
    uv run ruff check --fix .

# Verify formatting (non-mutating)
fmt-check:
    uv run ruff format --check .

# Lint
lint:
    uv run ruff check .

# Type-check
typecheck:
    uv run pyright

# Format-check, lint and type-check (CI-equivalent)
check: fmt-check lint typecheck

# Run the tests; SCADTEST_BINARIES lists the OpenSCAD binaries for the end-to-end tests
test *ARGS:
    uv run pytest {{ ARGS }}

# Remove build artifacts
clean:
    rm -rf .venv dist .pytest_cache .ruff_cache .pyright
