"""Zero-setup demo: fictional tender + profile + awards, embedded.

`bidcheck demo` needs no files, no profile and no API key, so a new
user (or a Grok Bot reviewer) sees a verdict and a board-pack summary
in under a second. The data is embedded in the package rather than read
from examples/, so the demo also works from a pip install. Everything
here is fictional; the same material lives in examples/ for the
file-based commands.

"Today" is pinned to 2026-12-21 by default so the demo verdict is
reproducible; pass --today to move it.
"""

from __future__ import annotations

from datetime import date

from .awards import Award, analyse_awards
from .dates import apply_countdowns, describe_countdown
from .offline import extract_offline
from .profile import CompanyProfile
from .scoring import assess

DEMO_TODAY = date(2026, 12, 21)

DEMO_TENDER = """\
# Provision of Harbour Lighting Maintenance Services

> Fictional sample tender, invented for BidCheck demos and tests.
> Any resemblance to a real procurement is coincidental.

Buyer: Port of Northhaven Authority (fictional)
Reference: PNA-2027-014
Country: Norway
CPV: 50232100
Submission deadline: 2027-03-15 12:00
Clarification questions deadline: 2027-02-22 12:00

The Port of Northhaven Authority invites tenders for preventive and
corrective maintenance of harbour lighting across three fictional ferry
terminals, for an initial term of three years with two optional one-year
extensions. This is a framework agreement with no guarantee of volume.

## Eligibility requirements

- Registered company with at least three years of trading history
- Annual turnover of at least EUR 2,000,000 in each of the last two years
- Three references for similar lighting maintenance contracts in the last five years
- Public liability insurance of at least EUR 5,000,000
- Certified electricians available for 24/7 call-out within 4 hours

## Mandatory documents

- Completed tender form, signed by an authorised representative
- Company registration certificate, not older than three months
- Audited accounts for the last two financial years
- Insurance certificate showing the required cover
- Health and safety policy and method statement

## Evaluation criteria

- Price: 60 percent, lowest compliant price scores maximum points
- Service plan and response times: 25 percent
- Relevant experience and references: 15 percent

## Contract terms

A performance bond of 10 percent of the annual contract value is required.
Liquidated damages apply for missed response times. Payment terms of 90
days apply from receipt of a correct invoice. A mandatory site visit will
be held at Terminal 1; bidders who do not attend will be excluded.
"""

DEMO_PROFILE = {
    "company": "Northlight Coastal Systems (fictional)",
    "products": [
        {
            "name": "Harbour lighting maintenance",
            "keywords": ["harbour lighting", "lighting maintenance",
                         "ferry terminal", "quay lighting",
                         "navigation lights"],
        },
        {
            "name": "Coastal sensor systems",
            "keywords": ["coastal sensor", "harbour surveillance",
                         "vessel detection", "perimeter sensor"],
        },
    ],
    "cpv_codes": ["50232100", "34993000", "35125100"],
    "countries": ["NO", "SE", "DK", "FI"],
    "exclusions": ["weapon", "ammunition", "explosives"],
}

DEMO_AWARDS = [
    Award(buyer="Port of Northhaven Authority (fictional)",
          winner="BrightQuay Services AS (fictional)",
          title="Harbour lighting maintenance, ferry terminals",
          award_date="2021-04-01", value=1320000, currency="EUR",
          duration_years=3),
    Award(buyer="Port of Northhaven Authority (fictional)",
          winner="BrightQuay Services AS (fictional)",
          title="Harbour lighting maintenance, ferry terminals",
          award_date="2024-04-01", value=1450000, currency="EUR",
          duration_years=3, contract_end="2027-03-31"),
    Award(buyer="Port of Northhaven Authority (fictional)",
          winner="HarbourWorks Ltd (fictional)",
          title="Quay lighting upgrade, Terminal 2",
          award_date="2023-09-15", value=1, currency="EUR",
          duration_years=1),
    Award(buyer="City of Exampleton (fictional)",
          winner="BrightQuay Services AS (fictional)",
          title="Street lighting maintenance",
          award_date="2025-01-20", value=890000, currency="EUR",
          duration_years=4),
]


def run_demo(today: date | None = None):
    """Run the full pipeline on the embedded fictional material.

    Returns (qualification, assessment, awards_analysis, today_used).
    """
    today = today or DEMO_TODAY
    q = apply_countdowns(extract_offline(DEMO_TENDER), today)
    profile = CompanyProfile.from_dict(DEMO_PROFILE)
    awards = analyse_awards(DEMO_AWARDS, q.buyer)
    assessment = assess(q, profile, awards)
    return q, assessment, awards, today


def render_demo(today: date | None = None) -> str:
    q, a, awards, today = run_demo(today)
    lines = [
        "BidCheck demo - fictional tender, fictional company, no setup, "
        "no API key.",
        f"(today pinned to {today.isoformat()} for a reproducible demo; "
        "pass --today to change it)",
        "",
        f"Verdict: {a.verdict} ({a.total}/100) - {a.verdict_reason}",
        f"Product: {a.product} ({a.fit_level}); route to market: {a.route}.",
        "_Qualification aid against the company profile; "
        "not a prediction of award._",
        "",
        "| Dimension | Score | Weight |",
        "|---|---:|---:|",
    ]
    lines += [
        f"| {d.label} | {d.score}/100 | {d.weight}% |" for d in a.dimensions
    ]
    lines += [
        "",
        "Board pack summary",
        f"- Opportunity: {q.title}; buyer {q.buyer}; "
        f"reference {q.reference}.",
        f"- Deadline: {q.deadline} "
        f"({describe_countdown(q.days_to_deadline)}); clarification "
        f"questions by {q.clarification_deadline} "
        f"({describe_countdown(q.days_to_clarification_deadline)}).",
        f"- Fit and route: {a.fit_level} on '{a.product}', "
        f"{a.route}. {a.route_reason}",
    ]
    if awards.repeat_winner:
        lines.append(
            f"- Competitive read: {awards.repeat_winner} won "
            f"{awards.repeat_winner_wins} of {len(awards.awards)} recorded "
            "awards from this buyer - an entrenched incumbent to plan "
            "around, not a reason to walk away unseen."
        )
    if awards.retender_window:
        start, end = awards.retender_window
        lines.append(
            f"- Re-tender window: {start.isoformat()} to "
            f"{end.isoformat()} (estimate from the latest contract end)."
        )
    lines.append("- Open questions for review:")
    lines += [f"  - {item}" for item in q.go_no_go_questions[:3]]
    if q.risks_red_flags:
        lines.append(
            f"- Red flags flagged: {len(q.risks_red_flags)} "
            f"(first: {q.risks_red_flags[0]})"
        )
    lines += [
        "",
        "Try it on your own tender:",
        "  bidcheck tender.md --profile profiles/eo-ir-supplier.json "
        "--board-pack",
        "Pick a segment profile pack in profiles/, edit the keywords, "
        "and the same verdict runs against your company.",
        "",
    ]
    return "\n".join(lines)
