"""MCP server wrapper: BidCheck as a tool any agent host can call.

Stdlib-only JSON-RPC 2.0 over stdio, implementing the Model Context
Protocol basics: ``initialize``, ``ping``, ``tools/list`` and
``tools/call``. One JSON object per line in, one per line out;
notifications (no ``id``) get no response.

Tools:
- ``qualify_tender``: tender text (or a local path) in, checklist +
  optional profile verdict out as JSON.
- ``qualify_ted_notice``: TED notice JSON/XML text (or path) in, same
  checklist shape out.
- ``board_pack``: same inputs, bid board pack Markdown out.

Safety rules travel with the tool descriptions: BidCheck never submits
a bid, never contacts a buyer, flags clearance/export terms as
questions, and its verdict is a qualification aid, not a prediction
of award. Everything runs locally; no network calls.

Run it with ``bidcheck mcp`` or ``python -m bidcheck.mcp_server``.
See docs/mcp.md for a host config snippet.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .awards import AwardsError, analyse_awards, load_awards
from .boardpack import render_board_pack
from .dates import apply_countdowns, parse_date
from .offline import extract_offline
from .profile import CompanyProfile, ProfileError, load_profile
from .render import render_json
from .scoring import assess
from .ted import TedError, parse_ted_notice

PROTOCOL_VERSION = "2024-11-05"

_SAFETY = (
    "Qualification aid only: never submits a bid, never contacts the "
    "buyer, clearance/export terms are flagged as questions, and the "
    "verdict is not a prediction of award."
)

_PROFILE_PROPS = {
    "profile_path": {
        "type": "string",
        "description": "Path to a company profile JSON (products with "
        "keywords, cpv_codes, countries, exclusions). Adds fit scoring "
        "and a QUALIFY/HOLD/DECLINE verdict. Segment templates live in "
        "profiles/.",
    },
    "profile": {
        "type": "object",
        "description": "Company profile as an inline object, same shape "
        "as the profile JSON file. Takes precedence over profile_path.",
    },
    "awards_path": {
        "type": "string",
        "description": "Path to an award-history JSON list: who won this "
        "buyer's similar tenders before.",
    },
    "today": {
        "type": "string",
        "description": "Date for deadline countdowns, YYYY-MM-DD "
        "(default: today). Mainly for reproducible demos and tests.",
    },
}

TOOLS = [
    {
        "name": "qualify_tender",
        "description": "Turn tender document text into a structured "
        "bid/no-bid qualification checklist: buyer, deadlines with "
        "countdowns, eligibility, mandatory documents, evaluation "
        "criteria, red flags, go/no-go questions. With a profile, adds "
        "six-dimension fit scoring and a QUALIFY/HOLD/DECLINE verdict. "
        + _SAFETY,
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string",
                         "description": "Tender document text "
                         "(Markdown or plain text)."},
                "path": {"type": "string",
                         "description": "Local path to a .md/.txt tender "
                         "document, if text is not supplied."},
                **_PROFILE_PROPS,
            },
        },
    },
    {
        "name": "qualify_ted_notice",
        "description": "Parse a TED (Tenders Electronic Daily) notice "
        "saved as JSON (Search API style) or XML (eForms UBL) into the "
        "same qualification checklist as qualify_tender, with optional "
        "profile scoring. No network calls. " + _SAFETY,
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string",
                         "description": "TED notice content: JSON or "
                         "XML text."},
                "path": {"type": "string",
                         "description": "Local path to a TED notice "
                         ".json/.xml file, if text is not supplied."},
                **_PROFILE_PROPS,
            },
        },
    },
    {
        "name": "board_pack",
        "description": "Render the bid board pack for a tender: "
        "opportunity summary, fit and route to market, questions for "
        "the tender documents, competitive read, timing, open "
        "questions - every claim sourced where feasible. Returns "
        "Markdown. " + _SAFETY,
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string",
                         "description": "Tender document text "
                         "(Markdown or plain text)."},
                "path": {"type": "string",
                         "description": "Local path to a .md/.txt tender "
                         "document, if text is not supplied."},
                **_PROFILE_PROPS,
            },
        },
    },
]


class ToolError(RuntimeError):
    """Execution error reported to the host as an isError tool result."""


def _document_text(args: dict) -> str:
    text = args.get("text")
    if isinstance(text, str) and text.strip():
        return text
    path = args.get("path")
    if isinstance(path, str) and path:
        try:
            return Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise ToolError(f"Cannot read document: {exc}") from exc
    raise ToolError("Supply the tender as 'text' or a local 'path'.")


def _profile(args: dict) -> CompanyProfile | None:
    if isinstance(args.get("profile"), dict):
        try:
            return CompanyProfile.from_dict(args["profile"])
        except ProfileError as exc:
            raise ToolError(str(exc)) from exc
    if args.get("profile_path"):
        try:
            return load_profile(args["profile_path"])
        except ProfileError as exc:
            raise ToolError(str(exc)) from exc
    return None


def _run(args: dict, *, ted: bool):
    """Shared pipeline: extract, countdowns, awards, assess."""
    text = _document_text(args)
    today = date.today()
    if args.get("today"):
        parsed = parse_date(str(args["today"]))
        if parsed is None:
            raise ToolError(
                f"'today' must be YYYY-MM-DD, got: {args['today']}")
        today = parsed
    try:
        q = parse_ted_notice(text) if ted else extract_offline(text)
    except TedError as exc:
        raise ToolError(str(exc)) from exc
    apply_countdowns(q, today)
    if not q.document_text:
        q.document_text = text
    awards = None
    if args.get("awards_path"):
        try:
            awards = analyse_awards(load_awards(args["awards_path"]), q.buyer)
        except AwardsError as exc:
            raise ToolError(str(exc)) from exc
    profile = _profile(args)
    assessment = assess(q, profile, awards) if profile else None
    return q, assessment, awards


def call_tool(name: str, args: dict | None) -> dict:
    """Execute one tool; returns an MCP tool result object."""
    args = args or {}
    if not isinstance(args, dict):
        raise ToolError("Tool arguments must be an object.")
    if name == "qualify_tender":
        q, assessment, awards = _run(args, ted=False)
        payload = json.loads(render_json(q, assessment, awards))
        return _result(payload)
    if name == "qualify_ted_notice":
        q, assessment, awards = _run(args, ted=True)
        payload = json.loads(render_json(q, assessment, awards))
        return _result(payload)
    if name == "board_pack":
        q, assessment, awards = _run(args, ted=False)
        pack = render_board_pack(q, assessment, awards)
        return {
            "content": [{"type": "text", "text": pack}],
            "structuredContent": {"board_pack": pack},
            "isError": False,
        }
    raise ToolError(f"Unknown tool: {name}")


def _result(payload: dict) -> dict:
    return {
        "content": [
            {"type": "text", "text": json.dumps(payload, indent=2)}
        ],
        "structuredContent": payload,
        "isError": False,
    }


def handle_request(request: dict) -> dict | None:
    """One JSON-RPC request in, one response out (None = notification)."""
    if not isinstance(request, dict):
        return _error(None, -32600, "Invalid Request")
    method = request.get("method")
    request_id = request.get("id")
    params = request.get("params") or {}
    if request_id is None:
        return None  # notification, e.g. notifications/initialized
    if method == "initialize":
        client_version = params.get("protocolVersion")
        return _ok(request_id, {
            "protocolVersion": client_version or PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "bidcheck", "version": __version__},
            "instructions": "Tender qualification for bid/no-bid "
            "decisions. " + _SAFETY,
        })
    if method == "ping":
        return _ok(request_id, {})
    if method == "tools/list":
        return _ok(request_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        if not name:
            return _error(request_id, -32602, "Missing tool name")
        try:
            return _ok(request_id, call_tool(name, params.get("arguments")))
        except ToolError as exc:
            return _ok(request_id, {
                "content": [{"type": "text", "text": str(exc)}],
                "isError": True,
            })
    return _error(request_id, -32601, f"Method not found: {method}")


def _ok(request_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id,
            "error": {"code": code, "message": message}}


def serve(stdin=None, stdout=None) -> int:
    """Line-delimited JSON-RPC loop on stdio until EOF."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            response = _error(None, -32700, "Parse error")
        else:
            response = handle_request(request)
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
