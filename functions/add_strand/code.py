#input_type_name: AddStrandInput
#output_type_name: AddStrandResult
#function_name: add_strand

"""Record a researched finding into the knowledge graph.

Upserts the source and target nodes by node_key, then creates or replaces the
directed strand between them. This is how the risk-analyst agent makes its
research durable and citable instead of just talking about it.
"""

from pydantic import BaseModel
from lemma_sdk import FunctionContext, Pod

_TYPES = {"company", "sector", "commodity", "country", "indicator", "event"}


class NodeSpec(BaseModel):
    node_key: str
    name: str
    node_type: str = "company"
    ticker: str | None = None


class AddStrandInput(BaseModel):
    source: NodeSpec
    target: NodeSpec
    relationship: str
    weight: float = 0.7          # 0..1 strength
    sign: int = 1               # +1 source helps target, -1 hurts
    lag: str = "days"           # immediate | days | weeks | quarters
    evidence: str = ""
    source_url: str | None = None


class AddStrandResult(BaseModel):
    ok: bool
    strand_id: str
    created_nodes: list[str]
    replaced: bool


def _upsert_node(pod: Pod, by_key: dict, spec: NodeSpec, created: list[str]) -> None:
    nt = spec.node_type if spec.node_type in _TYPES else "company"
    if spec.node_key in by_key:
        return
    row = {"node_key": spec.node_key, "name": spec.name, "node_type": nt}
    if spec.ticker:
        row["ticker"] = spec.ticker
    pod.table("nodes").create(row)
    by_key[spec.node_key] = row
    created.append(spec.node_key)


async def add_strand(ctx: FunctionContext, data: AddStrandInput) -> AddStrandResult:
    pod = Pod.from_env()

    node_rows = pod.records.list("nodes", limit=2000).to_dict()["items"]
    by_key = {n["node_key"]: n for n in node_rows}

    created: list[str] = []
    _upsert_node(pod, by_key, data.source, created)
    _upsert_node(pod, by_key, data.target, created)

    weight = max(0.0, min(1.0, data.weight))
    sign = 1 if data.sign >= 0 else -1

    # replace an existing strand with the same source/target/relationship
    existing = pod.records.list("strands", limit=5000, filter=[
        {"field": "source", "op": "eq", "value": data.source.node_key},
        {"field": "target", "op": "eq", "value": data.target.node_key},
        {"field": "relationship", "op": "eq", "value": data.relationship},
    ]).to_dict()["items"]

    payload = {
        "source": data.source.node_key, "target": data.target.node_key,
        "relationship": data.relationship, "weight": weight, "sign": sign,
        "lag": data.lag, "evidence": data.evidence or "",
        "source_url": data.source_url or "",
    }

    if existing:
        sid = existing[0]["id"]
        pod.table("strands").update(sid, payload)
        return AddStrandResult(ok=True, strand_id=str(sid), created_nodes=created, replaced=True)

    row = pod.table("strands").create(payload)
    return AddStrandResult(ok=True, strand_id=str(row["id"]), created_nodes=created, replaced=False)
