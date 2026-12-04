"""The baseline contract: toolset/risk gating, registry rules, generic endpoint tools, catalog freshness."""

import asyncio
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from mcp import Client

from binance_mcp_server.core import client as core_client
from binance_mcp_server.core.catalog import CATALOG
from binance_mcp_server.core.config import TOOLSETS, Settings, _toolsets
from binance_mcp_server.core.registry import REGISTRY, Risk, tool
from binance_mcp_server.server import create_server

ROOT = Path(__file__).resolve().parent.parent
ALL = frozenset(TOOLSETS)


def tools(settings):
    async def go():
        async with Client(create_server(settings)) as c:
            return {t.name: t for t in (await c.list_tools()).tools}
    return asyncio.run(go())


def call(settings, name, args):
    async def go():
        async with Client(create_server(settings)) as c:
            return await c.call_tool(name, args)
    return asyncio.run(go())


# --- gating -----------------------------------------------------------------------------


def test_default_settings_expose_no_write_tools():
    listed = tools(Settings())
    assert "spot_create_order" not in listed
    assert not [n for n in listed if n.endswith("_execute")]
    assert all(t.annotations.read_only_hint for t in listed.values())


def test_default_toolsets_are_spot_futures_wallet():
    prefixes = {n.split("_get_")[0] for n in tools(Settings()) if "_get_" in n}
    assert prefixes == {"spot", "futures", "wallet"}


def test_trading_flag_exposes_orders_but_not_funds():
    listed = tools(Settings(toolsets=ALL, allow_trading=True))
    assert "spot_create_order" in listed
    endpoints = " ".join(t.description for n, t in listed.items() if n.endswith("_execute"))
    assert "futures_create_order" in endpoints
    assert "withdraw " not in endpoints and "universal_transfer" not in endpoints


def test_funds_flag_exposes_funds_endpoints():
    listed = tools(Settings(toolsets=frozenset({"wallet"}), allow_funds=True))
    assert "- withdraw (" in listed["wallet_execute"].description


def test_toolset_filter():
    listed = tools(Settings(toolsets=frozenset({"margin"})))
    assert set(listed) == {"margin_query", "describe_endpoint"}


@pytest.mark.parametrize("raw,expected", [
    (None, {"spot", "futures", "wallet"}),
    ("all", set(TOOLSETS)),
    (" Spot , margin ", {"spot", "margin"}),
])
def test_toolsets_env_parsing(raw, expected):
    assert _toolsets(raw) == expected


def test_unknown_toolset_fails_loudly():
    with pytest.raises(ValueError, match="Unknown BINANCE_TOOLSETS"):
        _toolsets("spot,nft")


# --- registry rules ---------------------------------------------------------------------


def test_tool_names_are_toolset_prefixed():
    assert REGISTRY and all(name == f"{s.toolset}_{s.fn.__wrapped__.__name__}" for name, s in REGISTRY.items())


def test_unknown_toolset_is_rejected():
    with pytest.raises(ValueError, match="Unknown toolset"):
        tool("nft", Risk.READ, "x")


def test_duplicate_tool_is_rejected():
    def get_ticker_price():
        """Duplicate."""
    with pytest.raises(ValueError, match="Duplicate tool spot_get_ticker_price"):
        tool("spot", Risk.READ, "x")(get_ticker_price)


# --- generic endpoint tools -------------------------------------------------------------


def test_query_tool_calls_the_library_method(monkeypatch):
    mock = Mock()
    mock.get_klines.return_value = [[1, "2"]]
    monkeypatch.setattr(core_client, "_client", mock)
    result = call(Settings(), "spot_query", {"method": "get_klines", "params": {"symbol": "BTCUSDT", "interval": "1h"}})
    assert result.is_error is False
    assert result.structured_content == {"method": "get_klines", "result": [[1, "2"]]}
    mock.get_klines.assert_called_once_with(symbol="BTCUSDT", interval="1h")


def test_query_tool_rejects_write_endpoints(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(core_client, "_client", mock)
    result = call(Settings(allow_trading=True), "spot_query", {"method": "cancel_order", "params": {}})
    assert result.is_error is True
    assert mock.method_calls == []


def test_typed_endpoints_are_not_in_the_generic_tools():
    typed = {"get_symbol_ticker", "create_order", "get_all_orders", "futures_account", "get_deposit_address"}
    assert not typed & {e.method for e in CATALOG}


def test_describe_endpoint_returns_library_docs():
    result = call(Settings(), "describe_endpoint", {"method": "get_klines"})
    assert result.structured_content["http"] == "GET /api/v3/klines"
    assert ":param symbol:" in result.structured_content["documentation"]


def test_describe_endpoint_rejects_disabled_endpoint():
    result = call(Settings(), "describe_endpoint", {"method": "withdraw"})  # wallet funds: not enabled
    assert result.is_error is True and "Unknown or disabled endpoint" in result.content[0].text


def test_catalog_risks_and_toolsets_are_valid():
    assert {e.risk for e in CATALOG} <= {r.value for r in Risk}
    assert {e.toolset for e in CATALOG} <= set(TOOLSETS)


def test_catalog_and_coverage_doc_are_up_to_date():
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "tool_coverage.py"), "--check"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr + result.stdout
