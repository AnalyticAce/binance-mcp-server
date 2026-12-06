"""Tests for the futures account tools: get_api_trading_status."""

import asyncio
from unittest.mock import Mock

import pytest
from binance.exceptions import BinanceAPIException
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

from binance_mcp_server.core import client as core_client
from binance_mcp_server.server import mcp
from binance_mcp_server.toolsets.futures.account import get_api_trading_status

# Sample response from the Binance docs (GET /fapi/v1/apiTradingStatus).
SAMPLE = {
    "indicators": {
        "BTCUSDT": [
            {"isLocked": True, "plannedRecoverTime": 1545741270000, "indicator": "UFR", "value": 0.05, "triggerValue": 0.995},
            {"isLocked": True, "plannedRecoverTime": 1545741270000, "indicator": "IFER", "value": 0.99, "triggerValue": 0.99},
            {"isLocked": True, "plannedRecoverTime": 1545741270000, "indicator": "GCR", "value": 0.99, "triggerValue": 0.99},
            {"isLocked": True, "plannedRecoverTime": 1545741270000, "indicator": "DR", "value": 0.99, "triggerValue": 0.99},
        ]
    },
    "updateTime": 1545741270000,
}


def call(name, args):
    async def go():
        async with Client(mcp) as client:
            return await client.call_tool(name, args)
    return asyncio.run(go())


@pytest.fixture
def binance(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(core_client, "_client", mock)
    return mock


def test_get_api_trading_status_success(binance):
    binance.futures_api_trading_status.return_value = SAMPLE
    result = get_api_trading_status("BTCUSDT")
    assert result.updateTime == 1545741270000
    indicators = result.indicators["BTCUSDT"]
    assert [i.indicator for i in indicators] == ["UFR", "IFER", "GCR", "DR"]
    assert indicators[0].value == 0.05
    assert indicators[0].triggerValue == 0.995
    assert indicators[0].isLocked is True
    assert indicators[0].plannedRecoverTime == 1545741270000


def test_get_api_trading_status_request_mapping(binance):
    binance.futures_api_trading_status.return_value = SAMPLE
    get_api_trading_status("BTCUSDT")
    binance.futures_api_trading_status.assert_called_once_with(symbol="BTCUSDT")


def test_get_api_trading_status_without_symbol_sends_no_parameters(binance):
    binance.futures_api_trading_status.return_value = {"indicators": {"ACCOUNT": []}, "updateTime": 1545741270000}
    result = get_api_trading_status()
    assert result.indicators == {"ACCOUNT": []}
    binance.futures_api_trading_status.assert_called_once_with()


def test_symbol_is_normalized_to_upper_case(binance):
    binance.futures_api_trading_status.return_value = SAMPLE
    get_api_trading_status("btcusdt")
    binance.futures_api_trading_status.assert_called_once_with(symbol="BTCUSDT")


@pytest.mark.parametrize("args", [
    {"symbol": "BT"},
    {"symbol": "BTC USDT"},
    {"symbol": 123},
    {"symbol": "BTCUSDT", "recvWindow": 5000},
])
def test_schema_rejects_bad_arguments_before_binance(binance, args):
    result = call("futures_get_api_trading_status", args)
    assert result.is_error is True
    assert binance.method_calls == []


def test_binance_rejection_reaches_model_with_code(binance):
    text = '{"code": -1121, "msg": "Invalid symbol."}'
    binance.futures_api_trading_status.side_effect = BinanceAPIException(Mock(text=text), 400, text)
    with pytest.raises(ToolError, match=r"code -1121\): Invalid symbol\."):
        get_api_trading_status("BTCUSDT")


@pytest.mark.parametrize("bad", [
    {"updateTime": 1545741270000},
    {"indicators": {"BTCUSDT": [{"indicator": "UFR"}]}, "updateTime": 1545741270000},
    {"indicators": {"BTCUSDT": [{**SAMPLE["indicators"]["BTCUSDT"][0], "indicator": "XYZ"}]}, "updateTime": 1545741270000},
])
def test_malformed_response_is_masked_not_reported_as_invalid_input(binance, bad):
    binance.futures_api_trading_status.return_value = bad
    result = call("futures_get_api_trading_status", {"symbol": "BTCUSDT"})
    assert result.is_error is True
    text = result.content[0].text
    assert text.startswith("Error executing tool")
    assert "Invalid input" not in text
