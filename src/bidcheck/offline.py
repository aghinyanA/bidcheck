"""Deterministic, rule-based extraction. No network, no API key.

This is the demo/fallback engine: it reads headings, labelled fields and
bullet lists, and flags common bid risks by keyword. It will not match an
LLM on messy prose, which is exactly why the Grok engine exists.
"""

from __future__ import annotations

import re

from .models import Qualification

_LABELS = {
    "buyer": ("buyer", "contracting authority", "contracting entity", "issued by", "purchaser", "client"),
    "deadline": (
        "submission deadline",
        "deadline for submission",
        "tender deadline",
        "closing date",
        "deadline",
        "submit by",
    ),
    "clarification_deadline": (
        "clarification deadline",
        "clarification questions deadline",
        "deadline for clarification questions",
        "deadline for questions",
        "questions deadline",
        "clarification questions by",
        "last date for clarification questions",
    ),
    "reference": ("reference", "tender reference", "procurement reference", "case number", "ref"),
    "country": ("country", "buyer country", "place of performance", "location country"),
}

_SECTIONS = {
    "eligibility_requirements": (
        "eligibility",
        "qualification requirements",
        "selection criteria",
        "who can bid",
        "requirements for bidders",
    ),
    "mandatory_documents": (
        "mandatory documents",
        "required documents",
        "documents to submit",
        "submission documents",
        "required evidence",
    ),
    "evaluation_criteria": (
        "evaluation criteria",
        "award criteria",
        "scoring",
        "evaluation",
        "award",
    ),
    "risks_red_flags": ("risks", "red flags", "contract terms", "conditions"),
}

# keyword -> plain-language flag shown to the bid team
_RED_FLAGS: tuple[tuple[str, str], ...] = (
    ("unlimited liability", "Unlimited liability mentioned: legal review before bidding."),
    ("liquidated damages", "Liquidated damages apply: check cap and trigger."),
    ("performance bond", "Performance bond required: confirm bank capacity and cost."),
    ("bid bond", "Bid bond required: confirm amount and validity period."),
    ("mandatory site visit", "Mandatory site visit: missing it may disqualify the bid."),
    ("site visit is mandatory", "Mandatory site visit: missing it may disqualify the bid."),
    ("turnover", "Turnover threshold mentioned: verify against last audited accounts."),
    ("insurance", "Insurance requirement mentioned: confirm cover level is in place."),
    ("references", "Reference requirements mentioned: check number, recency and similarity."),
    ("exclusivity", "Exclusivity clause mentioned: check conflict with existing customers."),
    ("penalt", "Penalty clauses mentioned: check cap, grace period and cure rights."),
    ("only one supplier", "Specification may favour a single supplier: consider clarification questions."),
    ("or equivalent", "Brand named with 'or equivalent': evidence of equivalence will be needed."),
    ("framework agreement", "Framework agreement: volume is not guaranteed unless stated."),
    ("no guarantee of volume", "No volume guarantee: price the risk, not the headline value."),
    ("payment terms of 90", "Long payment terms (90 days): check cash-flow impact."),
    ("payment within 90", "Long payment terms (90 days): check cash-flow impact."),
)

_DATE_RE = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2})?|\d{1,2}\s+"
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{4}(?:,?\s+\d{2}:\d{2})?)\b",
    re.I,
)


def _clean(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip(" \t-*•")


def _is_heading(line: str) -> str | None:
    stripped = line.strip()
    if stripped.startswith("#"):
        return stripped.lstrip("#").strip().lower()
    if stripped.endswith(":") and len(stripped) < 60 and not stripped.startswith(("-", "*", "•")):
        return stripped.rstrip(":").strip().lower()
    return None


def _section_for(heading: str) -> str | None:
    for field_name, names in _SECTIONS.items():
        if any(name in heading for name in names):
            return field_name
    return None


def extract_offline(text: str) -> Qualification:
    result = Qualification(source_mode="offline")
    current_section: str | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        heading = _is_heading(line)
        if heading is not None:
            if line.startswith("#") and result.title == "Untitled tender" and not _section_for(heading):
                result.title = _clean(line.lstrip("#"))
                current_section = None
                continue
            current_section = _section_for(heading)
            if current_section is None and ":" in line and not line.startswith("#"):
                pass  # fall through: it may be a labelled field
            else:
                continue

        # Labelled fields: "Buyer: X", "**Deadline:** X"
        labelled = re.match(r"^\*{0,2}([^:*]{2,40})\*{0,2}\s*:\s*(.+)$", line)
        if labelled:
            label = labelled.group(1).strip().lower()
            value = _clean(labelled.group(2).strip("*"))
            matched = False
            for field_name, names in _LABELS.items():
                if label in names and getattr(result, field_name) is None:
                    setattr(result, field_name, value)
                    matched = True
                    break
            if matched:
                continue

        if current_section and line.startswith(("-", "*", "•")):
            item = _clean(line)
            bucket = getattr(result, current_section)
            if item and item not in bucket:
                bucket.append(item)

    if result.deadline is None:
        for line in text.splitlines():
            lowered_line = line.lower()
            if "clarification" in lowered_line or "question" in lowered_line:
                continue
            if "deadline" in lowered_line or "submit" in lowered_line:
                found = _DATE_RE.search(line)
                if found:
                    result.deadline = found.group(1)
                    break

    if result.clarification_deadline is None:
        for line in text.splitlines():
            lowered_line = line.lower()
            if "clarification" in lowered_line or "questions" in lowered_line:
                found = _DATE_RE.search(line)
                if found:
                    result.clarification_deadline = found.group(1)
                    break

    result.document_text = text
    result.cpv_codes = sorted(
        {m.group(0).replace("-", "")[:8] for m in re.finditer(r"\b\d{8}(?:-\d)?\b", text)}
    )

    lowered = text.lower()
    for keyword, flag in _RED_FLAGS:
        if keyword in lowered and flag not in result.risks_red_flags:
            result.risks_red_flags.append(flag)

    result.go_no_go_questions = _go_no_go_questions(result)
    return result


def _go_no_go_questions(q: Qualification) -> list[str]:
    questions = [
        "Do we meet every eligibility requirement with evidence we can produce before the deadline?",
        "Can we deliver the full scope at a margin that survives the stated contract terms?",
        "Is there an incumbent or a specification written around a competitor?",
    ]
    if q.deadline is None:
        questions.insert(0, "What is the submission deadline? It was not found in the document.")
    else:
        questions.insert(0, f"Can the full bid be produced and approved before {q.deadline}?")
    if q.clarification_deadline:
        questions.insert(
            1,
            f"Are our clarification questions submitted before {q.clarification_deadline}?",
        )
    if q.buyer is None:
        questions.append("Who is the buyer, and do we have any existing relationship or conflict?")
    if not q.evaluation_criteria:
        questions.append("How will bids be scored? Evaluation criteria were not found in the document.")
    if not q.mandatory_documents:
        questions.append("Which documents are mandatory? None were listed explicitly.")
    if q.risks_red_flags:
        questions.append("Has legal/finance reviewed each red flag above, and is any of them a hard no?")
    return questions
