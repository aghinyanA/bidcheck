"""Live tender search against the TED Search API, ranked by fit.

``bidcheck search --profile profile.json`` builds an expert query from
the profile (CPV codes, product keywords, countries, publication-date
window), POSTs it to the public TED Search API v3 (no key needed),
qualifies every returned notice with the existing scoring, and prints a
ranked shortlist. ``--early-signals`` adds a second pass over prior
information notices (planned purchases) so the user can position
before the contract notice exists.

Network honesty: TED is slow (seconds per query) and can be
unreachable. Failures raise TedSearchError with a plain message; the
CLI prints it and exits 1. Nothing is cached and no result is invented:
an empty shortlist means TED returned nothing for that query.
"""

from __future__ import annotations

import http.client
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, timedelta

from .dates import apply_countdowns
from .models import Qualification
from .offline import _RED_FLAGS, _go_no_go_questions
from .profile import CompanyProfile
from .scoring import Assessment, assess
from .winguide import WinGuide, build_win_guide

TED_SEARCH_URL = "https://api.ted.europa.eu/v3/notices/search"
DEFAULT_TIMEOUT = 60.0

# Open calls for tender, and prior information notices (early signals).
TENDER_NOTICE_TYPES = ("cn-standard", "cn-social", "pin-cfc-standard", "pin-cfc-social")
EARLY_NOTICE_TYPES = ("pin-only",)

FIELDS = [
    "publication-number",
    "notice-title",
    "buyer-name",
    "buyer-country",
    "classification-cpv",
    "notice-type",
    "publication-date",
    "deadline-receipt-tender-date-lot",
    "description-lot",
]

# Profile countries are alpha-2; TED buyer-country is alpha-3.
ALPHA3 = {
    "AT": "AUT", "BE": "BEL", "BG": "BGR", "HR": "HRV", "CY": "CYP",
    "CZ": "CZE", "DK": "DNK", "EE": "EST", "FI": "FIN", "FR": "FRA",
    "DE": "DEU", "GR": "GRC", "HU": "HUN", "IE": "IRL", "IT": "ITA",
    "LV": "LVA", "LT": "LTU", "LU": "LUX", "MT": "MLT", "NL": "NLD",
    "PL": "POL", "PT": "PRT", "RO": "ROU", "SK": "SVK", "SI": "SVN",
    "ES": "ESP", "SE": "SWE", "NO": "NOR", "IS": "ISL", "LI": "LIE",
    "GB": "GBR", "UK": "GBR", "CH": "CHE",
}
ALPHA2 = {v: k for k, v in ALPHA3.items() if k != "UK"}


class TedSearchError(RuntimeError):
    pass


@dataclass
class SearchHit:
    qualification: Qualification
    assessment: Assessment
    notice_type: str | None = None
    publication_date: str | None = None
    url: str | None = None
    early_signal: bool = False
    win_guide: WinGuide | None = None

    def to_dict(self) -> dict:
        q = self.qualification
        return {
            "reference": q.reference,
            "title": q.title,
            "buyer": q.buyer,
            "country": q.country,
            "notice_type": self.notice_type,
            "publication_date": self.publication_date,
            "deadline": q.deadline,
            "days_to_deadline": q.days_to_deadline,
            "cpv_codes": q.cpv_codes,
            "url": self.url,
            "early_signal": self.early_signal,
            "assessment": self.assessment.to_dict(),
            "win_guide": self.win_guide.to_dict() if self.win_guide else None,
        }


@dataclass
class SearchResults:
    query: str
    total: int
    hits: list[SearchHit] = field(default_factory=list)
    early_query: str | None = None
    early_total: int = 0
    early_hits: list[SearchHit] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "source": "TED Search API (api.ted.europa.eu/v3/notices/search)",
            "query": self.query,
            "total_matching": self.total,
            "note": (
                "Ranked by fit against the profile. Verdicts are a "
                "qualification aid, not a prediction of award. Every "
                "row links to its TED notice; verify deadline and "
                "scope there before acting."
            ),
            "tenders": [h.to_dict() for h in self.hits],
            "early_signals": [h.to_dict() for h in self.early_hits],
            "early_signals_query": self.early_query,
            "early_signals_total_matching": self.early_total,
        }


def build_query(
    profile: CompanyProfile,
    days: int = 30,
    early_signals: bool = False,
    today: date | None = None,
    max_keywords: int = 6,
) -> str:
    """TED expert query from a profile. Raises if nothing to search by."""
    today = today or date.today()
    since = (today - timedelta(days=max(days, 1))).strftime("%Y%m%d")

    match_parts: list[str] = []
    cpv = [c for c in profile.cpv_codes if re.fullmatch(r"\d{8}", c)]
    if cpv:
        match_parts.append(f"classification-cpv IN ({' '.join(cpv)})")
    keywords: list[str] = []
    for product in profile.products:
        for keyword in product.keywords:
            keyword = keyword.strip().lower()
            # Title phrases only: single generic words match half of TED.
            if " " in keyword and keyword not in keywords:
                keywords.append(keyword)
    keywords = keywords[:max_keywords]
    if keywords:
        phrases = " OR ".join(f'notice-title~("{k}")' for k in keywords)
        match_parts.append(f"({phrases})")
    if not match_parts:
        raise TedSearchError(
            "Profile has no CPV codes and no multi-word product "
            "keywords, so there is nothing to search TED by. Add CPV "
            "codes or buyer phrases to the profile (see "
            "`bidcheck profile build`)."
        )

    parts = [f"({' OR '.join(match_parts)})"]
    countries = [
        ALPHA3[c] for c in (c.upper() for c in profile.countries)
        if c in ALPHA3
    ]
    if countries:
        parts.append(f"buyer-country IN ({' '.join(countries)})")
    types = EARLY_NOTICE_TYPES if early_signals else TENDER_NOTICE_TYPES
    parts.append(f"notice-type IN ({' '.join(types)})")
    parts.append(f"publication-date>={since}")
    return " AND ".join(parts) + " SORT BY publication-date DESC"


def _text(value: object) -> str | None:
    """Flatten a TED field, preferring English (eng/en)."""
    if value is None:
        return None
    if isinstance(value, (str, int, float)):
        text = str(value).strip()
        return text or None
    if isinstance(value, dict):
        for lang in ("eng", "en"):
            if lang in value:
                text = _text(value[lang])
                if text:
                    return text
        for item in value.values():
            text = _text(item)
            if text:
                return text
        return None
    if isinstance(value, list):
        for item in value:
            text = _text(item)
            if text:
                return text
        return None
    return None


def _all_text(value: object) -> str:
    if isinstance(value, dict):
        # English description if present, else the first language.
        for lang in ("eng", "en"):
            if lang in value:
                return _all_text(value[lang])
        return " ".join(_all_text(v) for v in list(value.values())[:1])
    if isinstance(value, list):
        return " ".join(_all_text(v) for v in value)
    return str(value) if value is not None else ""


def notice_to_qualification(notice: dict) -> Qualification:
    q = Qualification(source_mode="ted-search")
    q.title = _text(notice.get("notice-title")) or q.title
    q.buyer = _text(notice.get("buyer-name"))
    q.reference = _text(notice.get("publication-number"))
    deadline = _text(notice.get("deadline-receipt-tender-date-lot"))
    q.deadline = deadline[:10] if deadline else None
    country = _text(notice.get("buyer-country"))
    q.country = ALPHA2.get((country or "").upper(), country)
    raw_cpv = notice.get("classification-cpv") or []
    if isinstance(raw_cpv, str):
        raw_cpv = [raw_cpv]
    q.cpv_codes = sorted(
        {
            re.sub(r"\D", "", str(c))[:8]
            for c in raw_cpv
            if len(re.sub(r"\D", "", str(c))) >= 8
        }
    )
    description = _all_text(notice.get("description-lot"))
    q.document_text = "\n".join(
        part for part in (q.title, q.buyer or "", description) if part
    )
    lowered = q.document_text.lower()
    for keyword, flag in _RED_FLAGS:
        if keyword in lowered and flag not in q.risks_red_flags:
            q.risks_red_flags.append(flag)
    q.go_no_go_questions = _go_no_go_questions(q)
    return q


def fetch_notices(
    query: str,
    limit: int = 20,
    timeout: float = DEFAULT_TIMEOUT,
    opener=None,
    url: str = TED_SEARCH_URL,
) -> tuple[int, list[dict]]:
    """One TED Search API call. Returns (total matching, notices)."""
    payload = {
        "query": query,
        "fields": FIELDS,
        "limit": max(1, min(limit, 250)),
        "page": 1,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "BidCheck (tender qualification; +https://github.com/aghinyanA/bidcheck)",
        },
        method="POST",
    )
    open_url = opener or urllib.request.urlopen
    # TED sometimes drops large chunked responses mid-read
    # (http.client.IncompleteRead, seen live 2026-12-22 on the first
    # real Weekly run). Retry transient read failures a few times
    # before giving up; never parse a partial body.
    body = None
    last_exc: Exception | None = None
    for attempt in range(12):
        try:
            with open_url(request, timeout=timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
            break
        except (http.client.IncompleteRead, ConnectionResetError) as exc:
            last_exc = exc
            if attempt < 11:
                time.sleep(min(2 * (attempt + 1), 10))
                continue
            raise TedSearchError(
                f"TED Search API dropped the response mid-read after "
                f"12 attempts ({exc}). Retry in a minute. "
                "No results were invented to fill the gap."
            ) from exc
        except urllib.error.HTTPError as exc:
            if exc.code in (307, 429, 502, 503, 504) and attempt < 11:
                # CloudFront intermittently 307s TED POSTs (live
                # 2026-12-22); same request usually succeeds.
                time.sleep(min(2 * (attempt + 1), 10))
                continue
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise TedSearchError(
                f"TED Search API returned HTTP {exc.code}: {detail}. "
                "The query may use a field or value TED rejects; try "
                "fewer CPV codes/countries, or check the query on "
                "ted.europa.eu expert search."
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise TedSearchError(
                f"Could not reach the TED Search API ({exc}). TED is "
                "often slow; retry in a minute, or check your network. "
                "No results were invented to fill the gap."
            ) from exc
        except json.JSONDecodeError as exc:
            raise TedSearchError(
                "TED Search API returned a response that is not JSON."
            ) from exc
    notices = body.get("notices") or []
    total = body.get("totalNoticeCount")
    return (int(total) if isinstance(total, int) else len(notices)), notices


def _rank(
    notices: list[dict],
    profile: CompanyProfile,
    today: date,
    early_signal: bool,
) -> list[SearchHit]:
    hits: list[SearchHit] = []
    for notice in notices:
        q = notice_to_qualification(notice)
        apply_countdowns(q, today)
        assessment = assess(q, profile)
        reference = q.reference
        hit = SearchHit(
                qualification=q,
                assessment=assessment,
                notice_type=_text(notice.get("notice-type")),
                publication_date=(_text(notice.get("publication-date")) or "")[:10] or None,
                url=(
                    f"https://ted.europa.eu/en/notice/{reference}"
                    if reference else None
                ),
                early_signal=early_signal,
        )
        if assessment.verdict == "QUALIFY":
            hit.win_guide = build_win_guide(q, assessment, profile, today=today)
        hits.append(hit)
    hits.sort(key=lambda h: h.assessment.total, reverse=True)
    return hits


def search_tenders(
    profile: CompanyProfile,
    days: int = 30,
    limit: int = 20,
    early_signals: bool = False,
    today: date | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    opener=None,
) -> SearchResults:
    today = today or date.today()
    # Fetch a wider pool than shown, then rank and trim: TED returns
    # newest first, and the best fit is rarely the newest notice.
    fetch_limit = min(250, max(limit * 4, limit))
    query = build_query(profile, days=days, today=today)
    total, notices = fetch_notices(
        query, limit=fetch_limit, timeout=timeout, opener=opener
    )
    results = SearchResults(
        query=query,
        total=total,
        hits=_rank(notices, profile, today, early_signal=False)[:limit],
    )
    if early_signals:
        early_query = build_query(
            profile, days=days, early_signals=True, today=today
        )
        early_total, early_notices = fetch_notices(
            early_query, limit=fetch_limit, timeout=timeout, opener=opener
        )
        results.early_query = early_query
        results.early_total = early_total
        results.early_hits = _rank(
            early_notices, profile, today, early_signal=True
        )[:limit]
    return results


def _hit_lines(hit: SearchHit, rank: int) -> list[str]:
    q, a = hit.qualification, hit.assessment
    deadline = (
        f"{q.deadline} ({q.days_to_deadline} days)"
        if q.deadline and q.days_to_deadline is not None
        else (q.deadline or "not in notice")
    )
    lines = [
        f"{rank}. **{a.verdict} {a.total}/100** - {q.title}",
        f"   Buyer: {q.buyer or 'not in notice'}"
        + (f" ({q.country})" if q.country else "")
        + f" | Published: {hit.publication_date or 'unknown'}"
        + f" | Deadline: {deadline}",
        f"   Product: {a.product or 'no keyword match (CPV only)'} ({a.fit_level}); "
        f"route: {a.route}. {a.verdict_reason}",
    ]
    if a.matched_keywords:
        lines.append(f"   Matched: {', '.join(a.matched_keywords)}")
    if hit.url:
        lines.append(f"   TED: {hit.url}")
    return lines


def render_search_markdown(results: SearchResults, profile: CompanyProfile, days: int) -> str:
    lines = [
        f"# Tender search: {profile.company}",
        "",
        f"TED notices published in the last {days} day(s) matching the "
        f"profile: {results.total} total, showing {len(results.hits)} "
        "ranked by fit. Verdicts are a qualification aid, not a "
        "prediction of award; verify scope and deadline on the TED "
        "notice before acting.",
        "",
        "## Ranked shortlist",
        "",
    ]
    if results.hits:
        for rank, hit in enumerate(results.hits, start=1):
            lines += _hit_lines(hit, rank) + [""]
    else:
        lines += [
            "No matching contract notices in the window. Widen "
            "--days, add CPV codes/keywords, or trim exclusions "
            "before concluding the market is quiet.",
            "",
        ]
    if results.early_query is not None:
        lines += [
            "## Early signals: planned purchases (prior information notices)",
            "",
            f"{results.early_total} total, showing "
            f"{len(results.early_hits)}. These are not yet tenders: "
            "the buyer has signalled a planned purchase. This is the "
            "window to position, ask questions through official "
            "channels, and be known before the contract notice lands. "
            "No deadline exists yet; dates below are publication dates.",
            "",
        ]
        if results.early_hits:
            for rank, hit in enumerate(results.early_hits, start=1):
                lines += _hit_lines(hit, rank) + [""]
        else:
            lines += ["No matching prior information notices in the window.", ""]
    declines = [h for h in results.hits if h.assessment.verdict == "DECLINE"]
    if declines:
        lines += [
            "## Why-not register: declines with reasons",
            "",
            "The filter stays visible. Disagree with a call? Record "
            "it with `bidcheck feedback --register register.json "
            "--ref <ref> --disagree --reason \"...\" "
            "--keywords \"...\"` and the profile weights adjust.",
            "",
        ]
        for hit in declines:
            q, a = hit.qualification, hit.assessment
            lines.append(
                f"- **DECLINE {a.total}/100** {q.title} "
                f"(ref {q.reference or 'unknown'}): {a.verdict_reason}"
            )
        lines.append("")
    qualify_guides = [h for h in results.hits if h.win_guide]
    if qualify_guides:
        lines += ["## Win guides for QUALIFY matches", ""]
        for hit in qualify_guides:
            lines += [hit.win_guide.render(), ""]
    lines += [
        "Next: qualify the QUALIFY/HOLD rows in full "
        "(`bidcheck notice.json --profile profile.json --board-pack`) "
        "once tender documents are available. BidCheck never submits "
        "or contacts buyers; the call stays human.",
        "",
    ]
    return "\n".join(lines)
