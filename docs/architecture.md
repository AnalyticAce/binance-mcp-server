# Architecture

The Binance MCP Server is a typed layer between MCP clients and the Binance REST API, built on the
official MCP Python SDK (`mcp.server.MCPServer`) and `python-binance`. It is designed to grow to every
relevant python-binance endpoint (~580, see [Tool coverage](tool-coverage.md)) without any shared file
growing with it, so that tools can be built in parallel by independent contributors or agents.

## Layers

```mermaid
graph TB
    A[MCP client] --> B[server.py<br/>create_server settings]
    B --> C[core/registry.py<br/>build_tools: filter by toolset + risk]
    C --> D[toolsets/&lt;toolset&gt;/*.py<br/>typed tools]
    C --> E[core/generic.py<br/>&lt;toolset&gt;_query / _execute / describe_endpoint]
    E --> F[core/catalog.py<br/>generated endpoint list]
    D --> G[core/errors.py binance_tool<br/>rate limit + error mapping]
    E --> G
    G --> H[core/client.py get_client<br/>one cached python-binance Client]
    H --> I[Binance REST API]
```

| Layer | Files | Changes when |
|---|---|---|
| **Server** | `server.py`, `cli.py` | Startup or transport behaviour changes. Never when a tool is added. |
| **Core** | `core/*.py` | Rarely, and only by its owner. Frozen contract for tool authors. |
| **Toolsets** | `toolsets/<toolset>/` | A tool is added or changed. This is where all tool work happens. |
| **Generated** | `core/catalog.py`, `docs/tool-coverage.md` | After every merge, by running `scripts/tool_coverage.py`. Never edited by hand. |

## Folder structure

```
binance_mcp_server/
  server.py              create_server(settings) -> MCPServer; module-level `mcp`; argparse main()
  cli.py                 `binance-mcp-server` command (Typer)
  security.py            credential checks, audit log helpers
  core/
    config.py            Settings (env), TOOLSETS, get_settings()
    client.py            get_client(): the process-wide python-binance Client
    errors.py            binance_tool, InvalidInputError, rate limiter, secret redaction
    types.py             cross-toolset types: Symbol, Coin, TimestampMs, DecimalStr, UnixMs, order enums
    validation.py        validate_symbol, validate_positive_number, ...
    registry.py          @tool, Risk, ANNOTATIONS, strict_tool, build_tools()
    generic.py           generic endpoint tools built from the catalog
    catalog.py           GENERATED
  toolsets/
    __init__.py          imports every toolset package (registers its tools)
    <toolset>/
      __init__.py        imports the toolset's modules
      models.py          (optional) models shared by several modules of this toolset
      <resource>.py      typed tools for one resource: market.py, trading.py, account.py, ...
scripts/tool_coverage.py classifies every Client method; writes the catalog and the coverage doc
tests/
  conftest.py            exposes all toolsets and write tools to the module-level server
  test_registry.py       gating, registry rules, generic tools, catalog freshness
  test_server.py         MCP surface: schemas, annotations, structured output
  test_error_handling.py error classification, masking, order rules
  toolsets/<toolset>/    tests for that toolset's typed tools
```

## Toolsets

A toolset is one Binance product area. Every tool belongs to exactly one, and its name is the tool's
prefix. Users choose which toolsets load with `BINANCE_TOOLSETS` (default `spot,futures,wallet`; `all` for
everything).

| Toolset | Covers (domains in the coverage doc) |
|---|---|
| `spot` | Spot market data, spot trading, spot account, general |
| `futures` | USDⓈ-M futures |
| `futures_coin` | COIN-M futures |
| `margin` | Cross and isolated margin |
| `wallet` | Wallet, convert, dust & small liability, fiat, Pay/C2C, travel rule |
| `earn` | Simple Earn, staking, Auto-Invest, Dual Investment |
| `loans` | Crypto loans (flexible, VIP, futures loans) |
| `options` | European options |
| `portfolio_margin` | Portfolio Margin (`papi`) |
| `sub_accounts` | Sub-accounts and managed sub-accounts |
| `algo` | TWAP / VP algo orders |
| `mining` | Mining pool |
| `other` | Gift card, copy trading |

The mapping lives in `scripts/tool_coverage.py` (`TOOLSET`) and the names in `core/config.py` (`TOOLSETS`);
the script refuses to run if they disagree.

## Safety model

Every tool and endpoint has a **risk**. Settings decide which risks are registered at all; a tool that is
not allowed is never listed, so the model can neither see nor call it.

| Risk | Meaning | Registered when | MCP annotations |
|---|---|---|---|
| `read` | No side effects | Always | `read_only_hint` |
| `config` | Changes account settings (leverage, margin type, position mode) | `BINANCE_ALLOW_TRADING=true` | not destructive, idempotent |
| `trade` | Places, modifies or cancels orders | `BINANCE_ALLOW_TRADING=true` | destructive, not idempotent |
| `funds` | Moves or locks money (withdraw, transfer, borrow, subscribe, stake) | `BINANCE_ALLOW_FUNDS=true` | destructive, not idempotent |

With default settings the server is read-only. The server instructions tell the model which write access
is enabled and to confirm with the user before any write.

## Two tiers of tools

**Typed tools** (`toolsets/`): hand-written, with precise input schemas, validation and typed output
models. These are what LLMs use best, so the common actions get one.

**Generic endpoint tools** (`core/generic.py`): every catalogued endpoint without a typed tool is still
callable. Per enabled toolset:

- `<toolset>_query(method, params)`: read endpoints; read-only annotation.
- `<toolset>_execute(method, params)`: write endpoints whose risk the settings allow; destructive annotation.
- `describe_endpoint(method)`: one tool for all of them; returns the endpoint's HTTP path, risk and
  python-binance documentation (parameters and a link to Binance's docs).

`method` is an enum of python-binance method names, listed with their endpoints in the tool description;
`params` uses Binance's own parameter names. Responses are returned unmodified as `{"method", "result"}`.

**Promotion is automatic.** The catalog contains every relevant method that no typed tool calls. When a
typed tool calls `get_client().<method>(...)`, rerunning the script removes `<method>` from the catalog,
and with it from the generic tools. The test suite fails while the catalog is stale.

## The tool contract

This is everything a tool author needs. A tool is **one decorated function in its toolset's package**.
No other file is edited (apart from the package `__init__.py` when a new module is added).

```python
# binance_mcp_server/toolsets/spot/market.py
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field

from binance_mcp_server.core.client import get_client
from binance_mcp_server.core.registry import Risk, tool
from binance_mcp_server.core.types import DecimalStr, Symbol, UnixMs
from binance_mcp_server.core.validation import validate_symbol


class AvgPrice(BaseModel):
    mins: int = Field(description="Averaging window in minutes.")
    price: DecimalStr = Field(description="Average price over the window, in the quote asset.")
    closeTime: UnixMs = Field(description="End of the averaging window, Unix ms.")


@tool("spot", Risk.READ, "Average Price")
def get_avg_price(symbol: Symbol) -> AvgPrice:
    """Get the current average price for a trading pair (Binance's 5-minute average)."""
    return AvgPrice.model_validate(get_client().get_avg_price(symbol=validate_symbol(symbol)))
```

Rules:

1. **Registration.** `@tool(toolset, risk, title)`. The MCP name is `<toolset>_<function name>`
   (`spot_get_avg_price`); duplicates and unknown toolsets fail at import.
2. **Naming.** Name the function after the action as Binance/python-binance phrases it (`get_open_orders`,
   `cancel_order`, `change_leverage`), without the toolset prefix: `futures_` is added by the registry.
3. **Risk.** Take it from the Risk column of [Tool coverage](tool-coverage.md). It sets annotations and
   gating; never set annotations yourself.
4. **Input schema.** Parameters are `Annotated[type, Field(description=..., constraints)]`, or a shared
   type from `core/types.py`. Use `Literal[...]` for enums, `ge`/`gt`/`le` for ranges, `pattern` for
   strings. Unknown arguments are rejected automatically. Parameter names are snake_case; map them to
   Binance's camelCase in the body.
5. **Output.** Return a pydantic model with a `description` on every field. Keep **Binance's field names**
   (camelCase) so `Model.model_validate(response)` needs no mapping. Amounts are `DecimalStr` (never
   floats), timestamps `UnixMs`, fixed value sets `Literal`. If the response is a list, wrap it:
   `class Orders(BaseModel): orders: list[Order]`.
6. **Binance access** only through `get_client()`. Numbers sent to Binance go through `to_decimal_str`.
7. **Errors.** Don't catch exceptions. Raise `InvalidInputError` for input the model can fix (e.g. a
   conditionally required argument); `binance_tool` (applied by `@tool`) turns it and Binance rejections
   into `ToolError`, and masks everything else.
8. **Shared models.** Models used by several modules of one toolset go in `toolsets/<toolset>/models.py`.
   Only types used by several toolsets go in `core/types.py`, through the core owner.
9. **One module per resource**, not per tool: `trading.py` holds create/get/cancel/replace order tools.
10. **Tests** in `tests/toolsets/<toolset>/test_<resource>.py` (see below).

### Testing a tool

Every tool reaches Binance through `core.client.get_client()`, which returns `core.client._client` once it
exists. Tests swap that one attribute:

```python
# tests/toolsets/spot/test_market.py
from unittest.mock import Mock

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from binance_mcp_server.core import client as core_client
from binance_mcp_server.toolsets.spot.market import get_avg_price


@pytest.fixture
def binance(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(core_client, "_client", mock)
    return mock


def test_get_avg_price(binance):
    binance.get_avg_price.return_value = {"mins": 5, "price": "9.35751834", "closeTime": 1694061154503}
    assert get_avg_price("btcusdt").price == "9.35751834"
    binance.get_avg_price.assert_called_once_with(symbol="BTCUSDT")


def test_get_avg_price_rejects_bad_symbol(binance):
    with pytest.raises(ToolError, match="Invalid input"):
        get_avg_price("B")
    binance.get_avg_price.assert_not_called()
```

`tests/test_server.py` checks every registered tool's title, output schema and annotations automatically,
so a new tool needs no change there.

### Definition of done

1. The tool follows the contract above and its tests pass (`uv run --with pytest pytest -q`).
2. `python scripts/tool_coverage.py` was run: the method shows as `Covered` and has left `core/catalog.py`.
3. The tool is listed in [API Reference](api-reference.md).

## Working in parallel

- **Ownership by directory.** One contributor (or agent) per toolset owns
  `binance_mcp_server/toolsets/<toolset>/` and `tests/toolsets/<toolset>/`. Nothing else is touched.
- **Core is frozen.** A change to `core/` (e.g. a new cross-toolset type) is a separate change by the core
  owner, merged before the tools that need it.
- **Generated files are never merged by hand.** On conflict in `core/catalog.py` or
  `docs/tool-coverage.md`, take either side and rerun `python scripts/tool_coverage.py`.
- **Work order.** A toolset's backlog is its section of [Tool coverage](tool-coverage.md): the `Build`
  rows, in phase order. See the [Implementation plan](implementation-plan.md).
- **A new toolset package** needs one line in `toolsets/__init__.py`; that line belongs to the toolset's
  owner and is the only shared-file edit.

## Request flow

1. The MCP client sends `tools/call` over STDIO, streamable HTTP or SSE.
2. `MCPServer` validates arguments against the tool's strict input schema; invalid or unknown arguments
   are rejected before any code runs.
3. `binance_tool` checks the rate limiter.
4. The tool validates further, calls python-binance through `get_client()`, and builds its result model.
5. `MCPServer` validates the result against the output schema and returns it as `structured_content`.

## Error handling

| Source | Raised as | Client receives |
|--------|-----------|-----------------|
| Invalid arguments (schema) | rejected by MCPServer | `is_error=true`, `... validation error for <name>Arguments ...` (unknown argument: `Extra inputs are not permitted`) |
| Validator (`InvalidInputError`) | `ToolError` | `is_error=true`, `Invalid input: ...` |
| Binance rejection (`BinanceAPIException`) | `ToolError` | `is_error=true`, `Binance rejected the request (code N): ...` |
| Network failure (`BinanceRequestException`) | `ToolError` | `is_error=true`, `Binance request failed: ...` |
| Rate limit exceeded | `ToolError` | `is_error=true`, `Rate limit exceeded. ...` |
| Anything else (bug, malformed Binance data, missing config) | propagates | `is_error=true`, exactly `Error executing tool <name>`; traceback logged on the server |

`ToolError` messages pass through `_sanitize_error_message`, which redacts key/secret-like strings.

## Configuration

| Variable | Default | Effect |
|---|---|---|
| `BINANCE_API_KEY`, `BINANCE_API_SECRET` | — | Required for any call |
| `BINANCE_TESTNET` | `false` | Spot and futures calls go to Binance testnets. `/sapi` endpoints (wallet, earn, margin, ...) have no testnet and always reach production. |
| `BINANCE_TOOLSETS` | `spot,futures,wallet` | Comma-separated toolsets, or `all`. Unknown names fail at startup. |
| `BINANCE_ALLOW_TRADING` | `false` | Register `config` and `trade` tools/endpoints |
| `BINANCE_ALLOW_FUNDS` | `false` | Register `funds` tools/endpoints |

The CLI has matching options: `--toolsets`, `--allow-trading`, `--allow-funds`. Settings are read once
(`get_settings()`); the server is built from them by `create_server(settings)`.

## Performance

- One `Client` per process (`core/client.py`), created on first use; python-binance pings once at
  construction. Tool calls make exactly the requests they need.
- Sync tools run on worker threads and share the client's `requests.Session`.
- Rate limiting is an in-process sliding window of 1200 tool calls per 60 s; it counts calls, not Binance
  request weight, and fails fast instead of queueing.
- Some responses are large (`spot_get_available_assets`, `spot_get_fee_info` without a symbol, deep order
  books, generic endpoints returning full lists).

## Security

- Credentials come from the environment, a `.env` file or CLI options; never from source.
- Writes are off by default and gated per risk; write tools carry destructive annotations so clients can
  ask the user first.
- Strict schemas, validators and `to_decimal_str` control what reaches Binance.
- `security.py` holds credential checks used by `server.main()`; its middleware and audit helpers are not
  applied to tool calls.
