"""Bid board pack: the one document the bid/no-bid meeting reads.

Sections mirror how a bid board actually decides: what is it, do we fit,
what must we ask, who are we up against, is there time, and what is
still open. Every claim carries its source where feasible: a field name
from the extraction, a document line, the profile, or the awards file.
Anything not sourced is labelled as not found, never filled in.
"""

from __future__ import annotations

from .awards import AwardsAnalysis, format_value
from .dates import describe_countdown
from .models import Qualification
from .scoring import Assessment, cite_line


def _deadline_line(label: str, value: str | None, days: int | None,
                   field_name: str = "deadline") -> str:
    if not value:
        return f"- **{label}:** not found in document [source: extraction]"
    countdown = describe_countdown(days)
    suffix = f" ({countdown})" if countdown else ""
    return f"- **{label}:** {value}{suffix} [source: {field_name} field]"


def render_board_pack(
    q: Qualification,
    assessment: Assessment | None = None,
    awards: AwardsAnalysis | None = None,
) -> str:
    lines: list[str] = [f"# Bid board pack: {q.title}", ""]
    if assessment:
        lines += [
            f"**Verdict: {assessment.verdict}** ({assessment.total}/100) - "
            f"{assessment.verdict_reason}",
            "",
            "_Score is a qualification aid against the company profile, "
            "not a prediction of award._",
            "",
        ]

    # 1 ------------------------------------------------------------------
    lines += ["## Opportunity summary", ""]
    lines.append(f"- **Buyer:** {q.buyer or 'not found in document'} [source: buyer field]")
    lines.append(f"- **Reference:** {q.reference or 'not found in document'} [source: reference field]")
    lines.append(f"- **Country:** {q.country or 'not found in document'} [source: country field]")
    lines.append(
        f"- **CPV:** {', '.join(q.cpv_codes) if q.cpv_codes else 'not found in document'} "
        "[source: cpv_codes field]"
    )
    lines.append(_deadline_line("Deadline", q.deadline, q.days_to_deadline))
    if q.clarification_deadline:
        lines.append(_deadline_line("Clarification questions by",
                                    q.clarification_deadline,
                                    q.days_to_clarification_deadline,
                                    "clarification_deadline"))
    if q.evaluation_criteria:
        lines += ["", "Evaluation criteria [source: evaluation_criteria field]:", ""]
        lines += [f"- {item}" for item in q.evaluation_criteria]
    else:
        lines += ["", "- Evaluation criteria: not found in document. Confirm before bidding."]

    # 2 ------------------------------------------------------------------
    lines += ["", "## Fit and route to market", ""]
    if assessment:
        lines.append(
            f"- **Product touched:** {assessment.product or 'none in profile'} "
            f"({assessment.fit_level}) [source: profile]"
        )
        if assessment.matched_keywords:
            lines.append(
                f"- **Matched keywords:** {', '.join(assessment.matched_keywords)} "
                "[source: profile keywords vs document text]"
            )
        lines.append(
            f"- **Route to market:** {assessment.route}. {assessment.route_reason} "
            "[source: document text]"
        )
        if assessment.exclusion_hits:
            lines.append(
                f"- **Exclusion hit:** {', '.join(assessment.exclusion_hits)} "
                "[source: profile exclusions vs document text]"
            )
        lines += ["", "| Dimension | Score | Weight | Rationale |", "|---|---:|---:|---|"]
        for d in assessment.dimensions:
            source = f" [source: {', '.join(d.sources)}]" if d.sources else ""
            lines.append(f"| {d.label} | {d.score}/100 | {d.weight}% | {d.rationale}{source} |")
    else:
        lines.append("- No company profile supplied (--profile), so fit and route are not assessed.")

    # 3 ------------------------------------------------------------------
    lines += ["", "## Questions for the tender documents", ""]
    questions: list[str] = []
    if not q.deadline:
        questions.append("What is the submission deadline? [source: deadline field missing]")
    if not q.evaluation_criteria:
        questions.append("How will bids be scored? [source: evaluation_criteria field missing]")
    if not q.mandatory_documents:
        questions.append("Which documents are mandatory? [source: mandatory_documents field missing]")
    for flag in q.risks_red_flags:
        questions.append(f"{flag} [source: risks_red_flags field]")
    if assessment:
        questions += [f"{item} [source: document text]" for item in assessment.review_questions]
    if q.clarification_deadline:
        questions.append(
            f"Submit clarification questions before {q.clarification_deadline}. "
            "[source: clarification_deadline field]"
        )
    lines += [f"- [ ] {item}" for item in questions] or ["- None derived from the document."]

    # 4 ------------------------------------------------------------------
    lines += ["", "## Competitive read", ""]
    if awards is not None and awards.awards:
        lines.append(
            f"- {len(awards.awards)} recorded award(s) from this buyer "
            f"of {awards.total_supplied} supplied [source: awards file]."
        )
        for award in sorted(awards.awards, key=lambda a: a.award_date or ""):
            lines.append(
                f"- {award.award_date or 'date not recorded'}: {award.winner or 'winner not recorded'} "
                f"won '{award.title or 'untitled'}' ({format_value(award)}) [source: awards file]."
            )
        if awards.repeat_winner:
            lines.append(
                f"- **Repeat winner:** {awards.repeat_winner} "
                f"({awards.repeat_winner_wins} wins) - plan the displacement story "
                "or the partner route [source: awards file]."
            )
        else:
            lines.append("- No repeat winner in the recorded history [source: awards file].")
        unpublished = sum(1 for a in awards.awards if a.published_value is None)
        if unpublished:
            lines.append(
                f"- {unpublished} award value(s) not published (recorded under 100); "
                "excluded from any value comparison [source: awards file]."
            )
    elif awards is not None:
        lines.append(
            "- Awards file supplied but no awards from this buyer in it "
            "[source: awards file]. Incumbency is unknown."
        )
    else:
        lines.append("- No award history supplied (--awards); incumbency is unknown.")
    incumbent_line = cite_line(q.document_text, "incumbent") if q.document_text else None
    if incumbent_line:
        lines.append(f"- Document mentions the incumbent [source: {incumbent_line}].")

    # 5 ------------------------------------------------------------------
    lines += ["", "## Timing", ""]
    lines.append(_deadline_line("Deadline", q.deadline, q.days_to_deadline))
    if q.clarification_deadline:
        lines.append(_deadline_line("Clarification questions by",
                                    q.clarification_deadline,
                                    q.days_to_clarification_deadline,
                                    "clarification_deadline"))
    if awards is not None and awards.retender_window:
        start, end = awards.retender_window
        lines.append(
            f"- **Re-tender window estimate:** {start.isoformat()} to {end.isoformat()}, "
            "based on the latest recorded contract end minus 6-12 months "
            "[source: awards file]. An estimate to plan around, not a promised date."
        )

    # 6 ------------------------------------------------------------------
    lines += ["", "## Open questions for review", ""]
    open_questions = list(q.go_no_go_questions)
    if assessment:
        for item in assessment.review_questions:
            if item not in open_questions:
                open_questions.append(item)
        if assessment.exclusion_hits:
            open_questions.insert(
                0,
                "Exclusion keyword matched: is this a hard no, or does the "
                "profile exclusion need revisiting by its owner?",
            )
    lines += [f"- [ ] {item}" for item in open_questions] or ["- None."]
    lines.append("")
    return "\n".join(lines)
