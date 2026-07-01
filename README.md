# Velum — Risk-Desk Event Impact Monitor

A Lemma pod that turns a financial **knowledge graph** into a live risk tool. Name an
event ("oil shock", "rate hike", "Mideast conflict") and Velum **propagates the shock**
through weighted relationships between companies, sectors, commodities, indicators and
countries — then maps it onto the desk's **portfolio**, grounds it in **live market
data**, and returns a ranked, citable risk read with hedges.

Reimagined from the `velum` Python agent (a financial knowledge-graph research harness)
into a deployed, multi-user Lemma product for the Gappy AI hackathon.

- **Live app:** https://velum-app.apps.lemma.work
- **Pod:** `velum-risk` (`019f1944-7975-7555-9ea5-6326693ab394`)

## Hero moment
Open the app → click **Oil Shock**. Within seconds the graph lights up: crude reddens,
**XOM/CVX glow green** (beneficiaries), **airlines (DAL/UAL) glow red** (headwinds), and
the **Portfolio panel** ranks the book by signed P&L impact — Delta is the worst hit,
Exxon the natural hedge, net **+0.05**. The analyst's read (with live XOM/DAL prices and
hedge ideas) fills in beside it. Nobody touched a spreadsheet.

## Architecture

| Layer | Resource | Role |
|---|---|---|
| Data | `nodes`, `strands` (shared) | the knowledge graph (entity + weighted/signed/lagged relationship) |
| Data | `holdings` (shared) | the desk's portfolio; a company's `node_key` == its ticker |
| Data | `pulses` (shared) | one saved event-impact analysis per run (impacted list + portfolio impact + traversed subgraph) |
| Automation | `run_pulse` (fn) | strongest-path severity propagation + sign + lag, maps onto holdings, writes a `pulses` row |
| Automation | `get_market_data` (fn) | live price/P-E/sector via Yahoo Finance (`yfinance`) |
| Automation | `add_strand` (fn) | record a researched finding (upsert nodes + strand) |
| Automation | `risk-analyst` (agent) | runs the pulse, grounds in market data + web research, returns structured `output_schema` |
| Interface | `velum-app` (HTML app) | the hero UI: live force-graph + pulse heatmap + portfolio panel + analyst read |
| Interface | Telegram surface | *(optional, template)* same analyst in chat |

## Import / rebuild from scratch

```bash
lemma pods create velum-risk --org <org> --description "Risk-desk event impact monitor"
lemma pods import ./velum-risk --pod velum-risk        # tables -> functions -> agents -> app
```

## Seed (records + file contents don't travel in bundles — run after import)

```bash
python seed/gen.py                                     # writes nodes/strands/holdings JSONL
lemma records import nodes    ./seed/nodes.jsonl    --pod velum-risk
lemma records import strands  ./seed/strands.jsonl  --pod velum-risk
lemma records import holdings ./seed/holdings.jsonl --pod velum-risk
# warm the demo so the app opens live:
lemma agents run risk-analyst "Run the impact analysis for event:oil_shock" --pod velum-risk
```

## Deploy the app

```bash
lemma apps deploy velum-app ./apps/velum-app/index.html --pod velum-risk --yes
```

## Per-layer verification

```bash
lemma functions run run_pulse --data '{"event":"oil shock"}' --pod velum-risk
lemma functions run get_market_data --data '{"ticker":"XOM"}' --pod velum-risk
lemma agents run risk-analyst "Crude is spiking toward \$120 — what does it mean for our book?" --pod velum-risk
```

**End-to-end success criterion:** an oil-shock pulse produces a `pulses` row whose
portfolio impact ranks DAL as the worst holding and XOM as a beneficiary (net positive),
and the app renders that cascade with the analyst's read.

## Manual / non-bundled setup

1. **Judge access (required).** Invite **ayush@gappy.ai** to the `velum-risk` pod
   (Lemma web UI -> pod -> Members -> invite) so the live app link is accessible.
2. **Telegram surface (optional).** No connectors are configured yet. To enable chat:
   create a bot via @BotFather -> `lemma connectors auth-configs create telegram` (paste
   token) -> create an account -> put its uuid into `payloads/telegram-surface.json`,
   move it to `surfaces/telegram/telegram.json`, and `lemma pods import ./surfaces/telegram`.

## Notes
- The graph is **extensible at runtime**: when the analyst's web research finds an
  exposure the graph is missing, it calls `add_strand` and the graph gets smarter.
- `run_pulse` ports velum's pulse engine: severity = strongest product of strand weights
  x decay/hop; sign = product of strand signs (a helps->hurts chain flips to a headwind);
  lag = the slowest hop on the dominant path.
