"""Calendar export: deadline events as an .ics file.

``--ics deadlines.ics`` on qualify / search / weekly writes one event
per clarification-question deadline and submission deadline found,
each with two reminders (7 days and 48 hours before). Dates BidCheck
could not find produce no event: a calendar entry invented from a
missing deadline is worse than none.

Output follows RFC 5545 basics: CRLF line endings, text escaping
(backslash, semicolon, comma, newline), and 75-octet line folding.
Deadlines are floating local times (the notice's own timezone is
rarely stated); date-only deadlines become all-day events.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from .dates import parse_date
from .models import Qualification

PRODID = "-//BidCheck//Tender deadlines//EN"
REMINDERS = ("-P7D", "-PT48H")


@dataclass
class DeadlineEvent:
    uid: str
    summary: str
    start: date | datetime
    description: str = ""
    location: str = ""

    @property
    def all_day(self) -> bool:
        return not isinstance(self.start, datetime)


def escape_text(value: str) -> str:
    """RFC 5545 TEXT escaping."""
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def fold_line(line: str) -> list[str]:
    """Fold a content line to at most 75 octets per physical line."""
    chunks: list[str] = []
    current = ""
    limit = 75
    for char in line:
        size = len(char.encode("utf-8"))
        if len(current.encode("utf-8")) + size > limit:
            chunks.append(current)
            current = " " + char
            limit = 75
        else:
            current += char
    chunks.append(current)
    return chunks


def _parse_deadline(value: str | None) -> date | datetime | None:
    if not value:
        return None
    text = value.strip()
    match = re.search(
        r"(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}):(\d{2}))?", text
    )
    if match:
        day = parse_date(match.group(1))
        if day is None:
            return None
        if match.group(2):
            return datetime.combine(
                day, time(int(match.group(2)), int(match.group(3)))
            )
        return day
    return parse_date(text)


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:48] or "tender"


def events_for_qualification(
    q: Qualification, url: str | None = None
) -> list[DeadlineEvent]:
    """Clarification + submission events for one tender (found dates only)."""
    events: list[DeadlineEvent] = []
    base = _slug(q.reference or q.title)
    buyer = f" Buyer: {q.buyer}." if q.buyer else ""
    reference = f" Reference: {q.reference}." if q.reference else ""
    for kind, label, raw in (
        ("clarification", "Clarification questions due", q.clarification_deadline),
        ("submission", "Bid submission deadline", q.deadline),
    ):
        start = _parse_deadline(raw)
        if start is None:
            continue
        events.append(
            DeadlineEvent(
                uid=f"{base}-{kind}@bidcheck",
                summary=f"{label}: {q.title}",
                start=start,
                description=(
                    f"{label} for {q.title}.{buyer}{reference} "
                    "Verify the exact time and timezone on the "
                    "buyer's notice before acting; BidCheck never "
                    "submits anything."
                ),
                location=url or "",
            )
        )
    return events


def events_for_hits(hits) -> list[DeadlineEvent]:
    """Events for search/weekly hits (objects with qualification + url)."""
    events: list[DeadlineEvent] = []
    seen: set[str] = set()
    for hit in hits:
        for event in events_for_qualification(
            hit.qualification, url=getattr(hit, "url", None)
        ):
            if event.uid not in seen:
                seen.add(event.uid)
                events.append(event)
    return events


def _format_dt(value: date | datetime) -> tuple[str, str]:
    if isinstance(value, datetime):
        return ";VALUE=DATE-TIME", value.strftime("%Y%m%dT%H%M%S")
    return ";VALUE=DATE", value.strftime("%Y%m%d")


def render_ics(
    events: list[DeadlineEvent], now: datetime | None = None
) -> str:
    """Render events as an iCalendar string (CRLF, folded)."""
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:BidCheck tender deadlines",
    ]
    for event in events:
        params, start = _format_dt(event.start)
        if isinstance(event.start, datetime):
            end_value: date | datetime = event.start + timedelta(hours=1)
        else:
            end_value = event.start + timedelta(days=1)
        end_params, end = _format_dt(end_value)
        lines += [
            "BEGIN:VEVENT",
            f"UID:{event.uid}",
            f"DTSTAMP:{stamp.strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART{params}:{start}",
            f"DTEND{end_params}:{end}",
            f"SUMMARY:{escape_text(event.summary)}",
        ]
        if event.description:
            lines.append(f"DESCRIPTION:{escape_text(event.description)}")
        if event.location:
            lines.append(f"LOCATION:{escape_text(event.location)}")
        for trigger in REMINDERS:
            lines += [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"TRIGGER:{trigger}",
                f"DESCRIPTION:{escape_text(event.summary)}",
                "END:VALARM",
            ]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    physical: list[str] = []
    for line in lines:
        physical += fold_line(line)
    return "\r\n".join(physical) + "\r\n"
