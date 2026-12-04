# Development Guide

> 🎯 **For End Users**: If you just want to use the Binance MCP Server, install it from PyPI with `pip install binance-mcp-server` and follow the [Setup Guide](setup.md).

> 👨‍💻 **For Developers**: This guide is for contributors who want to modify the source code, add features, or contribute to the project.

This guide covers development, testing, and contribution workflows for the Binance MCP Server.

## Development Setup

### Prerequisites

- **Python 3.10+**
- **Git** - For version control
- **uv** (recommended) or pip for package management

### Local Development Setup

#### 1. Clone the Repository
```bash
git clone https://github.com/AnalyticAce/BinanceMCPServer.git
cd BinanceMCPServer
```

#### 2. Install Dependencies
```bash
# Using uv (recommended): creates .venv and installs from uv.lock
uv sync

# Using pip
python -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
pip install -e .
```

#### 3. Set Up Git Hooks
```bash
just setup   # or: scripts/setup.sh
```
This points git at `.githooks/` (pre-commit checks on commit, Conventional Commit check on the message),
installs pre-commit with uv and creates `.env` from `.env.example`. `just check` runs every check CI runs.

#### 4. Configure Environment
Use testnet keys while developing:
```bash
export BINANCE_API_KEY="your_testnet_key"
export BINANCE_API_SECRET="your_testnet_secret"
export BINANCE_TESTNET="true"
```
The same variables can go in a `.env` file in the project root; it is loaded at startup.

## Project Structure

See [Architecture](architecture.md#folder-structure) for the full layout. In short:

- `binance_mcp_server/core/`: settings, the shared Binance client, errors, types, validators, the tool
  registry and the generic endpoint tools.
- `binance_mcp_server/toolsets/<toolset>/`: typed tools, one module per resource.
- `binance_mcp_server/server.py`: `create_server(settings)` builds the MCP server from the registry.
- `scripts/tool_coverage.py`: regenerates `core/catalog.py` and `docs/tool-coverage.md`.

## How a Tool Works

A tool is one function decorated with `@tool(toolset, risk, title)` in its toolset package. Its
`Annotated` parameters are the input schema, its return model is the output schema, and its risk decides
annotations and whether it is registered at all. The full contract, with a worked example, is in
[Architecture: the tool contract](architecture.md#the-tool-contract).

### Shared building blocks (`core/`)

| Name | Where | Purpose |
|------|-------|---------|
| `tool`, `Risk` | `core/registry.py` | Register a typed tool |
| `get_client()` | `core/client.py` | The process-wide python-binance `Client` (honours `BINANCE_TESTNET`) |
| `InvalidInputError` | `core/errors.py` | `ValueError` subclass for caller input the model can correct |
| `binance_tool` | `core/errors.py` | Applied by `@tool`: rate limit, then converts failures into `ToolError` |
| `validate_symbol`, `validate_positive_number`, `validate_limit_parameter`, ... | `core/validation.py` | Validators; raise `InvalidInputError` |
| `Symbol`, `Coin`, `TimestampMs` | `core/types.py` | Shared input types (pattern + description) |
| `DecimalStr`, `UnixMs`, `OrderSideName`, `OrderTypeName`, `OrderStatus`, `TimeInForce`, `PositionSide` | `core/types.py` | Shared output types and enums |
| `to_decimal_str(x)` | `core/types.py` | Formats a number for Binance in plain notation (`1e-05` → `"0.00001"`) |

### Results

Tools return typed pydantic models. The MCP SDK publishes each tool's `output_schema` from the return type, validates every result against it, and sends it as `structured_content`. Amounts (prices, quantities, balances) are decimal strings, never floats.

### Errors

`binance_tool` decides what the model sees:

| Raised inside the tool | Client receives |
|------------------------|-----------------|
| `InvalidInputError` (validators) | `is_error=true`, `Invalid input: <message>` |
| `BinanceAPIException` | `is_error=true`, `Binance rejected the request (code <code>): <message>` |
| `BinanceRequestException` | `is_error=true`, `Binance request failed: <message>` |
| Rate limit exceeded | `is_error=true`, `Rate limit exceeded. Retry in a few seconds.` |
| Anything else (bugs, malformed Binance data, missing config) | Propagates; the SDK returns exactly `Error executing tool <name>` and logs the traceback |

The client sees each `ToolError` message after the SDK's prefix, e.g. `Error executing tool spot_create_order: Invalid input: price is required for LIMIT orders`.

All `ToolError` messages pass through `_sanitize_error_message`, which redacts key/secret-like strings.

Invalid arguments never reach the tool: the strict input schema rejects wrong types, enum values, out-of-range numbers and unknown argument names. The client gets `is_error=true` with the pydantic message, for example:

```
Error executing tool spot_create_order: 1 validation error for spot_create_orderArguments
side
  Input should be 'BUY' or 'SELL' ...
```

An unknown argument reports `Extra inputs are not permitted`.

## Development Workflow

### Testing

#### Running Tests
```bash
# Run all tests
uv run --with pytest pytest -q

# Run a specific test file
uv run --with pytest pytest -q tests/toolsets/spot/test_market.py

# Run with verbose output
uv run --with pytest pytest -v
```

Tests never call Binance: they replace `binance_mcp_server.core.client._client` with a mock.

#### Test Layers

**Tool unit tests** (`tests/toolsets/<toolset>/`): call the implementation directly, assert on the returned model, and use `pytest.raises(ToolError)` for failures.

**Registry tests** (`tests/test_registry.py`): toolset and risk gating, registry rules, the generic endpoint tools, and a check that `core/catalog.py` and `docs/tool-coverage.md` are up to date.

**MCP surface tests** (`tests/test_server.py`, `tests/test_error_handling.py`): use the in-memory client `mcp.Client(mcp)` to check schemas, annotations, structured output and `is_error` results exactly as an MCP client sees them.

### Adding New Tools

1. Pick the next `Build` row for your toolset in [Tool coverage](tool-coverage.md).
2. Write the tool in `binance_mcp_server/toolsets/<toolset>/<resource>.py` following
   [the tool contract](architecture.md#the-tool-contract). If the module is new, import it in the
   toolset's `__init__.py`.
3. Add tests in `tests/toolsets/<toolset>/test_<resource>.py`
   ([example](architecture.md#testing-a-tool)).
4. Run `python scripts/tool_coverage.py`: the method moves to `Covered` and leaves the generic tools.
5. Run the tests, and add the tool to [API Reference](api-reference.md).

### Running the Development Server

#### STDIO Mode (for MCP clients)
```bash
# From source
uv run python -m binance_mcp_server.cli

# Installed package
binance-mcp-server
```

#### HTTP Mode (for development)
```bash
# From source
uv run python -m binance_mcp_server.cli --transport streamable-http --port 8000

# Installed package
binance-mcp-server --transport streamable-http --port 8000
```

The streamable HTTP endpoint is served at `http://localhost:8000/mcp` (SSE: `/sse`). It speaks MCP JSON-RPC, so use an MCP client (for example the MCP Inspector, `npx @modelcontextprotocol/inspector`) rather than plain `curl`. The HTTP transports have no authentication; keep them bound to `localhost`.

## Debugging

### Logging Configuration

`python -m binance_mcp_server.server` accepts a log level:

```bash
uv run python -m binance_mcp_server.server --log-level DEBUG
```

Logs go to stderr, so they never mix with the STDIO protocol stream.

### Calling a Tool Without an MCP Client

```python
import asyncio
from mcp import Client
from binance_mcp_server import mcp

async def main():
    async with Client(mcp) as client:
        result = await client.call_tool("spot_get_ticker_price", {"symbol": "BTCUSDT"})
        print(result.is_error, result.structured_content or result.content)

asyncio.run(main())
```

### Common Debug Scenarios

#### API Connection Issues
```python
from binance_mcp_server.core.client import get_client

client = get_client()   # raises RuntimeError if credentials are missing; python-binance pings on creation
print(client.get_server_time())
```

#### Rate Limiting
```python
from binance_mcp_server.core.errors import binance_rate_limiter

print(f"Calls in window: {len(binance_rate_limiter.calls)} / {binance_rate_limiter.max_calls}")
```

#### Configuration Validation
```python
from binance_mcp_server.core.config import get_settings

settings = get_settings()
print(settings.toolsets, settings.allow_trading, settings.allow_funds)
print(f"Errors: {settings.errors()}")
print(f"Testnet: {config.testnet}")
```

## Contributing Guidelines

### Submitting Pull Requests

1. **Fork the repository** on GitHub
2. **Create a feature branch** from `main`
3. **Make your changes** following the development workflow
4. **Add tests** for new functionality
5. **Update documentation** as needed
6. **Run the full test suite** and ensure all tests pass
7. **Submit a pull request** with a clear description

### Code Review Process

1. **Tests** must pass
2. **Code review** by maintainers
3. **Documentation review** for completeness and accuracy
4. **Testing** on testnet environment
5. **Merge** after approval

### Issue Reporting

When reporting issues, include:

- **Environment details** (Python version, OS, package version)
- **Configuration** (testnet vs production, anonymized)
- **Steps to reproduce** the issue
- **Expected vs actual behavior**
- **Error messages** and stack traces
- **Minimal code example** demonstrating the issue

### Feature Requests

For new features:

- **Describe the use case** and business value
- **Provide examples** of how the feature would be used
- **Consider implementation complexity** and maintenance burden
- **Check existing issues** to avoid duplicates

## Release Process

### Version Management

The project uses semantic versioning (SemVer):

- **MAJOR**: Breaking changes (including changes to tool result shapes)
- **MINOR**: New features, backward compatible
- **PATCH**: Bug fixes, backward compatible

The server reports the installed package version (from `pyproject.toml`) to MCP clients; there is no second copy to update.

### Creating a Release

Releases are automated by `release-please` (`.github/workflows/release.yml`): it keeps a release PR open that
bumps `pyproject.toml` and updates `CHANGELOG.md` from Conventional Commits. Merging it tags the release,
creates the GitHub Release and publishes to PyPI via trusted publishing. Docs deploy on every push to `main`
that touches `docs/`.

### Testing Checklist

Before release:

- [ ] All tests pass locally and in CI
- [ ] Documentation builds successfully (`mkdocs build`)
- [ ] Manual testing on testnet
- [ ] Manual testing on production (read-only tools only)
- [ ] Security review of changes

## Troubleshooting Development Issues

### Common Development Problems

#### 1. Import Errors
```bash
# Reinstall the project into the environment
uv sync          # or: pip install -e .
```

#### 2. Test Failures
```bash
# Run with output and stop at the first failure
uv run --with pytest pytest -x -s

# Run one test
uv run --with pytest pytest tests/toolsets/spot/test_market.py::TestGetOrderBook::test_get_order_book_sorting -v
```

#### 3. A Test Reaches the Real Binance Client
Patch `binance_mcp_server.core.client._client` (every tool gets the client through `get_client()`), not a
name inside a tool module.

#### 4. Output Validation Errors
If a tool returns exactly `Error executing tool <name>` and the log shows a pydantic `ValidationError`, Binance returned data that doesn't match the result model (a new enum value, a missing field). Update the model in the toolset module.

### Development Tools

#### Useful Scripts
```bash
just setup        # one-time: deps, git hooks, .env
just check        # every lint/security hook + tests
just test -x      # tests (args pass through to pytest)
just repo-setup   # GitHub merge settings, branch protection, pypi environment (admin)
```

#### IDE Configuration

**VS Code** - Recommended extensions:
- Python
- Pylance
- Even Better TOML

**PyCharm** - Recommended settings:
- Set pytest as the test runner
- Point the interpreter at `.venv`

This development guide provides everything needed to contribute effectively to the Binance MCP Server project.
