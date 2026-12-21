"""BidCheck Weekly: the dated report a Grok Bot delivers every week.

``bidcheck weekly --segment eo-ir-supplier --out reports/`` searches
live TED (tenders + early signals), and writes
``reports/bidcheck-weekly-YYYY-MM-DD.md``: top QUALIFY matches with
win-guide summaries, early signals to position on, the why-not
register (declines with reasons, so the filter stays visible), and a
coverage note stating exactly what was searched.

``--offline-sample`` renders the same report from embedded fictional
notices, for tests, demos and the sample report shipped in reports/.
Sample output is labelled SAMPLE on every page; live output never is.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from .profile import CompanyProfile
from .ted_search import (
    SearchResults,
    _rank,
    render_search_markdown,
    search_tenders,
)

SAMPLE_PROFILE = {
    "company": "Northlight Coastal Systems (fictional)",
    "products": [
        {
            "name": "EO/IR cameras",
            "keywords": ["eo/ir", "thermal imaging", "infrared camera",
                         "electro-optical", "surveillance system",
                         "observation system", "searchlight"],
        },
        {
            "name": "Harbour lighting maintenance",
            "keywords": ["harbour lighting", "lighting maintenance",
                         "ferry terminal"],
        },
    ],
    "cpv_codes": ["38600000", "35120000", "50232100"],
    "countries": ["NO", "SE", "DK", "FI"],
    "exclusions": ["weapon", "ammunition"],
}


def _notice(pub, title, buyer, country, cpv, deadline, desc,
            ntype="cn-standard", published="2026-12-15+01:00"):
    return {
        "publication-number": pub,
        "notice-title": {"eng": title},
        "buyer-name": {"eng": [buyer]},
        "buyer-country": [country],
        "classification-cpv": cpv,
        "notice-type": ntype,
        "publication-date": published,
        "deadline-receipt-tender-date-lot": [deadline] if deadline else [],
        "description-lot": {"eng": [desc]},
    }


SAMPLE_NOTICES = [
    _notice(
        "SAMPLE-001", "Coastal surveillance system with thermal imaging",
        "Example Coast Guard (fictional)", "NOR",
        ["35120000", "38600000"], "2027-02-20Z",
        "Electro-optical surveillance system with infrared camera "
        "and searchlight for coastal stations. Framework agreement, "
        "initial term four years with extension options. Evaluation: "
        "quality 60 percent, price 40 percent.",
    ),
    _notice(
        "SAMPLE-002", "Harbour lighting maintenance, ferry terminals",
        "Port of Northhaven Authority (fictional)", "NOR",
        ["50232100"], "2027-03-15Z",
        "Harbour lighting and lighting maintenance across ferry "
        "terminal sites. Framework agreement with extensions.",
    ),
    _notice(
        "SAMPLE-003", "Thermal camera mounts for weapon stations",
        "Example Army Procurement (fictional)", "SWE",
        ["38600000"], "2027-01-25Z",
        "Thermal imaging camera integrated with weapon station and "
        "ammunition handling.",
    ),
    _notice(
        "SAMPLE-004", "Office cleaning services, regional offices",
        "Example Municipality (fictional)", "FIN",
        ["90910000"], "2027-01-30Z",
        "Cleaning services for municipal office buildings.",
    ),
    _notice(
        "SAMPLE-005", "Observation system upgrade, border posts",
        "Example Border Guard (fictional)", "FIN",
        ["35120000"], "2027-02-28Z",
        "Observation system with electro-optical sensors and "
        "surveillance system integration. Security clearance "
        "required for installation personnel.",
    ),
]

SAMPLE_EARLY = [
    _notice(
        "SAMPLE-PIN-001", "Planned: coastal surveillance renewal",
        "Example Coast Guard (fictional)", "DNK",
        ["35120000"], None,
        "Prior information: planned renewal of coastal surveillance "
        "system with thermal imaging, market consultation expected.",
        ntype="pin-only",
    ),
    _notice(
        "SAMPLE-PIN-002", "Planned: harbour lighting framework",
        "Example Port Authority (fictional)", "SWE",
        ["50232100"], None,
        "Prior information: harbour lighting maintenance framework "
        "planned for next year.",
        ntype="pin-only",
    ),
]


def sample_results(
    profile: CompanyProfile | None = None, today: date | None = None
) -> SearchResults:
    """Fictional SearchResults, ranked by the real scorer."""
    profile = profile or CompanyProfile.from_dict(SAMPLE_PROFILE)
    today = today or date(2026, 12, 21)
    results = SearchResults(
        query="(offline sample - no TED query was run)",
        total=len(SAMPLE_NOTICES),
        hits=_rank(SAMPLE_NOTICES, profile, today, early_signal=False),
        early_query="(offline sample - no TED query was run)",
        early_total=len(SAMPLE_EARLY),
        early_hits=_rank(SAMPLE_EARLY, profile, today, early_signal=True),
    )
    for hit in results.hits + results.early_hits:
        hit.url = None  # fictional references must not look like real TED links
    return results


def _win_guide_summary(hit) -> list[str]:
    guide = hit.win_guide
    if guide is None:
        return []
    lines = [f"**Win guide summary.** Best route: {guide.route}. "
             f"{guide.route_reason}"]
    for label, items in (
        ("Positioning", guide.positioning),
        ("Incumbent", guide.incumbent),
        ("Ask in time", guide.clarification_questions),
        ("Timeline", guide.timeline),
        ("Walk away if", guide.risks_walkaway),
    ):
        if items:
            lines.append(f"- {label}: {items[0]}")
    return lines


def render_weekly(
    results: SearchResults,
    profile: CompanyProfile,
    days: int = 7,
    today: date | None = None,
    sample: bool = False,
    segment: str | None = None,
) -> str:
    today = today or date.today()
    since = today - timedelta(days=days)
    qualify = [h for h in results.hits if h.assessment.verdict == "QUALIFY"]
    hold = [h for h in results.hits if h.assessment.verdict == "HOLD"]
    decline = [h for h in results.hits if h.assessment.verdict == "DECLINE"]
    label = " (SAMPLE - fictional data)" if sample else ""
    lines = [
        f"# BidCheck Weekly{label}: {today.isoformat()}",
        "",
        f"For **{profile.company}**"
        + (f" (segment pack: {segment})" if segment else "")
        + f". Window: notices published {since.isoformat()} to "
        f"{today.isoformat()} ({days} days). "
        f"{len(qualify)} QUALIFY, {len(hold)} HOLD, "
        f"{len(decline)} DECLINE, {len(results.early_hits)} early "
        "signal(s) shown. Verdicts are a qualification aid, not a "
        "prediction of award; verify scope and deadline on the TED "
        "notice before acting.",
        "",
        "## Top QUALIFY matches",
        "",
    ]
    if qualify:
        for rank, hit in enumerate(qualify, start=1):
            q, a = hit.qualification, hit.assessment
            lines += [
                f"### {rank}. {a.verdict} {a.total}/100 - {q.title}",
                "",
                f"Buyer: {q.buyer or 'not in notice'}"
                + (f" ({q.country})" if q.country else "")
                + f" | Deadline: {q.deadline or 'not in notice'}"
                + (f" ({q.days_to_deadline} days)"
                   if q.days_to_deadline is not None else "")
                + f" | Product: {a.product or 'CPV only'} ({a.fit_level})"
                + f" | Route: {a.route}",
                "",
                a.verdict_reason,
                "",
            ]
            lines += _win_guide_summary(hit) + [""]
            if hit.url:
                lines += [f"TED: {hit.url}", ""]
    else:
        lines += [
            "No QUALIFY matches this week. That is information, not "
            "failure: check the HOLD list and early signals before "
            "widening the profile.",
            "",
        ]
    if hold:
        lines += ["## HOLD: resolve before committing", ""]
        for hit in hold:
            q, a = hit.qualification, hit.assessment
            lines.append(
                f"- **HOLD {a.total}/100** {q.title} "
                f"({q.buyer or 'buyer not in notice'}): {a.verdict_reason}"
            )
        lines.append("")
    lines += [
        "## Early signals: position before the notice",
        "",
    ]
    if results.early_hits:
        for hit in results.early_hits:
            q, a = hit.qualification, hit.assessment
            lines.append(
                f"- **{a.verdict} {a.total}/100** {q.title} "
                f"({q.buyer or 'buyer not in notice'}"
                + (f", {q.country}" if q.country else "")
                + f", published {hit.publication_date or 'unknown'}). "
                "Planned purchase, not yet a tender: this is the "
                "window to be known before the contract notice lands."
            )
        lines.append("")
    else:
        lines += ["No matching prior information notices in the window.", ""]
    lines += [
        "## Why-not register: declines with reasons",
        "",
        "The filter stays visible. Disagree with a call? Record it: "
        "`bidcheck feedback --register register.json --ref <ref> "
        "--disagree --reason \"...\" --keywords \"...\"` and the "
        "profile weights adjust.",
        "",
    ]
    if decline:
        for hit in decline:
            q, a = hit.qualification, hit.assessment
            lines.append(
                f"- **DECLINE {a.total}/100** {q.title} "
                f"(ref {q.reference or 'unknown'}): {a.verdict_reason}"
            )
        lines.append("")
    else:
        lines += ["No declines in the shown shortlist.", ""]
    lines += [
        "## Coverage note",
        "",
        f"- Searched: TED contract notices"
        + (" and prior information notices (early signals)"
           if results.early_query else "")
        + f" published in the last {days} day(s), matching profile "
        f"CPV codes ({', '.join(profile.cpv_codes) or 'none'}) and "
        "product phrases"
        + (f", buyer countries {', '.join(profile.countries)}"
           if profile.countries else "")
        + ".",
        f"- TED reported {results.total} matching tender(s)"
        + (f" and {results.early_total} early signal(s)"
           if results.early_query else "")
        + f"; this report ranks and shows {len(results.hits)} "
        "tender(s)"
        + (f" and {len(results.early_hits)} early signal(s)"
           if results.early_query else "")
        + ".",
        "- Not searched: national portals below EU thresholds, "
        "notices without matching CPV/keywords, and anything behind "
        "a buyer login. Absence here is not absence in the market.",
        "- Query: `" + results.query + "`",
    ]
    if results.early_query:
        lines.append("- Early-signals query: `" + results.early_query + "`")
    if sample:
        lines += [
            "",
            "**SAMPLE REPORT.** Every notice, buyer and score above "
            "is fictional, generated offline to show the format. "
            "Run `bidcheck weekly --profile profile.json` for the "
            "live TED version.",
        ]
    lines += [
        "",
        "BidCheck never submits a bid or contacts a buyer. The "
        "judgement stays human; the reading does not have to be.",
        "",
    ]
    return "\n".join(lines)


def run_weekly(
    profile: CompanyProfile,
    days: int = 7,
    limit: int = 20,
    today: date | None = None,
    timeout: float = 60.0,
    opener=None,
) -> SearchResults:
    return search_tenders(
        profile, days=days, limit=limit, early_signals=True,
        today=today, timeout=timeout, opener=opener,
    )


def weekly_filename(today: date, sample: bool = False) -> str:
    suffix = "-sample" if sample else ""
    return f"bidcheck-weekly-{today.isoformat()}{suffix}.md"


def write_weekly(
    out_dir: str | Path, content: str, today: date, sample: bool = False
) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / weekly_filename(today, sample=sample)
    path.write_text(content, encoding="utf-8")
    return path
