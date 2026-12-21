"""Grok engine: xAI's OpenAI-compatible chat completions API.

Configuration is environment-only so no key ever lands in the repo:
    XAI_API_KEY   required
    XAI_MODEL     optional, default "grok-4"
    XAI_BASE_URL  optional, default "https://api.x.ai/v1"
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .models import Qualification

DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4"

_SYSTEM_PROMPT = """You qualify public and private tenders for a bid team.
Read the tender document and return ONLY a JSON object with these keys:
title, buyer, deadline, clarification_deadline, reference (strings or null),
eligibility_requirements, mandatory_documents, evaluation_criteria,
risks_red_flags, go_no_go_questions (arrays of short strings).
Rules: copy dates, names and references exactly as written; use null or an
empty array when the document does not say; never invent requirements;
flag commercial/legal risks (liability, penalties, bonds, payment terms,
exclusivity, single-supplier specifications) under risks_red_flags; write
go_no_go_questions as decisions a bid manager must answer before bidding."""

_MAX_CHARS = 120_000


class GrokError(RuntimeError):
    pass


def extract_with_grok(
    text: str,
    api_key: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    timeout: float = 120.0,
) -> Qualification:
    api_key = api_key or os.environ.get("XAI_API_KEY")
    if not api_key:
        raise GrokError("XAI_API_KEY is not set. Export it, or run with --offline.")
    model = model or os.environ.get("XAI_MODEL", DEFAULT_MODEL)
    base_url = (base_url or os.environ.get("XAI_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")

    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": text[:_MAX_CHARS]},
        ],
    }
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise GrokError(f"xAI API returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise GrokError(f"Could not reach xAI API: {exc.reason}") from exc

    try:
        content = body["choices"][0]["message"]["content"]
        data = json.loads(content)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise GrokError("xAI API response did not contain the expected JSON object.") from exc
    if not isinstance(data, dict):
        raise GrokError("xAI API returned JSON that is not an object.")
    return Qualification.from_dict(data, source_mode=f"grok:{model}")
