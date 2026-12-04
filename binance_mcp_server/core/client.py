"""The one Binance client the process shares.

Client() pings Binance on construction, so building one per tool call cost an extra
round trip every time. Tests swap ``_client`` for a mock.
"""

from typing import Optional

from binance.client import Client

from binance_mcp_server.core.config import get_settings

_client: Optional[Client] = None


def get_client() -> Client:
    # ponytail: one shared client (one requests.Session) for all tool calls; per-thread clients if
    # concurrent calls ever contend on the session.
    global _client
    if _client is None:
        settings = get_settings()
        if settings.errors():
            raise RuntimeError("Invalid Binance configuration: " + ", ".join(settings.errors()))
        _client = Client(api_key=settings.api_key, api_secret=settings.api_secret, testnet=settings.testnet)
    return _client
