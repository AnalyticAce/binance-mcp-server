# Security Best Practices

This document describes the security measures in the Binance MCP Server and the practices you should follow when running it.

## Overview

This page describes the protections the server actually enforces, and what remains your responsibility. Each item below is backed by code in `server.py` and `utils.py` and covered by `tests/test_error_handling.py`.

## Security Features

### 1. Credential Management

✅ **Environment variables**
- Credentials come from `BINANCE_API_KEY` / `BINANCE_API_SECRET` (or a `.env` file), or from `--api-key` / `--api-secret`
- `binance-mcp-server` refuses to start if either is missing
- No credentials in source code, and credentials are not written to logs

⚠️ **Prefer environment variables to CLI flags.** `--api-key` and `--api-secret` are visible to other users through the process list.

```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"
export BINANCE_TESTNET="true"  # Recommended for development
```

✅ **Testnet works end to end for spot and futures.** With `BINANCE_TESTNET=true` (or `--binance-testnet`), spot calls go to `testnet.binance.vision` and USD-M futures calls go to `testnet.binancefuture.com`.

⚠️ **Wallet endpoints have no testnet.** `get_deposit_address`, `get_deposit_history`, `get_withdraw_history`, `get_account_snapshot` and `get_fee_info` use Binance `/sapi` endpoints and always call production. They are read-only.

### 2. Input Validation

Arguments are validated twice before anything is sent to Binance.

✅ **Schema validation (every tool)**
- Each tool publishes a JSON input schema with types, enums, ranges and patterns
- Unknown arguments are rejected (`additionalProperties: false`), so a misspelled or unsupported argument is never silently dropped
- Symbols must match `^[A-Za-z0-9]{3,20}$` and coins `^[A-Za-z0-9]{2,20}$`, which blocks injection-style strings such as `BTCUSDT' OR 1=1--`, `../../etc/passwd` or `BTC&network=ETH`
- `side`, `order_type`, `time_in_force` and `account_type` only accept their documented uppercase values
- `quantity`, `price` and `stop_price` must be greater than 0; order book `limit` must be 1–5000; timestamps must be ≥ 0

✅ **Server-side validators (`core/validation.py`)**
- `validate_symbol`: normalizes to uppercase, 3–20 alphanumeric characters, not purely numeric (pairs such as `1INCHUSDT` are valid)
- `validate_positive_number`, `validate_limit_parameter`, `validate_and_get_order_side`, `validate_and_get_order_type`
- `create_order` requires `price` for LIMIT, LIMIT_MAKER and the `*_LIMIT` types, and `stop_price` for the stop-loss and take-profit types
- `get_orders` requires `end_time ≥ start_time` and at most 24 hours between them

### 3. Order Safety

- Write tools are off by default. `BINANCE_ALLOW_TRADING` registers order and account-settings tools; `BINANCE_ALLOW_FUNDS` registers tools that move funds. Tools that are not enabled are not registered, so the model cannot call them.
- Order and fund tools (`spot_create_order`, every `*_execute` tool) are annotated `destructive_hint=True`, `idempotent_hint=False`, so MCP clients can ask the user first. Read tools are annotated read-only.
- Only the parameters an order type needs are sent; for example `price` is dropped for MARKET orders.
- Prices and quantities are sent in plain decimal notation (`0.00001`, never `1e-05`).
- There is **no** maximum order size or confirmation step inside the server. Use testnet and API key permissions to limit risk.

### 4. Error Handling & Information Protection

Failures reach the client as MCP tool errors (`is_error: true`). The message starts with `Error executing tool <name>`.

✅ **Errors the AI can act on** carry a short explanation:
```
Error executing tool create_order: Invalid input: price is required for LIMIT orders
Error executing tool create_order: Binance rejected the request (code -2010): Account has insufficient balance for requested action.
Error executing tool get_balance: Binance request failed: ...
Error executing tool get_ticker_price: Rate limit exceeded. Retry in a few seconds.
```

✅ **Redaction**: these messages pass through `_sanitize_error_message`, which replaces long alphanumeric strings (32+ characters, such as API keys) and `api key=…`, `secret…`, `token…` and `password…` patterns with `[REDACTED]`.

✅ **Masking**: any other exception (a missing configuration at call time, a network error during client setup, malformed Binance data, a bug) is returned only as:
```
Error executing tool get_balance
```
Nothing follows the tool name. The full traceback is written to the server log (stderr), not sent to the client.

### 5. Rate Limiting

✅ **In-process limiter**
- 1200 calls per 60-second sliding window, shared by all tools in the process
- When the limit is hit the tool fails before calling Binance
- The limit counts calls, not Binance request weight, and is not shared between processes. Binance's own limits still apply and come back as `Binance rejected the request (code -1003): ...`.

### 6. Network Exposure

⚠️ **HTTP and SSE transports have no authentication.** Anyone who can reach the port can call every tool, including `create_order`. The default host is `localhost`; do not bind to `0.0.0.0` or expose the port on a network. Use STDIO for MCP clients whenever possible.

### 7. Logging

- Logs go to stderr at INFO level
- Rejected arguments are logged by name only (`Tool 'create_order' rejected arguments: ['side']`)
- Tool errors are logged with the same redacted message the client receives; unexpected errors are logged with a traceback

## Not Enforced

`binance_mcp_server/security.py` contains helpers that are **not** applied to tool calls:

- `SecurityMiddleware` (injection-pattern and request-size checks) and `secure_tool_wrapper` are unused.
- `security_audit_log` (`SECURITY_EVENT` log lines) only runs once at startup of the alternative entry point `python -m binance_mcp_server.server`, not per tool call.
- `MCP_RATE_LIMIT_ENABLED`, `MCP_MAX_REQUESTS_PER_MINUTE`, `MCP_INPUT_VALIDATION` and `MCP_LOG_SECURITY` are read only by `SecurityConfig` on that same entry point, to print warnings. They do not change the rate limiter or validation.
- `validate_api_credentials` (rejects keys or secrets under 32 characters and placeholder values like `your_key`) only runs on `python -m binance_mcp_server.server`, not on `binance-mcp-server`.

## Configuration Options

### Environment Variables

| Variable | Description | Default | Security Impact |
|----------|-------------|---------|-----------------|
| `BINANCE_API_KEY` | Binance API key | **Required** | ⚠️ Critical |
| `BINANCE_API_SECRET` | Binance API secret | **Required** | ⚠️ Critical |
| `BINANCE_TESTNET` | Use testnet (`true` to enable) | `false` | 🛡️ Recommended for dev |

## Security Checklist

### Development Environment

- [ ] Use testnet for all development and testing (`BINANCE_TESTNET=true`)
- [ ] Never commit API credentials to version control
- [ ] Use `.env` files for local development (git-ignored)
- [ ] Keep HTTP/SSE transports on `localhost`

### Production Environment

- [ ] Use API keys with the minimum permissions (no withdrawals)
- [ ] Restrict API keys to your server's IP address
- [ ] Pass credentials through environment variables, not CLI flags
- [ ] Prefer the STDIO transport; never expose HTTP/SSE on a network
- [ ] Review server logs for repeated tool errors
- [ ] Rotate credentials regularly

### API Security

- [ ] Restrict API key permissions to required operations only
- [ ] Use IP whitelisting when possible
- [ ] Monitor API usage in your Binance account
- [ ] Keep dependencies up to date

## Security Monitoring

### Log Monitoring

Watch the server's stderr log for:

```
mcp.server.mcpserver.server - INFO - Tool 'create_order' rejected arguments: [...]
mcp.server.mcpserver.server - INFO - Tool '<name>' failed: 'Error executing tool <name>: Binance rejected the request (code ...)'
mcp.server.mcpserver.server - ERROR - Tool '<name>' raised an unexpected exception
```

### Common Security Patterns to Watch

1. **Repeated rejected arguments** - Possible probing, or a client sending the wrong schema
2. **Rate limit errors** - Potential abuse or a runaway agent loop
3. **Authentication errors (-2014, -2015)** - Wrong, revoked or IP-restricted keys
4. **Unexpected `create_order` calls** - Possible prompt injection; check what the agent was reading

## Incident Response

### If API Keys Are Compromised

1. **Immediately disable** the compromised API key in Binance
2. **Generate new credentials** with proper security
3. **Review server logs and Binance account history** for suspicious activity
4. **Update environment variables** across all deployments
5. **Monitor account** for unauthorized transactions

### If Server Is Compromised

1. **Shut down** the MCP server immediately
2. **Rotate all credentials** (API keys, secrets)
3. **Review system logs** for evidence of compromise
4. **Patch and update** all dependencies
5. **Conduct security audit** before restart

## Regular Security Maintenance

### Monthly Tasks

- [ ] Review and rotate API credentials
- [ ] Update dependencies and security patches
- [ ] Review server logs for anomalies

### Quarterly Tasks

- [ ] Conduct comprehensive security audit
- [ ] Review and update security documentation
- [ ] Penetration testing (if applicable)
- [ ] Security training updates

## Support & Reporting

For security issues or questions:

- **Create a security issue** (mark as confidential)
- **Email:** [dossehdosseh14@gmail.com](mailto:dossehdosseh14@gmail.com)
- **Include:** Detailed description, steps to reproduce, impact assessment

---

**⚠️ Remember: When in doubt about security, choose the more restrictive option.**
