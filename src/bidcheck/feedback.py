"""Why-not register: decline reasons plus agree/disagree feedback.

The filter stays visible. Every DECLINE in a sweep carries its reason,
and the human can answer back:

    bidcheck feedback --register register.json --ref 123456-2026 \\
        --disagree --reason "We do sell harbour sensors now" \\
        --keywords "harbour sensor, vessel detection" \\
        --profile profile.json --profile-out profile.json

The register is a small JSON file the user owns: feedback entries
(reference, agree/disagree, reason, keywords, date) and the keyword
weights those entries produced. Weights land in a *copy* of the
profile as ``keyword_weights``; scoring multiplies a matched
keyword's contribution by its weight (default 1.0, clamped
0.2-2.0). Disagreeing with a decline boosts the named keywords (the
filter was too harsh); agreeing with a decline, or disagreeing with
a qualify, dampens them. Nothing is learned silently: every weight
traces to a dated entry with the human's reason.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

MIN_WEIGHT = 0.2
MAX_WEIGHT = 2.0
BOOST = 1.25
DAMPEN = 0.8


class FeedbackError(RuntimeError):
    pass


@dataclass
class Register:
    entries: list[dict] = field(default_factory=list)
    keyword_weights: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "_about": (
                "BidCheck why-not register: agree/disagree feedback "
                "on verdicts, with reasons. keyword_weights are "
                "derived from the entries and copied into the "
                "profile; delete an entry and re-run to undo."
            ),
            "entries": self.entries,
            "keyword_weights": self.keyword_weights,
        }


def load_register(path: str | Path) -> Register:
    """Load a register, or start an empty one if the file is absent."""
    path = Path(path)
    if not path.is_file():
        return Register()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FeedbackError(f"Cannot read register {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise FeedbackError(f"Register {path} must be a JSON object.")
    entries = data.get("entries") or []
    weights = data.get("keyword_weights") or {}
    if not isinstance(entries, list) or not isinstance(weights, dict):
        raise FeedbackError(
            f"Register {path} needs 'entries' (list) and "
            "'keyword_weights' (object)."
        )
    clean_weights: dict[str, float] = {}
    for keyword, weight in weights.items():
        try:
            clean_weights[str(keyword).lower()] = _clamp(float(weight))
        except (TypeError, ValueError):
            continue
    return Register(
        entries=[e for e in entries if isinstance(e, dict)],
        keyword_weights=clean_weights,
    )


def save_register(register: Register, path: str | Path) -> None:
    Path(path).write_text(
        json.dumps(register.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _clamp(weight: float) -> float:
    return round(max(MIN_WEIGHT, min(MAX_WEIGHT, weight)), 3)


def record_feedback(
    register: Register,
    reference: str,
    agree: bool,
    reason: str,
    keywords: list[str] | None = None,
    verdict: str | None = None,
    today: date | None = None,
) -> dict:
    """Append one feedback entry and adjust keyword weights.

    Direction: disagreeing with a DECLINE (or agreeing with a
    QUALIFY) boosts the named keywords; agreeing with a DECLINE (or
    disagreeing with a QUALIFY) dampens them. Without a verdict,
    disagree = boost, agree = dampen, matching the why-not use case
    (feedback on declines). HOLD feedback is recorded without
    moving weights: borderline calls should not tune the filter.
    """
    if not reference.strip():
        raise FeedbackError("A tender reference (--ref) is required.")
    if not reason.strip():
        raise FeedbackError(
            "A reason (--reason) is required: the register is only "
            "useful if the human's thinking is recorded."
        )
    verdict = verdict.upper() if verdict else None
    if verdict not in (None, "QUALIFY", "HOLD", "DECLINE"):
        raise FeedbackError(
            f"--verdict must be QUALIFY, HOLD or DECLINE, got {verdict}."
        )
    clean_keywords = [
        k.strip().lower() for k in (keywords or []) if k.strip()
    ]
    if verdict == "HOLD":
        factor = 1.0
    elif verdict == "QUALIFY":
        factor = BOOST if agree else DAMPEN
    else:  # DECLINE or unspecified (why-not register)
        factor = DAMPEN if agree else BOOST
    adjusted: dict[str, float] = {}
    if factor != 1.0:
        for keyword in clean_keywords:
            current = register.keyword_weights.get(keyword, 1.0)
            register.keyword_weights[keyword] = _clamp(current * factor)
            adjusted[keyword] = register.keyword_weights[keyword]
    entry = {
        "reference": reference.strip(),
        "verdict": verdict,
        "agree": agree,
        "reason": reason.strip(),
        "keywords": clean_keywords,
        "weights_after": adjusted,
        "date": (today or date.today()).isoformat(),
    }
    register.entries.append(entry)
    return entry


def adjusted_profile_dict(profile_data: dict, register: Register) -> dict:
    """A copy of profile JSON with the register's weights merged in."""
    data = copy.deepcopy(profile_data)
    weights = dict(data.get("keyword_weights") or {})
    weights.update(register.keyword_weights)
    data["keyword_weights"] = weights
    return data
