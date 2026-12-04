"""Wallet deposits and withdrawals (Binance /sapi/v1/capital endpoints)."""

from typing import Literal, Optional

from pydantic import BaseModel, Field

from binance_mcp_server.core.client import get_client
from binance_mcp_server.core.registry import Risk, tool
from binance_mcp_server.core.types import Coin, DecimalStr, UnixMs

UTC_DATETIME = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"


class DepositAddress(BaseModel):
    coin: str = Field(description="Asset ticker, e.g. 'BTC'.")
    address: str = Field(description="Address to send deposits to, on the coin's default network.")
    tag: str = Field(description="Memo/tag required by some networks (e.g. XRP, BNB); empty if none.")
    url: str = Field(description="Block explorer link for the address; may be empty.")


@tool("wallet", Risk.READ, "Deposit Address")
def get_deposit_address(coin: Coin) -> DepositAddress:
    """Get the account's deposit address for a coin."""
    return DepositAddress.model_validate(get_client().get_deposit_address(coin=coin))


class Deposit(BaseModel):
    id: str = Field(description="Binance deposit id.")
    coin: str = Field(description="Asset ticker, e.g. 'BTC'.")
    amount: DecimalStr = Field(description="Deposited amount.")
    network: str = Field(description="Network the deposit arrived on, e.g. 'BTC', 'ETH', 'BSC'.")
    status: Literal[0, 1, 2, 6, 7, 8] = Field(description=(
        "0 pending, 1 success, 2 rejected, 6 credited but cannot withdraw yet, 7 wrong deposit, 8 waiting for user confirmation."
    ))
    address: str = Field(description="Address the deposit was sent to.")
    addressTag: str = Field(default="", description="Memo/tag used, if the network needs one.")
    txId: str = Field(description="On-chain transaction id; internal transfers use an 'Internal transfer' id.")
    insertTime: UnixMs = Field(description="When Binance saw the deposit, Unix ms.")
    completeTime: Optional[UnixMs] = Field(default=None, description="When the deposit was credited, Unix ms.")
    transferType: Literal[0, 1] = Field(default=0, description="0 external (on-chain), 1 internal transfer between Binance accounts.")
    confirmTimes: str = Field(default="", description="Confirmations received / required, e.g. '12/12'.")


class DepositHistory(BaseModel):
    deposits: list[Deposit] = Field(description="Deposits, newest first. Binance returns the last 90 days by default.")


@tool("wallet", Risk.READ, "Deposit History")
def get_deposit_history(coin: Coin) -> DepositHistory:
    """Get the account's deposit history for a coin."""
    return DepositHistory(deposits=get_client().get_deposit_history(coin=coin))


class Withdrawal(BaseModel):
    id: str = Field(description="Binance withdrawal id.")
    coin: str = Field(description="Asset ticker, e.g. 'BTC'.")
    amount: DecimalStr = Field(description="Withdrawn amount, excluding the fee.")
    transactionFee: DecimalStr = Field(description="Network fee charged, in the same coin.")
    network: str = Field(description="Network used, e.g. 'BTC', 'ETH', 'BSC'.")
    status: Literal[0, 1, 2, 3, 4, 5, 6] = Field(description=(
        "0 email sent, 1 cancelled, 2 awaiting approval, 3 rejected, 4 processing, 5 failure, 6 completed."
    ))
    address: str = Field(description="Destination address.")
    txId: str = Field(default="", description="On-chain transaction id; empty until broadcast.")
    applyTime: str = Field(pattern=UTC_DATETIME, description="Request time as 'YYYY-MM-DD HH:MM:SS' in UTC.")
    completeTime: Optional[str] = Field(default=None, pattern=UTC_DATETIME, description="Completion time as 'YYYY-MM-DD HH:MM:SS' in UTC.")
    transferType: Literal[0, 1] = Field(default=0, description="0 external (on-chain), 1 internal transfer between Binance accounts.")
    withdrawOrderId: Optional[str] = Field(default=None, description="Client id given when the withdrawal was requested, if any.")
    info: str = Field(default="", description="Reason for a failure or rejection, if any.")


class WithdrawHistory(BaseModel):
    withdrawals: list[Withdrawal] = Field(description="Withdrawals, newest first. Binance returns the last 90 days by default.")


@tool("wallet", Risk.READ, "Withdrawal History")
def get_withdraw_history(coin: Coin) -> WithdrawHistory:
    """Get the account's withdrawal history for a coin."""
    return WithdrawHistory(withdrawals=get_client().get_withdraw_history(coin=coin))
