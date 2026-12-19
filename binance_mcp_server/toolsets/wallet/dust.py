"""Small balances ("dust") converted to BNB (Binance /sapi/v1/asset/dribblet)."""

from typing import Optional

from pydantic import BaseModel, Field

from binance_mcp_server.core.client import get_client
from binance_mcp_server.core.errors import InvalidInputError
from binance_mcp_server.core.registry import Risk, tool
from binance_mcp_server.core.types import DecimalStr, TimestampMs, UnixMs


class DribbletDetail(BaseModel):
    transId: int = Field(description="Id of the conversion this asset was part of.")
    serviceChargeAmount: DecimalStr = Field(description="Fee charged for this asset, in BNB.")
    amount: DecimalStr = Field(description="Amount of fromAsset that was converted.")
    operateTime: UnixMs = Field(description="When the asset was converted, Unix ms.")
    transferedAmount: DecimalStr = Field(description="BNB credited for this asset, after the fee.")
    fromAsset: str = Field(description="Asset that was converted, e.g. 'USDT'.")
    targetAsset: Optional[str] = Field(default=None, description="Asset received, normally 'BNB'; absent in older records.")


class Dribblet(BaseModel):
    operateTime: UnixMs = Field(description="When the conversion ran, Unix ms.")
    totalTransferedAmount: DecimalStr = Field(description="Total BNB credited by this conversion, after fees.")
    totalServiceChargeAmount: DecimalStr = Field(description="Total fee charged for this conversion, in BNB.")
    transId: int = Field(description="Binance id of the conversion.")
    userAssetDribbletDetails: list[DribbletDetail] = Field(description="One entry per asset converted in this conversion.")


class DustLog(BaseModel):
    total: int = Field(ge=0, description="Number of conversions in the log.")
    userAssetDribblets: list[Dribblet] = Field(
        default_factory=list,
        description="Conversions, newest first. Binance returns at most the last 100, and none before 2020-12-01.",
    )


@tool("wallet", Risk.READ, "Dust Log")
def get_dust_log(start_time: TimestampMs = None, end_time: TimestampMs = None) -> DustLog:
    """Get the log of small balances ("dust") converted to BNB, optionally within a time range.

    end_time must not be before start_time. Binance returns at most the last 100 conversions.
    """
    if start_time is not None and end_time is not None and end_time < start_time:
        raise InvalidInputError("end_time must be greater than or equal to start_time")
    params = {}
    if start_time is not None:
        params["startTime"] = start_time
    if end_time is not None:
        params["endTime"] = end_time
    return DustLog.model_validate(get_client().get_dust_log(**params))
