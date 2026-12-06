# Binance MCP Server 🚀

[![PyPI version](https://img.shields.io/pypi/v/binance-mcp-server.svg?style=flat&color=blue)](https://pypi.org/project/binance-mcp-server/)
[![Cursor Store](https://img.shields.io/badge/Cursor%20Store-Available-blueviolet.svg)](https://www.cursor.store/mcp/AnalyticAce/BinanceMCPServer)
[![Documentation Status](https://github.com/AnalyticAce/binance-mcp-server/actions/workflows/deploy-docs.yml/badge.svg)](https://github.com/AnalyticAce/binance-mcp-server/actions/workflows/deploy-docs.yml)
[![CI](https://github.com/AnalyticAce/binance-mcp-server/actions/workflows/ci.yml/badge.svg)](https://github.com/AnalyticAce/binance-mcp-server/actions/workflows/ci.yml) [![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/AnalyticAce/binance-mcp-server/badge)](https://scorecard.dev/viewer/?uri=github.com/AnalyticAce/binance-mcp-server)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A powerful **Model Context Protocol (MCP) server** that enables AI agents to interact seamlessly with the **Binance cryptocurrency exchange**. This server provides a comprehensive suite of trading tools, market data access, and account management capabilities through the standardized MCP interface.

## 🌟 What is this?

This tool acts as a bridge between **AI Assistants** (like Claude, Cursor AI, or ChatGPT) and your **Binance Account**.

Instead of manually navigating the Binance website or app, you can ask your AI to:

* "Check the current price of Bitcoin"
* "Show me my account balance"
* "Buy 0.1 ETH at the current market price"

The AI sends the request to this server, which securely executes it on Binance and returns the result to your AI.

## 🚀 Quick Start

### 1️⃣ Installation

The easiest way to install is using `pip`:

```bash
pip install binance-mcp-server
```

### 2️⃣ Configuration

You need your **Binance API Keys** to allow this tool to access your account.

1. Log in to your Binance account and go to **API Management**.
2. Create a new API Key.
3. Set the keys as environment variables in your terminal:

```bash
# Required: Your Binance API credentials
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"

# Recommended: Use testnet for development and safe testing
export BINANCE_TESTNET="true"
```

### 3️⃣ Running with your AI

#### Configure for Claude Desktop / VSCode / Cursor

Add the following to your MCP settings configuration file (e.g., `claude_desktop_config.json` or `mcp_config.json`):

```json
{
  "mcpServers": {
    "binance": {
      "command": "binance-mcp-server",
      "args": ["--binance-testnet"],
      "env": {
        "BINANCE_API_KEY": "your_api_key",
        "BINANCE_API_SECRET": "your_api_secret"
      }
    }
  }
}
```

Passing credentials through `env` keeps them out of the process list. `--api-key` / `--api-secret` also work but are visible to other users of the machine.

> **Testnet:** with `--binance-testnet` (or `BINANCE_TESTNET=true`), spot and futures calls go to the Binance testnet. Endpoints under Binance `/sapi` (wallet, account snapshot, trading fees, margin, earn, ...) have no testnet and always reach production.

> **Read-only by default.** The server only exposes tools that read data until you opt in: `BINANCE_ALLOW_TRADING=true` (or `--allow-trading`) adds order and account-settings tools, and `BINANCE_ALLOW_FUNDS=true` (or `--allow-funds`) adds tools that move funds.

## 🎯 Key Capabilities

* **Every Binance product area**: spot, USDⓈ-M and COIN-M futures, margin, wallet, earn and staking, loans, options, portfolio margin, sub-accounts, algo orders and mining, picked with `BINANCE_TOOLSETS`.
* **Typed tools for the common actions**: live prices, order books, balances, fees, account snapshots, spot orders and order history, futures positions, PnL and liquidations, deposits and withdrawals.
* **Every other endpoint, too**: each toolset's `<toolset>_query` and `<toolset>_execute` tools reach any remaining Binance endpoint, and `describe_endpoint` explains its parameters.
* **Safe by default**: write tools are off until enabled and are annotated as destructive, so your AI client can ask before acting.
* **Typed results**: Every typed tool publishes an input and output JSON schema. Amounts are decimal strings exactly as Binance sends them (e.g. `"65000.10000000"`), and failures come back as MCP tool errors the AI can read and correct.

## 📚 Technical Reference

### Available Tools

<details>
<summary><strong>Click to expand full list of tools</strong></summary>

Tool names are `<toolset>_<action>`. Only the toolsets in `BINANCE_TOOLSETS` (default `spot,futures,wallet`) are loaded.

#### Spot (`spot`)

| Tool | Purpose |
|------|---------|
| `spot_get_ticker_price` | Latest traded price for a trading pair |
| `spot_get_ticker` | 24-hour price change statistics |
| `spot_get_order_book` | Current order book (bids/asks), best prices and spread |
| `spot_get_available_assets` | Trading rules and metadata for every listed pair |
| `spot_get_balance` | Free and locked spot balances (non-zero assets only) |
| `spot_get_fee_info` | Maker/taker commission rates |
| `spot_get_account_snapshot` | Daily snapshots for a SPOT, MARGIN or FUTURES account |
| `spot_get_orders` | Order history for a trading pair, optionally within a ≤ 24h window |
| `spot_create_order` | Place a spot order (**needs `BINANCE_ALLOW_TRADING`; spends real funds unless on testnet**) |

#### USDⓈ-M Futures (`futures`)

| Tool | Purpose |
|------|---------|
| `futures_get_position_info` | Current USD-M futures positions |
| `futures_get_pnl` | Wallet balance, unrealized profit and margin balance per asset |
| `futures_get_liquidation_history` | Forced (liquidation) orders |
| `futures_get_api_trading_status` | Quantitative trading rules status (unfilled ratio, etc.) |

#### Wallet (`wallet`)

| Tool | Purpose |
|------|---------|
| `wallet_get_deposit_address` | Deposit address for a coin |
| `wallet_get_deposit_history` | Deposit history for a coin |
| `wallet_get_withdraw_history` | Withdrawal history for a coin |

#### Every other endpoint

| Tool | Purpose |
|------|---------|
| `<toolset>_query` | Call any read-only endpoint of the toolset that has no dedicated tool |
| `<toolset>_execute` | Call any endpoint that changes the account (only with the matching `BINANCE_ALLOW_*` flag) |
| `describe_endpoint` | Parameters and Binance documentation link for any of those endpoints |

The full endpoint inventory is in [Tool coverage](docs/tool-coverage.md).

</details>

### Configuration Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `BINANCE_API_KEY` | Your Binance API key | ✅ | - |
| `BINANCE_API_SECRET` | Your Binance API secret | ✅ | - |
| `BINANCE_TESTNET` | Use testnet environment | ❌ | `false` |
| `BINANCE_TOOLSETS` | Toolsets to load (comma-separated, or `all`) | ❌ | `spot,futures,wallet` |
| `BINANCE_ALLOW_TRADING` | Expose order and account-settings tools | ❌ | `false` |
| `BINANCE_ALLOW_FUNDS` | Expose tools that move funds | ❌ | `false` |

## 🛠️ Development & Contributing

We welcome contributions! If you are a developer looking to improve this project:

1. **Clone the repo**: `git clone https://github.com/AnalyticAce/binance-mcp-server.git`
2. **Install dependencies**: `uv sync`
3. **Run tests**: `uv run --with pytest pytest`

See [CONTRIBUTING.md](docs/contributing.md) for detailed guidelines.

## 📄 License & Disclaimer

**License**: MIT

**Disclaimer**: This software is for educational purposes. Cryptocurrency trading involves financial risk. **Always use the Binance Testnet** for testing and development. The developers are not responsible for any financial losses.
