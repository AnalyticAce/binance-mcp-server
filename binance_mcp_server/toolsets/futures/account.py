"""USDⓈ-M futures account: positions, PnL and liquidations."""

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field

from binance_mcp_server.core.client import get_client
from binance_mcp_server.core.registry import Risk, tool
from binance_mcp_server.core.types import DecimalStr, OrderSideName, PositionSide, UnixMs
from binance_mcp_server.core.validation import validate_symbol

FuturesOrderType = Literal["LIMIT", "MARKET", "STOP", "STOP_MARKET", "TAKE_PROFIT", "TAKE_PROFIT_MARKET", "TRAILING_STOP_MARKET"]
FuturesTimeInForce = Literal["GTC", "IOC", "FOK", "GTX", "GTD"]
FuturesOrderStatus = Literal["NEW", "PARTIALLY_FILLED", "FILLED", "CANCELED", "REJECTED", "EXPIRED", "EXPIRED_IN_MATCH"]


class FuturesPosition(BaseModel):
    """A position from Binance's USD-M positionRisk (v3) endpoint."""

    symbol: str = Field(description="Futures contract, e.g. 'BTCUSDT'.")
    positionSide: PositionSide = Field(description="BOTH in one-way mode; LONG or SHORT in hedge mode.")
    positionAmt: DecimalStr = Field(description="Position size in contracts; negative for short.")
    entryPrice: DecimalStr = Field(description="Average entry price.")
    breakEvenPrice: DecimalStr = Field(description="Price at which the position breaks even after fees.")
    markPrice: DecimalStr = Field(description="Current mark price used for PnL and liquidation.")
    unRealizedProfit: DecimalStr = Field(description="Unrealized profit in the margin asset.")
    liquidationPrice: DecimalStr = Field(description="Estimated liquidation price; '0' if none.")
    notional: DecimalStr = Field(description="Position value at mark price; negative for short.")
    marginAsset: str = Field(description="Asset the position is margined in, e.g. 'USDT'.")
    isolatedMargin: DecimalStr = Field(description="Margin assigned to an isolated position; '0' for cross.")
    isolatedWallet: DecimalStr = Field(description="Isolated wallet balance; '0' for cross.")
    initialMargin: DecimalStr = Field(description="Initial margin required for the position and its open orders.")
    maintMargin: DecimalStr = Field(description="Maintenance margin required; liquidation happens below this.")
    positionInitialMargin: DecimalStr = Field(description="Initial margin required for the position at mark price.")
    openOrderInitialMargin: DecimalStr = Field(description="Initial margin required for open orders.")
    adl: int = Field(ge=0, le=5, description="Auto-deleveraging queue rank, 0 (safest) to 5.")
    bidNotional: DecimalStr = Field(description="Notional of open BUY orders.")
    askNotional: DecimalStr = Field(description="Notional of open SELL orders.")
    updateTime: UnixMs = Field(description="Last update, Unix ms.")


class Positions(BaseModel):
    positions: list[FuturesPosition] = Field(description="One entry per symbol and position side with a non-zero position.")


@tool("futures", Risk.READ, "Futures Positions")
def get_position_info() -> Positions:
    """Get current USD-M futures positions."""
    return Positions(positions=get_client().futures_position_information())


class FuturesAssetPnl(BaseModel):
    walletBalance: DecimalStr = Field(description="Wallet balance, excluding unrealized profit.")
    unrealizedProfit: DecimalStr = Field(description="Unrealized profit across open positions.")
    marginBalance: DecimalStr = Field(description="Wallet balance plus unrealized profit.")
    availableBalance: DecimalStr = Field(description="Balance available for new positions or withdrawal.")


class Pnl(BaseModel):
    assets: dict[str, FuturesAssetPnl] = Field(description="PnL keyed by margin asset, e.g. 'USDT'.")


@tool("futures", Risk.READ, "Futures PnL")
def get_pnl() -> Pnl:
    """Get futures wallet balance, unrealized profit, and margin balance per asset."""
    account = get_client().futures_account()
    return Pnl(assets={
        a["asset"]: FuturesAssetPnl(
            walletBalance=a["walletBalance"],
            unrealizedProfit=a["unrealizedProfit"],
            marginBalance=a["marginBalance"],
            availableBalance=a["availableBalance"],
        )
        for a in account["assets"]
    })


class LiquidationOrder(BaseModel):
    """A forced order from Binance's USD-M forceOrders endpoint."""

    orderId: int = Field(description="Binance order id.")
    symbol: str = Field(description="Futures contract, e.g. 'BTCUSDT'.")
    status: FuturesOrderStatus = Field(description="Order status, usually FILLED.")
    clientOrderId: str = Field(description="'autoclose-…' for liquidations, 'adl_autoclose' for auto-deleveraging.")
    side: OrderSideName = Field(description="BUY closes a short, SELL closes a long.")
    positionSide: PositionSide = Field(description="Position side that was closed.")
    type: FuturesOrderType = Field(description="Futures order type; forced orders are usually LIMIT.")
    timeInForce: FuturesTimeInForce = Field(description="Futures time in force; forced orders are usually IOC.")
    price: DecimalStr = Field(description="Order price.")
    avgPrice: DecimalStr = Field(description="Average fill price.")
    origQty: DecimalStr = Field(description="Quantity to liquidate.")
    executedQty: DecimalStr = Field(description="Quantity liquidated.")
    cumQuote: DecimalStr = Field(description="Quote asset value of the fills.")
    reduceOnly: bool = Field(description="Always true for forced orders.")
    time: UnixMs = Field(description="Liquidation time, Unix ms.")
    updateTime: Optional[UnixMs] = Field(default=None, description="Last update, Unix ms.")


class LiquidationHistory(BaseModel):
    orders: list[LiquidationOrder] = Field(description="Forced orders, newest first. Binance returns the last 7 days by default.")


@tool("futures", Risk.READ, "Liquidation History")
def get_liquidation_history() -> LiquidationHistory:
    """Get the account's futures liquidation (forced) orders."""
    return LiquidationHistory(orders=get_client().futures_liquidation_orders())


TradingRuleIndicatorName = Literal["UFR", "IFER", "GCR", "DR"]


class TradingRuleIndicator(BaseModel):
    """A quantitative trading rule indicator from Binance's USD-M apiTradingStatus endpoint."""

    indicator: TradingRuleIndicatorName = Field(
        description="UFR (unfilled order ratio), IFER (IOC/FOK expiration ratio), GCR (GTC cancellation ratio) or DR (dust order ratio)."
    )
    value: float = Field(description="Current ratio of the indicator.")
    triggerValue: float = Field(description="Ratio at which Binance restricts trading.")
    plannedRecoverTime: UnixMs = Field(description="When the restriction is planned to lift, Unix ms; 0 if none.")
    isLocked: bool = Field(description="True if the account or symbol is currently restricted by this rule.")


class ApiTradingStatus(BaseModel):
    indicators: dict[str, list[TradingRuleIndicator]] = Field(
        description="Indicators keyed by symbol, e.g. 'BTCUSDT'; 'ACCOUNT' when no symbol was requested."
    )
    updateTime: UnixMs = Field(description="Last update, Unix ms.")


@tool("futures", Risk.READ, "Futures API Trading Status")
def get_api_trading_status(
    symbol: Annotated[Optional[str], Field(
        description="Futures contract, e.g. 'BTCUSDT'. Omit for account-level indicators.",
        pattern=r"^[A-Za-z0-9]{3,20}$",
    )] = None,
) -> ApiTradingStatus:
    """Get the futures quantitative trading rules status (unfilled order ratio and similar indicators)."""
    params = {}
    if symbol and symbol.strip():
        params["symbol"] = validate_symbol(symbol)
    return ApiTradingStatus.model_validate(get_client().futures_api_trading_status(**params))
