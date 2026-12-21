"""Deadline parsing and countdowns.

Deadlines arrive as free text copied from documents ("2027-03-15 12:00",
"15 March 2027", TED's "20270315"), so parsing is forgiving and returns
None rather than guessing when a value does not look like a date.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from .models import Qualification

_FORMATS = (
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y%m%d",
    "%d %B %Y",
    "%d %B %Y %H:%M",
    "%d %B %Y, %H:%M",
    "%B %d, %Y",
    "%d/%m/%Y",
    "%d.%m.%Y",
)

# Trailing timezone offsets / zone names copied from notices, e.g.
# "2027-03-15T12:00:00+01:00" or "2027-03-15 12:00 CET".
_TZ_RE = re.compile(r"([+-]\d{2}:?\d{2}|Z|\s[A-Z]{2,5})$")


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    text = " ".join(str(value).strip().split())
    candidates = [text, _TZ_RE.sub("", text).strip()]
    # A date embedded in a longer string, e.g. "12:00 on 15 March 2027".
    embedded = re.search(r"\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]+\s+\d{4}", text)
    if embedded:
        candidates.append(embedded.group(0))
    for candidate in candidates:
        for fmt in _FORMATS:
            try:
                return datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
    return None


def days_until(value: str | None, today: date) -> int | None:
    """Whole days from ``today`` to the deadline; negative when past."""
    parsed = parse_date(value)
    return (parsed - today).days if parsed else None


def describe_countdown(days: int | None) -> str | None:
    if days is None:
        return None
    if days > 1:
        return f"{days} days remaining"
    if days == 1:
        return "1 day remaining"
    if days == 0:
        return "due today"
    if days == -1:
        return "1 day ago"
    return f"{-days} days ago"


def apply_countdowns(q: Qualification, today: date) -> Qualification:
    """Fill the countdown fields on a checklist, in place."""
    q.days_to_deadline = days_until(q.deadline, today)
    q.days_to_clarification_deadline = days_until(q.clarification_deadline, today)
    return q
