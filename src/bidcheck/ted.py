"""TED (Tenders Electronic Daily) notice import, offline.

Parses a TED notice saved to a local file, either JSON (TED Search API
style fields) or XML (eForms UBL), into the same Qualification checklist
as the other engines. No network calls: fetching a notice by publication
number is a roadmap item, this module only reads files you already have.

Field names vary between TED exports, so matching is deliberately
forgiving: keys are normalised and searched recursively, and anything not
found stays missing instead of being invented.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from .models import Qualification
from .offline import _RED_FLAGS, _go_no_go_questions


class TedError(RuntimeError):
    pass


def parse_ted_notice(text: str) -> Qualification:
    """Parse TED notice JSON or XML text into a Qualification."""
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise TedError(f"Not valid TED JSON: {exc}") from exc
        if isinstance(data, list):
            if not data:
                raise TedError("TED JSON list is empty.")
            data = data[0]
        if not isinstance(data, dict):
            raise TedError("TED JSON notice must be an object.")
        return _from_json(data)
    if stripped.startswith("<"):
        return _from_xml(text)
    raise TedError("Unrecognised TED notice format: expected JSON or XML.")


# ---------------------------------------------------------------- JSON ---

def _norm(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def _walk(data, out: list[tuple[str, object]]) -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            out.append((_norm(str(key)), value))
            _walk(value, out)
    elif isinstance(data, list):
        for item in data:
            _walk(item, out)


def _as_text(value: object) -> str | None:
    """Flatten a TED field value to one string, preferring English."""
    if value is None:
        return None
    if isinstance(value, (str, int, float)):
        text = str(value).strip()
        return text or None
    if isinstance(value, dict):
        for lang in ("eng", "en", "en-gb"):
            if lang in value:
                return _as_text(value[lang])
        for item in value.values():
            text = _as_text(item)
            if text:
                return text
        return None
    if isinstance(value, list):
        parts = [t for t in (_as_text(v) for v in value) if t]
        return "; ".join(parts) or None
    return None


def _as_items(value: object) -> list[str]:
    if isinstance(value, list):
        items = []
        for entry in value:
            items.extend(_as_items(entry))
        return items
    text = _as_text(value)
    return [text] if text else []


def _pick(fields: list[tuple[str, object]], names: tuple[str, ...]) -> str | None:
    for name in names:
        for key, value in fields:
            if key == name:
                text = _as_text(value)
                if text:
                    return text
    return None


def _pick_items(fields: list[tuple[str, object]], names: tuple[str, ...]) -> list[str]:
    items: list[str] = []
    for name in names:
        for key, value in fields:
            if key == name:
                for item in _as_items(value):
                    if item not in items:
                        items.append(item)
    return items


def _from_json(data: dict) -> Qualification:
    fields: list[tuple[str, object]] = []
    _walk(data, fields)

    q = Qualification(source_mode="ted")
    q.title = _pick(fields, ("noticetitle", "title", "procurementprojectname", "name")) or q.title
    q.buyer = _pick(
        fields,
        ("buyername", "contractingauthority", "organisationname", "officialname", "buyer"),
    )
    q.reference = _pick(
        fields,
        ("publicationnumber", "noticeid", "documentnumber", "reference", "id"),
    )
    q.deadline = _pick(
        fields,
        (
            "deadlinereceipttenderdatelot",
            "deadlinedatelot",
            "submissiondeadline",
            "tenderdeadline",
            "receipttenderdate",
            "deadline",
        ),
    )
    q.clarification_deadline = _pick(
        fields,
        ("clarificationdeadline", "deadlineforquestions", "questionsdeadline"),
    )
    q.country = _pick(fields, ("buyercountry", "country", "placeofperformancecountry"))
    q.cpv_codes = sorted(
        {
            re.sub(r"\D", "", item)[:8]
            for item in _pick_items(
                fields, ("classificationcpv", "cpvcode", "cpvcodes", "maincpv")
            )
            if len(re.sub(r"\D", "", item)) >= 8
        }
    )
    q.eligibility_requirements = _pick_items(
        fields,
        ("selectioncriteria", "eligibilityrequirements", "qualificationrequirements"),
    )
    q.mandatory_documents = _pick_items(
        fields,
        ("mandatorydocuments", "requireddocuments", "submissiondocuments"),
    )
    q.evaluation_criteria = _pick_items(
        fields,
        ("awardcriteria", "evaluationcriteria", "awardcriterion"),
    )
    _finish(q, json.dumps(data, ensure_ascii=False))
    return q


# ----------------------------------------------------------------- XML ---

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _children(elem: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in elem if _local(child.tag) == name]


def _find_all(root: ET.Element, name: str) -> list[ET.Element]:
    return [elem for elem in root.iter() if _local(elem.tag) == name]


def _first_text(root: ET.Element, names: tuple[str, ...]) -> str | None:
    for name in names:
        for elem in _find_all(root, name):
            if elem.text and elem.text.strip():
                return " ".join(elem.text.split())
    return None


def _nested_text(root: ET.Element, parent: str, names: tuple[str, ...]) -> str | None:
    for elem in _find_all(root, parent):
        text = _first_text(elem, names)
        if text:
            return text
    return None


def _section_items(root: ET.Element, parents: tuple[str, ...]) -> list[str]:
    items: list[str] = []
    for parent in parents:
        for elem in _find_all(root, parent):
            name = _first_text(elem, ("Name",))
            description = _first_text(elem, ("Description",))
            weight = _first_text(elem, ("WeightNumeric", "Weight"))
            parts = [p for p in (name, description) if p]
            item = ": ".join(parts) if parts else None
            if item and weight and weight not in item:
                item = f"{item} (weight {weight})"
            if item and item not in items:
                items.append(item)
    return items


def _from_xml(text: str) -> Qualification:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise TedError(f"Not valid TED XML: {exc}") from exc

    q = Qualification(source_mode="ted")
    q.title = (
        _nested_text(root, "ProcurementProject", ("Name",))
        or _first_text(root, ("NoticeTitle", "Title", "Name"))
        or q.title
    )
    q.buyer = (
        _nested_text(root, "ContractingParty", ("RegistrationName", "Name"))
        or _nested_text(root, "PartyName", ("Name",))
        or _first_text(root, ("BuyerName", "OfficialName"))
    )
    # The notice ID is a direct child of the root in eForms; deeper IDs
    # belong to lots and parties, so only fall back to those if needed.
    direct_id = _children(root, "ID")
    q.reference = (
        " ".join(direct_id[0].text.split())
        if direct_id and direct_id[0].text and direct_id[0].text.strip()
        else _first_text(root, ("PublicationNumber", "NoticeID", "Reference"))
    )
    deadline_date = _nested_text(
        root, "TenderSubmissionDeadlinePeriod", ("EndDate",)
    ) or _first_text(
        root,
        ("SubmissionDeadline", "TenderDeadline", "ReceiptTenderDate", "Deadline"),
    )
    deadline_time = _nested_text(root, "TenderSubmissionDeadlinePeriod", ("EndTime",))
    q.deadline = (
        f"{deadline_date} {deadline_time[:5]}"
        if deadline_date and deadline_time
        else deadline_date
    )
    q.clarification_deadline = _first_text(
        root,
        ("ClarificationDeadline", "QuestionsDeadline", "DeadlineForQuestions"),
    )
    q.country = _nested_text(root, "ContractingParty", ("CountryCode", "Country")) or _first_text(
        root, ("BuyerCountry", "CountryCode")
    )
    q.cpv_codes = sorted(
        {
            re.sub(r"\D", "", elem.text or "")[:8]
            for elem in _find_all(root, "ItemClassificationCode")
            if len(re.sub(r"\D", "", elem.text or "")) >= 8
        }
    )
    q.eligibility_requirements = _section_items(
        root, ("SelectionCriteria", "EligibilityRequirement")
    )
    q.mandatory_documents = _section_items(
        root, ("RequiredDocument", "SubmissionDocument", "MandatoryDocument")
    )
    q.evaluation_criteria = _section_items(
        root, ("AwardingCriterion", "AwardCriterion", "EvaluationCriterion")
    )
    blob = " ".join(
        elem.text for elem in root.iter() if elem.text and elem.text.strip()
    )
    _finish(q, blob)
    return q


# -------------------------------------------------------------- shared ---

def _finish(q: Qualification, blob: str) -> None:
    q.document_text = blob
    lowered = blob.lower()
    for keyword, flag in _RED_FLAGS:
        if keyword in lowered and flag not in q.risks_red_flags:
            q.risks_red_flags.append(flag)
    q.go_no_go_questions = _go_no_go_questions(q)
