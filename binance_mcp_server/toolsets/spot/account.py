"""Spot account: balances, commission rates and daily snapshots."""

from decimal import Decimal
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field

from binance_mcp_server.core.client import get_client
from binance_mcp_server.core.registry import Risk, tool
from binance_mcp_server.core.types import DecimalStr, UnixMs
from binance_mcp_server.core.validation import validate_symbol


class AssetBalance(BaseModel):
    free: DecimalStr = Field(description="Amount available to trade or withdraw.")
    locked: DecimalStr = Field(description="Amount held by open orders.")


class Balances(BaseModel):
    balances: dict[str, AssetBalance] = Field(description="Balances keyed by asset, e.g. 'BTC'.")


@tool("spot", Risk.READ, "Spot Balances")
def get_balance() -> Balances:
    """Get free and locked spot balances for every asset with a non-zero balance."""
    account = get_client().get_account()
    return Balances(balances={
        b["asset"]: AssetBalance(free=b["free"], locked=b["locked"])
        for b in account["balances"]
        if Decimal(b["free"]) > 0 or Decimal(b["locked"]) > 0
    })


class TradeFee(BaseModel):
    symbol: str = Field(description="Trading pair, e.g. 'BTCUSDT'.")
    makerCommission: DecimalStr = Field(description="Maker fee as a fraction, e.g. '0.001' = 0.1%.")
    takerCommission: DecimalStr = Field(description="Taker fee as a fraction, e.g. '0.001' = 0.1%.")
    makerCommissionPercent: str = Field(pattern=r"^\d+\.\d{4}%$", description="Maker fee formatted as a percent, e.g. '0.1000%'.")
    takerCommissionPercent: str = Field(pattern=r"^\d+\.\d{4}%$", description="Taker fee formatted as a percent, e.g. '0.1000%'.")


class FeeInfo(BaseModel):
    fees: list[TradeFee] = Field(description="Fees per trading pair, sorted by symbol.")
    count: int = Field(ge=0, description="Number of trading pairs returned.")
    requested_symbol: Optional[str] = Field(default=None, description="The symbol filter, if one was given.")


def _percent(fraction: str) -> str:
    return f"{Decimal(fraction) * 100:.4f}%"


@tool("spot", Risk.READ, "Trading Fees")
def get_fee_info(
    symbol: Annotated[Optional[str], Field(
        description="Trading pair, e.g. 'BTCUSDT'. Omit to get fees for all pairs (large response).",
        pattern=r"^[A-Za-z0-9]{3,20}$",
    )] = None,
) -> FeeInfo:
    """Get spot maker/taker commission rates for the account."""
    params = {}
    if symbol and symbol.strip():
        params["symbol"] = validate_symbol(symbol)

    fee_data = get_client().get_trade_fee(**params)
    if not isinstance(fee_data, list):
        fee_data = [fee_data]

    fees = sorted(
        (
            TradeFee(
                symbol=item["symbol"],
                makerCommission=item["makerCommission"],
                takerCommission=item["takerCommission"],
                makerCommissionPercent=_percent(item["makerCommission"]),
                takerCommissionPercent=_percent(item["takerCommission"]),
            )
            for item in fee_data
        ),
        key=lambda fee: fee.symbol,
    )
    return FeeInfo(fees=fees, count=len(fees), requested_symbol=params.get("symbol"))


class SnapshotBalance(BaseModel):
    asset: str = Field(description="Asset ticker, e.g. 'BTC'.")
    free: DecimalStr = Field(description="Amount available.")
    locked: DecimalStr = Field(description="Amount held by open orders.")


class MarginSnapshotAsset(BaseModel):
    asset: str = Field(description="Asset ticker, e.g. 'BTC'.")
    free: DecimalStr = Field(description="Amount available.")
    locked: DecimalStr = Field(description="Amount held by open orders.")
    borrowed: DecimalStr = Field(description="Amount borrowed.")
    interest: DecimalStr = Field(description="Interest owed.")
    netAsset: DecimalStr = Field(description="free + locked - borrowed - interest.")


class FuturesSnapshotAsset(BaseModel):
    asset: str = Field(description="Margin asset, e.g. 'USDT'.")
    walletBalance: DecimalStr = Field(description="Wallet balance, excluding unrealized profit.")
    marginBalance: DecimalStr = Field(description="Wallet balance plus unrealized profit.")


class FuturesSnapshotPosition(BaseModel):
    symbol: str = Field(description="Futures contract, e.g. 'BTCUSDT'.")
    positionAmt: DecimalStr = Field(description="Position size; negative for short.")
    entryPrice: DecimalStr = Field(description="Average entry price.")
    markPrice: DecimalStr = Field(description="Mark price at snapshot time.")
    unRealizedProfit: DecimalStr = Field(description="Unrealized profit at snapshot time.")


class SnapshotData(BaseModel):
    """Contents depend on the account type; fields for other types are null."""

    totalAssetOfBtc: Optional[DecimalStr] = Field(default=None, description="Spot and margin: total assets valued in BTC.")
    balances: Optional[list[SnapshotBalance]] = Field(default=None, description="Spot: balance per asset.")
    marginLevel: Optional[DecimalStr] = Field(default=None, description="Margin: total assets / total liabilities.")
    totalLiabilityOfBtc: Optional[DecimalStr] = Field(default=None, description="Margin: total liabilities valued in BTC.")
    totalNetAssetOfBtc: Optional[DecimalStr] = Field(default=None, description="Margin: net assets valued in BTC.")
    userAssets: Optional[list[MarginSnapshotAsset]] = Field(default=None, description="Margin: balance and debt per asset.")
    assets: Optional[list[FuturesSnapshotAsset]] = Field(default=None, description="Futures: balance per margin asset.")
    position: Optional[list[FuturesSnapshotPosition]] = Field(default=None, description="Futures: open positions.")


class Snapshot(BaseModel):
    type: Literal["spot", "margin", "futures"] = Field(description="Account type of this snapshot.")
    updateTime: UnixMs = Field(description="Snapshot time, Unix ms.")
    data: SnapshotData = Field(description="Balances and totals at snapshot time.")


class AccountSnapshot(BaseModel):
    code: int = Field(description="Binance status code; 200 means success.")
    msg: str = Field(description="Binance status message; empty on success.")
    snapshotVos: list[Snapshot] = Field(description="One snapshot per day, oldest first.")


@tool("spot", Risk.READ, "Account Snapshot")
def get_account_snapshot(
    account_type: Annotated[Literal["SPOT", "MARGIN", "FUTURES"], Field(description="Account to snapshot.")] = "SPOT",
) -> AccountSnapshot:
    """Get daily account snapshots (balances over recent days) for one account type."""
    return AccountSnapshot.model_validate(get_client().get_account_snapshot(type=account_type))
