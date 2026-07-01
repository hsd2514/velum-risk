"""India pack — incremental seed (stdlib only).

Adds Indian companies, India-specific indicators/events, and the strands wiring
them in (including links to existing nodes like commodity:oil, country:IN, sectors).
All node_keys here are NEW, so importing this does not duplicate the base seed.
Holdings are rewritten to a global+India book (caller clears holdings first).

Run:  python seed/india.py   ->  writes india.nodes.jsonl / india.strands.jsonl / holdings_global.jsonl
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))

COMPANIES = {
    "RELIANCE.NS": ("Reliance Industries", "energy"),
    "TCS.NS": ("Tata Consultancy Services", "technology"),
    "INFY.NS": ("Infosys", "technology"),
    "HDFCBANK.NS": ("HDFC Bank", "financials"),
    "ICICIBANK.NS": ("ICICI Bank", "financials"),
    "TATAMOTORS.NS": ("Tata Motors", "consumer_discretionary"),
    "ONGC.NS": ("Oil & Natural Gas Corp", "energy"),
    "BHARTIARTL.NS": ("Bharti Airtel", "communication_services"),
    "SUNPHARMA.NS": ("Sun Pharmaceutical", "healthcare"),
    "ADANIENT.NS": ("Adani Enterprises", "industrials"),
}
INDICATORS = {"indicator:rbi_repo_rate": "RBI Repo Rate", "indicator:inr": "Indian Rupee (USD/INR)"}
EVENTS = {"event:rupee_crisis": "Rupee Depreciation", "event:rbi_rate_hike": "RBI Rate Hike", "event:monsoon_failure": "Monsoon Failure"}

nodes = []
for k, n in INDICATORS.items(): nodes.append({"node_key": k, "name": n, "node_type": "indicator"})
for k, n in EVENTS.items(): nodes.append({"node_key": k, "name": n, "node_type": "event"})
for tk, (nm, _) in COMPANIES.items(): nodes.append({"node_key": tk, "name": nm, "node_type": "company", "ticker": tk})

S = []
def s(a, b, r, w, sg, lg, e): S.append({"source": a, "target": b, "relationship": r, "weight": w, "sign": sg, "lag": lg, "evidence": e})

for tk, (nm, sec) in COMPANIES.items():
    s(tk, f"sector:{sec}", "belongs_to_sector", 1.0, 1, "immediate", "NSE/GICS classification")
    s(tk, "country:IN", "domiciled_in", 1.0, 1, "immediate", "Listed on NSE India")

# oil / energy
s("ONGC.NS", "commodity:oil", "produces", 0.9, 1, "immediate", "ONGC is India's largest crude producer")
s("RELIANCE.NS", "commodity:oil", "refining_margin_on", 0.55, 1, "weeks", "Reliance refining gains on crude spreads")
s("commodity:oil", "TATAMOTORS.NS", "cost_input_to", 0.55, -1, "weeks", "Fuel + input costs weigh on autos")

# rates
s("indicator:rbi_repo_rate", "sector:financials", "directly_impacts", 0.85, 1, "weeks", "Repo rate moves bank margins")
s("event:rbi_rate_hike", "indicator:rbi_repo_rate", "increases", 1.0, 1, "immediate", "RBI hikes the repo rate")
s("event:rbi_rate_hike", "HDFCBANK.NS", "benefits", 0.7, 1, "weeks", "Higher rates lift bank NIM")
s("event:rbi_rate_hike", "ICICIBANK.NS", "benefits", 0.7, 1, "weeks", "Higher rates lift bank NIM")
s("event:rbi_rate_hike", "TATAMOTORS.NS", "hurts", 0.55, -1, "weeks", "Costlier auto loans dent demand")

# rupee
s("event:rupee_crisis", "indicator:inr", "weakens", 0.9, 1, "immediate", "INR depreciates vs USD")
s("event:rupee_crisis", "TCS.NS", "benefits", 0.75, 1, "weeks", "IT exporter earns in USD")
s("event:rupee_crisis", "INFY.NS", "benefits", 0.75, 1, "weeks", "IT exporter earns in USD")
s("event:rupee_crisis", "SUNPHARMA.NS", "benefits", 0.6, 1, "weeks", "Pharma exporter earns in USD")
s("event:rupee_crisis", "RELIANCE.NS", "hurts", 0.5, -1, "weeks", "Higher crude import bill in INR")
s("event:rupee_crisis", "TATAMOTORS.NS", "hurts", 0.55, -1, "weeks", "Imported components cost more")

# monsoon
s("event:monsoon_failure", "sector:consumer_staples", "hurts", 0.7, -1, "quarters", "Weak rural demand")
s("event:monsoon_failure", "indicator:cpi", "raises", 0.7, 1, "quarters", "Food inflation spikes")
s("event:monsoon_failure", "HDFCBANK.NS", "hurts", 0.4, -1, "quarters", "Rural credit stress")

# tie global oil shock into India
s("event:oil_shock", "ONGC.NS", "benefits", 0.8, 1, "days", "Crude upcycle lifts ONGC")
s("event:oil_shock", "RELIANCE.NS", "benefits", 0.5, 1, "days", "Refining + upstream exposure")
s("event:oil_shock", "TATAMOTORS.NS", "hurts", 0.5, -1, "weeks", "Fuel cost + demand drag")
s("event:oil_shock", "event:rupee_crisis", "triggers", 0.5, 1, "weeks", "Oil import bill widens deficit, pressures INR")

holdings = [
    {"ticker": "AAPL", "name": "Apple Inc.", "weight": 0.12},
    {"ticker": "NVDA", "name": "NVIDIA Corp.", "weight": 0.12},
    {"ticker": "XOM", "name": "Exxon Mobil", "weight": 0.10},
    {"ticker": "JPM", "name": "JPMorgan Chase", "weight": 0.08},
    {"ticker": "RELIANCE.NS", "name": "Reliance Industries", "weight": 0.12},
    {"ticker": "TCS.NS", "name": "Tata Consultancy Services", "weight": 0.12},
    {"ticker": "HDFCBANK.NS", "name": "HDFC Bank", "weight": 0.10},
    {"ticker": "ONGC.NS", "name": "Oil & Natural Gas Corp", "weight": 0.08},
    {"ticker": "TATAMOTORS.NS", "name": "Tata Motors", "weight": 0.08},
    {"ticker": "INFY.NS", "name": "Infosys", "weight": 0.08},
]

def dump(name, rows):
    with open(os.path.join(HERE, name), "w", encoding="utf-8") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    print(f"wrote {len(rows):3d} -> {name}")

dump("india.nodes.jsonl", nodes)
dump("india.strands.jsonl", S)
dump("holdings_global.jsonl", holdings)
