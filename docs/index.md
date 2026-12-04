# Binance MCP Server Documentation

Welcome to the comprehensive documentation for the **Binance MCP Server** - a powerful Model Context Protocol server that enables AI agents to interact seamlessly with the Binance cryptocurrency exchange.

## Overview

The Binance MCP Server provides a standardized interface for AI agents to access Binance's trading and market data APIs through the Model Context Protocol (MCP). Built on the official [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/), it offers 15 tools in five categories: market data, account, trading, futures and wallet.

Every tool publishes an input schema (unknown arguments are rejected) and an output schema. Results are typed structured output; amounts are decimal strings exactly as Binance sends them. Failures come back as MCP tool errors the AI can read and correct.

## Key Features

🔐 **Secure API Integration**
- Robust authentication with Binance API keys
- Production and testnet environments (wallet `/sapi` endpoints have no testnet)
- In-process rate limiter (1200 calls per 60 seconds)
- `spot_create_order` is marked destructive so clients can ask before running it

📊 **Comprehensive Market Data**
- Real-time price feeds and ticker information
- Order book data with customizable depth
- 24-hour trading statistics

💼 **Portfolio Management**
- Account balance tracking across all assets
- Position monitoring for futures trading
- Profit and loss (P&L) analysis

⚡ **Trading Operations**
- Place spot orders: market, limit, limit-maker, stop-loss and take-profit
- Order history for a pair, optionally within a 24-hour window
- Maker/taker fee rates

🏦 **Account Management**
- Deposit addresses, deposit and withdrawal history
- Daily account snapshots (spot, margin, futures)
- Futures liquidation history

## Quick Navigation

- **[Setup Guide](setup.md)** - Get started with installation and configuration
- **[API Reference](api-reference.md)** - Complete documentation of all 15 tools
- **[Architecture](architecture.md)** - Technical overview of the server design
- **[Examples](examples.md)** - Practical usage examples
- **[Configuration](configuration.md)** - Environment setup and configuration options
- **[Contributing](contributing.md)** - Guidelines for contributors

## Getting Started

### Quick Installation

```bash
# Install from PyPI (recommended)
pip install binance-mcp-server
```

### Basic Usage

1. **Install the package**: `pip install binance-mcp-server`
2. **Configure your API keys**: Set `BINANCE_API_KEY` and `BINANCE_API_SECRET` (and `BINANCE_TESTNET=true` while testing)
3. **Run the server**: `binance-mcp-server`
4. **Connect your MCP client**: Use STDIO transport to connect

### Why Choose the PyPI Package?

- 🎯 **Always Latest**: Automatically get the latest stable releases
- 🛡️ **Reliable**: Thoroughly tested releases with version management
- ⚡ **Simple**: One command installation and updates
- 🔧 **Maintained**: Regular updates and security patches

## Support

- 📖 [Full Documentation](https://analyticace.github.io/BinanceMCPServer/)
- 🐛 [Issues & Bug Reports](https://github.com/AnalyticAce/BinanceMCPServer/issues)
- 💬 [Discussions](https://github.com/AnalyticAce/BinanceMCPServer/discussions)

---

*Built with ❤️ using the [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/) and the [python-binance](https://python-binance.readthedocs.io/) library.*
