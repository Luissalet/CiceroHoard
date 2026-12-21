"""/api/agent/* — the bridge used by mcp_server.py (Bearer token from <DATA_DIR>/mcp-token)."""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from ..agent_tools import AGENT_INSTRUCTIONS, TOOLS, call_tool, tool_catalog
from ..hoard_link.agentkit import make_agent_router
from ..hoard_link.tokens import bearer_of, check_bearer, lookup_agent_token
from .deps import services


def _call(name: str, arguments: dict[str, Any], request: Request) -> Any:
    return call_tool(services(request), name, arguments, cap=True)


async def route_link_health(request: Request, call_next):
    """Handle the passive probe before shared call side effects."""
    if request.method != "POST" or request.url.path != "/api/agent/call":
        return await call_next(request)
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type and content_type != "application/json" and not (
        content_type.startswith("application/") and content_type.endswith("+json")
    ):
        return await call_next(request)
    try:
        body = await request.json()
    except ValueError:
        return await call_next(request)
    if not isinstance(body, dict) or body.get("name") != "cicero_link_health":
        return await call_next(request)

    header = request.headers.get("authorization")
    if not check_bearer(header, services(request).token):
        token = bearer_of(header)
        if not token or lookup_agent_token(request.app.state.config.data_dir, token) is None:
            return JSONResponse({"error": "Invalid MCP token.", "code": "unauthorized"}, status_code=401)
    if body.get("arguments") not in (None, {}):
        return JSONResponse({"error": "Link health takes no arguments.", "code": "invalid_arguments"}, status_code=400)
    return JSONResponse(_call(body["name"], {}, request))


# CiceroError / Refused / NotFound are AppErrors: the router answers them with their own status (400 / 403 / 404) and code
router = make_agent_router(
    tools_fn=tool_catalog,
    call_fn=_call,
    token_fn=lambda request: services(request).token,
    instructions=AGENT_INSTRUCTIONS,
    app_name="cicero",
    reasons=True,                                          # an agent says why for every write; the web UI is not an agent and is exempt
    data_dir=lambda request: services(request).config.data_dir,
    tools=TOOLS,
    ctx_fn=lambda request: services(request),
    proposals=lambda request: services(request).proposals,  # proposal_open... and any write «as a proposal»
)
