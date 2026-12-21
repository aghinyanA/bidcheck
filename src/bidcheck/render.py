from __future__ import annotations

import json

from .dates import describe_countdown
from .models import Qualification

_SECTIONS = (
    ("Eligibility requirements", "eligibility_requirements"),
    ("Mandatory documents", "mandatory_documents"),
    ("Evaluation criteria", "evaluation_criteria"),
    ("Risks / red flags", "risks_red_flags"),
    ("Go / no-go questions", "go_no_go_questions"),
)


def render_markdown(q: Qualification) -> str:
    lines = [f"# Bid qualification: {q.title}", ""]
    lines.append(f"- **Buyer:** {q.buyer or 'not found in document'}")
    deadline = q.deadline or "not found in document"
    countdown = describe_countdown(q.days_to_deadline)
    if countdown:
        deadline = f"{deadline} ({countdown})"
    lines.append(f"- **Deadline:** {deadline}")
    if q.clarification_deadline:
        clarification = q.clarification_deadline
        clarification_countdown = describe_countdown(q.days_to_clarification_deadline)
        if clarification_countdown:
            clarification = f"{clarification} ({clarification_countdown})"
        lines.append(f"- **Clarification questions by:** {clarification}")
    lines.append(f"- **Reference:** {q.reference or 'not found in document'}")
    lines.append(f"- **Extracted with:** {q.source_mode}")
    for heading, field_name in _SECTIONS:
        lines += ["", f"## {heading}", ""]
        items = getattr(q, field_name)
        if items:
            lines += [f"- [ ] {item}" for item in items]
        else:
            lines.append("- None found in document. Confirm before bidding.")
    lines.append("")
    return "\n".join(lines)


def render_json(q: Qualification) -> str:
    return json.dumps(q.to_dict(), indent=2, ensure_ascii=False) + "\n"
