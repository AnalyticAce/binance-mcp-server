"""Shared types. Constraints and descriptions here become tool input/output schemas.

Output models keep Binance's own field names (camelCase) so a response validates with
``Model.model_validate(response)`` and needs no mapping code.
"""

from decimal import Decimal
from typing import Annotated, Literal, Optional

from pydantic import Field

# --- outputs: amounts stay decimal strings exactly as Binance sends them (no float rounding)
DecimalStr = Annotated[str, Field(pattern=r"^-?\d+(\.\d+)?$")]
UnixMs = Annotated[int, Field(ge=0, description="Unix timestamp in milliseconds.")]

OrderSideName = Literal["BUY", "SELL"]
OrderTypeName = Literal[
    "MARKET", "LIMIT", "LIMIT_MAKER",
    "STOP_LOSS", "STOP_LOSS_LIMIT", "TAKE_PROFIT", "TAKE_PROFIT_LIMIT",
]
OrderStatus = Literal[
    "NEW", "PENDING_NEW", "PARTIALLY_FILLED", "FILLED", "CANCELED",
    "PENDING_CANCEL", "REJECTED", "EXPIRED", "EXPIRED_IN_MATCH",
]
TimeInForce = Literal["GTC", "IOC", "FOK"]
PositionSide = Literal["BOTH", "LONG", "SHORT"]

# --- inputs
Symbol = Annotated[str, Field(
    description="Trading pair as BASEQUOTE with no separator, e.g. 'BTCUSDT', 'ETHBTC'.",
    pattern=r"^[A-Za-z0-9]{3,20}$",
)]
Coin = Annotated[str, Field(description="Asset ticker, e.g. 'BTC', 'USDT'.", pattern=r"^[A-Za-z0-9]{2,20}$")]
TimestampMs = Annotated[Optional[int], Field(description="Unix timestamp in milliseconds.", ge=0)]


def to_decimal_str(value: float) -> str:
    """Format a number for Binance in plain notation: 1e-05 -> '0.00001'."""
    return format(Decimal(repr(value)), "f")
