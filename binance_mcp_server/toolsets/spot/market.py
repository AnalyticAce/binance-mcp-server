"""Spot market data: public prices, statistics, order books and trading rules."""

from decimal import Decimal
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field

from binance_mcp_server.core.client import get_client
from binance_mcp_server.core.registry import Risk, tool
from binance_mcp_server.core.types import DecimalStr, OrderTypeName, Symbol, UnixMs
from binance_mcp_server.core.validation import validate_limit_parameter, validate_symbol


class TickerPrice(BaseModel):
    symbol: str = Field(description="Trading pair, e.g. 'BTCUSDT'.")
    price: DecimalStr = Field(description="Last traded price in the quote asset.")


@tool("spot", Risk.READ, "Ticker Price")
def get_ticker_price(symbol: Symbol) -> TickerPrice:
    """Get the latest traded price for a trading pair."""
    return TickerPrice.model_validate(get_client().get_symbol_ticker(symbol=validate_symbol(symbol)))


class Ticker24h(BaseModel):
    symbol: str = Field(description="Trading pair, e.g. 'BTCUSDT'.")
    price_change: DecimalStr = Field(description="Absolute price change over the window.")
    price_change_percent: DecimalStr = Field(description="Price change over the window, in percent.")
    weighted_avg_price: DecimalStr = Field(description="Volume-weighted average price.")
    prev_close_price: DecimalStr = Field(description="Close price of the previous window.")
    last_price: DecimalStr = Field(description="Last traded price.")
    bid_price: DecimalStr = Field(description="Best bid price.")
    ask_price: DecimalStr = Field(description="Best ask price.")
    open_price: DecimalStr = Field(description="Price at the start of the window.")
    high_price: DecimalStr = Field(description="Highest price in the window.")
    low_price: DecimalStr = Field(description="Lowest price in the window.")
    volume: DecimalStr = Field(description="Traded volume in the base asset.")
    quote_volume: DecimalStr = Field(description="Traded volume in the quote asset.")
    open_time: UnixMs = Field(description="Window start, Unix ms.")
    close_time: UnixMs = Field(description="Window end, Unix ms.")
    count: int = Field(ge=0, description="Number of trades in the window.")


@tool("spot", Risk.READ, "24h Ticker Statistics")
def get_ticker(symbol: Symbol) -> Ticker24h:
    """Get 24-hour rolling price statistics (change, high/low, volume) for a trading pair."""
    t = get_client().get_ticker(symbol=validate_symbol(symbol))
    return Ticker24h(
        symbol=t["symbol"],
        price_change=t["priceChange"],
        price_change_percent=t["priceChangePercent"],
        weighted_avg_price=t["weightedAvgPrice"],
        prev_close_price=t["prevClosePrice"],
        last_price=t["lastPrice"],
        bid_price=t["bidPrice"],
        ask_price=t["askPrice"],
        open_price=t["openPrice"],
        high_price=t["highPrice"],
        low_price=t["lowPrice"],
        volume=t["volume"],
        quote_volume=t["quoteVolume"],
        open_time=t["openTime"],
        close_time=t["closeTime"],
        count=t["count"],
    )


class PriceLevel(BaseModel):
    price: DecimalStr = Field(description="Price in the quote asset.")
    quantity: DecimalStr = Field(description="Quantity in the base asset available at this price.")


class OrderBook(BaseModel):
    symbol: str = Field(description="Trading pair, e.g. 'BTCUSDT'.")
    lastUpdateId: int = Field(description="Binance order book update id.")
    bids: list[PriceLevel] = Field(description="Bids, best (highest) first.")
    asks: list[PriceLevel] = Field(description="Asks, best (lowest) first.")
    bidCount: int = Field(ge=0, description="Number of bid levels returned.")
    askCount: int = Field(ge=0, description="Number of ask levels returned.")
    spread: Optional[DecimalStr] = Field(description="Best ask minus best bid; null if a side is empty.")
    spreadPercent: Optional[float] = Field(description="Spread as a percent of the best bid (a ratio, not an amount); null if a side is empty.")
    bestBid: Optional[PriceLevel] = Field(default=None, description="Highest bid; null if there are no bids.")
    bestAsk: Optional[PriceLevel] = Field(default=None, description="Lowest ask; null if there are no asks.")


@tool("spot", Risk.READ, "Order Book")
def get_order_book(
    symbol: Symbol,
    limit: Annotated[Optional[int], Field(description="Price levels per side. Binance default is 100.", ge=1, le=5000)] = None,
) -> OrderBook:
    """Get the current order book (bids and asks), best price, and spread for a trading pair."""
    params = {"symbol": validate_symbol(symbol)}
    validated_limit = validate_limit_parameter(limit, max_limit=5000)
    if validated_limit is not None:
        params["limit"] = validated_limit

    book = get_client().get_order_book(**params)
    bids = sorted(book["bids"], key=lambda level: Decimal(level[0]), reverse=True)
    asks = sorted(book["asks"], key=lambda level: Decimal(level[0]))

    spread = spread_percent = None
    if bids and asks:
        best_bid, best_ask = Decimal(bids[0][0]), Decimal(asks[0][0])
        spread = format(best_ask - best_bid, "f")
        spread_percent = float((best_ask - best_bid) / best_bid * 100) if best_bid > 0 else None

    levels = lambda side: [PriceLevel(price=p, quantity=q) for p, q in side]  # noqa: E731
    return OrderBook(
        symbol=params["symbol"],
        lastUpdateId=book["lastUpdateId"],
        bids=levels(bids),
        asks=levels(asks),
        bidCount=len(bids),
        askCount=len(asks),
        spread=spread,
        spreadPercent=spread_percent,
        bestBid=levels(bids[:1])[0] if bids else None,
        bestAsk=levels(asks[:1])[0] if asks else None,
    )


SymbolStatus = Literal["PRE_TRADING", "TRADING", "POST_TRADING", "END_OF_DAY", "HALT", "AUCTION_MATCH", "BREAK"]


class SymbolFilter(BaseModel):
    """One trading rule. `filterType` says which of the other fields are set."""

    filterType: str = Field(description=(
        "PRICE_FILTER, PERCENT_PRICE, PERCENT_PRICE_BY_SIDE, LOT_SIZE, MARKET_LOT_SIZE, MIN_NOTIONAL, NOTIONAL, "
        "ICEBERG_PARTS, MAX_NUM_ORDERS, MAX_NUM_ALGO_ORDERS, MAX_NUM_ICEBERG_ORDERS, MAX_POSITION or TRAILING_DELTA."
    ))
    # PRICE_FILTER
    minPrice: Optional[DecimalStr] = Field(default=None, description="PRICE_FILTER: lowest allowed price.")
    maxPrice: Optional[DecimalStr] = Field(default=None, description="PRICE_FILTER: highest allowed price.")
    tickSize: Optional[DecimalStr] = Field(default=None, description="PRICE_FILTER: price must be a multiple of this.")
    # LOT_SIZE / MARKET_LOT_SIZE
    minQty: Optional[DecimalStr] = Field(default=None, description="LOT_SIZE / MARKET_LOT_SIZE: smallest quantity.")
    maxQty: Optional[DecimalStr] = Field(default=None, description="LOT_SIZE / MARKET_LOT_SIZE: largest quantity.")
    stepSize: Optional[DecimalStr] = Field(default=None, description="LOT_SIZE / MARKET_LOT_SIZE: quantity must be a multiple of this.")
    # MIN_NOTIONAL / NOTIONAL
    minNotional: Optional[DecimalStr] = Field(default=None, description="MIN_NOTIONAL / NOTIONAL: smallest price x quantity.")
    maxNotional: Optional[DecimalStr] = Field(default=None, description="NOTIONAL: largest price x quantity.")
    applyToMarket: Optional[bool] = Field(default=None, description="MIN_NOTIONAL: whether it applies to MARKET orders.")
    applyMinToMarket: Optional[bool] = Field(default=None, description="NOTIONAL: whether minNotional applies to MARKET orders.")
    applyMaxToMarket: Optional[bool] = Field(default=None, description="NOTIONAL: whether maxNotional applies to MARKET orders.")
    avgPriceMins: Optional[int] = Field(default=None, description="Minutes of average price used by percent and notional filters; 0 = last price.")
    # PERCENT_PRICE / PERCENT_PRICE_BY_SIDE
    multiplierUp: Optional[DecimalStr] = Field(default=None, description="PERCENT_PRICE: max price as a multiple of the average price.")
    multiplierDown: Optional[DecimalStr] = Field(default=None, description="PERCENT_PRICE: min price as a multiple of the average price.")
    bidMultiplierUp: Optional[DecimalStr] = Field(default=None, description="PERCENT_PRICE_BY_SIDE: max BUY price multiple.")
    bidMultiplierDown: Optional[DecimalStr] = Field(default=None, description="PERCENT_PRICE_BY_SIDE: min BUY price multiple.")
    askMultiplierUp: Optional[DecimalStr] = Field(default=None, description="PERCENT_PRICE_BY_SIDE: max SELL price multiple.")
    askMultiplierDown: Optional[DecimalStr] = Field(default=None, description="PERCENT_PRICE_BY_SIDE: min SELL price multiple.")
    # Count limits
    limit: Optional[int] = Field(default=None, description="ICEBERG_PARTS: max parts of an iceberg order.")
    maxNumOrders: Optional[int] = Field(default=None, description="MAX_NUM_ORDERS: max open orders on the pair.")
    maxNumAlgoOrders: Optional[int] = Field(default=None, description="MAX_NUM_ALGO_ORDERS: max open stop / take-profit orders.")
    maxNumIcebergOrders: Optional[int] = Field(default=None, description="MAX_NUM_ICEBERG_ORDERS: max open iceberg orders.")
    maxPosition: Optional[DecimalStr] = Field(default=None, description="MAX_POSITION: max base asset position.")
    # TRAILING_DELTA (basis points)
    minTrailingAboveDelta: Optional[int] = Field(default=None, description="TRAILING_DELTA: min delta above, in BIPS.")
    maxTrailingAboveDelta: Optional[int] = Field(default=None, description="TRAILING_DELTA: max delta above, in BIPS.")
    minTrailingBelowDelta: Optional[int] = Field(default=None, description="TRAILING_DELTA: min delta below, in BIPS.")
    maxTrailingBelowDelta: Optional[int] = Field(default=None, description="TRAILING_DELTA: max delta below, in BIPS.")


class SymbolInfo(BaseModel):
    symbol: str = Field(description="Trading pair, e.g. 'BTCUSDT'.")
    status: SymbolStatus = Field(description="Trading status; orders are accepted only in TRADING.")
    baseAsset: str = Field(description="Asset being bought or sold, e.g. 'BTC'.")
    baseAssetPrecision: int = Field(description="Decimal places supported for the base asset.")
    quoteAsset: str = Field(description="Asset prices are quoted in, e.g. 'USDT'.")
    quoteAssetPrecision: int = Field(description="Decimal places supported for the quote asset.")
    orderTypes: list[OrderTypeName] = Field(description="Order types allowed on this pair.")
    icebergAllowed: bool = Field(description="Whether iceberg orders are allowed.")
    ocoAllowed: bool = Field(description="Whether OCO order lists are allowed.")
    quoteOrderQtyMarketAllowed: bool = Field(description="Whether MARKET orders may be sized in the quote asset.")
    allowTrailingStop: bool = Field(description="Whether trailing stop orders are allowed.")
    isSpotTradingAllowed: bool = Field(description="Whether spot trading is enabled.")
    isMarginTradingAllowed: bool = Field(description="Whether margin trading is enabled.")
    filters: list[SymbolFilter] = Field(description="Trading rules that every order must pass.")
    permissionSets: list[list[str]] = Field(default_factory=list, description="Account permissions that may trade this pair, e.g. [['SPOT']].")


class ExchangeAssets(BaseModel):
    assets: dict[str, SymbolInfo] = Field(description="Symbol info keyed by trading pair.")
    count: int = Field(ge=0, description="Number of trading pairs.")


@tool("spot", Risk.READ, "Exchange Info")
def get_available_assets() -> ExchangeAssets:
    """Get exchange trading rules and metadata for every listed trading pair. The response is large."""
    info = get_client().get_exchange_info()
    assets = {s["symbol"]: s for s in info["symbols"]}
    return ExchangeAssets(assets=assets, count=len(assets))
