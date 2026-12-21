"""Win guide: the best way to win one matched opportunity, with sources.

For a QUALIFY/HOLD tender, the guide assembles what a capture lead
would put on one page: route to win, positioning angle from the
evaluation weights, incumbent counter-strategy from award history,
clarification questions to ask in time, teaming gaps, the evidence
checklist, a backward timeline from the deadline, and walk-away
triggers.

Everything is derived from the notice, the profile and the awards
file. Missing inputs are labelled "not in the notice / not supplied"
and turned into questions. The guide never invents buyer intent,
win probability, or a price: it structures the pursuit so humans can
decide and act.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from .awards import AwardsAnalysis
from .dates import parse_date
from .models import Qualification
from .profile import CompanyProfile
from .scoring import Assessment, _country_code


@dataclass
class WinGuide:
    title: str
    verdict: str
    total: int
    route: str
    route_reason: str
    positioning: list[str] = field(default_factory=list)
    incumbent: list[str] = field(default_factory=list)
    clarification_questions: list[str] = field(default_factory=list)
    teaming_gaps: list[str] = field(default_factory=list)
    evidence_checklist: list[str] = field(default_factory=list)
    timeline: list[str] = field(default_factory=list)
    risks_walkaway: list[str] = field(default_factory=list)
    note: str = (
        "Sourced from the notice, profile and awards supplied. "
        "Missing items are labelled, not filled in. This guide "
        "structures the pursuit; it does not predict award, set a "
        "price, submit anything, or contact the buyer."
    )

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "verdict": self.verdict,
            "total_score": self.total,
            "route_to_win": self.route,
            "route_reason": self.route_reason,
            "positioning": self.positioning,
            "incumbent_counter_strategy": self.incumbent,
            "clarification_questions": self.clarification_questions,
            "teaming_gaps": self.teaming_gaps,
            "evidence_checklist": self.evidence_checklist,
            "backward_timeline": self.timeline,
            "risks_and_walkaway_triggers": self.risks_walkaway,
            "note": self.note,
        }

    def render(self) -> str:
        def section(heading: str, items: list[str]) -> list[str]:
            lines = [f"### {heading}", ""]
            lines += [f"- {item}" for item in items] or ["- Not enough data supplied."]
            return lines + [""]

        lines = [
            f"## Win guide: {self.title}",
            "",
            f"Verdict {self.verdict} ({self.total}/100). "
            f"**Best route to win: {self.route}.** {self.route_reason}",
            "",
        ]
        lines += section("Positioning angle (from evaluation criteria)", self.positioning)
        lines += section("Incumbent counter-strategy", self.incumbent)
        lines += section("Clarification questions to ask in time", self.clarification_questions)
        lines += section("Teaming gaps to close", self.teaming_gaps)
        lines += section("Evidence and documents checklist", self.evidence_checklist)
        lines += section("Backward timeline from the deadline", self.timeline)
        lines += section("Risks and walk-away triggers", self.risks_walkaway)
        lines += [self.note, ""]
        return "\n".join(lines)


def _weights(criteria: list[str]) -> list[tuple[str, float]]:
    """(criterion, weight) pairs parsed from 'Price: 60 percent' style text."""
    parsed: list[tuple[str, float]] = []
    for item in criteria:
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent|points?)", item, re.I)
        if match:
            label = re.split(r"[:\-–]", item)[0].strip() or item
            parsed.append((label, float(match.group(1))))
    return sorted(parsed, key=lambda pair: pair[1], reverse=True)


def _positioning(q: Qualification, a: Assessment) -> list[str]:
    items: list[str] = []
    weighted = _weights(q.evaluation_criteria)
    if weighted:
        top_label, top_weight = weighted[0]
        items.append(
            f"Heaviest criterion in the notice: {top_label} "
            f"({top_weight:g}). Win or lose is decided there first; "
            "put your strongest evidence against it. [source: evaluation_criteria]"
        )
        for label, weight in weighted[1:4]:
            items.append(
                f"{label} carries {weight:g}: score it deliberately, "
                "do not leave points to generic text. [source: evaluation_criteria]"
            )
        price = next((w for label, w in weighted if "price" in label.lower()), None)
        if price is not None and price >= 50:
            items.append(
                "Price-led evaluation: qualify your cost base before "
                "writing quality prose; a compliant low price beats a "
                "beautiful expensive bid here."
            )
        elif price is not None and price <= 30:
            items.append(
                "Quality-led evaluation: references, method and team "
                "evidence outweigh shaving price; invest writing time "
                "in scored quality criteria."
            )
    elif q.evaluation_criteria:
        items.append(
            "Evaluation criteria are listed without weights in the "
            "notice: ask for the weighting via clarification before "
            "deciding where to invest. [source: evaluation_criteria]"
        )
    else:
        items.append(
            "Evaluation criteria not in the notice supplied: get the "
            "tender documents and weights before positioning. Do not "
            "assume price or quality leads."
        )
    if a.matched_keywords:
        items.append(
            f"Lead with the matched scope ({', '.join(a.matched_keywords)}) "
            f"for product '{a.product}': mirror the buyer's own words "
            "from the notice in headings and compliance tables."
        )
    if a.fit_level == "Partial":
        items.append(
            "Fit is Partial: position on the part you clearly carry "
            "and name how the rest is covered (partner, subcontractor, "
            "or explicit exclusion if lots allow)."
        )
    elif a.fit_level == "Adjacent":
        items.append(
            "Fit is Adjacent: a direct prime bid is weak. Position as "
            "the specialist supplier to a prime/integrator instead."
        )
    return items


def _incumbent(q: Qualification, awards: AwardsAnalysis | None) -> list[str]:
    if awards is None:
        return [
            "No award history supplied: who won this buyer's previous "
            "rounds is unknown. Check TED award notices for the buyer "
            "before the gate; do not assume an open field."
        ]
    if not awards.awards:
        return [
            "Awards file supplied but no awards from this buyer in it: "
            "incumbency unknown. Search TED award notices for the buyer."
        ]
    items: list[str] = []
    if awards.repeat_winner:
        items.append(
            f"{awards.repeat_winner} won {awards.repeat_winner_wins} of "
            f"{len(awards.awards)} recorded awards from this buyer: "
            "assume the specification and evaluation habits favour "
            "them until proven otherwise. [source: awards file]"
        )
        items.append(
            "Counter-strategy: find the scored criteria where an "
            "incumbent is weakest (transition risk is theirs to lose, "
            "innovation and price tension are yours to win), and use "
            "clarification questions to surface any requirement "
            "written around their product."
        )
        items.append(
            "Price to displace, not to match: budget for transition "
            "costs the buyer will weigh against switching."
        )
    else:
        items.append(
            f"{len(awards.awards)} recorded award(s) from this buyer, "
            "no repeat winner: the field looks contestable on past "
            "form. [source: awards file]"
        )
    if awards.latest and awards.latest.winner:
        items.append(
            f"Latest recorded winner: {awards.latest.winner}"
            + (f" ({awards.latest.award_date})" if awards.latest.award_date else "")
            + "."
        )
    if awards.retender_window:
        start, end = awards.retender_window
        items.append(
            f"Current contract re-tender window estimated "
            f"{start.isoformat()} to {end.isoformat()}: if this notice "
            "is not that re-tender, position for it in parallel."
        )
    if awards.published_values:
        items.append(
            "Published award values on record: "
            + ", ".join(f"{v:,.0f}" for v in awards.published_values)
            + " (values under 100 treated as not published). Use as "
            "a sanity band, not a price target."
        )
    return items


def _clarification_questions(
    q: Qualification, a: Assessment
) -> list[str]:
    questions: list[str] = []
    if q.clarification_deadline:
        questions.append(
            f"Ask before {q.clarification_deadline}"
            + (
                f" ({q.days_to_clarification_deadline} day(s) from today)"
                if q.days_to_clarification_deadline is not None else ""
            )
            + ", through the buyer's official channel only."
        )
    else:
        questions.append(
            "Clarification deadline not in the notice supplied: find "
            "it in the tender documents first; missing it forfeits "
            "every question below."
        )
    if not q.evaluation_criteria or not _weights(q.evaluation_criteria):
        questions.append("What are the evaluation criteria and their exact weights?")
    if not q.eligibility_requirements:
        questions.append(
            "What are the selection/eligibility requirements "
            "(turnover, insurance, references, certifications)?"
        )
    if a.fit_level != "Fit":
        questions.append(
            "Can the scope be bid in lots, or with subcontractors/"
            "consortium partners covering parts we do not supply?"
        )
    for review in a.review_questions:
        questions.append(review)
    questions.append(
        "Is there an incumbent system/service this must integrate "
        "with or replace, and who operates it today?"
    )
    questions.append(
        "What does the buyer count as a compliant bid: mandatory "
        "documents, formats, language, and submission portal steps?"
    )
    return questions


def _teaming_gaps(
    q: Qualification, a: Assessment, profile: CompanyProfile | None
) -> list[str]:
    gaps: list[str] = []
    if a.route == "through integrator":
        gaps.append(
            "Route is through an integrator: identify 2-3 integrators "
            "active with this buyer, approach with the matched product "
            "scope, and agree exclusivity/teaming terms before the "
            "clarification deadline. (You make the approach; BidCheck "
            "never contacts anyone.)"
        )
    elif a.route == "through platform builder":
        gaps.append(
            "Route is through a platform builder: confirm your product "
            "is qualified/specified on the platform, or what "
            "qualification testing and timeline that takes."
        )
    else:
        gaps.append(
            "Direct route: no teaming required by the route itself. "
            "Still confirm delivery, installation and support coverage "
            "in the buyer's country."
        )
    if a.fit_level in ("Partial", "Adjacent"):
        gaps.append(
            f"Fit is {a.fit_level}: list every scope element your "
            "products do not cover and assign each to a partner, a "
            "subcontractor, or a clarification question about lots."
        )
    burden = " ".join(q.eligibility_requirements).lower()
    for term, gap in (
        ("turnover", "Turnover threshold: if your accounts fall short, a consortium partner or parent guarantee may be needed."),
        ("insurance", "Insurance requirement: confirm cover level and territory with your broker early."),
        ("reference", "Reference requirements: line up referees who will actually respond before the deadline."),
        ("certified", "Certification requirements: check validity dates and whether partner certificates count."),
        ("24/7", "24/7 service requirement: staff or subcontract the rota; price it, do not promise it free."),
        ("site visit", "Site visit requirement: book it; missing a mandatory visit can disqualify the bid."),
    ):
        if term in burden:
            gaps.append(gap)
    if profile is not None and q.country and profile.countries:
        if _country_code(q.country) not in {
            _country_code(c) or c.upper() for c in profile.countries
        }:
            gaps.append(
                f"Buyer country {q.country} is outside the profile "
                "market list: local partner, registration, tax and "
                "language requirements need checking before bidding."
            )
    return gaps


def _evidence(q: Qualification) -> list[str]:
    items: list[str] = []
    for req in q.eligibility_requirements:
        items.append(f"Eligibility evidence: {req}")
    for doc in q.mandatory_documents:
        items.append(f"Mandatory document: {doc}")
    if not q.eligibility_requirements and not q.mandatory_documents:
        items.append(
            "Eligibility requirements and mandatory documents are not "
            "in the notice supplied: extract them from the tender "
            "documents into this checklist before the internal gate."
        )
    items.append(
        "Compliance matrix: every mandatory ('shall') requirement "
        "mapped to a section, page and evidence item in the bid."
    )
    items.append(
        "Pricing schedule checked against the evaluation formula, "
        "with options/extensions priced as the buyer will score them."
    )
    return items


def _timeline(q: Qualification, today: date) -> list[str]:
    deadline = parse_date(q.deadline)
    if deadline is None:
        return [
            "Submission deadline not in the notice supplied: no "
            "backward timeline is possible until it is known. Find it "
            "first; every other date hangs off it."
        ]
    days = (deadline - today).days
    if days < 0:
        return [
            f"Deadline {deadline.isoformat()} has passed ({-days} "
            "day(s) ago). Do not bid; record the decline and watch "
            "for the re-tender / early signal instead."
        ]
    # Backward plan, scaled to the time actually available.
    submit_buffer = deadline - timedelta(days=max(1, min(3, days // 10)))
    review = deadline - timedelta(days=max(3, round(days * 0.15)))
    draft = deadline - timedelta(days=max(7, round(days * 0.35)))
    gate = deadline - timedelta(days=max(10, round(days * 0.55)))
    items = []
    clarification = parse_date(q.clarification_deadline)
    if clarification:
        items.append(
            f"{clarification.isoformat()}: clarification questions "
            "submitted (buyer's official channel)."
        )
    else:
        items.append(
            "Clarification deadline unknown: confirm it, then submit "
            "questions at least 2 days before it."
        )
    items += [
        f"{gate.isoformat()}: internal bid/no-bid gate with this guide, "
        "teaming and price-to-win decided.",
        f"{draft.isoformat()}: full draft complete, compliance matrix filled.",
        f"{review.isoformat()}: independent review (red team) and pricing sign-off.",
        f"{submit_buffer.isoformat()}: submit, leaving a buffer before "
        f"the {deadline.isoformat()} deadline for portal problems.",
        f"{deadline.isoformat()}: submission deadline ({days} day(s) from today).",
    ]
    if days < 14:
        items.append(
            "Under two weeks to deadline: only bid if the response is "
            "already substantially prepared; otherwise decline and "
            "position for the next round."
        )
    return items


def _risks(q: Qualification, a: Assessment) -> list[str]:
    items: list[str] = []
    for flag in q.risks_red_flags:
        items.append(f"Red flag from the notice: {flag}")
    for hit in a.exclusion_hits:
        items.append(
            f"Exclusion keyword '{hit}' matched: walk away unless a "
            "human explicitly overrules the exclusion list."
        )
    for cap in a.caps_applied:
        items.append(f"Score cap applied ({cap}): understand it before committing resources.")
    weakest = min(a.dimensions, key=lambda d: d.score) if a.dimensions else None
    if weakest and weakest.score < 45:
        items.append(
            f"Weakest dimension: {weakest.label} ({weakest.score}/100). "
            f"{weakest.rationale} Walk away if this cannot be fixed "
            "before the gate."
        )
    items += [
        "Walk away if: eligibility evidence cannot be produced, the "
        "price-to-win is below your cost floor, teaming is unsigned "
        "at the gate, or clarification answers reveal a specification "
        "written for another supplier with no compliant alternative.",
        "Record the decision and reason either way; the decline "
        "register is how the filter stays honest.",
    ]
    return items


def build_win_guide(
    q: Qualification,
    assessment: Assessment,
    profile: CompanyProfile | None = None,
    awards: AwardsAnalysis | None = None,
    today: date | None = None,
) -> WinGuide:
    today = today or date.today()
    return WinGuide(
        title=q.title,
        verdict=assessment.verdict,
        total=assessment.total,
        route=assessment.route,
        route_reason=assessment.route_reason,
        positioning=_positioning(q, assessment),
        incumbent=_incumbent(q, awards),
        clarification_questions=_clarification_questions(q, assessment),
        teaming_gaps=_teaming_gaps(q, assessment, profile),
        evidence_checklist=_evidence(q),
        timeline=_timeline(q, today),
        risks_walkaway=_risks(q, assessment),
    )
