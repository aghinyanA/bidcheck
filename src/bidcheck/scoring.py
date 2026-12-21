"""Deterministic fit scoring against a company profile.

Six weighted dimensions, each 0-100 with a plain-language rationale.
The score is a qualification aid for the bid/no-bid discussion. It is
NOT a prediction of award: it says how well this tender fits this
company and how much friction stands in the way, nothing more.

Hard rules (caps a bid board would apply before looking at the total):
- An exclusion keyword match caps the total at 25, whatever the fit.
- A submission deadline already passed caps the total at 25: the bid
  cannot be submitted, however good the fit was.
- No product keyword and no CPV match caps the total at 40: other
  dimensions cannot compensate for not selling what is being bought.
- Under a week to the deadline caps the total at 64 (HOLD at best):
  qualify only if the bid is already substantially prepared.
- Clearance / export / ITAR / dual-use terms are flagged as questions
  for the review, never concluded either way by this tool.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .awards import AwardsAnalysis
from .models import Qualification
from .profile import CompanyProfile

EXCLUSION_CAP = 25
PAST_DEADLINE_CAP = 25
NO_FIT_CAP = 40
SHORT_DEADLINE_CAP = 64
SHORT_DEADLINE_DAYS = 7

# dimension -> weight in the total (sums to 100)
WEIGHTS = {
    "product_fit": 30,
    "market_fit": 15,
    "eligibility_burden": 15,
    "timing": 15,
    "competition": 10,
    "strategic_value": 15,
}

_COUNTRY_NAMES = {
    "NO": "norway", "SE": "sweden", "DK": "denmark", "FI": "finland",
    "IS": "iceland", "EE": "estonia", "LV": "latvia", "LT": "lithuania",
    "PL": "poland", "DE": "germany", "NL": "netherlands", "BE": "belgium",
    "FR": "france", "ES": "spain", "IT": "italy", "PT": "portugal",
    "IE": "ireland", "GB": "united kingdom", "UK": "united kingdom",
    "AT": "austria", "CH": "switzerland", "CZ": "czechia", "SK": "slovakia",
    "HU": "hungary", "RO": "romania", "BG": "bulgaria", "HR": "croatia",
    "SI": "slovenia", "GR": "greece", "MT": "malta", "CY": "cyprus",
    "LU": "luxembourg", "NOR": "norway", "SWE": "sweden", "DNK": "denmark",
    "FIN": "finland", "POL": "poland", "DEU": "germany", "NLD": "netherlands",
    "FRA": "france", "ESP": "spain", "ITA": "italy", "GBR": "united kingdom",
}

# Terms that must be reviewed by a human with the right clearance/export
# competence. BidCheck only raises the question.
_REVIEW_TERMS: tuple[tuple[str, str], ...] = (
    ("security clearance", "Security clearance is mentioned: who on the team holds it, and does it transfer to this buyer/country?"),
    ("nato clearance", "NATO clearance is mentioned: confirm level, validity and facility requirements with security."),
    ("classified", "Classified material is mentioned: confirm handling, storage and personnel requirements before bidding."),
    ("itar", "ITAR is mentioned: export-control review needed on components, data and personnel access."),
    ("export licence", "An export licence is mentioned: confirm issuing authority and lead time."),
    ("export license", "An export license is mentioned: confirm issuing authority and lead time."),
    ("export control", "Export control is mentioned: confirm classification of the product and end-use restrictions."),
    ("dual-use", "Dual-use is mentioned: confirm classification and licensing route before bidding."),
    ("dual use", "Dual use is mentioned: confirm classification and licensing route before bidding."),
)

_PLATFORM_TERMS = ("platform builder", "shipbuilder", "shipyard", "vessel builder", "vehicle builder", "aircraft manufacturer", "prime contractor")
_INTEGRATOR_TERMS = ("system integrator", "systems integrator", "integrator", "consortium", "subcontractor", "through a partner", "reseller", "local partner")


@dataclass
class Dimension:
    name: str
    label: str
    score: int
    weight: int
    rationale: str
    sources: list[str] = field(default_factory=list)


@dataclass
class Assessment:
    company: str
    total: int
    verdict: str  # QUALIFY | HOLD | DECLINE
    verdict_reason: str
    dimensions: list[Dimension] = field(default_factory=list)
    product: str | None = None
    fit_level: str = "Adjacent"  # Fit | Partial | Adjacent
    matched_keywords: list[str] = field(default_factory=list)
    route: str = "direct"  # direct | through platform builder | through integrator
    route_reason: str = ""
    exclusion_hits: list[str] = field(default_factory=list)
    caps_applied: list[str] = field(default_factory=list)
    review_questions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "company": self.company,
            "total_score": self.total,
            "verdict": self.verdict,
            "verdict_reason": self.verdict_reason,
            "note": "Qualification aid only; not a prediction of award.",
            "product": self.product,
            "fit_level": self.fit_level,
            "matched_keywords": self.matched_keywords,
            "route_to_market": self.route,
            "route_reason": self.route_reason,
            "exclusion_hits": self.exclusion_hits,
            "exclusion_cap": EXCLUSION_CAP if self.exclusion_hits else None,
            "caps_applied": self.caps_applied,
            "review_questions": self.review_questions,
            "dimensions": [
                {
                    "name": d.name, "label": d.label, "score": d.score,
                    "weight": d.weight, "rationale": d.rationale,
                    "sources": d.sources,
                }
                for d in self.dimensions
            ],
        }


def _clamp(value: float) -> int:
    return max(0, min(100, round(value)))


def _hits(text: str, terms) -> list[str]:
    lowered = " ".join(text.lower().split())
    return [t for t in terms if " ".join(t.lower().split()) in lowered]


def cite_line(text: str, needle: str) -> str | None:
    """'document line N' citation for the first line containing needle."""
    lowered = needle.lower()
    for number, line in enumerate(text.splitlines(), start=1):
        if lowered in line.lower():
            return f"document line {number}"
    return None


def _country_code(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip().lower()
    for code, name in _COUNTRY_NAMES.items():
        if text == code.lower() or text == name:
            return code[:2] if len(code) == 3 else code
    return value.strip().upper()[:2] if len(value.strip()) <= 3 else None


def assess(
    q: Qualification,
    profile: CompanyProfile,
    awards: AwardsAnalysis | None = None,
) -> Assessment:
    text = q.document_text or " ".join(
        [q.title, q.buyer or "", *q.eligibility_requirements,
         *q.mandatory_documents, *q.evaluation_criteria, *q.risks_red_flags]
    )
    lowered = text.lower()
    dimensions: list[Dimension] = []

    # --- product fit -----------------------------------------------------
    # Keyword hits are weighted by feedback (profile.keyword_weights,
    # default 1.0): agree/disagree on past verdicts tunes how much a
    # keyword counts, never whether it matched.
    def weighted(hits: list[str]) -> float:
        return sum(
            profile.keyword_weights.get(h.strip().lower(), 1.0) for h in hits
        )

    best_name, best_hits, best_weight = None, [], 0.0
    for product in profile.products:
        hits = _hits(text, product.keywords)
        if weighted(hits) > best_weight or (
            hits and best_name is None
        ):
            best_name, best_hits, best_weight = product.name, hits, weighted(hits)
    cpv_exact = [c for c in q.cpv_codes if c in profile.cpv_codes]
    cpv_prefix = [
        c for c in q.cpv_codes
        if c not in cpv_exact and any(c[:4] == p[:4] for p in profile.cpv_codes)
    ]
    effective_hits = round(best_weight)
    base = {0: 5, 1: 45, 2: 65, 3: 80}.get(effective_hits, 92)
    product_score = _clamp(base + (8 if cpv_exact else 4 if cpv_prefix else 0))
    if effective_hits >= 3 or cpv_exact:
        fit_level = "Fit"
    elif best_hits or cpv_prefix:
        fit_level = "Partial"
    else:
        fit_level = "Adjacent"
    weighted_note = (
        f" (feedback-weighted as {best_weight:.2f})"
        if profile.keyword_weights and best_hits
        and abs(best_weight - len(best_hits)) > 0.01
        else ""
    )
    rationale = (
        f"{len(best_hits)} keyword(s) for '{best_name}' matched{weighted_note}"
        + (f": {', '.join(best_hits)}" if best_hits else "")
        + (f"; CPV {', '.join(cpv_exact)} matches the profile exactly" if cpv_exact else "")
        + (f"; CPV {', '.join(cpv_prefix)} shares a CPV group with the profile" if cpv_prefix else "")
        + "."
    ) if best_name else "Profile has no products to match against."
    sources = [f"profile product '{best_name}'"] if best_name else []
    if best_hits and (line := cite_line(text, best_hits[0])):
        sources.append(line)
    if q.cpv_codes:
        sources.append("cpv_codes field")
    dimensions.append(Dimension("product_fit", "Product fit", product_score,
                                WEIGHTS["product_fit"], rationale, sources))

    # --- market / country fit -------------------------------------------
    tender_country = _country_code(q.country)
    profile_countries = {_country_code(c) or c for c in profile.countries}
    if tender_country and tender_country in profile_countries:
        market_score = 90
        rationale = f"Buyer country {tender_country} is in the profile's market list."
    elif tender_country:
        market_score = 20
        rationale = f"Buyer country {tender_country} is not in the profile's market list ({', '.join(sorted(profile_countries)) or 'empty'})."
    else:
        market_score = 50
        rationale = "Buyer country not found in the document; market fit cannot be confirmed."
    dimensions.append(Dimension("market_fit", "Market / country fit", market_score,
                                WEIGHTS["market_fit"], rationale, ["country field"]))

    # --- eligibility burden (higher = lighter burden) --------------------
    burden_signals = _hits(
        " ".join(q.eligibility_requirements + q.mandatory_documents),
        ("turnover", "insurance", "references", "certified", "24/7",
         "audited", "bond", "years of trading", "site visit"),
    )
    burden_score = _clamp(
        90 - 4 * len(q.eligibility_requirements)
        - 2 * len(q.mandatory_documents) - 3 * len(burden_signals)
    )
    rationale = (
        f"{len(q.eligibility_requirements)} eligibility requirement(s) and "
        f"{len(q.mandatory_documents)} mandatory document(s)"
        + (f"; heavier signals: {', '.join(burden_signals)}" if burden_signals else "")
        + ". Higher score means lighter burden."
    )
    dimensions.append(Dimension("eligibility_burden", "Eligibility burden",
                                burden_score, WEIGHTS["eligibility_burden"],
                                rationale,
                                ["eligibility_requirements field",
                                 "mandatory_documents field"]))

    # --- timing ----------------------------------------------------------
    days = q.days_to_deadline
    if days is None:
        timing_score, rationale = 40, "Submission deadline not found; timing cannot be assessed."
    elif days < 0:
        timing_score, rationale = 0, f"Deadline passed {-days} day(s) ago."
    else:
        timing_score = (90 if days >= 60 else 80 if days >= 45 else 65 if days >= 30
                        else 50 if days >= 21 else 35 if days >= 14 else 20 if days >= 7 else 10)
        rationale = f"{days} day(s) to the submission deadline."
    if q.days_to_clarification_deadline is not None and q.days_to_clarification_deadline < 0:
        timing_score = _clamp(timing_score - 15)
        rationale += " Clarification-question deadline has already passed."
    dimensions.append(Dimension("timing", "Timing", timing_score,
                                WEIGHTS["timing"], rationale, ["deadline field"]))

    # --- competition / incumbency ---------------------------------------
    incumbent_terms = _hits(text, ("incumbent", "current supplier",
                                   "existing contractor", "only one supplier",
                                   "or equivalent"))
    if awards is not None and awards.repeat_winner:
        competition_score = 35
        rationale = (f"{awards.repeat_winner} won {awards.repeat_winner_wins} of "
                     f"{len(awards.awards)} recorded awards from this buyer: "
                     "an entrenched incumbent signal.")
        comp_sources = ["awards file"]
    elif awards is not None and awards.awards:
        competition_score = 65
        rationale = (f"{len(awards.awards)} recorded award(s) from this buyer, "
                     "no repeat winner: the field looks contestable.")
        comp_sources = ["awards file"]
    elif incumbent_terms:
        competition_score = 40
        rationale = f"Incumbency/specification signals in the text: {', '.join(incumbent_terms)}."
        comp_sources = [cite_line(text, incumbent_terms[0]) or "document text"]
    else:
        competition_score = 55
        rationale = "No award history supplied and no incumbency signals found; competition is unknown, scored neutral."
        comp_sources = ["document text"]
    if incumbent_terms and awards is not None and awards.repeat_winner:
        competition_score = _clamp(competition_score - 5)
        rationale += f" Text also signals: {', '.join(incumbent_terms)}."
    dimensions.append(Dimension("competition", "Competition / incumbency",
                                competition_score, WEIGHTS["competition"],
                                rationale, comp_sources))

    # --- strategic value -------------------------------------------------
    strategic_signals = _hits(
        text,
        ("framework agreement", "extension", "multi-year", "initial term",
         "reference site", "pilot", "strategic", "long-term"),
    )
    strategic_score = _clamp(40 + 8 * len(strategic_signals)
                             + (10 if fit_level == "Fit" else 0))
    rationale = (
        f"Strategic signals: {', '.join(strategic_signals)}."
        if strategic_signals else
        "No framework, duration or reference-value signals found."
    )
    dimensions.append(Dimension("strategic_value", "Strategic value",
                                strategic_score, WEIGHTS["strategic_value"],
                                rationale, ["document text"]))

    # --- route to market -------------------------------------------------
    platform_hits = _hits(text, _PLATFORM_TERMS)
    integrator_hits = _hits(text, _INTEGRATOR_TERMS)
    if platform_hits:
        route = "through platform builder"
        route_reason = f"Document mentions {', '.join(platform_hits)}: the product likely reaches the buyer on someone else's platform."
    elif integrator_hits:
        route = "through integrator"
        route_reason = f"Document mentions {', '.join(integrator_hits)}: delivery looks integrator-led."
    elif fit_level == "Adjacent":
        route = "through integrator"
        route_reason = "Fit is only adjacent; an integrator or partner would need to carry the core scope."
    else:
        route = "direct"
        route_reason = "Buyer contracts directly and the product fit carries the scope; no platform/integrator signals found."

    # --- exclusions, review questions, verdict ---------------------------
    exclusion_hits = _hits(text, profile.exclusions)
    review_questions = [question for term, question in _REVIEW_TERMS if term in lowered]

    total = _clamp(sum(d.score * d.weight for d in dimensions) / 100)
    caps_applied: list[str] = []
    if exclusion_hits:
        total = min(total, EXCLUSION_CAP)
        caps_applied.append(f"exclusion cap {EXCLUSION_CAP}")
    if days is not None and days < 0:
        total = min(total, PAST_DEADLINE_CAP)
        caps_applied.append(f"past-deadline cap {PAST_DEADLINE_CAP}")
    if not best_hits and not cpv_exact and not cpv_prefix:
        total = min(total, NO_FIT_CAP)
        caps_applied.append(f"no-product-fit cap {NO_FIT_CAP}")
    if days is not None and 0 <= days < SHORT_DEADLINE_DAYS:
        total = min(total, SHORT_DEADLINE_CAP)
        caps_applied.append(f"short-deadline cap {SHORT_DEADLINE_CAP}")
    if total >= 65:
        verdict = "QUALIFY"
    elif total >= 45:
        verdict = "HOLD"
    else:
        verdict = "DECLINE"
    if exclusion_hits:
        reason = (f"Exclusion keyword(s) matched ({', '.join(exclusion_hits)}); "
                  f"score capped at {EXCLUSION_CAP}.")
    elif days is not None and days < 0:
        reason = (f"Submission deadline passed {-days} day(s) ago; "
                  f"score capped at {PAST_DEADLINE_CAP}.")
    elif not best_hits and not cpv_exact and not cpv_prefix:
        reason = ("No product keyword or CPV match against the profile; "
                  f"score capped at {NO_FIT_CAP}.")
    elif days is not None and 0 <= days < SHORT_DEADLINE_DAYS and verdict == "HOLD":
        reason = (f"Strong fit but only {days} day(s) to the deadline; "
                  "hold unless the bid is already substantially prepared.")
    elif verdict == "QUALIFY":
        reason = f"{fit_level} product fit via {route} route, with time to bid."
    elif verdict == "HOLD":
        weakest = min(dimensions, key=lambda d: d.score)
        reason = f"Borderline: weakest dimension is {weakest.label.lower()} ({weakest.score}/100). Resolve it before committing bid resources."
    else:
        weakest = min(dimensions, key=lambda d: d.score)
        reason = f"Below the qualify line; weakest dimension is {weakest.label.lower()} ({weakest.score}/100)."

    return Assessment(
        company=profile.company, total=total, verdict=verdict,
        verdict_reason=reason, dimensions=dimensions, product=best_name,
        fit_level=fit_level, matched_keywords=best_hits, route=route,
        route_reason=route_reason, exclusion_hits=exclusion_hits,
        caps_applied=caps_applied,
        review_questions=review_questions,
    )
