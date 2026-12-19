"""Tests for wallet_get_dust_log (GET /sapi/v1/asset/dribblet)."""

import asyncio
from unittest.mock import Mock

import pytest
from binance.exceptions import BinanceAPIException
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

from binance_mcp_server.core import client as core_client
from binance_mcp_server.server import mcp
from binance_mcp_server.toolsets.wallet.dust import get_dust_log

# Sample response from Binance's DustLog documentation.
DUST_LOG = {
    "total": 8,
    "userAssetDribblets": [
        {
            "operateTime": 1615985535000,
            "totalTransferedAmount": "0.00132256",
            "totalServiceChargeAmount": "0.00002699",
            "transId": 45178372831,
            "userAssetDribbletDetails": [
                {
                    "transId": 4359321,
                    "serviceChargeAmount": "0.000009",
                    "amount": "0.0009",
                    "operateTime": 1615985535000,
                    "transferedAmount": "0.000441",
                    "fromAsset": "USDT",
                    "targetAsset": "BNB",
                },
                {
                    "transId": 4359321,
                    "serviceChargeAmount": "0.00001799",
                    "amount": "0.0009",
                    "operateTime": 1615985535000,
                    "transferedAmount": "0.00088156",
                    "fromAsset": "ETH",
                    "targetAsset": "BNB",
                },
            ],
        },
        {
            "operateTime": 1616203180000,
            "totalTransferedAmount": "0.00058795",
            "totalServiceChargeAmount": "0.000012",
            "transId": 4357015,
            "userAssetDribbletDetails": [
                {
                    "transId": 4357015,
                    "serviceChargeAmount": "0.00001",
                    "amount": "0.001",
                    "operateTime": 1616203180000,
                    "transferedAmount": "0.00049",
                    "fromAsset": "USDT",
                },
            ],
        },
    ],
}


@pytest.fixture
def binance(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(core_client, "_client", mock)
    return mock


def call(args):
    async def go():
        async with Client(mcp) as client:
            return await client.call_tool("wallet_get_dust_log", args)
    return asyncio.run(go())


def error_text(result):
    assert result.is_error is True
    assert result.structured_content is None
    return result.content[0].text


def api_error(code, msg):
    text = f'{{"code": {code}, "msg": "{msg}"}}'
    return BinanceAPIException(Mock(text=text), 400, text)


def test_returns_dust_log(binance):
    binance.get_dust_log.return_value = DUST_LOG
    log = get_dust_log()
    assert log.total == 8
    assert len(log.userAssetDribblets) == 2
    first = log.userAssetDribblets[0]
    assert first.transId == 45178372831
    assert first.totalTransferedAmount == "0.00132256"
    assert first.userAssetDribbletDetails[1].fromAsset == "ETH"
    assert first.userAssetDribbletDetails[1].targetAsset == "BNB"
    assert log.userAssetDribblets[1].userAssetDribbletDetails[0].targetAsset is None
    binance.get_dust_log.assert_called_once_with()


def test_structured_output_over_mcp(binance):
    binance.get_dust_log.return_value = DUST_LOG
    result = call({})
    assert result.is_error is False
    assert result.structured_content["userAssetDribblets"][0]["transId"] == 45178372831


def test_maps_time_range_to_binance_names(binance):
    binance.get_dust_log.return_value = DUST_LOG
    call({"start_time": 1615000000000, "end_time": 1617000000000})
    binance.get_dust_log.assert_called_once_with(startTime=1615000000000, endTime=1617000000000)


def test_sends_only_the_bound_that_was_given(binance):
    binance.get_dust_log.return_value = DUST_LOG
    get_dust_log(start_time=1615000000000)
    binance.get_dust_log.assert_called_once_with(startTime=1615000000000)


@pytest.mark.parametrize("args", [
    {"start_time": -1},
    {"end_time": "yesterday"},
    {"account_type": "MARGIN"},
])
def test_schema_rejects_bad_arguments(binance, args):
    assert call(args).is_error is True
    binance.get_dust_log.assert_not_called()


def test_rejects_end_before_start(binance):
    text = error_text(call({"start_time": 2000, "end_time": 1000}))
    assert "Invalid input: end_time must be greater than or equal to start_time" in text
    binance.get_dust_log.assert_not_called()


def test_rejects_end_before_start_on_direct_call(binance):
    with pytest.raises(ToolError, match="Invalid input"):
        get_dust_log(start_time=2000, end_time=1000)
    binance.get_dust_log.assert_not_called()


def test_binance_rejection_reaches_model(binance):
    binance.get_dust_log.side_effect = api_error(-1021, "Timestamp for this request is outside of the recvWindow.")
    text = error_text(call({}))
    assert "code -1021" in text and "recvWindow" in text


@pytest.mark.parametrize("bad", [
    {"userAssetDribblets": []},                                            # missing total
    {"total": 1, "userAssetDribblets": [{"transId": 1}]},                  # missing dribblet fields
    {**DUST_LOG, "userAssetDribblets": [{**DUST_LOG["userAssetDribblets"][1], "totalTransferedAmount": 0.1}]},
])
def test_malformed_response_is_masked(binance, bad):
    binance.get_dust_log.return_value = bad
    text = error_text(call({}))
    assert text == "Error executing tool wallet_get_dust_log"


@pytest.mark.parametrize("empty", [{"total": 0, "userAssetDribblets": []}, {"total": 0}])
def test_empty_log_is_not_an_error(binance, empty):
    binance.get_dust_log.return_value = empty
    result = call({})
    assert result.is_error is False
    assert result.structured_content == {"total": 0, "userAssetDribblets": []}
