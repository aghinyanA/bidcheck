"""Beyond-defence segments: packs, profile builder, weekly --segment."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bidcheck.profile import load_profile  # noqa: E402
from bidcheck.profile_builder import SEGMENTS, build_profile  # noqa: E402

NEW_PACKS = [
    "construction-infrastructure",
    "healthcare-medtech",
    "energy-utilities",
    "it-software-public-sector",
    "transport-logistics",
    "environmental-services",
]

# (description, products, expected CPV division, expected keyword)
BUILD_CASES = {
    "construction-infrastructure": (
        "We build roads and bridges for road authorities in Sweden "
        "and Norway. We do not do tunnelling.",
        "road construction, bridge construction",
        "45000000", "construction works"),
    "healthcare-medtech": (
        "We supply medical devices and patient monitoring to "
        "hospitals in Germany and Sweden.",
        "medical devices, patient monitoring",
        "33100000", "medical equipment"),
    "energy-utilities": (
        "We deliver solar panels, wind turbines and grid equipment "
        "to utilities in Poland and France.",
        "solar panels, substations",
        "09300000", "solar power"),
    "it-software-public-sector": (
        "We provide SaaS case management software and cloud "
        "migration to municipalities in Finland and Ireland.",
        "SaaS case management system, cloud software",
        "48000000", "software platform"),
    "transport-logistics": (
        "We operate electric bus services and rail transport for "
        "regional authorities in Norway and Sweden.",
        "electric buses, public transport services",
        "34000000", "public transport"),
    "environmental-services": (
        "We run waste collection, recycling and wastewater "
        "treatment for municipalities in the Netherlands and Belgium.",
        "waste collection, recycling services",
        "90000000", "waste management"),
}


class NewSegmentPacks(unittest.TestCase):
    def test_packs_load_with_three_products(self):
        for slug in NEW_PACKS:
            with self.subTest(pack=slug):
                raw = json.loads(
                    (ROOT / "profiles" / f"{slug}.json").read_text())
                self.assertIn("_about", raw)
                profile = load_profile(ROOT / "profiles" / f"{slug}.json")
                self.assertEqual(len(profile.products), 3)
                for product in profile.products:
                    self.assertGreaterEqual(len(product.keywords), 4)
                self.assertGreaterEqual(len(profile.cpv_codes), 4)
                self.assertTrue(all(
                    len(c) == 8 and c.isdigit()
                    for c in profile.cpv_codes))
                self.assertGreaterEqual(len(profile.countries), 8)
                self.assertTrue(profile.exclusions)

    def test_builder_dictionary_covers_new_segments(self):
        for slug in NEW_PACKS:
            self.assertIn(slug, SEGMENTS)


class ProfileBuilderBeyondDefence(unittest.TestCase):
    def test_description_per_segment_builds_sensible_profile(self):
        for slug, (desc, products, cpv, keyword) in BUILD_CASES.items():
            with self.subTest(segment=slug):
                build = build_profile(desc, products=products)
                self.assertIn(cpv, build.profile.cpv_codes)
                all_keywords = [
                    k for p in build.profile.products for k in p.keywords]
                self.assertIn(keyword, all_keywords)
                self.assertTrue(any(
                    slug in item for item in build.inferred),
                    build.inferred)
                self.assertTrue(build.profile.countries)

    def test_exclusions_only_when_stated(self):
        build = build_profile(
            BUILD_CASES["construction-infrastructure"][0],
            products=BUILD_CASES["construction-infrastructure"][1])
        self.assertIn("tunnelling", build.profile.exclusions)
        build = build_profile(
            BUILD_CASES["healthcare-medtech"][0],
            products=BUILD_CASES["healthcare-medtech"][1])
        self.assertEqual(build.profile.exclusions, [])


class WeeklyNewSegments(unittest.TestCase):
    def test_weekly_segment_resolves_for_new_packs(self):
        for slug in NEW_PACKS:
            with self.subTest(segment=slug), \
                    tempfile.TemporaryDirectory() as tmp:
                proc = subprocess.run(
                    [sys.executable, "-m", "bidcheck", "weekly",
                     "--segment", slug, "--offline-sample",
                     "--out", tmp],
                    cwd=ROOT, capture_output=True, text=True,
                    env={"PYTHONPATH": str(ROOT / "src"),
                         "PATH": "/usr/bin:/bin:/usr/local/bin"})
                self.assertEqual(proc.returncode, 0, proc.stderr)
                reports = list(Path(tmp).glob("*.md"))
                self.assertEqual(len(reports), 1)
                self.assertIn(slug, reports[0].read_text())


class EvalSetGrew(unittest.TestCase):
    def test_eval_cases_cover_new_segments(self):
        spec = json.loads((ROOT / "evals/expected.json").read_text())
        self.assertEqual(len(spec["cases"]), 26)
        profiles = {c["profile"] for c in spec["cases"]}
        for slug in NEW_PACKS:
            self.assertIn(f"profiles/{slug}.json", profiles)


if __name__ == "__main__":
    unittest.main()
