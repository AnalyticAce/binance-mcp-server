"""End-to-end checks of the MCP surface: schemas, annotations, structured output, errors."""

import asyncio
from unittest.mock import Mock, patch

import pytest
from binance.exceptions import BinanceAPIException
from mcp import Client

from binance_mcp_server.server import mcp


def run(coro):
    return asyncio.run(coro)


async def list_tools():
    async with Client(mcp) as client:
        return {t.name: t for t in (await client.list_tools()).tools}


async def call(name, args):
    async with Client(mcp) as client:
        return await client.call_tool(name, args)


def test_tools_are_annotated_and_have_output_schemas():
    tools = run(list_tools())
    for name, tool in tools.items():
        assert tool.title, name
        assert tool.output_schema and tool.output_schema["type"] == "object", name
        if name == "spot_create_order" or name.endswith("_execute"):
            assert tool.annotations.destructive_hint is True, name
            assert tool.annotations.read_only_hint is False, name
            assert tool.annotations.idempotent_hint is False, name
        else:
            assert tool.annotations.read_only_hint is True, name


def test_create_order_input_schema():
    schema = run(list_tools())["spot_create_order"].input_schema
    props = schema["properties"]
    assert props["side"]["enum"] == ["BUY", "SELL"]
    assert "MARKET" in props["order_type"]["enum"]
    assert props["quantity"]["exclusiveMinimum"] == 0
    assert props["symbol"]["pattern"]
    assert set(schema["required"]) == {"symbol", "side", "order_type", "quantity"}


@pytest.mark.parametrize("args", [
    {"symbol": "BTCUSDT", "side": "HOLD", "order_type": "MARKET", "quantity": 1},
    {"symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET", "quantity": 0},
    {"symbol": "BTC/USDT", "side": "BUY", "order_type": "MARKET", "quantity": 1},
])
def test_invalid_arguments_rejected_before_binance(args):
    with patch("binance_mcp_server.toolsets.spot.trading.get_client") as get_client:
        result = run(call("spot_create_order", args))
    assert result.is_error is True
    get_client.assert_not_called()


@patch("binance_mcp_server.toolsets.spot.market.get_client")
def test_success_returns_structured_content(get_client):
    get_client.return_value.get_symbol_ticker.return_value = {"symbol": "BTCUSDT", "price": "65000.10"}
    result = run(call("spot_get_ticker_price", {"symbol": "btcusdt"}))
    assert result.is_error is False
    assert result.structured_content == {"symbol": "BTCUSDT", "price": "65000.10"}


@patch("binance_mcp_server.toolsets.spot.trading.get_client")
def test_binance_rejection_is_a_tool_error_the_model_can_read(get_client):
    response = Mock(text='{"code": -2010, "msg": "Account has insufficient balance."}')
    get_client.return_value.create_order.side_effect = BinanceAPIException(response, 400, response.text)

    result = run(call("spot_create_order", {"symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET", "quantity": 1}))

    assert result.is_error is True
    assert result.structured_content is None
    text = result.content[0].text
    assert "-2010" in text and "insufficient balance" in text


@patch("binance_mcp_server.toolsets.spot.account.get_client")
def test_unexpected_exception_is_masked(get_client):
    get_client.return_value.get_account.side_effect = RuntimeError("internal detail /secret/path")
    result = run(call("spot_get_balance", {}))
    assert result.is_error is True
    assert "internal detail" not in result.content[0].text
