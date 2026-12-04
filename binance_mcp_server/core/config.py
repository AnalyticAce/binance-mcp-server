"""Server settings, read once from the environment (and .env)."""

import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

# One toolset per Binance product area. A tool belongs to exactly one; the same names
# appear in docs/tool-coverage.md and BINANCE_TOOLSETS.
TOOLSETS = (
    "spot", "futures", "futures_coin", "margin", "wallet", "earn", "loans",
    "options", "portfolio_margin", "sub_accounts", "algo", "mining", "other",
)
DEFAULT_TOOLSETS = ("spot", "futures", "wallet")


def _flag(name: str) -> bool:
    return os.getenv(name, "false").strip().lower() == "true"


def _toolsets(raw: Optional[str]) -> frozenset[str]:
    names = {t.strip().lower() for t in (raw or ",".join(DEFAULT_TOOLSETS)).split(",") if t.strip()}
    if "all" in names:
        return frozenset(TOOLSETS)
    unknown = names - set(TOOLSETS)
    if unknown:
        raise ValueError(f"Unknown BINANCE_TOOLSETS {sorted(unknown)}; choose from {', '.join(TOOLSETS)} or 'all'")
    return frozenset(names)


@dataclass(frozen=True)
class Settings:
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    testnet: bool = False
    toolsets: frozenset[str] = frozenset(DEFAULT_TOOLSETS)
    allow_trading: bool = False  # orders and account settings (risk: trade, config)
    allow_funds: bool = False    # withdrawals, transfers, borrowing, earn/staking (risk: funds)

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        return cls(
            api_key=os.getenv("BINANCE_API_KEY"),
            api_secret=os.getenv("BINANCE_API_SECRET"),
            testnet=_flag("BINANCE_TESTNET"),
            toolsets=_toolsets(os.getenv("BINANCE_TOOLSETS")),
            allow_trading=_flag("BINANCE_ALLOW_TRADING"),
            allow_funds=_flag("BINANCE_ALLOW_FUNDS"),
        )

    def errors(self) -> list[str]:
        return [f"{name} environment variable is required"
                for name, value in (("BINANCE_API_KEY", self.api_key), ("BINANCE_API_SECRET", self.api_secret))
                if not value]


_settings: Optional[Settings] = None


def get_settings(reload: bool = False) -> Settings:
    """Settings for the running process, read on first use (or again with reload=True)."""
    global _settings
    if _settings is None or reload:
        _settings = Settings.from_env()
    return _settings
