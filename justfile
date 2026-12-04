set dotenv-load := true

default:
    @just --list

# One-time local setup (deps, hooks, .env)
setup:
    scripts/setup.sh

# Apply GitHub repo settings and branch protection (needs gh + admin)
repo-setup:
    scripts/repo-setup.sh

# Lint, secret-scan and test everything CI checks
check: && test
    scripts/check.sh

# Run the test suite
test *args:
    uv run --with pytest pytest -q {{args}}

# Run the MCP server (stdio)
run *args:
    uv run binance-mcp-server {{args}}

# Build the sdist and wheel
build:
    uv build

# Serve the docs locally
docs:
    uvx --with mkdocs-material --with pillow --with cairosvg mkdocs serve
