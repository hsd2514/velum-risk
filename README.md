# Velum — Conversational Risk-Desk Copilot

Velum is an AI copilot for trading desks that answers what-if questions instantly. Name a macro event and Velum propagates the shock through a live causal knowledge graph onto your portfolio — returning net impact, worst positions, and hedge suggestions in seconds through plain chat.

Built entirely on the Lemma platform for the Gappy AI Hackathon.

**Live app:** https://velum-app.apps.lemma.work

---

## The Problem

When a macro event hits, portfolio managers have no fast way to understand how it ripples through their specific book. Bloomberg gives prices, not causality. Research takes hours. By the time the picture is clear, the market has already moved.

Market risk is a graph problem. Events cause sector moves which cause stock moves. But traders have no queryable causal map connected to their actual positions. Velum builds and maintains that map, and lets traders query it through conversation.

---

## What It Does

Type a question in plain English and Velum reasons over your portfolio:

| Command | What it does |
|---|---|
| `/pulse oil to $120` | Propagates the shock through the graph, scores every holding, returns net impact + hedge |
| `/radar` | Ranks all known macro risks by portfolio exposure, surfaces blind spots |
| `/flow fed rate hike` | Generates ranked LONG/SHORT trade ideas from a shock |
| `/anticipate rupee -5%` | Models directional moves across holdings for any driver |
| `/calendar` | Maps upcoming catalysts to graph-linked holdings |
| `/map RELIANCE.NS` | Shows upstream drivers and downstream impacts for any node |
| `/portfolio` | Lists current holdings with weights |
| `/lint` | Checks graph health, finds orphan nodes and broken strands |

Results export to Google Docs or Notion in one message. The same agent runs on Telegram.

---

## Architecture

Velum is built on five Lemma primitives working together.

**Tables (Datastore)**

| Table | Purpose |
|---|---|
| `nodes` | Graph entities: companies, sectors, commodities, countries, indicators |
| `strands` | Causal links with weight, sign (helps/hurts), lag, and evidence |
| `holdings` | Portfolio positions with ticker and weight |
| `pulses` | Completed event propagation results including traversed subgraph for rendering |

**Pod Functions**

| Function | Purpose |
|---|---|
| `run_pulse` | BFS graph traversal with strongest-path severity propagation, maps onto holdings, writes a pulse row |
| `add_strand` | Adds new causal links during conversation so the graph grows in real time |
| `get_market_data` | Fetches live prices and metadata via yfinance |

**Agent**

The `risk-analyst` agent runs with POD and WEB_SEARCH toolsets, explicit grants on all tables and functions, and auto permission mode so tool calls never interrupt the conversation. Eight slash commands are defined with precise tool-call patterns and speed rules.

**App**

Single-page frontend with a live D3.js force-directed knowledge graph (nodes coloured by type, edges by sign), a pulse heatmap panel, and a portfolio exposure panel. Embeds the Lemma `lemma-agent-thread` web component for chat.

**Surfaces and Connectors**

Telegram surface routes to the agent for mobile access. Notion, Google Docs, Gmail, and Airtable are connected via `connector.use` grants so the agent can export analysis directly from chat.

---

## How the Pulse Engine Works

`run_pulse` does BFS over the strands adjacency list starting from the matched event node:

- **Severity** propagates as the product of strand weights times a decay factor per hop
- **Sign** is the product of strand signs along the path (a helps->hurts chain becomes a net headwind)
- **Lag** is the slowest hop on the dominant path

Each holding is scored by looking up its ticker in the propagated severity map. Net portfolio impact is the sum of weight * severity * sign across all holdings. The full traversed subgraph is saved to the `pulses` table for the app to render live.

---

## External Tools

| Tool | Purpose |
|---|---|
| yfinance | Live market prices inside `get_market_data` |
| D3.js | Force-directed graph visualisation in the frontend |
| marked.js | Markdown rendering inside chat bubbles |
| Lemma Web Search | Live macro news and earnings date lookups |
| Telegram Bot API | Via Lemma native Telegram surface |
| Google Docs API | Via Lemma connector for exporting analysis |
| Notion API | Via Lemma connector for exporting analysis |

No external LLM APIs. Model is provided by Lemma's agent runtime.

---

## Setup

```bash
# Clone and import the pod
git clone https://github.com/hsd2514/velum-risk
cd velum-risk

# Set env vars
export LEMMA_POD_ID=<your-pod-id>
export LEMMA_ORG_ID=<your-org-id>

# Import everything
lemma pods import .
```

Seed the graph after import:

```bash
lemma records import nodes   ./seed/nodes.jsonl
lemma records import strands ./seed/strands.jsonl
lemma records import holdings ./seed/holdings.jsonl
```

Test the pulse engine:

```bash
lemma functions run run_pulse --data '{"event":"oil shock"}'
lemma agents run risk-analyst "What if oil spikes to $120?"
```
