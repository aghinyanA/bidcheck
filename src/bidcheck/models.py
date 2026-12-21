from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Qualification:
    """Structured bid/no-bid qualification checklist for one tender."""

    title: str = "Untitled tender"
    buyer: str | None = None
    deadline: str | None = None
    clarification_deadline: str | None = None
    # Filled by dates.apply_countdowns(); None when the date is missing
    # or unparseable. Negative means the date has passed.
    days_to_deadline: int | None = None
    days_to_clarification_deadline: int | None = None
    reference: str | None = None
    country: str | None = None
    cpv_codes: list[str] = field(default_factory=list)
    # Full source text, kept for scoring/citations; never serialised.
    document_text: str = field(default="", repr=False)
    eligibility_requirements: list[str] = field(default_factory=list)
    mandatory_documents: list[str] = field(default_factory=list)
    evaluation_criteria: list[str] = field(default_factory=list)
    risks_red_flags: list[str] = field(default_factory=list)
    go_no_go_questions: list[str] = field(default_factory=list)
    source_mode: str = "offline"

    def to_dict(self) -> dict:
        data = asdict(self)
        data.pop("document_text", None)
        return data

    @classmethod
    def from_dict(cls, data: dict, source_mode: str = "grok") -> "Qualification":
        def text(key: str) -> str | None:
            value = data.get(key)
            return str(value).strip() if value not in (None, "") else None

        def items(key: str) -> list[str]:
            value = data.get(key) or []
            if isinstance(value, str):
                return [value.strip()] if value.strip() else []
            return [str(v).strip() for v in value if str(v).strip()]

        return cls(
            title=text("title") or "Untitled tender",
            buyer=text("buyer"),
            deadline=text("deadline"),
            clarification_deadline=text("clarification_deadline"),
            reference=text("reference"),
            country=text("country"),
            cpv_codes=items("cpv_codes"),
            eligibility_requirements=items("eligibility_requirements"),
            mandatory_documents=items("mandatory_documents"),
            evaluation_criteria=items("evaluation_criteria"),
            risks_red_flags=items("risks_red_flags"),
            go_no_go_questions=items("go_no_go_questions"),
            source_mode=source_mode,
        )
