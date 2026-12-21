from __future__ import annotations

import json

from .awards import AwardsAnalysis
from .dates import describe_countdown
from .models import Qualification
from .scoring import Assessment
from .winguide import WinGuide

_SECTIONS = (
    ("Eligibility requirements", "eligibility_requirements"),
    ("Mandatory documents", "mandatory_documents"),
    ("Evaluation criteria", "evaluation_criteria"),
    ("Risks / red flags", "risks_red_flags"),
    ("Go / no-go questions", "go_no_go_questions"),
)


def render_markdown(q: Qualification, assessment: Assessment | None = None) -> str:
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
    if assessment:
        lines += [
            "",
            f"## Fit assessment: {assessment.verdict} ({assessment.total}/100)",
            "",
            f"{assessment.verdict_reason} Product: {assessment.product or 'none'} "
            f"({assessment.fit_level}); route to market: {assessment.route}.",
            "",
            "_Qualification aid against the company profile; not a prediction of award._",
            "",
            "| Dimension | Score | Weight | Rationale |",
            "|---|---:|---:|---|",
        ]
        lines += [
            f"| {d.label} | {d.score}/100 | {d.weight}% | {d.rationale} |"
            for d in assessment.dimensions
        ]
        if assessment.review_questions:
            lines += ["", "Flagged for review (not assessed by BidCheck):", ""]
            lines += [f"- [ ] {item}" for item in assessment.review_questions]
    for heading, field_name in _SECTIONS:
        lines += ["", f"## {heading}", ""]
        items = getattr(q, field_name)
        if items:
            lines += [f"- [ ] {item}" for item in items]
        else:
            lines.append("- None found in document. Confirm before bidding.")
    lines.append("")
    return "\n".join(lines)


def render_json(
    q: Qualification,
    assessment: Assessment | None = None,
    awards: AwardsAnalysis | None = None,
    board_pack: str | None = None,
    win_guide: WinGuide | None = None,
) -> str:
    data = q.to_dict()
    if assessment:
        data["assessment"] = assessment.to_dict()
    if awards:
        data["award_history"] = awards.to_dict()
    if board_pack:
        data["board_pack"] = board_pack
    if win_guide:
        data["win_guide"] = win_guide.to_dict()
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
