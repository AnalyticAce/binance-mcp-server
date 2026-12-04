"""Input validators. The MCP schema already enforces most of this; these guard direct calls
and normalize values (case, plain-notation numbers) before they reach Binance."""

from typing import Any, Optional

from binance.client import Client

from binance_mcp_server.core.errors import InvalidInputError


def validate_symbol(symbol: str) -> str:
    """Normalize a trading pair to upper-case alphanumerics."""
    if not symbol or not isinstance(symbol, str):
        raise InvalidInputError("Symbol must be a non-empty string")
    symbol = symbol.upper().strip()
    if len(symbol) < 3:
        raise InvalidInputError("Symbol must be at least 3 characters long")
    if len(symbol) > 20:
        raise InvalidInputError("Symbol must be less than 20 characters long")
    sanitized = "".join(c for c in symbol if c.isalnum())
    if len(sanitized) < 3:
        raise InvalidInputError("Symbol must be at least 3 characters long after removing special characters")
    # Leading digits are valid (e.g. 1INCHUSDT, 1000SATSUSDT); purely numeric is not.
    if sanitized.isdigit():
        raise InvalidInputError("Symbol cannot be purely numeric")
    return sanitized


def validate_and_get_order_side(side: str) -> Any:
    if not side or not isinstance(side, str):
        raise InvalidInputError("Order side must be a non-empty string")
    side = side.upper().strip()
    if side == "BUY":
        return Client.SIDE_BUY
    if side == "SELL":
        return Client.SIDE_SELL
    raise InvalidInputError("Invalid order side. Must be 'BUY' or 'SELL'.")


_ORDER_TYPES = {
    "LIMIT": Client.ORDER_TYPE_LIMIT,
    "MARKET": Client.ORDER_TYPE_MARKET,
    "STOP_LOSS": Client.ORDER_TYPE_STOP_LOSS,
    "STOP_LOSS_LIMIT": Client.ORDER_TYPE_STOP_LOSS_LIMIT,
    "TAKE_PROFIT": Client.ORDER_TYPE_TAKE_PROFIT,
    "TAKE_PROFIT_LIMIT": Client.ORDER_TYPE_TAKE_PROFIT_LIMIT,
    "LIMIT_MAKER": Client.ORDER_TYPE_LIMIT_MAKER,
}


def validate_and_get_order_type(order_type: str) -> Any:
    if not order_type or not isinstance(order_type, str):
        raise InvalidInputError("Order type must be a non-empty string")
    order_type = order_type.upper().strip()
    if order_type not in _ORDER_TYPES:
        raise InvalidInputError(f"Invalid order type. Must be one of: {', '.join(_ORDER_TYPES)}")
    return _ORDER_TYPES[order_type]


def validate_positive_number(value: float, field_name: str, min_value: float = 0.0, max_value: Optional[float] = None) -> float:
    if not isinstance(value, (int, float)):
        raise InvalidInputError(f"{field_name} must be a number")
    if value <= min_value:
        raise InvalidInputError(f"{field_name} must be greater than {min_value}")
    if max_value is not None and value > max_value:
        raise InvalidInputError(f"{field_name} must be less than or equal to {max_value}")
    if value > 1e15:
        raise InvalidInputError(f"{field_name} value is too large")
    return float(value)


def validate_limit_parameter(limit: Optional[int], max_limit: int = 5000) -> Optional[int]:
    if limit is None:
        return None
    if not isinstance(limit, int):
        raise InvalidInputError("Limit must be an integer")
    if limit <= 0:
        raise InvalidInputError("Limit must be greater than 0")
    if limit > max_limit:
        raise InvalidInputError(f"Limit must be less than or equal to {max_limit}")
    return limit
