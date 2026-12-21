import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bidcheck.awards import AwardsError, analyse_awards, format_value, load_awards
from bidcheck.boardpack import render_board_pack
from bidcheck.cli import main
from bidcheck.dates import apply_countdowns
from bidcheck.models import Qualification
from bidcheck.offline import extract_offline
from bidcheck.profile import CompanyProfile, ProfileError, load_profile
from bidcheck.scoring import EXCLUSION_CAP, WEIGHTS, assess

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 21)


def sample_q():
    q = extract_offline((ROOT / "examples/sample_tender.md").read_text())
    return apply_countdowns(q, TODAY)


def sample_profile():
    return load_profile(ROOT / "examples/sample_profile.json")


def sample_awards(q):
    return analyse_awards(load_awards(ROOT / "examples/sample_awards.json"), q.buyer)


class ProfileTests(unittest.TestCase):
    def test_sample_profile_loads(self):
        profile = sample_profile()
        self.assertEqual(len(profile.products), 2)
        self.assertIn("NO", profile.countries)
        self.assertIn("weapon", profile.exclusions)

    def test_bad_profile_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p.json"
            path.write_text("{not json")
            with self.assertRaises(ProfileError):
                load_profile(path)
            path.write_text('{"products": [{"keywords": []}]}')
            with self.assertRaises(ProfileError):
                load_profile(path)


class ScoringTests(unittest.TestCase):
    def test_weights_sum_to_100(self):
        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_sample_tender_qualifies(self):
        q = sample_q()
        result = assess(q, sample_profile(), sample_awards(q))
        self.assertEqual(result.verdict, "QUALIFY")
        self.assertGreaterEqual(result.total, 65)
        self.assertEqual(result.fit_level, "Fit")
        self.assertEqual(result.product, "Harbour lighting maintenance")
        self.assertEqual(result.route, "direct")
        self.assertEqual(len(result.dimensions), 6)
        for dimension in result.dimensions:
            self.assertTrue(0 <= dimension.score <= 100)
            self.assertTrue(dimension.rationale)

    def test_exclusion_caps_score(self):
        q = sample_q()
        q.document_text += "\nScope includes weapon mounts."
        result = assess(q, sample_profile(), sample_awards(q))
        self.assertEqual(result.exclusion_hits, ["weapon"])
        self.assertLessEqual(result.total, EXCLUSION_CAP)
        self.assertEqual(result.verdict, "DECLINE")

    def test_no_fit_declines(self):
        q = Qualification(title="Catering services", buyer="Example Council",
                          country="FR", document_text="Catering for school canteens.")
        q.days_to_deadline = 10
        result = assess(q, sample_profile())
        self.assertEqual(result.fit_level, "Adjacent")
        self.assertEqual(result.verdict, "DECLINE")
        self.assertEqual(result.route, "through integrator")

    def test_partial_fit_and_platform_route(self):
        q = Qualification(
            title="Sensors for new patrol vessel", buyer="Example Navy",
            country="SE",
            document_text="Coastal sensor package to be supplied via the shipbuilder.",
        )
        q.days_to_deadline = 50
        result = assess(q, sample_profile())
        self.assertEqual(result.fit_level, "Partial")
        self.assertEqual(result.route, "through platform builder")

    def test_clearance_terms_are_questions_not_conclusions(self):
        q = sample_q()
        q.document_text += "\nPersonnel need security clearance. ITAR applies. Dual-use items included."
        result = assess(q, sample_profile())
        joined = " ".join(result.review_questions)
        self.assertIn("security clearance", joined.lower())
        self.assertIn("ITAR", joined)
        self.assertIn("Dual-use", joined)
        for question in result.review_questions:
            self.assertTrue(question.endswith("?") or "review" in question
                            or "confirm" in question.lower())

    def test_repeat_winner_lowers_competition(self):
        q = sample_q()
        with_awards = assess(q, sample_profile(), sample_awards(q))
        without = assess(q, sample_profile())
        comp = lambda a: next(d.score for d in a.dimensions if d.name == "competition")
        self.assertLess(comp(with_awards), comp(without))

    def test_past_deadline_scores_zero_timing(self):
        q = sample_q()
        q.days_to_deadline = -3
        result = assess(q, sample_profile())
        timing = next(d for d in result.dimensions if d.name == "timing")
        self.assertEqual(timing.score, 0)


class AwardsTests(unittest.TestCase):
    def test_repeat_winner_and_retender_window(self):
        q = sample_q()
        analysis = sample_awards(q)
        self.assertEqual(analysis.repeat_winner, "BrightQuay Services AS (fictional)")
        self.assertEqual(analysis.repeat_winner_wins, 2)
        self.assertEqual(len(analysis.awards), 3)  # other buyer excluded
        self.assertIsNotNone(analysis.retender_window)
        start, end = analysis.retender_window
        self.assertLess(start, end)

    def test_values_under_100_not_published(self):
        q = sample_q()
        analysis = sample_awards(q)
        self.assertEqual(analysis.published_values, [1320000.0, 1450000.0])
        unpublished = [a for a in analysis.awards if a.published_value is None]
        self.assertEqual(len(unpublished), 1)
        self.assertEqual(format_value(unpublished[0]), "value not published")

    def test_no_matching_buyer(self):
        analysis = analyse_awards(load_awards(ROOT / "examples/sample_awards.json"),
                                  "Unknown Buyer")
        self.assertEqual(analysis.awards, [])
        self.assertIsNone(analysis.repeat_winner)

    def test_bad_awards_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.json"
            path.write_text('{"nope": true}')
            # dict without 'awards' key -> empty list, not an error
            self.assertEqual(load_awards(path), [])
            path.write_text("[1, 2]")
            with self.assertRaises(AwardsError):
                load_awards(path)


class BoardPackTests(unittest.TestCase):
    def test_all_sections_and_sources(self):
        q = sample_q()
        pack = render_board_pack(q, assess(q, sample_profile(), sample_awards(q)),
                                 sample_awards(q))
        for heading in ("## Opportunity summary", "## Fit and route to market",
                        "## Questions for the tender documents",
                        "## Competitive read", "## Timing",
                        "## Open questions for review"):
            self.assertIn(heading, pack)
        self.assertIn("QUALIFY", pack)
        self.assertIn("not a prediction of award", pack)
        self.assertIn("[source:", pack)
        self.assertIn("Repeat winner", pack)
        self.assertIn("value not published", pack)
        self.assertIn("Re-tender window estimate", pack)

    def test_board_pack_without_profile_or_awards(self):
        pack = render_board_pack(sample_q())
        self.assertIn("No company profile supplied", pack)
        self.assertIn("No award history supplied", pack)


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.md"
            code = main([str(ROOT / "examples/sample_tender.md"), "--offline",
                         "--today", "2026-12-21", "-o", str(out), *args])
            return code, out.read_text() if out.exists() else ""

    def test_cli_profile_board_pack(self):
        code, text = self.run_cli(
            "--profile", str(ROOT / "examples/sample_profile.json"),
            "--awards", str(ROOT / "examples/sample_awards.json"),
            "--board-pack",
        )
        self.assertEqual(code, 0)
        self.assertIn("# Bid board pack:", text)
        self.assertIn("Verdict: QUALIFY", text)

    def test_cli_json_includes_assessment(self):
        code, text = self.run_cli(
            "--profile", str(ROOT / "examples/sample_profile.json"),
            "--format", "json",
        )
        self.assertEqual(code, 0)
        data = json.loads(text)
        self.assertEqual(data["assessment"]["verdict"], "QUALIFY")
        self.assertNotIn("document_text", data)

    def test_cli_bad_profile_path_fails_cleanly(self):
        code, _ = self.run_cli("--profile", "/nonexistent/profile.json")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
