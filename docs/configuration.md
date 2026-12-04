# Configuration Guide

## Environment Variables

The Binance MCP Server uses environment variables for configuration. This approach ensures security by keeping sensitive credentials out of source code.

### Required Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `BINANCE_API_KEY` | Your Binance API key | `abc123def456...` |
| `BINANCE_API_SECRET` | Your Binance API secret | `xyz789uvw012...` |

### Optional Variables

| Variable | Default | Description | Options |
|----------|---------|-------------|---------|
| `BINANCE_TESTNET` | `false` | Use Binance testnet | `true`, `false` |
| `BINANCE_TOOLSETS` | `spot,futures,wallet` | Product areas to expose | Comma-separated: `spot`, `futures`, `futures_coin`, `margin`, `wallet`, `earn`, `loans`, `options`, `portfolio_margin`, `sub_accounts`, `algo`, `mining`, `other`; or `all` |
| `BINANCE_ALLOW_TRADING` | `false` | Expose tools that place, modify or cancel orders, or change account settings (leverage, margin type) | `true`, `false` |
| `BINANCE_ALLOW_FUNDS` | `false` | Expose tools that move or lock funds (withdraw, transfers, borrowing, earn/staking) | `true`, `false` |

Use exactly `true` (case-insensitive) to enable a flag; any other value means off. An unknown toolset name stops the server at startup.

With the defaults the server is **read-only**: write tools are not registered, so the model cannot see or call them. See [Architecture: safety model](architecture.md#safety-model).

## Configuration Methods

### Method 1: Environment Variables (Recommended)

=== "Linux/macOS"
    ```bash
    export BINANCE_API_KEY="your_api_key_here"
    export BINANCE_API_SECRET="your_api_secret_here"
    export BINANCE_TESTNET="true"
    ```

=== "Windows PowerShell"
    ```powershell
    $env:BINANCE_API_KEY="your_api_key_here"
    $env:BINANCE_API_SECRET="your_api_secret_here"
    $env:BINANCE_TESTNET="true"
    ```

=== "Windows Command Prompt"
    ```cmd
    set BINANCE_API_KEY=your_api_key_here
    set BINANCE_API_SECRET=your_api_secret_here
    set BINANCE_TESTNET=true
    ```

### Method 2: .env File

Create a `.env` file in your project directory:

```bash
# .env file
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
BINANCE_TESTNET=true
```

The server loads the `.env` file from the current working directory at startup, using `python-dotenv`.

### Method 3: MCP Client Configuration

When configuring MCP clients like Claude Desktop, include environment variables in the configuration:

```json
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

## API Key Management

### Creating API Keys

1. **Login to Binance**: Visit [binance.com](https://binance.com) or [binance.us](https://binance.us)
2. **Navigate to API Management**: Account → API Management
3. **Create New Key**: Click "Create API" → "System generated"
4. **Set Permissions**:
   - ✅ **Enable Reading** (Required for market data)
   - ✅ **Enable Spot Trading** (Required for trading)
   - ✅ **Enable Futures** (Optional, for futures trading)
   - ❌ **Enable Withdrawals** (Not recommended for security)

### API Key Security

#### IP Restrictions (Recommended)
- Add your server's IP address to the allowed list
- Use "Restrict access to trusted IPs only"
- Update IP restrictions when your server IP changes

#### Key Rotation
- Rotate API keys regularly (monthly/quarterly)
- Delete unused API keys
- Monitor API key usage in Binance account

#### Permissions
- Only enable necessary permissions
- Avoid enabling withdrawal permissions unless absolutely required
- Use separate keys for different applications

### Testnet vs Production

#### Testnet Configuration
```bash
export BINANCE_TESTNET="true"
```

- **URLs**: spot `https://testnet.binance.vision`, USD-M futures `https://testnet.binancefuture.com`
- **Purpose**: Development and testing with fake money
- **Benefits**: Safe experimentation, no real financial risk
- **Limitations**: Reduced functionality, fake data. Testnet keys are created separately on the testnet sites.

!!! warning "Wallet endpoints have no testnet"
    `get_deposit_address`, `get_deposit_history`, `get_withdraw_history`, `get_account_snapshot` and `get_fee_info` use Binance `/sapi` endpoints. The SDK has no testnet for them, so they always call production, even in testnet mode. They are read-only, and with testnet keys they will usually fail authentication.

#### Production Configuration
```bash
export BINANCE_TESTNET="false"  # or omit entirely
```

- **URLs**: spot `https://api.binance.com`, USD-M futures `https://fapi.binance.com`
- **Purpose**: Live trading with real money
- **Benefits**: Full functionality, real market data
- **Requirements**: Extra caution, proper risk management

## Server Configuration

### Command Line Options

```bash
binance-mcp-server [OPTIONS]
```

| Option | Description | Default | Example |
|--------|-------------|---------|---------|
| `-k`, `--api-key` | Binance API key (or `BINANCE_API_KEY`) | – | `--api-key ...` |
| `-s`, `--api-secret` | Binance API secret (or `BINANCE_API_SECRET`) | – | `--api-secret ...` |
| `-t`, `--binance-testnet` | Use the Binance testnet (or `BINANCE_TESTNET`) | off | `--binance-testnet` |
| `--toolsets` | Toolsets to expose (or `BINANCE_TOOLSETS`) | `spot,futures,wallet` | `--toolsets spot,margin` |
| `--allow-trading` | Expose order and account-settings tools (or `BINANCE_ALLOW_TRADING`) | off | `--allow-trading` |
| `--allow-funds` | Expose fund-moving tools (or `BINANCE_ALLOW_FUNDS`) | off | `--allow-funds` |
| `--transport` | `stdio`, `streamable-http` or `sse` | `stdio` | `--transport streamable-http` |
| `-p`, `--port` | Port for HTTP/SSE transport | `8000` | `--port 3000` |
| `-h`, `--host` | Host for HTTP/SSE transport | `localhost` | `--host 127.0.0.1` |

`-h` is the short form of `--host`; use `--help` for help. Prefer environment variables to `--api-key` / `--api-secret`, which show up in the process list.

### Transport Options

#### STDIO (Default)
```bash
binance-mcp-server
```
- **Best for**: MCP clients (Claude, etc.)
- **Communication**: stdin/stdout
- **Use case**: Production MCP integration

#### HTTP
```bash
binance-mcp-server --transport streamable-http --port 8000
```
- **Best for**: Testing and development, MCP clients that connect over HTTP
- **Communication**: MCP Streamable HTTP at `http://localhost:8000/mcp`
- **Use case**: API testing, debugging

#### SSE (Server-Sent Events)
```bash
binance-mcp-server --transport sse --port 8080
```
- **Best for**: Older MCP clients that only support SSE
- **Communication**: MCP over server-sent events at `http://localhost:8080/sse`

!!! danger "No authentication on HTTP and SSE"
    Neither HTTP transport has authentication. Anyone who can reach the port can call every registered tool, including write tools if they are enabled. Keep the default `--host localhost`, and do not bind to `0.0.0.0` on a reachable network.

## Logging Configuration

Logs go to stderr (stdout carries the MCP protocol in STDIO mode) at INFO level.

`binance-mcp-server` has no log-level option. To change the level, run the alternative entry point, which accepts `--log-level` (`DEBUG`, `INFO`, `WARNING`, `ERROR`) plus the same `--transport`, `--host` and `--port` options:

```bash
python -m binance_mcp_server.server --log-level DEBUG
```

This entry point validates credentials more strictly (key and secret at least 32 characters) and exits with code 84 on configuration errors.

### Example Log Output

```bash
2026-01-01 12:00:01 - binance_mcp_server.server - INFO - Registered 18 tools (toolsets: futures, spot, wallet; trading: False; funds: False)
2026-01-01 12:00:02 - mcp.server.mcpserver.server - INFO - Tool 'spot_create_order' rejected arguments: ['side']
2026-01-01 12:00:03 - mcp.server.mcpserver.server - INFO - Tool 'spot_create_order' failed: 'Error executing tool spot_create_order: Binance rejected the request (code -2010): Account has insufficient balance for requested action.'
2026-01-01 12:00:04 - mcp.server.mcpserver.server - ERROR - Tool 'spot_get_balance' raised an unexpected exception
Traceback (most recent call last):
  ...
```

Unexpected failures are logged with a full traceback but returned to the client only as `Error executing tool <name>`.

## Configuration Validation

`binance-mcp-server` checks that both credentials are set before starting. If one is missing, it prints the problem to stderr and exits with code 1:

### Missing API Key or Secret
```
Configuration Error:
  • BINANCE_API_KEY environment variable is required
  • BINANCE_API_SECRET environment variable is required
```

The credentials themselves are not checked at startup. A wrong key, or a network problem, shows up on the first tool call as a tool error:

### Invalid API Credentials
```
Error executing tool get_balance: Binance rejected the request (code -2014): API-key format invalid.
```

### Network Issues
```
Error executing tool get_balance: Binance request failed: ...
```

If the Binance client cannot be created at all (for example Binance is unreachable during its initial ping), the client only sees `Error executing tool <name>`; the cause is in the server log.

## Production Deployment

### Docker Configuration

```dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install the package
RUN pip install binance-mcp-server

# Set environment variables
ENV BINANCE_TESTNET=false

# Command to run the server (STDIO)
CMD ["binance-mcp-server"]
```

```bash
# Run with environment variables; -i keeps stdin open for the STDIO transport
docker run -i -e BINANCE_API_KEY="your_key" \
           -e BINANCE_API_SECRET="your_secret" \
           -e BINANCE_TESTNET="false" \
           your-binance-mcp-server
```

### Environment-Specific Configuration

#### Development
```bash
# Development environment: testnet, debug logs
export BINANCE_TESTNET="true"
python -m binance_mcp_server.server --log-level DEBUG
```

#### Production
```bash
# Production environment
export BINANCE_TESTNET="false"
binance-mcp-server
```

### Health Checks

The server provides basic health checking through configuration validation:

```python
from binance_mcp_server.config import BinanceConfig

def health_check():
    try:
        config = BinanceConfig()
        if config.is_valid():
            return {"status": "healthy", "testnet": config.testnet}
        else:
            return {"status": "unhealthy", "errors": config.get_validation_errors()}
    except Exception as e:
        return {"status": "error", "message": str(e)}
```

## Troubleshooting Configuration

### Common Issues

#### 1. Environment Variables Not Set
**Problem**: Variables set in terminal but not visible to the process

**Solutions**:
- Use `.env` file instead
- Check if variables are exported: `export VARIABLE=value`
- Restart terminal/IDE after setting variables

#### 2. Wrong Testnet Setting
**Problem**: Using production keys with testnet or vice versa

**Solutions**:
- Verify `BINANCE_TESTNET` matches your API key type
- Testnet keys only work with testnet endpoints
- Production keys only work with production endpoints

#### 3. API Key Permissions
**Problem**: API operations failing due to insufficient permissions

**Solutions**:
- Check API key permissions in Binance account
- Enable "Reading" and "Spot Trading" permissions
- Avoid enabling "Withdrawals" unless necessary

#### 4. IP Restrictions
**Problem**: API calls failing due to IP restrictions

**Solutions**:
- Add your server IP to allowed list in Binance
- Remove IP restrictions for testing
- Use VPN if server IP changes frequently

### Configuration Testing

Test your configuration before deployment:

```bash
# Opens a web UI where you can call get_ticker_price (read-only)
npx @modelcontextprotocol/inspector binance-mcp-server --binance-testnet
```

Expected result (structured content of a successful call):
```json
{
  "symbol": "BTCUSDT",
  "price": "42350.50000000"
}
```

Amounts are decimal strings, exactly as Binance sends them.
