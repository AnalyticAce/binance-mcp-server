# Setup Guide

## Installation

### Prerequisites
- **Python 3.10+** - Required for modern typing and async support
- **Binance Account** - With API access enabled
- **API Credentials** - API Key and Secret from Binance

### Step 1: Install the Package

The easiest way to get started is by installing the official package from [PyPI](https://pypi.org/project/binance-mcp-server/):

=== "pip (Recommended)"
    ```bash
    # Install the latest stable release
    pip install binance-mcp-server
    ```

=== "uv (Fast Package Manager)"
    ```bash
    # Install using uv for fast, reliable package management
    uv add binance-mcp-server
    ```

=== "Development Installation"
    ```bash
    # Only for contributors - regular users should use pip install above
    git clone https://github.com/AnalyticAce/binance-mcp-server.git
    cd binance-mcp-server
    uv sync
    ```

> 💡 **Benefits of PyPI Installation:**
> - ✅ Always the latest stable version
> - ✅ Automatic dependency management
> - ✅ Easy updates with `pip install --upgrade binance-mcp-server`
> - ✅ No need to manage source code

## Configuration

### Step 2: Binance API Setup

1. **Login to Binance**: Go to [binance.com](https://binance.com) or [binance.us](https://binance.us)

2. **Create API Key**:
   - Navigate to Account → API Management
   - Click "Create API"
   - Choose "System generated" API key

3. **Configure Permissions**:
   ```
   ✅ Enable Reading      (Required for market data)
   ✅ Enable Spot Trading (Required for trading operations)
   ✅ Enable Futures      (Optional, for futures trading)
   ❌ Enable Withdrawals  (Not recommended for security)
   ```

4. **IP Restrictions** (Recommended):
   - Add your server's IP address
   - Use "Restrict access to trusted IPs only"

### Step 3: Environment Variables

Set up your API credentials as environment variables:

=== "Linux/macOS"
    ```bash
    # Required: Your Binance API credentials
    export BINANCE_API_KEY="your_api_key_here"
    export BINANCE_API_SECRET="your_api_secret_here"

    # Recommended: Use testnet for development
    export BINANCE_TESTNET="true"
    ```

=== "Windows (PowerShell)"
    ```powershell
    # Required: Your Binance API credentials
    $env:BINANCE_API_KEY="your_api_key_here"
    $env:BINANCE_API_SECRET="your_api_secret_here"

    # Recommended: Use testnet for development
    $env:BINANCE_TESTNET="true"
    ```

=== ".env File"
    ```bash
    # Create a .env file in your project directory
    BINANCE_API_KEY=your_api_key_here
    BINANCE_API_SECRET=your_api_secret_here
    BINANCE_TESTNET=true
    ```

### Configuration Options

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `BINANCE_API_KEY` | ✅ Yes | None | Your Binance API key |
| `BINANCE_API_SECRET` | ✅ Yes | None | Your Binance API secret |
| `BINANCE_TESTNET` | ❌ No | `false` | Use testnet environment (only the exact value `true` enables it) |

A `.env` file in the working directory is loaded automatically when the server starts.

## Running the Server

### Step 4: Start the Server

=== "STDIO (MCP Clients)"
    ```bash
    # Default mode for MCP clients (Claude, etc.) - using PyPI installation
    binance-mcp-server

    # Against the Binance testnet
    binance-mcp-server --binance-testnet
    ```

=== "HTTP (Testing)"
    ```bash
    # For testing and development (listens on localhost only)
    binance-mcp-server --transport streamable-http --port 8000
    ```

    !!! danger "No authentication on HTTP transports"
        The HTTP and SSE transports have no authentication. Anyone who can reach the port can call every tool, including `spot_create_order`. Keep the default `--host localhost`; do not bind to `0.0.0.0` on a reachable network.

=== "SSE (Server-Sent Events)"
    ```bash
    # Server-sent events transport
    binance-mcp-server --transport sse --port 8080
    ```

### Command Line Options

```bash
binance-mcp-server [OPTIONS]

Options:
  -k, --api-key TEXT               Binance API key (or set BINANCE_API_KEY)
  -s, --api-secret TEXT            Binance API secret (or set BINANCE_API_SECRET)
  -t, --binance-testnet            Use the Binance testnet (or set BINANCE_TESTNET=true)
  --transport [stdio|streamable-http|sse]  Transport method (default: stdio)
  -p, --port INTEGER               Port for HTTP/SSE transport (default: 8000)
  -h, --host TEXT                  Host for HTTP/SSE transport (default: localhost)
  --help                           Show help message
```

Note that `-h` is the short form of `--host`; use `--help` for help. Prefer environment variables over `--api-key` / `--api-secret`, which are visible in the process list.

## MCP Client Configuration

### Claude Desktop Configuration

Add to your Claude Desktop configuration file:

=== "macOS"
    ```json
    // ~/Library/Application Support/Claude/claude_desktop_config.json
    {
      "mcpServers": {
        "binance": {
          "command": "binance-mcp-server",
          "args": [],
          "env": {
            "BINANCE_API_KEY": "your_api_key_here",
            "BINANCE_API_SECRET": "your_api_secret_here",
            "BINANCE_TESTNET": "true"
          }
        }
      }
    }
    ```

=== "Windows"
    ```json
    // %APPDATA%\Claude\claude_desktop_config.json
    {
      "mcpServers": {
        "binance": {
          "command": "binance-mcp-server",
          "args": [],
          "env": {
            "BINANCE_API_KEY": "your_api_key_here",
            "BINANCE_API_SECRET": "your_api_secret_here",
            "BINANCE_TESTNET": "true"
          }
        }
      }
    }
    ```

### Other MCP Clients

For other MCP clients, use the STDIO transport:

```bash
# Start server in STDIO mode
binance-mcp-server
```

The server will communicate via stdin/stdout for MCP protocol messages.

## Verification

### Step 5: Test Your Setup

Test the server connection:

=== "MCP Inspector"
    ```bash
    # Opens a web UI that lists the tools and lets you call them
    npx @modelcontextprotocol/inspector binance-mcp-server --binance-testnet
    ```

=== "Python Testing"
    ```python
    import asyncio
    import os

    os.environ["BINANCE_API_KEY"] = "your_key"
    os.environ["BINANCE_API_SECRET"] = "your_secret"
    os.environ["BINANCE_TESTNET"] = "true"

    from mcp import Client
    from binance_mcp_server import mcp

    async def main():
        async with Client(mcp) as client:  # in-memory, no transport needed
            result = await client.call_tool("spot_get_ticker_price", {"symbol": "BTCUSDT"})
            if result.is_error:
                print("Error:", result.content[0].text)
            else:
                print("BTC price:", result.structured_content["price"])  # e.g. "65000.10000000"

    asyncio.run(main())
    ```

## Troubleshooting

### Common Issues

Tool failures are returned to the client as MCP tool errors (`is_error: true`). The message always starts with `Error executing tool <name>`, followed by one of the details below.

#### ❌ Configuration Errors
The server refuses to start:
```
Configuration Error:
  • BINANCE_API_KEY environment variable is required
```
**Solution**: Ensure environment variables are set correctly

#### ❌ API Authentication Errors
```
Error executing tool spot_get_balance: Binance rejected the request (code -2014): API-key format invalid.
Error executing tool spot_get_balance: Binance rejected the request (code -2015): Invalid API-key, IP, or permissions for action.
```
**Solutions**:
- Verify API key and secret are correct
- Check API key permissions in Binance account
- Ensure IP restrictions allow your server IP
- Testnet keys only work with `--binance-testnet`, and production keys only without it

#### ❌ Rate Limit Errors
```
Error executing tool spot_get_ticker_price: Rate limit exceeded. Retry in a few seconds.
```
This comes from the server's own limiter (1200 calls per 60 seconds). Binance's own limits surface as `Binance rejected the request (code -1003): ...`.

**Solutions**:
- Wait before retrying
- Reduce request frequency

#### ❌ Network Errors
```
Error executing tool spot_get_balance: Binance request failed: ...
```
**Solutions**:
- Check internet connectivity
- Verify firewall settings

#### ❌ Invalid arguments
```
Error executing tool spot_create_order: 1 validation error for spot_create_orderArguments
side
  Input should be 'BUY' or 'SELL' [type=literal_error, input_value='buy', input_type=str]
```
Arguments are checked against the tool's input schema before anything is sent to Binance: wrong types, values outside an enum or range, and unknown arguments (`Extra inputs are not permitted`) are rejected.

#### ❌ Generic tool errors
```
Error executing tool spot_get_balance
```
Nothing follows the tool name: unexpected failures (including a missing or broken configuration at call time) are masked so no internal details reach the client. The full traceback is in the server log (stderr).

### Testnet vs Production

| Environment | Spot | USD-M futures | Purpose |
|------------|------|---------------|---------|
| **Testnet** | `https://testnet.binance.vision` | `https://testnet.binancefuture.com` | Development & Testing |
| **Production** | `https://api.binance.com` | `https://fapi.binance.com` | Live Trading |

The wallet tools (`wallet_get_deposit_address`, `wallet_get_deposit_history`, `wallet_get_withdraw_history`), `spot_get_account_snapshot` and `spot_get_fee_info` use Binance `/sapi` endpoints, which have no testnet: they always call production, even in testnet mode. They are read-only.

!!! warning "Important"
    Always start with testnet (`BINANCE_TESTNET=true`) for development and testing. Testnet uses fake money and allows safe experimentation.

### Logging

Logs are written to stderr at INFO level. `binance-mcp-server` has no log-level option; for debug logs, run the alternative entry point:

```bash
python -m binance_mcp_server.server --log-level DEBUG
```

This entry point also validates credentials more strictly (key and secret at least 32 characters) and exits with code 84 on configuration errors.

Log output includes:
- Configuration validation results
- Full tracebacks for unexpected tool errors (masked in the response to the client)

## Next Steps

- 📖 **[API Reference](api-reference.md)** - Learn about all available tools
- 💡 **[Examples](examples.md)** - See practical usage examples
- 🏗️ **[Architecture](architecture.md)** - Understand the system design
- 🤝 **[Contributing](contributing.md)** - Help improve the server
