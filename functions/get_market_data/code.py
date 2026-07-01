#input_type_name: GetMarketDataInput
#output_type_name: GetMarketDataResult
#function_name: get_market_data
#python_packages: yfinance

"""Live market data for a ticker via Yahoo Finance, for grounding analysis."""

from pydantic import BaseModel
from lemma_sdk import FunctionContext, Pod


class GetMarketDataInput(BaseModel):
    ticker: str


class GetMarketDataResult(BaseModel):
    ticker: str
    ok: bool
    price: float | None = None
    currency: str | None = None
    pe_ratio: float | None = None
    market_cap: float | None = None
    sector: str | None = None
    name: str | None = None
    change_pct: float | None = None
    error: str | None = None


async def get_market_data(ctx: FunctionContext, data: GetMarketDataInput) -> GetMarketDataResult:
    import yfinance as yf

    tkr = data.ticker.strip().upper()
    try:
        info = yf.Ticker(tkr).info or {}
    except Exception as e:  # network / rate-limit
        return GetMarketDataResult(ticker=tkr, ok=False, error=str(e)[:200])

    price = info.get("currentPrice") or info.get("regularMarketPrice")
    if not info or price is None:
        return GetMarketDataResult(ticker=tkr, ok=False, error="no data")

    prev = info.get("previousClose")
    change = round((price - prev) / prev * 100, 2) if (price and prev) else None

    return GetMarketDataResult(
        ticker=tkr, ok=True,
        price=price, currency=info.get("currency"),
        pe_ratio=info.get("trailingPE"), market_cap=info.get("marketCap"),
        sector=info.get("sector"), name=info.get("shortName") or info.get("longName"),
        change_pct=change,
    )
