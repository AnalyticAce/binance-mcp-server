"""Turning failures into MCP tool errors the model can act on."""

import re
import time
from functools import wraps

from binance.exceptions import BinanceAPIException, BinanceRequestException
from mcp.server.mcpserver.exceptions import ToolError


class InvalidInputError(ValueError):
    """Raised by the validators for caller input the model can correct."""


class RateLimiter:
    """Sliding-window call counter (Binance allows ~1200 weight per minute)."""

    def __init__(self, max_calls: int = 1200, window: int = 60):
        self.max_calls = max_calls
        self.window = window
        self.calls: list[float] = []

    def can_proceed(self) -> bool:
        now = time.time()
        self.calls = [t for t in self.calls if now - t < self.window]
        if len(self.calls) < self.max_calls:
            self.calls.append(now)
            return True
        return False


binance_rate_limiter = RateLimiter(max_calls=1200, window=60)

_SENSITIVE = [
    r"\b[A-Za-z0-9]{32,}\b",                       # API keys / secrets
    r"(?i)api[_\s-]*key[:\s=]*[A-Za-z0-9]+",
    r"(?i)secret[:\s=]*[A-Za-z0-9]+",
    r"(?i)token[:\s=]*[A-Za-z0-9]+",
    r"(?i)password[:\s=]*[A-Za-z0-9]+",
]


def _sanitize_error_message(message: str) -> str:
    if not isinstance(message, str):
        return "An error occurred"
    for pattern in _SENSITIVE:
        message = re.sub(pattern, "[REDACTED]", message)
    return message


def binance_tool(func):
    """Applied to every tool by the registry.

    Applies the rate limiter and converts failures the model can act on into
    ``ToolError`` (returned to the client as ``is_error=True``):

    - ``InvalidInputError`` -> invalid input
    - ``BinanceAPIException`` -> Binance rejected the request (code + message)
    - ``BinanceRequestException`` -> Binance request failed

    Anything else propagates (e.g. pydantic ``ValidationError`` from malformed Binance
    data, which is not the caller's fault); the MCP server masks it and logs it.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not binance_rate_limiter.can_proceed():
            raise ToolError("Rate limit exceeded. Retry in a few seconds.")
        try:
            return func(*args, **kwargs)
        except InvalidInputError as e:
            raise ToolError(_sanitize_error_message(f"Invalid input: {e}")) from e
        except BinanceAPIException as e:
            raise ToolError(_sanitize_error_message(
                f"Binance rejected the request (code {e.code}): {e.message}"
            )) from e
        except BinanceRequestException as e:
            raise ToolError(_sanitize_error_message(f"Binance request failed: {e.message}")) from e
    return wrapper
