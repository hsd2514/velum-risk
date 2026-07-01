#input_type_name: ExportToDocInput
#output_type_name: ExportToDocResult
#function_name: export_to_doc

"""Export markdown to Google Docs or Notion via direct Lemma API call."""

import os
import httpx
from pydantic import BaseModel
from lemma_sdk import FunctionContext

GOOGLE_DOCS_ACCOUNT = "019f1cf8-1b3d-77c3-8fd2-3d3a23bee1a3"
NOTION_ACCOUNT      = "019f1cf9-dc93-71ff-bdb2-53347b01cb22"
BASE_URL            = "https://api.lemma.work"


class ExportToDocInput(BaseModel):
    title: str
    content: str                     # markdown text
    destination: str = "google_docs" # "google_docs" or "notion"
    notion_parent_id: str = ""       # Notion page/DB ID (required for Notion)


class ExportToDocResult(BaseModel):
    url: str
    destination: str
    title: str


def _run_connector(org_id: str, token: str, auth_config: str, operation: str,
                   payload: dict, account_id: str) -> dict:
    url = f"{BASE_URL}/organizations/{org_id}/connectors/{auth_config}/operations/{operation}/execute"
    resp = httpx.post(
        url,
        json={"payload": payload, "account_id": account_id},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


async def export_to_doc(ctx: FunctionContext, data: ExportToDocInput) -> ExportToDocResult:
    token  = os.environ["LEMMA_TOKEN"]
    org_id = os.environ["LEMMA_ORG_ID"]
    dest   = data.destination.lower().strip()

    if dest == "notion":
        if not data.notion_parent_id:
            raise ValueError(
                "notion_parent_id is required for Notion export. "
                "Ask the user to paste their Notion page URL and extract the ID "
                "(32 hex chars after the last dash in the URL)."
            )
        r = _run_connector(org_id, token, "notion", "NOTION_CREATE_NOTION_PAGE",
                           {"parent_id": data.notion_parent_id,
                            "title": data.title,
                            "markdown": data.content},
                           NOTION_ACCOUNT)
        result = r.get("result") or r
        url = result.get("url") or result.get("display_url") or "https://notion.so"

    else:  # google_docs
        r = _run_connector(org_id, token, "google_docs", "GOOGLEDOCS_CREATE_DOCUMENT_MARKDOWN",
                           {"title": data.title, "markdown_content": data.content},
                           GOOGLE_DOCS_ACCOUNT)
        result = r.get("result") or r
        url = result.get("display_url") or result.get("url") or "https://docs.google.com"

    return ExportToDocResult(url=url, destination=dest, title=data.title)
