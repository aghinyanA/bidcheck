import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bidcheck.cli import main
from bidcheck.dates import apply_countdowns, days_until, describe_countdown, parse_date
from bidcheck.offline import extract_offline
from bidcheck.ted import TedError, parse_ted_notice

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "sample_tender.md"
TED_SAMPLE = ROOT / "examples" / "sample_ted_notice.json"
TODAY = date(2026, 12, 21)

TED_XML = """<?xml version="1.0" encoding="UTF-8"?>
<ContractNotice xmlns="urn:oasis:names:specification:ubl:schema:xsd:ContractNotice-2"
    xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
    xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:ID>111111-2027</cbc:ID>
  <cac:ContractingParty>
    <cac:Party>
      <cac:PartyName><cbc:Name>City of Exampleham (fictional)</cbc:Name></cac:PartyName>
    </cac:Party>
  </cac:ContractingParty>
  <cac:TenderingProcess>
    <cac:TenderSubmissionDeadlinePeriod>
      <cbc:EndDate>2027-04-01</cbc:EndDate>
      <cbc:EndTime>12:00:00+02:00</cbc:EndTime>
    </cac:TenderSubmissionDeadlinePeriod>
  </cac:TenderingProcess>
  <cac:ProcurementProject>
    <cbc:Name>Exampleham Street Lighting Framework</cbc:Name>
    <cbc:Description>Framework agreement with no guarantee of volume.
      Liquidated damages apply.</cbc:Description>
  </cac:ProcurementProject>
  <cac:ProcurementProjectLot>
    <cac:TenderingTerms>
      <cac:SelectionCriteria>
        <cbc:Name>Economic standing</cbc:Name>
        <cbc:Description>Annual turnover of at least EUR 1,000,000</cbc:Description>
      </cac:SelectionCriteria>
      <cac:AwardingCriteria>
        <cac:AwardingCriterion>
          <cbc:Name>Price</cbc:Name>
          <cbc:WeightNumeric>70</cbc:WeightNumeric>
        </cac:AwardingCriterion>
      </cac:AwardingCriteria>
    </cac:TenderingTerms>
  </cac:ProcurementProjectLot>
</ContractNotice>
"""


class DateParsingTests(unittest.TestCase):
    def test_formats(self):
        expected = date(2027, 3, 15)
        for value in (
            "2027-03-15",
            "2027-03-15 12:00",
            "2027-03-15T12:00:00+01:00",
            "20270315",
            "15 March 2027",
            "15 March 2027, 12:00",
            "12:00 on 15 March 2027",
        ):
            self.assertEqual(parse_date(value), expected, value)

    def test_unparseable_is_none_not_a_guess(self):
        self.assertIsNone(parse_date(None))
        self.assertIsNone(parse_date(""))
        self.assertIsNone(parse_date("see annex B"))
        self.assertIsNone(days_until("see annex B", TODAY))

    def test_countdown_wording(self):
        self.assertEqual(describe_countdown(84), "84 days remaining")
        self.assertEqual(describe_countdown(1), "1 day remaining")
        self.assertEqual(describe_countdown(0), "due today")
        self.assertEqual(describe_countdown(-3), "3 days ago")
        self.assertIsNone(describe_countdown(None))


class CountdownTests(unittest.TestCase):
    def test_sample_tender_countdowns(self):
        q = apply_countdowns(extract_offline(SAMPLE.read_text(encoding="utf-8")), TODAY)
        self.assertEqual(q.clarification_deadline, "2027-02-22 12:00")
        self.assertEqual(q.days_to_deadline, 84)
        self.assertEqual(q.days_to_clarification_deadline, 63)

    def test_clarification_question_in_go_no_go(self):
        q = extract_offline(SAMPLE.read_text(encoding="utf-8"))
        self.assertTrue(any("clarification" in item.lower() for item in q.go_no_go_questions))

    def test_past_deadline_is_negative(self):
        q = apply_countdowns(extract_offline(SAMPLE.read_text(encoding="utf-8")), date(2027, 3, 20))
        self.assertEqual(q.days_to_deadline, -5)


class TedJsonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q = parse_ted_notice(TED_SAMPLE.read_text(encoding="utf-8"))

    def test_core_fields(self):
        self.assertIn("Harbour Lighting", self.q.title)
        self.assertIn("Northhaven", self.q.buyer)
        self.assertEqual(self.q.reference, "000000-2027")
        self.assertIn("2027-03-15", self.q.deadline)
        self.assertIn("2027-02-22", self.q.clarification_deadline)
        self.assertEqual(self.q.source_mode, "ted")

    def test_sections_and_red_flags(self):
        self.assertEqual(len(self.q.eligibility_requirements), 4)
        self.assertEqual(len(self.q.mandatory_documents), 4)
        self.assertEqual(len(self.q.evaluation_criteria), 3)
        joined = " ".join(self.q.risks_red_flags).lower()
        self.assertIn("performance bond", joined)
        self.assertIn("site visit", joined)

    def test_countdowns_apply_to_ted(self):
        q = apply_countdowns(parse_ted_notice(TED_SAMPLE.read_text(encoding="utf-8")), TODAY)
        self.assertEqual(q.days_to_deadline, 84)
        self.assertEqual(q.days_to_clarification_deadline, 63)


class TedXmlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q = parse_ted_notice(TED_XML)

    def test_core_fields(self):
        self.assertIn("Exampleham", self.q.title)
        self.assertIn("Exampleham", self.q.buyer)
        self.assertEqual(self.q.reference, "111111-2027")
        self.assertEqual(self.q.deadline, "2027-04-01 12:00")
        self.assertEqual(self.q.source_mode, "ted")

    def test_criteria_and_red_flags(self):
        self.assertTrue(any("turnover" in item.lower() for item in self.q.eligibility_requirements))
        self.assertTrue(any("Price" in item and "70" in item for item in self.q.evaluation_criteria))
        joined = " ".join(self.q.risks_red_flags).lower()
        self.assertIn("liquidated damages", joined)
        self.assertIn("no volume guarantee", joined)

    def test_bad_input_fails_cleanly(self):
        with self.assertRaises(TedError):
            parse_ted_notice("not a notice")
        with self.assertRaises(TedError):
            parse_ted_notice("{broken json")
        with self.assertRaises(TedError):
            parse_ted_notice("<ContractNotice><unclosed>")


class CliCountdownAndTedTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_today_flag_markdown(self):
        code, out, _ = self.run_cli(
            [str(SAMPLE), "--offline", "--today", "2026-12-21"]
        )
        self.assertEqual(code, 0)
        self.assertIn("2027-03-15 12:00 (84 days remaining)", out)
        self.assertIn("Clarification questions by:** 2027-02-22 12:00 (63 days remaining)", out)

    def test_today_flag_json(self):
        code, out, _ = self.run_cli(
            [str(SAMPLE), "--offline", "--format", "json", "--today", "2026-12-21"]
        )
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["days_to_deadline"], 84)
        self.assertEqual(data["days_to_clarification_deadline"], 63)

    def test_bad_today_fails_cleanly(self):
        code, _, err = self.run_cli([str(SAMPLE), "--offline", "--today", "next-week"])
        self.assertEqual(code, 2)
        self.assertIn("--today", err)

    def test_ted_json_auto_detected(self):
        code, out, _ = self.run_cli([str(TED_SAMPLE), "--today", "2026-12-21"])
        self.assertEqual(code, 0)
        self.assertIn("**Extracted with:** ted", out)
        self.assertIn("84 days remaining", out)


if __name__ == "__main__":
    unittest.main()
