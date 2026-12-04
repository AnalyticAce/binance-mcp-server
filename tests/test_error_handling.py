"""
Error and security handling, at two levels:

- ``core.errors.binance_tool``: how failures are classified and sanitized.
- The MCP surface (in-memory client): schema rejection, is_error results,
  masking of unexpected failures, and what reaches Binance.

"""

import asyncio
from unittest.mock import Mock, patch

import pytest
from binance.exceptions import BinanceAPIException, BinanceRequestException
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

from binance_mcp_server.core import client as core_client
from binance_mcp_server.core import config as core_config
from binance_mcp_server.core import errors
from binance_mcp_server.core.errors import InvalidInputError, binance_tool
from binance_mcp_server.server import mcp

SECRET = "Zx9" * 22  # 66 alphanumeric chars, shaped like a Binance API secret
MARKET_BUY = {"symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET", "quantity": 1}


def api_error(code, msg):
    text = f'{{"code": {code}, "msg": "{msg}"}}'
    return BinanceAPIException(Mock(text=text), 400, text)


def call(name, args):
    async def go():
        async with Client(mcp) as client:
            return await client.call_tool(name, args)
    return asyncio.run(go())


def error_text(result):
    assert result.is_error is True
    assert result.structured_content is None
    return result.content[0].text


@pytest.fixture
def client(monkeypatch):
    """A mock Binance client: every tool reaches Binance through core.client.get_client()."""
    mock = Mock()
    monkeypatch.setattr(core_client, "_client", mock)
    return mock


# --- binance_tool: classification and sanitization -------------------------------------


class TestBinanceToolDecorator:
    def test_validator_error_becomes_invalid_input(self):
        @binance_tool
        def f():
            raise InvalidInputError("Symbol must be at least 3 characters long")
        with pytest.raises(ToolError, match="^Invalid input: Symbol must be at least 3"):
            f()

    def test_api_exception_keeps_binance_code_and_message(self):
        @binance_tool
        def f():
            raise api_error(-1121, "Invalid symbol.")
        with pytest.raises(ToolError, match=r"code -1121\): Invalid symbol\."):
            f()

    def test_api_exception_with_non_json_body(self):
        @binance_tool
        def f():
            raise BinanceAPIException(Mock(text="<html>502</html>"), 502, "<html>502</html>")
        with pytest.raises(ToolError, match="Invalid JSON error message from Binance"):
            f()

    def test_request_exception(self):
        @binance_tool
        def f():
            raise BinanceRequestException("Connection reset")
        with pytest.raises(ToolError, match="^Binance request failed: Connection reset$"):
            f()

    def test_unexpected_exception_is_not_converted(self):
        @binance_tool
        def f():
            raise KeyError("price")
        with pytest.raises(KeyError):
            f()

    def test_secret_in_binance_message_is_redacted(self):
        @binance_tool
        def f():
            raise api_error(-2014, f"API-key format invalid: {SECRET}")
        with pytest.raises(ToolError) as exc:
            f()
        assert SECRET not in str(exc.value)
        assert "[REDACTED]" in str(exc.value)

    def test_rate_limit_blocks_before_calling(self):
        called = Mock()

        @binance_tool
        def f():
            called()
        with patch.object(errors.binance_rate_limiter, "can_proceed", return_value=False):
            with pytest.raises(ToolError, match="Rate limit exceeded"):
                f()
        called.assert_not_called()

    def test_wrapper_preserves_identity(self):
        def get_thing(symbol: str) -> int:
            """Doc."""
        wrapped = binance_tool(get_thing)
        assert wrapped.__wrapped__ is get_thing
        assert wrapped.__name__ == "get_thing" and wrapped.__doc__ == "Doc."

    def test_malformed_upstream_data_is_not_blamed_on_the_caller(self):
        from binance_mcp_server.toolsets.spot.trading import Order

        @binance_tool
        def f():
            return Order.model_validate({"symbol": "BTCUSDT"})  # Binance omitted required fields
        with pytest.raises(Exception) as exc:
            f()
        assert not isinstance(exc.value, ToolError)  # propagates, so the server masks it

    def test_unparseable_binance_number_is_not_blamed_on_the_caller(self):
        @binance_tool
        def f():
            return float("not-a-number")  # e.g. Binance sent "" for a price
        with pytest.raises(ValueError) as exc:
            f()
        assert not isinstance(exc.value, ToolError)


# --- MCP surface: schema rejects bad input before any Binance call ----------------------


@pytest.mark.parametrize("tool,args", [
    ("spot_create_order", {**MARKET_BUY, "side": "HOLD"}),
    ("spot_create_order", {**MARKET_BUY, "side": "buy"}),
    ("spot_create_order", {**MARKET_BUY, "order_type": "OCO"}),
    ("spot_create_order", {**MARKET_BUY, "quantity": 0}),
    ("spot_create_order", {**MARKET_BUY, "quantity": -1}),
    ("spot_create_order", {**MARKET_BUY, "quantity": "1e3; DROP"}),
    ("spot_create_order", {**MARKET_BUY, "order_type": "LIMIT", "price": 0}),
    ("spot_create_order", {"symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET"}),
    ("spot_create_order", {**MARKET_BUY, "symbol": "BTC/USDT"}),
    ("spot_create_order", {**MARKET_BUY, "symbol": "BTCUSDT' OR 1=1--"}),
    ("spot_create_order", {**MARKET_BUY, "symbol": "../../etc/passwd"}),
    ("spot_create_order", {**MARKET_BUY, "symbol": "A" * 21}),
    ("spot_get_ticker_price", {"symbol": "BT"}),
    ("spot_get_ticker_price", {"symbol": "BTC\nUSDT"}),
    ("spot_get_ticker_price", {}),
    ("spot_get_order_book", {"symbol": "BTCUSDT", "limit": 0}),
    ("spot_get_order_book", {"symbol": "BTCUSDT", "limit": 5001}),
    ("spot_get_order_book", {"symbol": "BTCUSDT", "limit": 1.5}),
    ("spot_get_orders", {"symbol": "BTCUSDT", "start_time": -1}),
    ("spot_get_account_snapshot", {"account_type": "SAVINGS"}),
    ("wallet_get_deposit_address", {"coin": "B"}),
    ("wallet_get_deposit_address", {"coin": "BTC&network=ETH"}),
    ("spot_get_fee_info", {"symbol": "BTC USDT"}),
])
def test_schema_rejects_bad_arguments_before_binance(client, tool, args):
    result = call(tool, args)
    assert result.is_error is True
    assert client.method_calls == []


def test_unknown_argument_is_rejected(client):
    client.get_symbol_ticker.return_value = {"symbol": "BTCUSDT", "price": "1"}
    result = call("spot_get_ticker_price", {"symbol": "BTCUSDT", "stopPrice": 60000})
    assert result.is_error is True


# --- MCP surface: execution errors the model can fix -----------------------------------


def test_binance_rejection_reaches_model_with_code(client):
    client.create_order.side_effect = api_error(-2010, "Account has insufficient balance for requested action.")
    text = error_text(call("spot_create_order", MARKET_BUY))
    assert "-2010" in text and "insufficient balance" in text


def test_validator_error_reaches_model(client):
    text = error_text(call("spot_create_order", {**MARKET_BUY, "order_type": "LIMIT"}))
    assert "price is required for LIMIT orders" in text
    client.create_order.assert_not_called()


def test_rate_limit_reaches_model(client):
    with patch.object(errors.binance_rate_limiter, "can_proceed", return_value=False):
        text = error_text(call("spot_get_ticker_price", {"symbol": "BTCUSDT"}))
    assert "Rate limit exceeded" in text
    client.get_symbol_ticker.assert_not_called()


def test_network_failure_reaches_model(client):
    client.get_balance = None
    client.get_account.side_effect = BinanceRequestException("Read timed out")
    assert "Read timed out" in error_text(call("spot_get_balance", {}))


# --- MCP surface: unexpected failures are masked ---------------------------------------


@pytest.mark.parametrize("exc", [
    RuntimeError(f"Invalid Binance configuration: secret={SECRET}"),
    KeyError("walletBalance"),
    ConnectionError("https://api.binance.com/api/v3/account?signature=abc"),
])
def test_unexpected_failures_are_masked(client, exc):
    client.get_account.side_effect = exc
    text = error_text(call("spot_get_balance", {}))
    assert SECRET not in text and "signature" not in text and "walletBalance" not in text


def test_missing_credentials_are_masked(monkeypatch):
    monkeypatch.delenv("BINANCE_API_KEY", raising=False)
    monkeypatch.delenv("BINANCE_API_SECRET", raising=False)
    monkeypatch.setattr(core_config, "_settings", None)
    monkeypatch.setattr(core_client, "_client", None)
    text = error_text(call("spot_get_balance", {}))
    assert "BINANCE_API" not in text


def test_secret_from_binance_is_redacted_end_to_end(client):
    client.get_account.side_effect = api_error(-2015, f"Invalid API-key {SECRET}, IP, or permissions for action.")
    text = error_text(call("spot_get_balance", {}))
    assert SECRET not in text and "-2015" in text


# --- What reaches Binance for orders ---------------------------------------------------


ORDER_RESPONSE = {
    "symbol": "BTCUSDT", "orderId": 1, "orderListId": -1, "clientOrderId": "c", "transactTime": 1700000000000,
    "price": "0.00000000", "origQty": "1.00000000", "executedQty": "0.00000000", "cummulativeQuoteQty": "0.00000000",
    "status": "NEW", "timeInForce": "GTC", "type": "MARKET", "side": "BUY", "workingTime": 1700000000000, "fills": [],
}


def test_market_order_drops_price(client):
    client.create_order.return_value = ORDER_RESPONSE
    call("spot_create_order", {**MARKET_BUY, "price": 123.0})
    assert "price" not in client.create_order.call_args.kwargs


def test_symbol_is_normalized_before_sending(client):
    client.create_order.return_value = ORDER_RESPONSE
    call("spot_create_order", {**MARKET_BUY, "symbol": "btcusdt"})
    assert client.create_order.call_args.kwargs["symbol"] == "BTCUSDT"


def test_limit_order_sends_time_in_force(client):
    client.create_order.return_value = ORDER_RESPONSE
    call("spot_create_order", {**MARKET_BUY, "order_type": "LIMIT", "price": 60000})
    assert "timeInForce" in client.create_order.call_args.kwargs


def test_symbol_starting_with_digit_is_accepted(client):
    client.get_symbol_ticker.return_value = {"symbol": "1INCHUSDT", "price": "0.3"}
    assert call("spot_get_ticker_price", {"symbol": "1INCHUSDT"}).is_error is False


def test_inverted_time_range_is_rejected(client):
    client.get_all_orders.return_value = []
    result = call("spot_get_orders", {"symbol": "BTCUSDT", "start_time": 2000, "end_time": 1000})
    assert result.is_error is True


def test_strict_arguments_are_published_in_schema():
    async def go():
        async with Client(mcp) as client:
            return (await client.list_tools()).tools
    for tool in asyncio.run(go()):
        assert tool.input_schema.get("additionalProperties") is False, tool.name


@pytest.mark.parametrize("order_type,extra,sent", [
    ("LIMIT", {"price": 60000}, {"price": "60000.0", "timeInForce": "GTC"}),
    ("LIMIT", {"price": 60000, "time_in_force": "IOC"}, {"price": "60000.0", "timeInForce": "IOC"}),
    ("LIMIT_MAKER", {"price": 60000}, {"price": "60000.0"}),
    ("STOP_LOSS", {"stop_price": 50000, "price": 1}, {"stopPrice": "50000.0"}),
    ("STOP_LOSS_LIMIT", {"stop_price": 50000, "price": 49900}, {"stopPrice": "50000.0", "price": "49900.0", "timeInForce": "GTC"}),
    ("TAKE_PROFIT", {"stop_price": 70000}, {"stopPrice": "70000.0"}),
    ("TAKE_PROFIT_LIMIT", {"stop_price": 70000, "price": 70100, "time_in_force": "FOK"}, {"stopPrice": "70000.0", "price": "70100.0", "timeInForce": "FOK"}),
    ("MARKET", {"stop_price": 1, "time_in_force": "GTC"}, {}),
])
def test_order_parameters_follow_binance_rules(client, order_type, extra, sent):
    client.create_order.return_value = ORDER_RESPONSE
    result = call("spot_create_order", {**MARKET_BUY, "order_type": order_type, **extra})
    assert result.is_error is False
    kwargs = client.create_order.call_args.kwargs
    assert {k: kwargs[k] for k in ("price", "stopPrice", "timeInForce") if k in kwargs} == sent


@pytest.mark.parametrize("order_type,extra,message", [
    ("STOP_LOSS", {}, "stop_price is required for STOP_LOSS"),
    ("TAKE_PROFIT_LIMIT", {"price": 1}, "stop_price is required for TAKE_PROFIT_LIMIT"),
    ("STOP_LOSS_LIMIT", {"stop_price": 1}, "price is required for STOP_LOSS_LIMIT"),
])
def test_missing_order_parameter_reaches_model(client, order_type, extra, message):
    text = error_text(call("spot_create_order", {**MARKET_BUY, "order_type": order_type, **extra}))
    assert message in text
    client.create_order.assert_not_called()


def test_invalid_time_in_force_is_rejected(client):
    assert call("spot_create_order", {**MARKET_BUY, "order_type": "LIMIT", "price": 1, "time_in_force": "DAY"}).is_error
    client.create_order.assert_not_called()


def test_small_numbers_reach_binance_in_plain_notation(client):
    client.create_order.return_value = ORDER_RESPONSE
    call("spot_create_order", {**MARKET_BUY, "order_type": "LIMIT", "quantity": 0.00001, "price": 0.00000123})
    kwargs = client.create_order.call_args.kwargs
    assert kwargs["quantity"] == "0.00001" and kwargs["price"] == "0.00000123"
    assert kwargs["newOrderRespType"] == "FULL"


def test_get_orders_rejects_window_over_24_hours(client):
    day = 24 * 60 * 60 * 1000
    text = error_text(call("spot_get_orders", {"symbol": "BTCUSDT", "start_time": 0, "end_time": day + 1}))
    assert "24 hours" in text
    client.get_all_orders.assert_not_called()


@pytest.mark.parametrize("bad", [
    {"status": "SOMETHING_NEW"},   # value outside the documented enum
    {"price": "1e-5"},              # not a plain decimal string
    {"price": 65000.1},             # number where Binance sends a string
])
def test_unexpected_binance_output_is_masked_not_passed_on(client, bad):
    client.create_order.return_value = {**ORDER_RESPONSE, **bad}
    text = error_text(call("spot_create_order", MARKET_BUY))
    assert "Invalid input" not in text
