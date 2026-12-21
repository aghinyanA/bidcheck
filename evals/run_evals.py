#!/usr/bin/env python3
"""Run the BidCheck eval set and print verdict accuracy.

26 fictional tenders, each scored against a segment profile pack.
Expected verdicts in expected.json are the bid-board judgement a human
would make given that profile, written before running the scorer.
Accuracy is reported as measured; a failing case is a finding about
the scorer, not something to edit away in the expected file.

Usage: python3 evals/run_evals.py [--verbose]
Exit code 0 when accuracy is at least the threshold in the test suite
(0.85), 1 below it.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bidcheck.awards import analyse_awards, load_awards  # noqa: E402
from bidcheck.dates import apply_countdowns, parse_date  # noqa: E402
from bidcheck.offline import extract_offline  # noqa: E402
from bidcheck.profile import load_profile  # noqa: E402
from bidcheck.scoring import assess  # noqa: E402

ACCURACY_THRESHOLD = 0.85


def run_evals() -> list[dict]:
    """Score every case; returns one result dict per case."""
    spec = json.loads((ROOT / "evals/expected.json").read_text())
    today = parse_date(spec["today"]) or date.today()
    results = []
    for case in spec["cases"]:
        text = (ROOT / "evals" / case["file"]).read_text()
        q = apply_countdowns(extract_offline(text), today)
        profile = load_profile(ROOT / case["profile"])
        awards = None
        if case.get("awards"):
            awards = analyse_awards(
                load_awards(ROOT / "evals" / case["awards"]), q.buyer)
        assessment = assess(q, profile, awards)
        ok = assessment.verdict == case["expected_verdict"]
        if case.get("expect_review_questions"):
            ok = ok and bool(assessment.review_questions)
        results.append({
            "id": case["id"],
            "expected": case["expected_verdict"],
            "actual": assessment.verdict,
            "score": assessment.total,
            "ok": ok,
            "reason": assessment.verdict_reason,
            "rationale": case["rationale"],
        })
    return results


def accuracy(results: list[dict]) -> float:
    return sum(1 for r in results if r["ok"]) / len(results) if results else 0.0


def main(argv: list[str] | None = None) -> int:
    verbose = "--verbose" in (argv or sys.argv[1:])
    results = run_evals()
    for r in results:
        mark = "ok  " if r["ok"] else "MISS"
        print(f"{mark} {r['id']}: expected {r['expected']}, "
              f"got {r['actual']} ({r['score']}/100)")
        if verbose or not r["ok"]:
            print(f"     human: {r['rationale']}")
            print(f"     tool:  {r['reason']}")
    acc = accuracy(results)
    passed = sum(1 for r in results if r["ok"])
    print(f"\nAccuracy: {passed}/{len(results)} = {acc:.0%} "
          f"(threshold {ACCURACY_THRESHOLD:.0%})")
    return 0 if acc >= ACCURACY_THRESHOLD else 1


if __name__ == "__main__":
    raise SystemExit(main())
