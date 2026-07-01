"""Generate JSONL seed files for the velum-risk pod (stdlib only).

Run:  python seed/gen.py
Then: seed/seed.sh  (imports the JSONL into the pod tables)

Invariant: every company node's node_key == its ticker, so holdings map onto
graph severities directly.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

SECTORS = {
    "sector:technology": "Technology",
    "sector:energy": "Energy",
    "sector:financials": "Financials",
    "sector:consumer_discretionary": "Consumer Discretionary",
    "sector:consumer_staples": "Consumer Staples",
    "sector:industrials": "Industrials",
    "sector:materials": "Materials",
    "sector:communication_services": "Communication Services",
    "sector:real_estate": "Real Estate",
    "sector:utilities": "Utilities",
    "sector:healthcare": "Healthcare",
}
COUNTRIES = {
    "country:US": "United States", "country:KR": "South Korea",
    "country:TW": "Taiwan", "country:CN": "China", "country:SA": "Saudi Arabia",
}
COMMODITIES = {
    "commodity:oil": "Crude Oil", "commodity:gold": "Gold",
    "commodity:lithium": "Lithium", "commodity:natural_gas": "Natural Gas",
    "commodity:copper": "Copper",
}
INDICATORS = {
    "indicator:fed_funds_rate": "Federal Funds Rate", "indicator:cpi": "CPI Inflation",
    "indicator:10y_yield": "10Y Treasury Yield", "indicator:dxy": "US Dollar Index",
    "indicator:vix": "Volatility Index",
}
EVENTS = {
    "event:oil_shock": "Oil Shock",
    "event:rate_hike": "Interest Rate Hike",
    "event:semiconductor_shortage": "Semiconductor Shortage",
    "event:middle_east_conflict": "Middle East Conflict",
    "event:trade_war": "US-China Trade War",
    "event:recession": "Recession",
}
COMPANIES = {
    "AAPL": "Apple Inc.", "MSFT": "Microsoft Corp.", "NVDA": "NVIDIA Corp.",
    "TSM": "Taiwan Semiconductor", "TSLA": "Tesla Inc.", "XOM": "Exxon Mobil",
    "CVX": "Chevron Corp.", "JPM": "JPMorgan Chase", "BAC": "Bank of America",
    "GOOGL": "Alphabet Inc.", "AMZN": "Amazon.com", "META": "Meta Platforms",
    "AVGO": "Broadcom Inc.", "DAL": "Delta Air Lines", "UAL": "United Airlines",
}

nodes = []
for key, name in SECTORS.items():
    nodes.append({"node_key": key, "name": name, "node_type": "sector"})
for key, name in COUNTRIES.items():
    nodes.append({"node_key": key, "name": name, "node_type": "country"})
for key, name in COMMODITIES.items():
    nodes.append({"node_key": key, "name": name, "node_type": "commodity"})
for key, name in INDICATORS.items():
    nodes.append({"node_key": key, "name": name, "node_type": "indicator"})
for key, name in EVENTS.items():
    nodes.append({"node_key": key, "name": name, "node_type": "event"})
for tkr, name in COMPANIES.items():
    nodes.append({"node_key": tkr, "name": name, "node_type": "company", "ticker": tkr})

S = []  # (source, target, relationship, weight, sign, lag, evidence)

# sector membership
sect = {
    "AAPL": "technology", "MSFT": "technology", "NVDA": "technology", "TSM": "technology",
    "AVGO": "technology", "GOOGL": "communication_services", "META": "communication_services",
    "AMZN": "consumer_discretionary", "TSLA": "consumer_discretionary",
    "XOM": "energy", "CVX": "energy", "JPM": "financials", "BAC": "financials",
    "DAL": "industrials", "UAL": "industrials",
}
for tkr, s in sect.items():
    S.append((tkr, f"sector:{s}", "belongs_to_sector", 1.0, 1, "immediate", "GICS classification"))

# domicile
dom = {"TSM": "TW", "AAPL": "US", "MSFT": "US", "XOM": "US", "JPM": "US"}
for tkr, c in dom.items():
    S.append((tkr, f"country:{c}", "domiciled_in", 1.0, 1, "immediate", "SEC/exchange filing"))

# supply chain
S.append(("TSM", "AAPL", "supplies_chips_to", 0.9, 1, "weeks", "TSMC fabricates Apple A/M-series silicon"))
S.append(("TSM", "NVDA", "supplies_chips_to", 0.9, 1, "weeks", "TSMC fabricates NVIDIA GPUs"))
S.append(("TSM", "AVGO", "supplies_chips_to", 0.85, 1, "weeks", "TSMC fabricates Broadcom chips"))
S.append(("commodity:lithium", "TSLA", "supply_chain_input", 0.85, 1, "quarters", "EV battery cell dependency"))
S.append(("commodity:oil", "DAL", "cost_input_to", 0.8, -1, "weeks", "Jet fuel is a major airline cost"))
S.append(("commodity:oil", "UAL", "cost_input_to", 0.8, -1, "weeks", "Jet fuel is a major airline cost"))

# producers
S.append(("XOM", "commodity:oil", "produces", 0.95, 1, "immediate", "Exxon is a major integrated oil producer"))
S.append(("CVX", "commodity:oil", "produces", 0.92, 1, "immediate", "Chevron is a major oil producer"))
S.append(("commodity:oil", "sector:energy", "primary_commodity", 0.95, 1, "immediate", "Oil drives energy-sector revenue"))
S.append(("commodity:natural_gas", "sector:utilities", "fuel_input", 0.7, -1, "weeks", "Gas prices move utility input costs"))
S.append(("commodity:copper", "sector:industrials", "input_to", 0.6, -1, "quarters", "Copper is a core industrial input"))

# macro indicators -> sectors
S.append(("indicator:fed_funds_rate", "sector:technology", "inversely_impacts", 0.75, -1, "weeks", "Higher rates compress growth valuations"))
S.append(("indicator:fed_funds_rate", "sector:financials", "directly_impacts", 0.9, 1, "weeks", "Rate changes move bank net interest margin"))
S.append(("indicator:fed_funds_rate", "sector:real_estate", "inversely_impacts", 0.85, -1, "weeks", "Mortgage costs rise with rates"))
S.append(("indicator:10y_yield", "sector:technology", "inversely_impacts", 0.7, -1, "weeks", "Long rates discount future tech cash flows"))
S.append(("indicator:cpi", "indicator:fed_funds_rate", "drives", 0.8, 1, "quarters", "Hot CPI pushes the Fed to hike"))
S.append(("indicator:dxy", "sector:materials", "inversely_impacts", 0.5, -1, "weeks", "Strong dollar weighs on commodities"))

# events
def ev(e, t, rel, w, sign, lag, why):
    S.append((f"event:{e}", t, rel, w, sign, lag, why))

ev("oil_shock", "commodity:oil", "spikes_price_of", 0.95, 1, "immediate", "Oil shock raises crude prices")
ev("oil_shock", "sector:energy", "benefits", 0.8, 1, "days", "Producers gain on higher prices")
ev("oil_shock", "sector:consumer_discretionary", "hurts", 0.7, -1, "weeks", "Fuel costs squeeze discretionary spend")
ev("oil_shock", "XOM", "benefits", 0.85, 1, "days", "Exxon revenue rises with oil")
ev("oil_shock", "CVX", "benefits", 0.82, 1, "days", "Chevron revenue rises with oil")

ev("middle_east_conflict", "event:oil_shock", "triggers", 0.85, 1, "immediate", "Regional conflict threatens oil supply")
ev("middle_east_conflict", "commodity:gold", "spikes_price_of", 0.7, 1, "days", "Safe-haven demand lifts gold")
ev("middle_east_conflict", "indicator:vix", "raises", 0.75, 1, "immediate", "Geopolitical risk spikes volatility")

ev("rate_hike", "indicator:fed_funds_rate", "increases", 1.0, 1, "immediate", "A hike is the funds rate rising")
ev("rate_hike", "sector:technology", "hurts", 0.75, -1, "weeks", "Higher rates compress growth stocks")
ev("rate_hike", "sector:financials", "benefits", 0.7, 1, "weeks", "Banks earn more on net interest margin")

ev("semiconductor_shortage", "TSM", "increases_demand_for", 0.9, 1, "weeks", "TSMC pricing power rises in shortage")
ev("semiconductor_shortage", "TSLA", "hurts", 0.8, -1, "weeks", "Tesla output constrained by chips")
ev("semiconductor_shortage", "AAPL", "hurts", 0.7, -1, "weeks", "iPhone build delayed by chip constraints")
ev("semiconductor_shortage", "NVDA", "hurts", 0.6, -1, "weeks", "GPU supply constrained")

ev("trade_war", "TSM", "hurts", 0.75, -1, "quarters", "Tariffs/export controls hit Taiwan chips")
ev("trade_war", "commodity:copper", "hurts", 0.5, -1, "quarters", "Trade slowdown cuts industrial demand")
ev("trade_war", "indicator:dxy", "raises", 0.55, 1, "weeks", "Risk-off lifts the dollar")

ev("recession", "indicator:fed_funds_rate", "lowers", 0.7, -1, "quarters", "Fed cuts into a downturn")
ev("recession", "sector:consumer_discretionary", "hurts", 0.85, -1, "quarters", "Discretionary spend falls in recession")
ev("recession", "sector:financials", "hurts", 0.7, -1, "quarters", "Credit losses rise in recession")
ev("recession", "indicator:vix", "raises", 0.8, 1, "weeks", "Recession fear spikes volatility")

strands = [
    {"source": s, "target": t, "relationship": r, "weight": w, "sign": sg, "lag": lg, "evidence": e}
    for (s, t, r, w, sg, lg, e) in S
]

holdings = [
    {"ticker": "AAPL", "name": "Apple Inc.", "weight": 0.22},
    {"ticker": "NVDA", "name": "NVIDIA Corp.", "weight": 0.18},
    {"ticker": "XOM", "name": "Exxon Mobil", "weight": 0.15},
    {"ticker": "JPM", "name": "JPMorgan Chase", "weight": 0.15},
    {"ticker": "TSLA", "name": "Tesla Inc.", "weight": 0.10},
    {"ticker": "DAL", "name": "Delta Air Lines", "weight": 0.10},
    {"ticker": "TSM", "name": "Taiwan Semiconductor", "weight": 0.10},
]


def dump(name, rows):
    path = os.path.join(HERE, name)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"wrote {len(rows):3d} -> {name}")


dump("nodes.jsonl", nodes)
dump("strands.jsonl", strands)
dump("holdings.jsonl", holdings)
