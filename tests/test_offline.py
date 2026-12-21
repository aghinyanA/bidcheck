import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bidcheck.offline import extract_offline

SAMPLE = (Path(__file__).resolve().parents[1] / "examples" / "sample_tender.md").read_text(
    encoding="utf-8"
)


class OfflineExtractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q = extract_offline(SAMPLE)

    def test_labelled_fields(self):
        self.assertIn("Harbour Lighting", self.q.title)
        self.assertIn("Northhaven", self.q.buyer)
        self.assertEqual(self.q.deadline, "2027-03-15 12:00")
        self.assertEqual(self.q.reference, "PNA-2027-014")

    def test_sections(self):
        self.assertEqual(len(self.q.eligibility_requirements), 5)
        self.assertEqual(len(self.q.mandatory_documents), 5)
        self.assertEqual(len(self.q.evaluation_criteria), 3)
        self.assertTrue(any("Price: 60" in c for c in self.q.evaluation_criteria))

    def test_red_flags(self):
        joined = " ".join(self.q.risks_red_flags).lower()
        for expected in ("performance bond", "liquidated damages", "site visit", "90 days", "turnover"):
            self.assertIn(expected, joined)

    def test_go_no_go_questions_reference_deadline(self):
        self.assertTrue(any("2027-03-15" in q for q in self.q.go_no_go_questions))

    def test_missing_fields_become_questions(self):
        q = extract_offline("# Mystery tender\n\nSome prose with no structure.\n")
        self.assertIsNone(q.buyer)
        self.assertIsNone(q.deadline)
        joined = " ".join(q.go_no_go_questions).lower()
        self.assertIn("deadline", joined)
        self.assertIn("buyer", joined)
        self.assertIn("scored", joined)

    def test_deterministic(self):
        self.assertEqual(extract_offline(SAMPLE).to_dict(), self.q.to_dict())


if __name__ == "__main__":
    unittest.main()
