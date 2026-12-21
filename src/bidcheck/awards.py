"""Award history: who won this buyer's similar tenders before?

Input is a JSON list the bid team maintains (from TED award notices or
their own records), e.g.:

    [{"buyer": "Port of Northhaven Authority (fictional)",
      "winner": "BrightQuay Services AS (fictional)",
      "title": "Harbour lighting maintenance",
      "award_date": "2024-04-01", "value": 1450000, "currency": "EUR",
      "duration_years": 3}]

Values under 100 are treated as "not published": buyers sometimes record
a nominal 1 instead of the real contract value, and averaging that in
would poison every number downstream.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .dates import parse_date

NOT_PUBLISHED_BELOW = 100


class AwardsError(RuntimeError):
    pass


@dataclass
class Award:
    buyer: str = ""
    winner: str = ""
    title: str = ""
    award_date: str | None = None
    value: float | None = None
    currency: str | None = None
    duration_years: float | None = None
    contract_end: str | None = None

    @property
    def published_value(self) -> float | None:
        if self.value is None or self.value < NOT_PUBLISHED_BELOW:
            return None
        return self.value

    def end_date(self) -> date | None:
        explicit = parse_date(self.contract_end)
        if explicit:
            return explicit
        start = parse_date(self.award_date)
        if start and self.duration_years:
            return start + timedelta(days=round(self.duration_years * 365.25))
        return None


@dataclass
class AwardsAnalysis:
    buyer: str | None
    awards: list[Award] = field(default_factory=list)  # same-buyer awards
    total_supplied: int = 0
    repeat_winner: str | None = None
    repeat_winner_wins: int = 0
    latest: Award | None = None
    retender_window: tuple[date, date] | None = None
    published_values: list[float] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "buyer": self.buyer,
            "same_buyer_awards": len(self.awards),
            "total_supplied": self.total_supplied,
            "repeat_winner": self.repeat_winner,
            "repeat_winner_wins": self.repeat_winner_wins,
            "latest_winner": self.latest.winner if self.latest else None,
            "latest_award_date": self.latest.award_date if self.latest else None,
            "retender_window": (
                [d.isoformat() for d in self.retender_window]
                if self.retender_window
                else None
            ),
            "published_values": self.published_values,
            "unpublished_values": sum(
                1 for a in self.awards if a.published_value is None
            ),
        }


def load_awards(path: str | Path) -> list[Award]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise AwardsError(f"Cannot read awards file: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AwardsError(f"Awards file is not valid JSON: {exc}") from exc
    if isinstance(data, dict):
        data = data.get("awards") or []
    if not isinstance(data, list):
        raise AwardsError("Awards JSON must be a list of award objects.")
    awards: list[Award] = []
    for entry in data:
        if not isinstance(entry, dict):
            raise AwardsError("Each award must be an object.")
        def num(key: str) -> float | None:
            value = entry.get(key)
            try:
                return float(value) if value not in (None, "") else None
            except (TypeError, ValueError):
                return None
        awards.append(
            Award(
                buyer=str(entry.get("buyer") or "").strip(),
                winner=str(entry.get("winner") or "").strip(),
                title=str(entry.get("title") or "").strip(),
                award_date=str(entry["award_date"]) if entry.get("award_date") else None,
                value=num("value"),
                currency=str(entry["currency"]) if entry.get("currency") else None,
                duration_years=num("duration_years"),
                contract_end=str(entry["contract_end"]) if entry.get("contract_end") else None,
            )
        )
    return awards


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", name.lower()).strip()


def _same_buyer(a: str, b: str) -> bool:
    na, nb = _norm(a), _norm(b)
    return bool(na and nb and (na in nb or nb in na))


def analyse_awards(awards: list[Award], buyer: str | None) -> AwardsAnalysis:
    """Same-buyer history, repeat winner, and re-tender window estimate."""
    matched = [a for a in awards if buyer and _same_buyer(a.buyer, buyer)]
    analysis = AwardsAnalysis(
        buyer=buyer, awards=matched, total_supplied=len(awards)
    )
    if not matched:
        return analysis
    wins = Counter(a.winner for a in matched if a.winner)
    if wins:
        winner, count = wins.most_common(1)[0]
        if count >= 2 or (len(matched) >= 2 and count / len(matched) >= 0.5):
            analysis.repeat_winner = winner
            analysis.repeat_winner_wins = count
    dated = [(parse_date(a.award_date), a) for a in matched]
    dated = [(d, a) for d, a in dated if d]
    if dated:
        analysis.latest = max(dated, key=lambda pair: pair[0])[1]
    ends = [a.end_date() for a in matched]
    ends = [e for e in ends if e]
    if ends:
        end = max(ends)
        # Buyers usually re-tender 6-12 months before expiry; the window
        # is an estimate to plan around, not a promised date.
        analysis.retender_window = (end - timedelta(days=365), end - timedelta(days=180))
    analysis.published_values = [
        a.published_value for a in matched if a.published_value is not None
    ]
    return analysis


def format_value(award: Award) -> str:
    value = award.published_value
    if value is None:
        return "value not published"
    currency = f" {award.currency}" if award.currency else ""
    return f"{value:,.0f}{currency}"
