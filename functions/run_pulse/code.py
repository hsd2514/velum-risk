#input_type_name: RunPulseInput
#output_type_name: RunPulseResult
#function_name: run_pulse

"""Deterministic event-impact propagation over the strands graph.

Ports velum's pulse engine: from an event node, severity propagates along the
strongest path (product of strand weights x decay per hop); the sign (helps/hurts)
is the product of strand signs along that path; the lag is the slowest hop. Then
it maps severities onto the desk's holdings to get portfolio impact, and writes a
complete `pulses` row whose `graph` field is the traversed subgraph for the app.
"""

from collections import deque

from pydantic import BaseModel
from lemma_sdk import FunctionContext, Pod

_LAG_RANK = {"immediate": 0, "days": 1, "weeks": 2, "quarters": 3}


class RunPulseInput(BaseModel):
    event: str              # event node_key ("event:oil_shock"), or a name ("oil shock")
    decay: float = 0.85     # severity multiplier per hop
    min_severity: float = 0.05  # prune nodes weaker than this


class ImpactedNode(BaseModel):
    node_key: str
    name: str
    node_type: str
    severity: float
    sign: int               # +1 beneficiary, -1 headwind
    lag: str


class PortfolioLine(BaseModel):
    ticker: str
    weight: float
    severity: float
    sign: int
    contribution: float     # weight * severity * sign (signed exposure)


class RunPulseResult(BaseModel):
    pulse_id: str
    event: str
    resolved: bool
    impacted: list[ImpactedNode]
    portfolio: list[PortfolioLine]
    net_portfolio_impact: float
    status: str


def _slower(a: str, b: str) -> str:
    return a if _LAG_RANK.get(a, 1) >= _LAG_RANK.get(b, 1) else b


_STOP = {"the", "a", "an", "to", "of", "in", "on", "at", "by", "for", "and", "or",
         "if", "what", "whatif", "when", "impact", "shock", "spike", "spikes",
         "crisis", "event", "rises", "rise", "rising", "falls", "fall", "drops",
         "drop", "up", "down", "hits", "hit", "goes", "surge", "surges", "price",
         "prices", "my", "book", "portfolio", "is", "are", "my"}


def _tokens(s: str) -> set[str]:
    out = set()
    for raw in "".join(c if c.isalnum() else " " for c in (s or "").lower()).split():
        if raw.isdigit() or raw in _STOP or len(raw) < 2:
            continue
        out.add(raw)
    return out


# node types ranked as event-start candidates (events best, then macro drivers)
_TYPE_PREF = {"event": 3.0, "commodity": 2.0, "indicator": 2.0,
              "country": 1.5, "sector": 1.0, "company": 0.7}


def _resolve_event(ev: str, node_rows: list, nodes_by_key: dict):
    """Best-effort map of a free-text event phrase to a starting node_key.

    Handles exact keys, `event:<slug>` forms, and fuzzy token overlap against
    every node's key + name (so "oil to $120" -> commodity:oil / event:oil_shock,
    "rbi hikes rates" -> event:rbi_rate_hike, etc.)."""
    ev = (ev or "").strip()
    if not ev:
        return None
    # 1) exact / slugged key
    for cand in (ev, f"event:{ev.lower().replace(' ', '_')}",
                 ev.lower().replace(" ", "_")):
        if cand in nodes_by_key:
            return cand
    # 2) fuzzy token overlap
    q = _tokens(ev)
    if not q:
        return None
    best, best_score = None, 0.0
    for n in node_rows:
        key = n.get("node_key", "")
        cand = _tokens(n.get("name", "")) | _tokens(key.split(":")[-1])
        if not cand:
            continue
        shared = len(q & cand)
        if not shared:
            continue
        # recall over the node's own tokens, weighted by how "driver-like" it is
        score = (shared + shared / len(cand)) * _TYPE_PREF.get(n.get("node_type"), 0.5)
        if score > best_score:
            best, best_score = key, score
    return best


async def run_pulse(ctx: FunctionContext, data: RunPulseInput) -> RunPulseResult:
    pod = Pod.from_env()

    # --- load the graph from shared tables ---
    node_rows = pod.records.list("nodes", limit=2000).to_dict()["items"]
    strand_rows = pod.records.list("strands", limit=5000).to_dict()["items"]
    holding_rows = pod.records.list("holdings", limit=1000).to_dict()["items"]

    nodes_by_key = {n["node_key"]: n for n in node_rows}

    # adjacency: source -> list of (target, weight, sign, lag, relationship, evidence)
    adj: dict[str, list[tuple]] = {}
    for s in strand_rows:
        adj.setdefault(s["source"], []).append((
            s["target"], float(s.get("weight") or 1.0), int(s.get("sign") or 1),
            s.get("lag") or "days", s.get("relationship") or "", s.get("evidence") or "",
        ))

    # --- resolve the event to a start node_key (fuzzy, forgiving) ---
    ev = data.event.strip()
    start = _resolve_event(ev, node_rows, nodes_by_key)

    if start is None:
        row = pod.table("pulses").create({
            "event": ev, "status": "error",
            "summary": f"Could not resolve event '{ev}' to a node.",
            "impacted": [], "portfolio_impact": [], "graph": {"nodes": [], "strands": []},
        })
        return RunPulseResult(pulse_id=str(row["id"]), event=ev, resolved=False,
                              impacted=[], portfolio=[], net_portfolio_impact=0.0,
                              status="error")

    # --- propagate (strongest-path severity, sign product, slowest lag) ---
    sev = {start: 1.0}
    sign = {start: 1}
    lag = {start: "immediate"}
    touched_edges: list[tuple] = []
    seen_edges: set[tuple] = set()
    q: deque[str] = deque([start])
    while q:
        cur = q.popleft()
        cur_sev = sev[cur]
        for tgt, w, sg, lg, rel, evid in adj.get(cur, []):
            new = cur_sev * w * data.decay
            if new < data.min_severity:
                continue
            if (cur, tgt) not in seen_edges:
                seen_edges.add((cur, tgt))
                touched_edges.append((cur, tgt, w, sg, lg, rel, evid))
            if new > sev.get(tgt, 0.0):
                sev[tgt] = new
                sign[tgt] = sign[cur] * sg
                lag[tgt] = _slower(lag[cur], lg)
                q.append(tgt)

    # --- ranked impacted nodes (exclude the origin) ---
    impacted: list[ImpactedNode] = []
    for key, s in sorted(sev.items(), key=lambda kv: -kv[1]):
        if key == start:
            continue
        n = nodes_by_key.get(key, {})
        impacted.append(ImpactedNode(
            node_key=key, name=n.get("name", key), node_type=n.get("node_type", "company"),
            severity=round(s, 4), sign=sign.get(key, 1), lag=lag.get(key, "days"),
        ))

    # --- portfolio impact: each holding's company node_key == its ticker ---
    portfolio: list[PortfolioLine] = []
    net = 0.0
    for h in holding_rows:
        tkr = h["ticker"]
        s = sev.get(tkr, 0.0)
        sg = sign.get(tkr, 1)
        wt = float(h.get("weight") or 0.0)
        contribution = round(wt * s * sg, 4)
        net += contribution
        if s > 0:
            portfolio.append(PortfolioLine(ticker=tkr, weight=wt, severity=round(s, 4),
                                           sign=sg, contribution=contribution))
    portfolio.sort(key=lambda p: p.contribution)  # worst (most negative) first
    net = round(net, 4)

    # --- traversed subgraph for the app to render ---
    sub_keys = set(sev.keys())
    g_nodes = [{"node_key": k, "name": nodes_by_key.get(k, {}).get("name", k),
                "node_type": nodes_by_key.get(k, {}).get("node_type", "company"),
                "severity": round(sev[k], 4), "sign": sign.get(k, 1)} for k in sub_keys]
    g_strands = [{"source": s_, "target": t_, "weight": w_, "sign": sg_,
                  "relationship": rel_, "evidence": evid_}
                 for (s_, t_, w_, sg_, lg_, rel_, evid_) in touched_edges]

    summary = (f"{len(impacted)} nodes impacted by '{nodes_by_key.get(start, {}).get('name', ev)}'. "
               f"Net portfolio impact {net:+.3f}.")

    row = pod.table("pulses").create({
        "event": nodes_by_key.get(start, {}).get("name", ev),
        "status": "complete",
        "summary": summary,
        "impacted": [i.model_dump() for i in impacted],
        "portfolio_impact": {"net": net, "lines": [p.model_dump() for p in portfolio]},
        "graph": {"nodes": g_nodes, "strands": g_strands},
    })

    return RunPulseResult(
        pulse_id=str(row["id"]), event=ev, resolved=True,
        impacted=impacted, portfolio=portfolio, net_portfolio_impact=net,
        status="complete",
    )
