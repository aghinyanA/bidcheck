"""Profile builder + TED search tests. Network is always mocked."""

import io
import json
import unittest
import urllib.error
from datetime import date
from unittest import mock

from bidcheck.cli import main
from bidcheck.profile import CompanyProfile, Product, load_profile
from bidcheck.profile_builder import (
    ProfileBuildError,
    build_profile,
    enrich_with_grok,
)
from bidcheck.ted_search import (
    TedSearchError,
    build_query,
    fetch_notices,
    notice_to_qualification,
    render_search_markdown,
    search_tenders,
)

DESC = (
    "Northlight Coastal Systems builds EO/IR cameras and searchlights "
    "for coast guards in Sweden and Norway. We do not sell weapons or "
    "ammunition."
)


def fake_opener(payload, capture=None):
    def opener(request, timeout=None):
        if capture is not None:
            capture.append(json.loads(request.data.decode("utf-8")))
        return io.BytesIO(json.dumps(payload).encode("utf-8"))

    return opener


def notice(pub, title, cpv, country="SWE", deadline="2027-02-01Z",
           ntype="cn-standard", desc="Surveillance system with thermal imaging camera."):
    return {
        "publication-number": pub,
        "notice-title": {"eng": title},
        "buyer-name": {"eng": ["Example Buyer"]},
        "buyer-country": [country],
        "classification-cpv": cpv,
        "notice-type": ntype,
        "publication-date": "2026-12-15+01:00",
        "deadline-receipt-tender-date-lot": [deadline] if deadline else [],
        "description-lot": {"eng": [desc]},
    }


class ProfileBuilderTests(unittest.TestCase):
    def test_build_from_description_and_products(self):
        build = build_profile(DESC, products="EO/IR cameras, searchlights")
        p = build.profile
        self.assertEqual(p.company, "Northlight Coastal Systems")
        self.assertEqual([prod.name for prod in p.products],
                         ["EO/IR cameras", "searchlights"])
        self.assertIn("thermal imaging", p.products[0].keywords)
        self.assertIn("38600000", p.cpv_codes)
        self.assertEqual(p.countries, ["NO", "SE"])
        self.assertEqual(p.exclusions, ["weapons", "ammunition"])
        self.assertTrue(any("segment" in i for i in build.inferred))
        self.assertTrue(build.check)

    def test_exclusions_never_invented(self):
        build = build_profile("Acme makes thermal cameras for ports.",
                              products="thermal cameras")
        self.assertEqual(build.profile.exclusions, [])
        self.assertTrue(any("none were invented" in c for c in build.check))

    def test_countries_default_eu_with_note(self):
        build = build_profile("Acme makes thermal cameras.",
                              products="thermal cameras")
        self.assertIn("SE", build.profile.countries)
        self.assertGreater(len(build.profile.countries), 25)
        self.assertTrue(any("default" in i for i in build.inferred))

    def test_countries_argument_wins(self):
        build = build_profile(DESC, products="EO/IR cameras",
                              countries="SE,NO,DE")
        self.assertEqual(build.profile.countries, ["SE", "NO", "DE"])

    def test_products_drafted_from_description(self):
        build = build_profile("We supply counter-drone detection systems.")
        self.assertTrue(build.profile.products)
        self.assertIn("35600000", build.profile.cpv_codes)

    def test_empty_input_is_clean_error(self):
        with self.assertRaises(ProfileBuildError):
            build_profile("")
        with self.assertRaises(ProfileBuildError):
            build_profile("We are a nice company doing nice things.")

    def test_profile_round_trips_through_loader(self):
        import tempfile, os
        build = build_profile(DESC, products="EO/IR cameras")
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False
        ) as fh:
            json.dump(build.to_dict(), fh)
            path = fh.name
        try:
            loaded = load_profile(path)
            self.assertEqual(loaded.company, "Northlight Coastal Systems")
            self.assertTrue(loaded.products[0].keywords)
        finally:
            os.unlink(path)

    def test_grok_enrichment_without_key_fails_clean(self):
        build = build_profile(DESC, products="EO/IR cameras")
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(ProfileBuildError) as ctx:
                enrich_with_grok(build, DESC)
        self.assertIn("XAI_API_KEY", str(ctx.exception))

    def test_grok_enrichment_merges_mocked(self):
        build = build_profile(DESC, products="EO/IR cameras")
        body = {"choices": [{"message": {"content": json.dumps({
            "keywords": {"EO/IR cameras": ["ptz camera", "thermal imaging"]},
            "cpv_codes": ["38651600", "bogus"],
        })}}]}
        enrich_with_grok(build, DESC, api_key="test",
                         opener=fake_opener(body))
        self.assertIn("ptz camera", build.profile.products[0].keywords)
        self.assertIn("38651600", build.profile.cpv_codes)
        self.assertIn("38600000", build.profile.cpv_codes)  # kept


class TedSearchTests(unittest.TestCase):
    def setUp(self):
        self.profile = CompanyProfile(
            company="Example",
            products=[Product("EO/IR cameras",
                              ["thermal imaging", "surveillance system"])],
            cpv_codes=["38600000", "35120000"],
            countries=["SE", "NO"],
            exclusions=["weapon"],
        )
        self.today = date(2026, 12, 21)

    def test_query_shape(self):
        q = build_query(self.profile, days=30, today=self.today)
        self.assertIn("classification-cpv IN (38600000 35120000)", q)
        self.assertIn('notice-title~("thermal imaging")', q)
        self.assertIn("buyer-country IN (SWE NOR)", q)
        self.assertIn("cn-standard", q)
        self.assertIn("publication-date>=20261121", q)
        early = build_query(self.profile, early_signals=True, today=self.today)
        self.assertIn("pin-only", early)
        self.assertNotIn("cn-standard", early)

    def test_query_without_cpv_or_keywords_errors(self):
        empty = CompanyProfile(company="X", products=[Product("Widgets", ["widget"])])
        with self.assertRaises(TedSearchError):
            build_query(empty, today=self.today)

    def test_notice_parsing(self):
        q = notice_to_qualification(
            notice("123456-2026", "Sweden – Cameras – Test", ["38651600", "38651600"])
        )
        self.assertEqual(q.reference, "123456-2026")
        self.assertEqual(q.country, "SE")
        self.assertEqual(q.cpv_codes, ["38651600"])
        self.assertEqual(q.deadline, "2027-02-01")
        self.assertIn("thermal imaging", q.document_text)

    def test_search_ranks_and_renders_mocked(self):
        calls = []
        payloads = [
            {"totalNoticeCount": 2, "notices": [
                notice("111111-2026", "Weak fit", ["90910000"],
                       desc="Cleaning of offices."),
                notice("222222-2026", "Strong fit", ["38600000"]),
            ]},
            {"totalNoticeCount": 1, "notices": [
                notice("333333-2026", "Planned cameras", ["38600000"],
                       deadline=None, ntype="pin-only"),
            ]},
        ]

        def opener(request, timeout=None):
            calls.append(json.loads(request.data.decode("utf-8")))
            return io.BytesIO(json.dumps(payloads[len(calls) - 1]).encode())

        results = search_tenders(
            self.profile, days=30, limit=5, early_signals=True,
            today=self.today, opener=opener,
        )
        self.assertEqual(len(calls), 2)
        self.assertIn("pin-only", calls[1]["query"])
        self.assertEqual(results.hits[0].qualification.reference, "222222-2026")
        self.assertGreater(results.hits[0].assessment.total,
                           results.hits[1].assessment.total)
        self.assertEqual(len(results.early_hits), 1)
        self.assertTrue(results.early_hits[0].early_signal)
        md = render_search_markdown(results, self.profile, 30)
        self.assertIn("Ranked shortlist", md)
        self.assertIn("Early signals", md)
        self.assertIn("position", md)
        self.assertIn("https://ted.europa.eu/en/notice/222222-2026", md)
        data = results.to_dict()
        self.assertEqual(data["total_matching"], 2)
        self.assertEqual(len(data["early_signals"]), 1)

    def test_fetch_http_error_is_clear(self):
        def opener(request, timeout=None):
            raise urllib.error.HTTPError(
                request.full_url, 400, "Bad Request", None,
                io.BytesIO(b'{"message":"Validation error"}'),
            )

        with self.assertRaises(TedSearchError) as ctx:
            fetch_notices("query", opener=opener)
        self.assertIn("HTTP 400", str(ctx.exception))

    def test_fetch_retries_dropped_response(self):
        # Live 2026-12-22: TED/CloudFront intermittently drops large
        # chunked responses (IncompleteRead) and 307s POSTs.
        import http.client

        calls = {"n": 0}
        payload = json.dumps(
            {"totalNoticeCount": 0, "notices": []}).encode()

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                if calls["n"] < 3:
                    raise http.client.IncompleteRead(b"partial")
                return payload

        def opener(request, timeout=None):
            calls["n"] += 1
            if calls["n"] == 1:
                raise urllib.error.HTTPError(
                    request.full_url, 307, "Redirect", None,
                    io.BytesIO(b""))
            return Resp()

        with mock.patch("bidcheck.ted_search.time.sleep"):
            total, notices = fetch_notices("query", opener=opener)
        self.assertEqual((total, notices), (0, []))
        self.assertEqual(calls["n"], 3)

    def test_fetch_unreachable_is_clear(self):
        def opener(request, timeout=None):
            raise urllib.error.URLError("no route")

        with self.assertRaises(TedSearchError) as ctx:
            fetch_notices("query", opener=opener)
        self.assertIn("Could not reach", str(ctx.exception))
        self.assertIn("No results were invented", str(ctx.exception))

    def test_cli_profile_build_and_search_mocked(self):
        import tempfile, os, contextlib
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "profile.json")
            with contextlib.redirect_stdout(io.StringIO()) as buf:
                rc = main(["profile", "build", "--description", DESC,
                           "--products", "EO/IR cameras, searchlights",
                           "--countries", "SE,NO", "--out", out])
            self.assertEqual(rc, 0)
            self.assertIn("Profile draft", buf.getvalue())
            self.assertTrue(os.path.exists(out))

            payload = {"totalNoticeCount": 1,
                       "notices": [notice("222222-2026", "Strong", ["38600000"])]}
            with mock.patch(
                "bidcheck.ted_search.urllib.request.urlopen",
                fake_opener(payload),
            ):
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    rc = main(["search", "--profile", out, "--days", "30",
                               "--limit", "5", "--today", "2026-12-21"])
            self.assertEqual(rc, 0)
            self.assertIn("Ranked shortlist", buf.getvalue())

    def test_cli_search_failure_exit_code(self):
        import tempfile, os, contextlib
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "profile.json")
            with open(out, "w") as fh:
                json.dump({
                    "company": "X",
                    "products": [{"name": "Cameras",
                                  "keywords": ["thermal imaging"]}],
                    "cpv_codes": ["38600000"], "countries": ["SE"],
                    "exclusions": [],
                }, fh)

            def boom(request, timeout=None):
                raise urllib.error.URLError("down")

            with mock.patch("bidcheck.ted_search.urllib.request.urlopen", boom):
                with contextlib.redirect_stderr(io.StringIO()):
                    rc = main(["search", "--profile", out])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()


class WinGuideTests(unittest.TestCase):
    def _guide(self, awards=True):
        from bidcheck.awards import analyse_awards, load_awards
        from bidcheck.dates import apply_countdowns
        from bidcheck.offline import extract_offline
        from bidcheck.scoring import assess
        from bidcheck.winguide import build_win_guide
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent
        q = extract_offline((root / "examples/sample_tender.md").read_text())
        apply_countdowns(q, date(2026, 12, 21))
        profile = load_profile(root / "examples/sample_profile.json")
        analysis = (
            analyse_awards(load_awards(root / "examples/sample_awards.json"), q.buyer)
            if awards else None
        )
        assessment = assess(q, profile, analysis)
        return build_win_guide(q, assessment, profile, analysis,
                               today=date(2026, 12, 21))

    def test_win_guide_sections_and_sources(self):
        guide = self._guide()
        self.assertEqual(guide.verdict, "QUALIFY")
        self.assertEqual(guide.route, "direct")
        self.assertTrue(any("Price" in i and "60" in i for i in guide.positioning))
        self.assertTrue(any("BrightQuay" in i for i in guide.incumbent))
        self.assertTrue(any("2027-02-22" in i for i in guide.clarification_questions))
        self.assertTrue(any("Turnover" in i for i in guide.teaming_gaps))
        self.assertTrue(any("Mandatory document" in i for i in guide.evidence_checklist))
        self.assertTrue(any("2027-03-15" in i for i in guide.timeline))
        self.assertTrue(any("Walk away if" in i for i in guide.risks_walkaway))
        rendered = guide.render()
        for heading in ("Best route to win", "Positioning angle",
                        "Incumbent counter-strategy", "Backward timeline",
                        "walk-away"):
            self.assertIn(heading, rendered)
        self.assertIn("does not predict award", rendered)

    def test_win_guide_missing_data_labelled(self):
        guide = self._guide(awards=False)
        self.assertTrue(any("unknown" in i for i in guide.incumbent))

    def test_cli_win_guide_requires_profile(self):
        import contextlib
        with contextlib.redirect_stderr(io.StringIO()):
            rc = main(["examples/sample_tender.md", "--offline", "--win-guide"])
        self.assertEqual(rc, 2)

    def test_cli_win_guide_json(self):
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = main(["examples/sample_tender.md", "--offline",
                       "--today", "2026-12-21",
                       "--profile", "examples/sample_profile.json",
                       "--awards", "examples/sample_awards.json",
                       "--win-guide", "--format", "json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["win_guide"]["route_to_win"], "direct")
        self.assertTrue(data["win_guide"]["backward_timeline"])

    def test_search_attaches_win_guide_to_qualify_only(self):
        profile = CompanyProfile(
            company="Example",
            products=[Product("EO/IR cameras", ["thermal imaging", "surveillance system"])],
            cpv_codes=["38600000"], countries=["SE"], exclusions=[],
        )
        payload = {"totalNoticeCount": 2, "notices": [
            notice("111111-2026", "Weak", ["90910000"], desc="Cleaning."),
            notice("222222-2026", "Strong surveillance system", ["38600000"]),
        ]}
        results = search_tenders(profile, limit=5, today=date(2026, 12, 21),
                                 opener=fake_opener(payload))
        by_ref = {h.qualification.reference: h for h in results.hits}
        strong = by_ref["222222-2026"]
        if strong.assessment.verdict == "QUALIFY":
            self.assertIsNotNone(strong.win_guide)
        self.assertIsNone(by_ref["111111-2026"].win_guide)
        md = render_search_markdown(results, profile, 30)
        if strong.win_guide:
            self.assertIn("Win guides for QUALIFY matches", md)
