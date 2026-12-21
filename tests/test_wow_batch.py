"""WOW batch tests: demo site, weekly, agent team docs, ICS,
why-not feedback, benchmark. No network."""

import io
import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from bidcheck.benchmark import keyword_baseline_verdict, run_benchmark
from bidcheck.cli import main
from bidcheck.feedback import (
    FeedbackError,
    adjusted_profile_dict,
    load_register,
    record_feedback,
    save_register,
)
from bidcheck.ics import (
    DeadlineEvent,
    escape_text,
    events_for_qualification,
    fold_line,
    render_ics,
)
from bidcheck.models import Qualification
from bidcheck.offline import extract_offline
from bidcheck.profile import CompanyProfile, load_profile
from bidcheck.scoring import assess
from bidcheck.ted_search import render_search_markdown
from bidcheck.weekly import (
    SAMPLE_PROFILE,
    render_weekly,
    sample_results,
    weekly_filename,
    write_weekly,
)

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 21)


class IcsTests(unittest.TestCase):
    def test_escape_text(self):
        self.assertEqual(
            escape_text("a;b,c\\d\ne"), "a\\;b\\,c\\\\d\\ne"
        )

    def test_fold_line_75_octets(self):
        folded = fold_line("SUMMARY:" + "x" * 200)
        self.assertTrue(all(len(l.encode()) <= 75 for l in folded))
        self.assertTrue(all(l.startswith(" ") for l in folded[1:]))
        # Unfolding restores the original line.
        self.assertEqual(
            "".join([folded[0]] + [l[1:] for l in folded[1:]]),
            "SUMMARY:" + "x" * 200,
        )

    def test_events_only_for_found_dates(self):
        q = Qualification(
            title="Harbour lighting, phase 2; urgent",
            buyer="Port (fictional)", reference="PNA-1",
            deadline="2027-03-15 12:00",
            clarification_deadline="2027-02-22 12:00",
        )
        events = events_for_qualification(q, url="https://example.invalid/n")
        self.assertEqual(len(events), 2)
        ics = render_ics(events, now=datetime(2026, 12, 21, tzinfo=timezone.utc))
        self.assertIn("\r\n", ics)
        self.assertIn("DTSTART;VALUE=DATE-TIME:20270315T120000", ics)
        self.assertIn("DTSTART;VALUE=DATE-TIME:20270222T120000", ics)
        self.assertEqual(ics.count("TRIGGER:-P7D"), 2)
        self.assertEqual(ics.count("TRIGGER:-PT48H"), 2)
        self.assertIn("Harbour lighting\\, phase 2\\; urgent", ics)
        self.assertTrue(ics.endswith("END:VCALENDAR\r\n"))
        for line in ics.split("\r\n"):
            self.assertLessEqual(len(line.encode()), 75)

    def test_missing_deadline_no_event_and_all_day(self):
        q = Qualification(title="No dates")
        self.assertEqual(events_for_qualification(q), [])
        q.deadline = "2027-03-15"
        events = events_for_qualification(q)
        ics = render_ics(events)
        self.assertIn("DTSTART;VALUE=DATE:20270315", ics)
        self.assertIn("DTEND;VALUE=DATE:20270316", ics)

    def test_cli_qualify_ics(self):
        with tempfile.TemporaryDirectory() as tmp:
            ics_path = Path(tmp) / "deadlines.ics"
            out = io.StringIO()
            import contextlib
            with contextlib.redirect_stdout(out):
                rc = main([
                    str(ROOT / "examples/sample_tender.md"), "--offline",
                    "--today", "2026-12-21",
                    "--profile", str(ROOT / "examples/sample_profile.json"),
                    "--ics", str(ics_path),
                ])
            self.assertEqual(rc, 0)
            ics = ics_path.read_text()
            self.assertEqual(ics.count("BEGIN:VEVENT"), 2)
            self.assertIn("Clarification questions due", ics)


class FeedbackTests(unittest.TestCase):
    def test_disagree_decline_boosts_agree_dampens(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "register.json"
            register = load_register(path)  # absent -> empty
            entry = record_feedback(
                register, "REF-1", agree=False,
                reason="We sell harbour sensors now",
                keywords=["Harbour Sensor"], today=TODAY,
            )
            self.assertEqual(entry["weights_after"]["harbour sensor"], 1.25)
            record_feedback(
                register, "REF-2", agree=True, reason="Correct decline",
                keywords=["harbour sensor"], today=TODAY,
            )
            self.assertEqual(register.keyword_weights["harbour sensor"], 1.0)
            save_register(register, path)
            loaded = load_register(path)
            self.assertEqual(len(loaded.entries), 2)
            self.assertEqual(loaded.entries[0]["reason"],
                             "We sell harbour sensors now")

    def test_hold_records_without_tuning_and_reason_required(self):
        register = load_register("/nonexistent/register.json")
        entry = record_feedback(
            register, "REF-3", agree=False, reason="Borderline",
            keywords=["radar"], verdict="HOLD", today=TODAY,
        )
        self.assertEqual(entry["weights_after"], {})
        self.assertEqual(register.keyword_weights, {})
        with self.assertRaises(FeedbackError):
            record_feedback(register, "REF-4", agree=True, reason="  ")

    def test_weights_clamp_and_profile_copy(self):
        register = load_register("/nonexistent/register.json")
        for _ in range(10):
            record_feedback(register, "R", agree=False, reason="more",
                            keywords=["sensor"], today=TODAY)
        self.assertEqual(register.keyword_weights["sensor"], 2.0)
        profile = {"company": "X", "products": [], "keyword_weights": {"a": 1.5}}
        adjusted = adjusted_profile_dict(profile, register)
        self.assertEqual(adjusted["keyword_weights"]["sensor"], 2.0)
        self.assertEqual(adjusted["keyword_weights"]["a"], 1.5)
        self.assertNotIn("sensor", profile["keyword_weights"])

    def test_weighted_scoring_moves_product_fit(self):
        text = (ROOT / "examples/sample_tender.md").read_text()
        q = extract_offline(text)
        from bidcheck.dates import apply_countdowns
        apply_countdowns(q, TODAY)
        profile = load_profile(ROOT / "examples/sample_profile.json")
        base = assess(q, profile)
        profile.keyword_weights = {
            k: 0.2 for p in profile.products for k in p.keywords
        }
        dampened = assess(q, profile)
        self.assertLess(dampened.total, base.total)
        self.assertTrue(any("feedback-weighted" in d.rationale
                            for d in dampened.dimensions))

    def test_cli_feedback_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            register = Path(tmp) / "register.json"
            profile = Path(tmp) / "profile.json"
            profile.write_text((ROOT / "examples/sample_profile.json").read_text())
            out = io.StringIO()
            import contextlib
            with contextlib.redirect_stdout(out):
                rc = main([
                    "feedback", "--register", str(register),
                    "--ref", "SAMPLE-004", "--disagree",
                    "--reason", "We sell harbour sensors",
                    "--keywords", "harbour sensor",
                    "--profile", str(profile), "--today", "2026-12-21",
                ])
            self.assertEqual(rc, 0)
            self.assertIn("harbour sensor=1.25", out.getvalue())
            data = json.loads(profile.read_text())
            self.assertEqual(data["keyword_weights"]["harbour sensor"], 1.25)
            # Adjusted profile still loads and scores.
            load_profile(profile)


class WeeklyTests(unittest.TestCase):
    def test_sample_weekly_sections_and_label(self):
        profile = CompanyProfile.from_dict(SAMPLE_PROFILE)
        results = sample_results(profile, today=TODAY)
        report = render_weekly(results, profile, today=TODAY, sample=True)
        self.assertIn("BidCheck Weekly (SAMPLE - fictional data)", report)
        self.assertIn("## Top QUALIFY matches", report)
        self.assertIn("Win guide summary", report)
        self.assertIn("## Early signals", report)
        self.assertIn("## Why-not register: declines with reasons", report)
        self.assertIn("DECLINE", report)
        self.assertIn("## Coverage note", report)
        self.assertIn("Not searched: national portals", report)
        self.assertNotIn("ted.europa.eu/en/notice/SAMPLE", report)

    def test_live_label_absent_and_filename(self):
        profile = CompanyProfile.from_dict(SAMPLE_PROFILE)
        report = render_weekly(sample_results(profile, today=TODAY),
                               profile, today=TODAY, sample=False)
        self.assertNotIn("SAMPLE", report.splitlines()[0])
        self.assertEqual(weekly_filename(TODAY), "bidcheck-weekly-2026-12-21.md")
        self.assertEqual(weekly_filename(TODAY, sample=True),
                         "bidcheck-weekly-2026-12-21-sample.md")

    def test_cli_weekly_offline_sample_and_ics(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "reports"
            ics_path = Path(tmp) / "deadlines.ics"
            out = io.StringIO()
            import contextlib
            with contextlib.redirect_stdout(out):
                rc = main([
                    "weekly", "--offline-sample", "--today", "2026-12-21",
                    "--out", str(out_dir), "--ics", str(ics_path),
                ])
            self.assertEqual(rc, 0)
            report = out_dir / "bidcheck-weekly-2026-12-21-sample.md"
            self.assertTrue(report.is_file())
            self.assertIn("SAMPLE", report.read_text())
            self.assertIn("BEGIN:VCALENDAR", ics_path.read_text())

    def test_cli_weekly_segment_sample_and_missing_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            import contextlib
            with contextlib.redirect_stdout(out):
                rc = main([
                    "weekly", "--segment", "eo-ir-supplier",
                    "--offline-sample", "--today", "2026-12-21",
                    "--out", tmp,
                ])
            self.assertEqual(rc, 0)
            self.assertIn("segment pack: eo-ir-supplier", out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["weekly", "--out", tmp]), 2)
                self.assertEqual(
                    main(["weekly", "--segment", "nope", "--out", tmp]), 2)

    def test_shipped_sample_report(self):
        shipped = ROOT / "reports/bidcheck-weekly-2026-12-21-sample.md"
        self.assertTrue(shipped.is_file())
        text = shipped.read_text()
        self.assertIn("SAMPLE", text)
        self.assertIn("Why-not register", text)

    def test_search_markdown_has_why_not(self):
        profile = CompanyProfile.from_dict(SAMPLE_PROFILE)
        results = sample_results(profile, today=TODAY)
        markdown = render_search_markdown(results, profile, 7)
        self.assertIn("## Why-not register: declines with reasons", markdown)
        self.assertIn("bidcheck feedback", markdown)


class BenchmarkTests(unittest.TestCase):
    def test_benchmark_numbers(self):
        result = run_benchmark(ROOT)
        self.assertEqual(result["cases"], 26)
        self.assertEqual(result["bidcheck"]["correct"], 26)
        self.assertEqual(result["keyword_baseline"]["correct"], 16)
        self.assertEqual(result["keyword_baseline"]["noise_surfaced"], 10)
        self.assertEqual(result["bidcheck"]["noise_surfaced"], 0)
        self.assertGreater(result["bidcheck"]["accuracy"],
                           result["keyword_baseline"]["accuracy"])

    def test_baseline_is_keyword_only(self):
        profile = load_profile(ROOT / "profiles/cyber-security.json")
        self.assertEqual(
            keyword_baseline_verdict("Catering services", [], profile),
            "DECLINE")
        self.assertEqual(
            keyword_baseline_verdict("Security operations centre services", [], profile),
            "QUALIFY")

    def test_benchmark_doc_matches_measured(self):
        doc = (ROOT / "docs/benchmark.md").read_text()
        result = run_benchmark(ROOT)
        self.assertIn(f"{result['bidcheck']['correct']}/26", doc)
        self.assertIn(f"{result['keyword_baseline']['correct']}/26", doc)
        self.assertIn("fictional", doc.lower())


class SiteAndDocsTests(unittest.TestCase):
    def test_site_self_contained_and_labelled(self):
        html = (ROOT / "docs/index.html").read_text()
        js = (ROOT / "docs/app.js").read_text()
        css = (ROOT / "docs/style.css").read_text()
        for content in (html, js, css):
            self.assertNotIn("cdn", content.lower())
            self.assertNotIn("googleapis", content.lower())
            self.assertNotIn("@import", content)
        self.assertIn("DEMO DATA", html)
        self.assertIn("DEMO DATA", js)
        self.assertIn("https://api.ted.europa.eu/v3/notices/search", js)
        self.assertIn("buildProfile", js)
        self.assertIn("early", js.lower())
        self.assertIn("winGuideHtml", js)
        self.assertIn('src="app.js"', html)
        self.assertIn('href="style.css"', html)

    def test_agent_team_docs(self):
        doc = (ROOT / "docs/agent-team.md").read_text()
        for role in ("Scout", "Analyst", "Red Team", "Coach"):
            self.assertIn(role, doc)
        prompts = (ROOT / "examples/agent_team_prompts.md").read_text()
        for role in ("Scout", "Analyst", "Red Team", "Coach"):
            self.assertIn(role, prompts)
        skill = (ROOT / "SKILL.md").read_text()
        self.assertIn("agent team", skill.lower())
        self.assertIn("bidcheck weekly", skill)
        self.assertIn("bidcheck feedback", skill)


if __name__ == "__main__":
    unittest.main()
