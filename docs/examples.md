# Usage Examples

This guide provides practical examples of using the Binance MCP Server tools in various scenarios.

Each example shows the tool name and its arguments, and for some the structured result the tool returns. Results are typed JSON objects (no `success`/`data` wrapper). Amounts are decimal strings exactly as Binance sends them, for example `"42350.50000000"`. See the [API Reference](api-reference.md) for every field.

## Getting Started Examples

### Basic Market Data

#### Get Current Bitcoin Price
```json
{
  "tool": "spot_get_ticker_price",
  "arguments": {
    "symbol": "BTCUSDT"
  }
}
```

**Response:**
```json
{
  "symbol": "BTCUSDT",
  "price": "42350.50000000"
}
```

#### Get 24-Hour Market Statistics
```json
{
  "tool": "spot_get_ticker",
  "arguments": {
    "symbol": "ETHUSDT"
  }
}
```

**Response (abridged):**
```json
{
  "symbol": "ETHUSDT",
  "price_change": "-12.40000000",
  "price_change_percent": "-0.493",
  "last_price": "2501.60000000",
  "high_price": "2540.00000000",
  "low_price": "2488.10000000",
  "volume": "182345.12340000",
  "open_time": 1704000000000,
  "close_time": 1704086399999,
  "count": 1048576
}
```

**Use case**: Track daily performance, price changes, and trading volume.

## Trading Examples

!!! warning "Real money"
    `spot_create_order` places a real order unless the server runs with `BINANCE_TESTNET=true`. It is annotated as destructive so MCP clients can ask before running it.

### Placing Orders

`side` and `order_type` are uppercase values. Which other arguments are required depends on the order type:

| `order_type` | `price` | `stop_price` | `time_in_force` |
|--------------|---------|--------------|-----------------|
| `MARKET` | ignored | ignored | ignored |
| `LIMIT` | required | ignored | optional, default `GTC` |
| `LIMIT_MAKER` | required | ignored | ignored |
| `STOP_LOSS`, `TAKE_PROFIT` | ignored | required | ignored |
| `STOP_LOSS_LIMIT`, `TAKE_PROFIT_LIMIT` | required | required | optional, default `GTC` |

`time_in_force` is `GTC` (until canceled), `IOC` (fill what is possible, cancel the rest) or `FOK` (fill completely or cancel).

#### Market Buy Order
```json
{
  "tool": "spot_create_order",
  "arguments": {
    "symbol": "BTCUSDT",
    "side": "BUY",
    "order_type": "MARKET",
    "quantity": 0.001
  }
}
```

**Response (abridged):**
```json
{
  "symbol": "BTCUSDT",
  "orderId": 28,
  "orderListId": -1,
  "clientOrderId": "6gCrw2kRUAF9CvJDGP16IP",
  "status": "FILLED",
  "type": "MARKET",
  "side": "BUY",
  "timeInForce": "GTC",
  "price": "0.00000000",
  "origQty": "0.00100000",
  "executedQty": "0.00100000",
  "cummulativeQuoteQty": "42.35050000",
  "transactTime": 1704067200000,
  "fills": [
    {"price": "42350.50000000", "qty": "0.00100000", "commission": "0.00000100", "commissionAsset": "BTC", "tradeId": 56}
  ]
}
```

**Use case**: Buy Bitcoin immediately at current market price.

#### Limit Sell Order
```json
{
  "tool": "spot_create_order",
  "arguments": {
    "symbol": "ETHUSDT",
    "side": "SELL",
    "order_type": "LIMIT",
    "quantity": 0.5,
    "price": 2500.00
  }
}
```

**Use case**: Sell Ethereum when price reaches $2,500. The order stays open until canceled (`time_in_force` defaults to `GTC`).

#### Immediate-or-Cancel Limit Order
```json
{
  "tool": "spot_create_order",
  "arguments": {
    "symbol": "ETHUSDT",
    "side": "BUY",
    "order_type": "LIMIT",
    "quantity": 0.5,
    "price": 2480.00,
    "time_in_force": "IOC"
  }
}
```

**Use case**: Buy up to 0.5 ETH at $2,480 or better right now, without leaving an open order.

### Order Management

#### Check Order History
```json
{
  "tool": "spot_get_orders",
  "arguments": {
    "symbol": "BTCUSDT",
    "start_time": 1704000000000,
    "end_time": 1704086400000
  }
}
```

Times are Unix timestamps in **milliseconds**. `end_time` must not be before `start_time`, and they can be at most 24 hours apart. Omit both to get the most recent orders.

**Use case**: Review all Bitcoin orders from one day.

## Portfolio Management Examples

### Account Monitoring

#### Check All Balances
```json
{
  "tool": "spot_get_balance",
  "arguments": {}
}
```

**Example Response:**
```json
{
  "balances": {
    "BTC": {"free": "0.12345678", "locked": "0.00000000"},
    "ETH": {"free": "2.50000000", "locked": "0.50000000"},
    "USDT": {"free": "1234.56000000", "locked": "100.00000000"}
  }
}
```

Only assets with a non-zero free or locked balance are included.

**Use case**: Monitor portfolio composition and available funds.

#### Get Account Snapshot
```json
{
  "tool": "spot_get_account_snapshot",
  "arguments": {
    "account_type": "SPOT"
  }
}
```

**Example Response (abridged):**
```json
{
  "code": 200,
  "msg": "",
  "snapshotVos": [
    {
      "type": "spot",
      "updateTime": 1576281599000,
      "data": {
        "totalAssetOfBtc": "0.09942700",
        "balances": [{"asset": "BTC", "free": "0.09905021", "locked": "0.00000000"}]
      }
    }
  ]
}
```

`account_type` is `SPOT`, `MARGIN` or `FUTURES`. This tool always calls the production API, even in testnet mode.

**Use case**: Generate portfolio reports and track account performance over time.

### Futures Trading

#### Check Positions
```json
{
  "tool": "futures_get_position_info",
  "arguments": {}
}
```

**Example Response (abridged):**
```json
{
  "positions": [
    {
      "symbol": "ADAUSDT",
      "positionSide": "BOTH",
      "positionAmt": "30",
      "entryPrice": "0.385",
      "markPrice": "0.41047590",
      "unRealizedProfit": "0.76427700",
      "liquidationPrice": "0",
      "notional": "12.31427700",
      "marginAsset": "USDT",
      "maintMargin": "0.08004280",
      "adl": 2,
      "updateTime": 1720736417660
    }
  ]
}
```

**Use case**: Monitor open futures positions, margin and liquidation prices.

#### Check P&L
```json
{
  "tool": "futures_get_pnl",
  "arguments": {}
}
```

**Example Response:**
```json
{
  "assets": {
    "USDT": {
      "walletBalance": "23.72469206",
      "unrealizedProfit": "0.76427700",
      "marginBalance": "24.48896906",
      "availableBalance": "23.10897821"
    }
  }
}
```

**Use case**: Track unrealized profit and available margin per asset.

## Market Analysis Examples

### Order Book Analysis

#### Get Market Depth
```json
{
  "tool": "spot_get_order_book",
  "arguments": {
    "symbol": "BTCUSDT",
    "limit": 20
  }
}
```

**Example Response (abridged):**
```json
{
  "symbol": "BTCUSDT",
  "lastUpdateId": 1027024,
  "bids": [
    {"price": "42350.00000000", "quantity": "1.50000000"},
    {"price": "42349.50000000", "quantity": "2.10000000"}
  ],
  "asks": [
    {"price": "42350.50000000", "quantity": "2.10000000"},
    {"price": "42351.00000000", "quantity": "1.80000000"}
  ],
  "bidCount": 20,
  "askCount": 20,
  "spread": "0.50000000",
  "spreadPercent": 0.0011806375442739079,
  "bestBid": {"price": "42350.00000000", "quantity": "1.50000000"},
  "bestAsk": {"price": "42350.50000000", "quantity": "2.10000000"}
}
```

Bids are sorted best (highest) first, asks best (lowest) first. `spreadPercent` is a ratio, so it is a number rather than a decimal string. `limit` is 1–5000; Binance's default is 100.

**Use case**: Analyze market liquidity and find optimal entry/exit points.

### Trading Pair Discovery

#### List Available Assets
```json
{
  "tool": "spot_get_available_assets",
  "arguments": {}
}
```

Returns `{"assets": {...}, "count": ...}` with one entry per trading pair, including its status, allowed order types and `filters` (tick size, lot size, minimum notional). The response is large.

**Use case**: Discover trading pairs, and check a pair's `LOT_SIZE` and `PRICE_FILTER` before placing an order.

## Transaction History Examples

The wallet tools use Binance `/sapi` endpoints, which have no testnet: they always call production, even in testnet mode.

### Deposit Tracking

#### Check Bitcoin Deposits
```json
{
  "tool": "wallet_get_deposit_history",
  "arguments": {
    "coin": "BTC"
  }
}
```

**Example Response (abridged):**
```json
{
  "deposits": [
    {
      "id": "769800519366885376",
      "coin": "BTC",
      "amount": "0.00100000",
      "network": "BTC",
      "status": 1,
      "address": "bc1q...",
      "txId": "98A3EA560C6B...",
      "insertTime": 1661493146000,
      "confirmTimes": "1/1"
    }
  ]
}
```

`status`: 0 pending, 1 success, 2 rejected, 6 credited but cannot withdraw yet, 7 wrong deposit, 8 waiting for user confirmation.

**Use case**: Verify incoming Bitcoin transfers and deposit confirmations.

#### Get Deposit Address
```json
{
  "tool": "wallet_get_deposit_address",
  "arguments": {
    "coin": "ETH"
  }
}
```

**Example Response:**
```json
{
  "coin": "ETH",
  "address": "0xb1fCa7AdB2Ff7Bd5f8b8b8b8b8b8b8b8b8b8b8b8",
  "tag": "",
  "url": "https://etherscan.io/address/0xb1fCa7AdB2Ff7Bd5f8b8b8b8b8b8b8b8b8b8b8b8"
}
```

**Use case**: Get the deposit address for receiving Ethereum.

### Withdrawal Monitoring

#### Check Withdrawal Status
```json
{
  "tool": "wallet_get_withdraw_history",
  "arguments": {
    "coin": "USDT"
  }
}
```

**Example Response (abridged):**
```json
{
  "withdrawals": [
    {
      "id": "b6ae22b3aa844210a7041aee7589627c",
      "coin": "USDT",
      "amount": "8.91000000",
      "transactionFee": "0.004",
      "network": "ETH",
      "status": 6,
      "address": "0x94df8b352de7f46f64b01d3666bf6e936e44ce60",
      "txId": "0xb5ef8c13b968a406cc62a93a8bd80f9e...",
      "applyTime": "2019-10-12 11:12:02"
    }
  ]
}
```

`status`: 0 email sent, 1 cancelled, 2 awaiting approval, 3 rejected, 4 processing, 5 failure, 6 completed. `applyTime` is UTC.

**Use case**: Track outgoing USDT transfers and withdrawal status.

## Fee Analysis Examples

### Trading Cost Calculation

#### Get Trading Fees
```json
{
  "tool": "spot_get_fee_info",
  "arguments": {
    "symbol": "BTCUSDT"
  }
}
```

**Example Response:**
```json
{
  "fees": [
    {
      "symbol": "BTCUSDT",
      "makerCommission": "0.001",
      "takerCommission": "0.001",
      "makerCommissionPercent": "0.1000%",
      "takerCommissionPercent": "0.1000%"
    }
  ],
  "count": 1,
  "requested_symbol": "BTCUSDT"
}
```

Omit `symbol` to get fees for all pairs (large response). This tool always calls the production API, even in testnet mode.

**Use case**: Calculate trading costs and optimize order types (maker vs taker).

## Advanced Scenarios

### Automated Trading Bot

Here's an example workflow for a simple trading bot:

#### 1. Check Market Conditions
```json
{
  "tool": "spot_get_ticker",
  "arguments": {"symbol": "BTCUSDT"}
}
```

#### 2. Analyze Order Book
```json
{
  "tool": "spot_get_order_book",
  "arguments": {"symbol": "BTCUSDT", "limit": 10}
}
```

#### 3. Check Available Balance
```json
{
  "tool": "spot_get_balance",
  "arguments": {}
}
```

#### 4. Place Strategic Order
```json
{
  "tool": "spot_create_order",
  "arguments": {
    "symbol": "BTCUSDT",
    "side": "BUY",
    "order_type": "LIMIT",
    "quantity": 0.001,
    "price": 42000.0
  }
}
```

#### 5. Monitor Order Status
```json
{
  "tool": "spot_get_orders",
  "arguments": {"symbol": "BTCUSDT"}
}
```

### Portfolio Rebalancing

#### 1. Get Current Portfolio
```json
{
  "tool": "spot_get_balance",
  "arguments": {}
}
```

#### 2. Check Current Prices
```json
{
  "tool": "spot_get_ticker_price",
  "arguments": {"symbol": "BTCUSDT"}
}
```

```json
{
  "tool": "spot_get_ticker_price",
  "arguments": {"symbol": "ETHUSDT"}
}
```

#### 3. Calculate Rebalancing Trades
Based on portfolio percentages and current values. Parse amounts with a decimal type (for example Python's `Decimal`) rather than float to keep them exact.

#### 4. Execute Rebalancing Orders
```json
{
  "tool": "spot_create_order",
  "arguments": {
    "symbol": "BTCUSDT",
    "side": "SELL",
    "order_type": "MARKET",
    "quantity": 0.01
  }
}
```

### Risk Management

#### 1. Monitor Futures Positions
```json
{
  "tool": "futures_get_position_info",
  "arguments": {}
}
```

#### 2. Check Liquidation History
```json
{
  "tool": "futures_get_liquidation_history",
  "arguments": {}
}
```

#### 3. Set Stop-Loss Orders
```json
{
  "tool": "spot_create_order",
  "arguments": {
    "symbol": "BTCUSDT",
    "side": "SELL",
    "order_type": "STOP_LOSS_LIMIT",
    "quantity": 0.001,
    "stop_price": 40000.0,
    "price": 39900.0
  }
}
```

**Use case**: When the price falls to $40,000, place a limit sell at $39,900. Use `STOP_LOSS` with only `stop_price` to sell at market instead.

## Error Handling Examples

### Tool Errors

Failures come back as MCP tool errors: the result has `is_error: true`, no structured content, and a text message that starts with `Error executing tool <name>`.

**Binance rejected the request** (the Binance error code is included):
```
Error executing tool spot_create_order: Binance rejected the request (code -2010): Account has insufficient balance for requested action.
```

**Invalid input caught by the server:**
```
Error executing tool spot_create_order: Invalid input: price is required for LIMIT orders
```

**Invalid argument caught by the input schema** (before anything is sent to Binance):
```
Error executing tool spot_create_order: 1 validation error for spot_create_orderArguments
side
  Input should be 'BUY' or 'SELL' [type=literal_error, input_value='buy', input_type=str]
```

**Unexpected failure** (details are only in the server log):
```
Error executing tool spot_get_balance
```

**Common errors and solutions:**

1. **Insufficient Balance** (`code -2010`)
   - Check balance before placing orders
   - Adjust order quantity

2. **Invalid Symbol** (`code -1121`)
   - Use the pair without a separator (e.g. "BTCUSDT", not "BTC/USDT")
   - Check the `spot_get_available_assets` list

3. **Filter failures** (`code -1013`, e.g. `Filter failure: LOT_SIZE`)
   - Round `quantity` to the pair's `stepSize` and `price` to its `tickSize` (see `spot_get_available_assets`)

4. **Rate Limit Exceeded** (`Rate limit exceeded. Retry in a few seconds.`)
   - Wait before retrying
   - Implement exponential backoff

### Validation Examples

#### Symbol Validation
```json
// ✅ Correct
{"symbol": "BTCUSDT"}
{"symbol": "btcusdt"}     // normalized to BTCUSDT
{"symbol": "1INCHUSDT"}   // pairs may start with a digit

// ❌ Incorrect
{"symbol": "BTC/USDT"}    // separators are rejected
{"symbol": "BT"}          // at least 3 characters
```

#### Order Side Validation
```json
// ✅ Correct
{"side": "BUY"}
{"side": "SELL"}

// ❌ Incorrect
{"side": "buy"}
{"side": "Buy"}
```

#### Unknown Arguments
```json
// ❌ Rejected with "Extra inputs are not permitted"
{"symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET", "qty": 0.001}
```

## Integration Examples

### Claude Desktop Integration

Add to your Claude Desktop configuration:

```json
{
  "mcpServers": {
    "binance": {
      "command": "binance-mcp-server",
      "args": [],
      "env": {
        "BINANCE_API_KEY": "your_key",
        "BINANCE_API_SECRET": "your_secret",
        "BINANCE_TESTNET": "true"
      }
    }
  }
}
```

### Python Integration

Use the MCP Python SDK client. It can run the server in memory, launch it over STDIO, or connect to a running HTTP server:

```python
import asyncio
from mcp import Client

# In memory (no transport):      from binance_mcp_server import mcp; Client(mcp)
# Running HTTP server:            Client("http://localhost:8000/mcp")
#   started with: binance-mcp-server --transport streamable-http

async def main():
    async with Client("http://localhost:8000/mcp") as client:
        result = await client.call_tool("spot_get_ticker_price", {"symbol": "BTCUSDT"})
        if result.is_error:
            print("Error:", result.content[0].text)
        else:
            print("BTC price:", result.structured_content["price"])

asyncio.run(main())
```

### MCP Inspector

For manual testing, the MCP Inspector lists the tools with their schemas and lets you call them from a browser:

```bash
npx @modelcontextprotocol/inspector binance-mcp-server --binance-testnet
```

## Best Practices

### 1. Always Use Testnet First
```bash
export BINANCE_TESTNET="true"
```

Spot and futures tools then use the testnet. Wallet tools, `spot_get_account_snapshot` and `spot_get_fee_info` have no testnet and still call production.

### 2. Check `is_error` Before Processing
```python
if result.is_error:
    message = result.content[0].text
    # Handle error
else:
    data = result.structured_content
    # Process data
```

### 3. Implement Retry Logic
```python
import asyncio

async def retry_tool_call(client, tool_name, arguments, max_retries=3):
    for attempt in range(max_retries):
        result = await client.call_tool(tool_name, arguments)
        if not result.is_error:
            return result
        if "Rate limit exceeded" in result.content[0].text:
            await asyncio.sleep(2 ** attempt)  # Exponential backoff
            continue
        return result  # Non-retryable error
    return result
```

### 4. Keep Amounts Exact
```python
from decimal import Decimal

price = Decimal(result.structured_content["price"])  # not float(...)
```

### 5. Monitor Rate Limits
- The server allows 1200 tool calls per 60 seconds per process
- Binance's own request-weight limits also apply (`code -1003` when exceeded)
- Implement request queuing for high-frequency applications

These examples provide a foundation for building cryptocurrency trading applications, portfolio management tools, and market analysis systems using the Binance MCP Server.
