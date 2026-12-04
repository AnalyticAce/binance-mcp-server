"""Regression: BINANCE_TESTNET must reach the Binance client, or orders hit production."""

from unittest.mock import patch

from binance_mcp_server.core import client as core_client
from binance_mcp_server.core import config as core_config


def _fresh(monkeypatch):
    monkeypatch.setenv("BINANCE_API_KEY", "k" * 64)
    monkeypatch.setenv("BINANCE_API_SECRET", "s" * 64)
    monkeypatch.setattr(core_config, "_settings", None)
    monkeypatch.setattr(core_client, "_client", None)


def test_testnet_flag_reaches_client(monkeypatch):
    for flag, expected in (("true", True), ("false", False)):
        monkeypatch.setenv("BINANCE_TESTNET", flag)
        _fresh(monkeypatch)
        with patch.object(core_client, "Client") as client_cls:
            core_client.get_client()
        assert client_cls.call_args.kwargs["testnet"] is expected


def test_client_is_built_once(monkeypatch):
    _fresh(monkeypatch)
    with patch.object(core_client, "Client") as client_cls:
        assert core_client.get_client() is core_client.get_client()
    client_cls.assert_called_once()
