"""Tool registry: one decorator declares a tool; settings decide whether it is exposed.

A typed tool is a single function:

    @tool("spot", Risk.READ, "Ticker Price")
    def get_ticker_price(symbol: Symbol) -> TickerPrice:
        \"\"\"Description shown to the model.\"\"\"

- MCP name: ``<toolset>_<function name>`` (``spot_get_ticker_price``).
- Input schema: the ``Annotated`` parameters. Output schema: the return model.
- Annotations and gating: from ``risk``.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Callable

from mcp.server.mcpserver.tools import Tool
from mcp.types import ToolAnnotations
from pydantic import ConfigDict

from binance_mcp_server.core.config import TOOLSETS, Settings
from binance_mcp_server.core.errors import binance_tool


class Risk(str, Enum):
    READ = "read"      # no side effects
    CONFIG = "config"  # changes account settings (leverage, margin type, ...)
    TRADE = "trade"    # places, modifies or cancels orders
    FUNDS = "funds"    # moves or locks money (withdraw, transfer, borrow, stake)


ANNOTATIONS = {
    Risk.READ: ToolAnnotations(read_only_hint=True, open_world_hint=True),
    Risk.CONFIG: ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=True),
    Risk.TRADE: ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True),
    Risk.FUNDS: ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True),
}


def allowed(risk: Risk, settings: Settings) -> bool:
    if risk is Risk.READ:
        return True
    if risk is Risk.FUNDS:
        return settings.allow_funds
    return settings.allow_trading


@dataclass(frozen=True)
class ToolSpec:
    name: str
    toolset: str
    risk: Risk
    title: str
    fn: Callable


REGISTRY: dict[str, ToolSpec] = {}


def tool(toolset: str, risk: Risk, title: str):
    """Register a typed tool. Returns the function wrapped with ``binance_tool``."""
    if toolset not in TOOLSETS:
        raise ValueError(f"Unknown toolset {toolset!r}")

    def register(fn):
        wrapped = binance_tool(fn)
        name = f"{toolset}_{fn.__name__}"
        if name in REGISTRY:
            raise ValueError(f"Duplicate tool {name}")
        REGISTRY[name] = ToolSpec(name, toolset, risk, title, wrapped)
        return wrapped
    return register


def strict_tool(fn, **kwargs) -> Tool:
    """Build a Tool whose arguments reject unknown keys (additionalProperties: false).

    The SDK's generated argument model ignores extra keys, which silently drops
    misspelled or unsupported arguments. Tool.parameters and fn_metadata.arg_model
    are read on every list/call, so swapping in a strict subclass is enough.
    """
    t = Tool.from_function(fn, **kwargs)
    base = t.fn_metadata.arg_model
    strict = type(base.__name__, (base,), {"model_config": ConfigDict(**base.model_config, extra="forbid")})
    t.fn_metadata.arg_model = strict
    t.parameters = strict.model_json_schema(by_alias=True)
    return t


def build_tools(settings: Settings) -> list[Tool]:
    """Every tool the settings allow: typed tools first, then generic endpoint tools."""
    import binance_mcp_server.toolsets  # noqa: F401  (registers typed tools)
    from binance_mcp_server.core.generic import generic_tools

    typed = [
        strict_tool(s.fn, name=s.name, title=s.title, annotations=ANNOTATIONS[s.risk])
        for s in REGISTRY.values()
        if s.toolset in settings.toolsets and allowed(s.risk, settings)
    ]
    return typed + generic_tools(settings)
