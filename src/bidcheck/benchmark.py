"""Benchmark: BidCheck verdicts vs a keyword-alert baseline.

Method (docs/benchmark.md): the 26 fictional eval tenders, each with
a human bid-board verdict written before scoring. Two systems read
the same tender against the same segment profile:

- **Keyword alert baseline**: what a tender-alert subscription does.
  If any product keyword (or profile CPV code) appears, the notice
  is surfaced as a match (predicted QUALIFY); otherwise it is not
  surfaced (predicted DECLINE). No exclusions, no deadline, no
  country, no burden, no HOLD.
- **BidCheck**: the full six-dimension assessment with caps.

Reported: verdict accuracy, QUALIFY precision/recall, and noise
(notices surfaced that the human would not qualify). Honest label:
fictional regression set, written by the tool's author; this measures
decision-shape coverage, not field accuracy on real tenders.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .awards import analyse_awards, load_awards
from .dates import apply_countdowns, parse_date
from .offline import extract_offline
from .profile import CompanyProfile, load_profile
from .scoring import assess


def keyword_baseline_verdict(text: str, cpv_codes: list[str],
                             profile: CompanyProfile) -> str:
    lowered = " ".join(text.lower().split())
    for product in profile.products:
        for keyword in product.keywords:
            if " ".join(keyword.lower().split()) in lowered:
                return "QUALIFY"
    if any(code in profile.cpv_codes for code in cpv_codes):
        return "QUALIFY"
    return "DECLINE"


def run_benchmark(root: str | Path) -> dict:
    root = Path(root)
    spec = json.loads((root / "evals/expected.json").read_text())
    today = parse_date(spec["today"]) or date.today()
    rows = []
    for case in spec["cases"]:
        text = (root / "evals" / case["file"]).read_text()
        q = apply_countdowns(extract_offline(text), today)
        profile = load_profile(root / case["profile"])
        awards = None
        if case.get("awards"):
            awards = analyse_awards(
                load_awards(root / "evals" / case["awards"]), q.buyer
            )
        assessment = assess(q, profile, awards)
        baseline = keyword_baseline_verdict(
            q.document_text or text, q.cpv_codes, profile
        )
        rows.append({
            "id": case["id"],
            "expected": case["expected_verdict"],
            "bidcheck": assessment.verdict,
            "bidcheck_score": assessment.total,
            "keyword_baseline": baseline,
        })

    def metrics(key: str) -> dict:
        correct = sum(1 for r in rows if r[key] == r["expected"])
        predicted_qualify = [r for r in rows if r[key] == "QUALIFY"]
        true_qualify = [r for r in rows if r["expected"] == "QUALIFY"]
        tp = sum(1 for r in predicted_qualify if r["expected"] == "QUALIFY")
        return {
            "accuracy": correct / len(rows) if rows else 0.0,
            "correct": correct,
            "surfaced_as_qualify": len(predicted_qualify),
            "qualify_precision": (
                tp / len(predicted_qualify) if predicted_qualify else 0.0
            ),
            "qualify_recall": tp / len(true_qualify) if true_qualify else 0.0,
            "noise_surfaced": len(predicted_qualify) - tp,
        }

    return {
        "cases": len(rows),
        "today": spec["today"],
        "bidcheck": metrics("bidcheck"),
        "keyword_baseline": metrics("keyword_baseline"),
        "rows": rows,
        "note": (
            "Fictional eval set with author-written expected verdicts. "
            "Measures decision-shape coverage, not field accuracy."
        ),
    }


def render_benchmark(result: dict) -> str:
    b, k = result["bidcheck"], result["keyword_baseline"]
    lines = [
        f"Benchmark on {result['cases']} fictional eval tenders "
        f"(today pinned to {result['today']}):",
        "",
        "| System | Verdict accuracy | Surfaced as QUALIFY | "
        "QUALIFY precision | QUALIFY recall | Noise surfaced |",
        "|---|---:|---:|---:|---:|---:|",
        f"| BidCheck | {b['correct']}/{result['cases']} "
        f"({b['accuracy']:.0%}) | {b['surfaced_as_qualify']} | "
        f"{b['qualify_precision']:.0%} | {b['qualify_recall']:.0%} | "
        f"{b['noise_surfaced']} |",
        f"| Keyword alert baseline | {k['correct']}/{result['cases']} "
        f"({k['accuracy']:.0%}) | {k['surfaced_as_qualify']} | "
        f"{k['qualify_precision']:.0%} | {k['qualify_recall']:.0%} | "
        f"{k['noise_surfaced']} |",
        "",
        result["note"],
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[2]
    print(render_benchmark(run_benchmark(root)), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
