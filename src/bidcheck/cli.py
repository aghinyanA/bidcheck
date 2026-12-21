from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from .awards import AwardsError, analyse_awards, load_awards
from .boardpack import render_board_pack
from .dates import apply_countdowns, parse_date
from .demo import render_demo
from .profile import ProfileError, load_profile
from .scoring import assess
from .grok import GrokError, extract_with_grok
from .offline import extract_offline
from .pdf import PdfError, extract_pdf_text
from .render import render_json, render_markdown
from .profile_builder import (
    ProfileBuildError,
    build_profile,
    enrich_with_grok,
)
from .ted import TedError, parse_ted_notice
from .winguide import build_win_guide
from .ted_search import (
    TedSearchError,
    render_search_markdown,
    search_tenders,
)
from .feedback import (
    FeedbackError,
    adjusted_profile_dict,
    load_register,
    record_feedback,
    save_register,
)
from .ics import events_for_hits, events_for_qualification, render_ics
from .weekly import (
    SAMPLE_PROFILE,
    render_weekly,
    run_weekly,
    sample_results,
    write_weekly,
)


def read_document(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        return extract_pdf_text(path)
    return path.read_text(encoding="utf-8", errors="replace")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bidcheck",
        description="Turn a tender document into a structured bid/no-bid qualification checklist.",
    )
    parser.add_argument(
        "document",
        nargs="?",
        help="Tender document: .md, .txt, .pdf, or a TED notice "
        "(.json/.xml). Or 'demo' (zero-setup fictional demo), 'mcp' "
        "(MCP server on stdio), 'profile build' (draft a profile from "
        "a company description), 'search' (live TED search ranked "
        "against a profile), 'weekly' (BidCheck Weekly report), "
        "'feedback' (why-not register), or 'benchmark'.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Zero-setup demo on embedded fictional material: verdict "
        "plus board-pack summary, no files or API key needed",
    )
    parser.add_argument(
        "--mcp",
        action="store_true",
        help="Run the MCP server (JSON-RPC over stdio) for agent hosts",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Rule-based extraction, no API key needed")
    mode.add_argument("--grok", action="store_true", help="Use the xAI Grok API (needs XAI_API_KEY)")
    mode.add_argument(
        "--ted",
        action="store_true",
        help="Parse as a TED notice (JSON/XML file; auto-detected by extension)",
    )
    parser.add_argument("--model", help="Grok model name (default: $XAI_MODEL or grok-4)")
    parser.add_argument(
        "--today",
        help="Date for deadline countdowns, YYYY-MM-DD (default: today). "
        "Mainly for reproducible demos and tests.",
    )
    parser.add_argument(
        "--profile",
        help="Company profile JSON (products, CPV codes, countries, exclusions): "
        "adds deterministic fit scoring and a QUALIFY/HOLD/DECLINE verdict",
    )
    parser.add_argument(
        "--awards",
        help="Award history JSON: who won this buyer's similar tenders before",
    )
    parser.add_argument(
        "--board-pack",
        action="store_true",
        help="Render a bid board pack (opportunity, fit/route, questions, "
        "competitive read, timing, open questions) instead of the checklist",
    )
    parser.add_argument(
        "--win-guide",
        action="store_true",
        help="Add a win guide (route, positioning, incumbent "
        "counter-strategy, clarification questions, teaming gaps, "
        "evidence checklist, backward timeline, walk-away triggers). "
        "Needs --profile; --awards sharpens the incumbent read",
    )
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument(
        "--ics",
        help="Also write deadline calendar events (.ics: clarification "
        "+ submission, reminders 7 days and 48 hours before)",
    )
    parser.add_argument("-o", "--output", help="Write to this file instead of stdout")
    return parser


def _profile_build(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="bidcheck profile build",
        description="Draft a company profile from a description and "
        "product list. Review the draft before use.",
    )
    parser.add_argument("--description", help="What the company does, in plain language")
    parser.add_argument("--description-file", help="Read the description from this file")
    parser.add_argument(
        "--products",
        help='Comma-separated products, e.g. "EO/IR cameras, searchlights"',
    )
    parser.add_argument(
        "--countries",
        help="Comma-separated markets, e.g. SE,NO,DE "
        "(default: countries named in the description, else EU/EEA)",
    )
    parser.add_argument("--company", help="Company name (default: inferred)")
    parser.add_argument("--out", help="Write profile JSON here (default: stdout)")
    parser.add_argument(
        "--grok",
        action="store_true",
        help="Enrich keywords/CPV via the Grok API (needs XAI_API_KEY); "
        "offline results are kept and merged",
    )
    parser.add_argument("--model", help="Grok model name (default: $XAI_MODEL or grok-4)")
    args = parser.parse_args(argv)

    description = args.description or ""
    if args.description_file:
        try:
            description = Path(args.description_file).read_text(
                encoding="utf-8", errors="replace"
            )
        except OSError as exc:
            print(f"bidcheck: cannot read description file: {exc}", file=sys.stderr)
            return 2
    try:
        build = build_profile(
            description,
            products=args.products,
            countries=args.countries,
            company=args.company,
        )
        if args.grok:
            build = enrich_with_grok(build, description, model=args.model)
    except ProfileBuildError as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 2 if "XAI_API_KEY" in str(exc) or "nothing" in str(exc) or "No products" in str(exc) else 1

    profile_json = json.dumps(build.to_dict(), indent=2, ensure_ascii=False) + "\n"
    if args.out:
        Path(args.out).write_text(profile_json, encoding="utf-8")
        sys.stdout.write(build.summary())
        print(f"Wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(profile_json)
        print(build.summary(), file=sys.stderr)
    return 0


def _search(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="bidcheck search",
        description="Search live TED notices matching a company "
        "profile, ranked by fit. Needs network; TED is slow.",
    )
    parser.add_argument("--profile", required=True, help="Company profile JSON")
    parser.add_argument(
        "--days", type=int, default=30,
        help="Publication-date window in days (default 30)",
    )
    parser.add_argument(
        "--limit", type=int, default=20,
        help="Notices to fetch and rank per section (default 20, max 250)",
    )
    parser.add_argument(
        "--early-signals", action="store_true",
        help="Also search prior information notices (planned "
        "purchases) and show them as an early-signals section",
    )
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument(
        "--win-guide",
        action="store_true",
        help="Add a win guide (route, positioning, incumbent "
        "counter-strategy, clarification questions, teaming gaps, "
        "evidence checklist, backward timeline, walk-away triggers). "
        "Needs --profile; --awards sharpens the incumbent read",
    )
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument(
        "--ics",
        help="Also write deadline calendar events (.ics) for the "
        "shortlist (reminders 7 days and 48 hours before)",
    )
    parser.add_argument("--today", help="Pin today, YYYY-MM-DD (reproducible runs)")
    parser.add_argument(
        "--timeout", type=float, default=60.0,
        help="TED API timeout in seconds (default 60; TED is slow)",
    )
    parser.add_argument("-o", "--output", help="Write to this file instead of stdout")
    args = parser.parse_args(argv)

    today = date.today()
    if args.today:
        parsed = parse_date(args.today)
        if parsed is None:
            print(f"bidcheck: --today must be YYYY-MM-DD, got: {args.today}", file=sys.stderr)
            return 2
        today = parsed
    try:
        profile = load_profile(args.profile)
    except ProfileError as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 2
    try:
        results = search_tenders(
            profile,
            days=args.days,
            limit=args.limit,
            early_signals=args.early_signals,
            today=today,
            timeout=args.timeout,
        )
    except TedSearchError as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 1

    if args.ics:
        events = events_for_hits(results.hits + results.early_hits)
        Path(args.ics).write_text(render_ics(events), encoding="utf-8", newline="")
        print(f"Wrote {args.ics} ({len(events)} deadline event(s))", file=sys.stderr)
    if args.json or args.format == "json":
        output = json.dumps(results.to_dict(), indent=2, ensure_ascii=False) + "\n"
    else:
        output = render_search_markdown(results, profile, args.days)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(output)
    return 0


def _resolve_segment(segment: str) -> Path | None:
    name = segment if segment.endswith(".json") else f"{segment}.json"
    candidates = [
        Path("profiles") / name,
        Path(__file__).resolve().parents[2] / "profiles" / name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _weekly(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="bidcheck weekly",
        description="BidCheck Weekly: dated report with top QUALIFY "
        "matches and win-guide summaries, early signals, declines "
        "with reasons, and a coverage note. Live TED by default.",
    )
    parser.add_argument("--profile", help="Company profile JSON")
    parser.add_argument(
        "--segment",
        help="Segment profile pack name, e.g. eo-ir-supplier "
        "(profiles/<segment>.json)",
    )
    parser.add_argument("--days", type=int, default=7,
                        help="Publication window in days (default 7)")
    parser.add_argument("--limit", type=int, default=20,
                        help="Notices to rank per section (default 20)")
    parser.add_argument("--out", default="reports",
                        help="Output directory (default reports/)")
    parser.add_argument(
        "--offline-sample", action="store_true",
        help="Render from embedded fictional notices, labelled "
        "SAMPLE; no network. For demos and tests.",
    )
    parser.add_argument(
        "--ics",
        help="Also write deadline calendar events (.ics) for the report",
    )
    parser.add_argument("--today", help="Pin today, YYYY-MM-DD")
    parser.add_argument("--timeout", type=float, default=60.0,
                        help="TED API timeout in seconds (default 60)")
    args = parser.parse_args(argv)

    today = date.today()
    if args.today:
        parsed = parse_date(args.today)
        if parsed is None:
            print(f"bidcheck: --today must be YYYY-MM-DD, got: {args.today}",
                  file=sys.stderr)
            return 2
        today = parsed
    profile = None
    profile_path = args.profile
    if args.segment and not profile_path:
        resolved = _resolve_segment(args.segment)
        if resolved is None:
            print(f"bidcheck: no segment pack profiles/{args.segment}.json",
                  file=sys.stderr)
            return 2
        profile_path = str(resolved)
    if profile_path:
        try:
            profile = load_profile(profile_path)
        except ProfileError as exc:
            print(f"bidcheck: {exc}", file=sys.stderr)
            return 2
    if args.offline_sample:
        from .profile import CompanyProfile

        profile = profile or CompanyProfile.from_dict(SAMPLE_PROFILE)
        results = sample_results(profile, today=today)
    else:
        if profile is None:
            print("bidcheck: weekly needs --profile or --segment "
                  "(or --offline-sample for the fictional demo report)",
                  file=sys.stderr)
            return 2
        try:
            results = run_weekly(
                profile, days=args.days, limit=args.limit,
                today=today, timeout=args.timeout,
            )
        except TedSearchError as exc:
            print(f"bidcheck: {exc}", file=sys.stderr)
            return 1
    content = render_weekly(
        results, profile, days=args.days, today=today,
        sample=args.offline_sample, segment=args.segment,
    )
    path = write_weekly(args.out, content, today, sample=args.offline_sample)
    print(f"Wrote {path}", file=sys.stderr)
    if args.ics:
        events = events_for_hits(results.hits + results.early_hits)
        Path(args.ics).write_text(render_ics(events), encoding="utf-8", newline="")
        print(f"Wrote {args.ics} ({len(events)} deadline event(s))",
              file=sys.stderr)
    sys.stdout.write(content)
    return 0


def _feedback(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="bidcheck feedback",
        description="Why-not register: record agree/disagree on a "
        "verdict with a reason; keyword weights adjust in a profile "
        "copy. The filter learns only from dated human reasons.",
    )
    parser.add_argument("--register", required=True,
                        help="Register JSON (created if absent)")
    parser.add_argument("--ref", required=True, help="Tender reference")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--agree", action="store_true",
                       help="Agree with the verdict")
    group.add_argument("--disagree", action="store_true",
                       help="Disagree with the verdict")
    parser.add_argument("--reason", required=True,
                        help="Why, in the human's words (required)")
    parser.add_argument(
        "--keywords",
        help='Comma-separated keywords to re-weight, e.g. '
        '"harbour sensor, vessel detection"',
    )
    parser.add_argument("--verdict", choices=("QUALIFY", "HOLD", "DECLINE"),
                        help="Verdict being judged (default: DECLINE, "
                        "the why-not case)")
    parser.add_argument("--profile", help="Profile JSON to copy and adjust")
    parser.add_argument(
        "--profile-out",
        help="Write the adjusted profile copy here "
        "(default: overwrite --profile path only if given explicitly "
        "as the same path)",
    )
    parser.add_argument("--today", help="Pin entry date, YYYY-MM-DD")
    args = parser.parse_args(argv)

    today = date.today()
    if args.today:
        parsed = parse_date(args.today)
        if parsed is None:
            print(f"bidcheck: --today must be YYYY-MM-DD, got: {args.today}",
                  file=sys.stderr)
            return 2
        today = parsed
    keywords = [k.strip() for k in (args.keywords or "").split(",") if k.strip()]
    try:
        register = load_register(args.register)
        entry = record_feedback(
            register, args.ref, agree=args.agree, reason=args.reason,
            keywords=keywords, verdict=args.verdict, today=today,
        )
        save_register(register, args.register)
    except FeedbackError as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 2
    print(
        f"Recorded {'agree' if args.agree else 'disagree'} on "
        f"{args.ref}: {args.reason}"
    )
    if entry["weights_after"]:
        adjusted = ", ".join(
            f"{k}={v}" for k, v in entry["weights_after"].items()
        )
        print(f"Keyword weights now: {adjusted}")
    elif keywords:
        print("Weights unchanged (HOLD feedback is recorded, not tuned on).")
    else:
        print("No --keywords given, so no weights moved; the reason "
              "is still on the register.")
    if args.profile:
        try:
            profile_data = json.loads(
                Path(args.profile).read_text(encoding="utf-8")
            )
        except (OSError, json.JSONDecodeError) as exc:
            print(f"bidcheck: cannot read profile: {exc}", file=sys.stderr)
            return 2
        out_path = args.profile_out or args.profile
        Path(out_path).write_text(
            json.dumps(adjusted_profile_dict(profile_data, register),
                       indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Wrote adjusted profile copy to {out_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:2] == ["profile", "build"]:
        return _profile_build(argv[2:])
    if argv[:1] == ["search"]:
        return _search(argv[1:])
    if argv[:1] == ["weekly"]:
        return _weekly(argv[1:])
    if argv[:1] == ["feedback"]:
        return _feedback(argv[1:])
    if argv[:1] == ["benchmark"]:
        from .benchmark import main as benchmark_main

        return benchmark_main(argv[1:])
    parser = build_parser()
    args = parser.parse_args(argv)
    today = date.today()
    if args.today:
        parsed_today = parse_date(args.today)
        if parsed_today is None:
            print(f"bidcheck: --today must be YYYY-MM-DD, got: {args.today}", file=sys.stderr)
            return 2
        today = parsed_today

    if args.mcp or args.document == "mcp":
        from .mcp_server import serve

        return serve()
    if args.demo or args.document == "demo":
        output = render_demo(today if args.today else None)
        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
            print(f"Wrote {args.output}", file=sys.stderr)
        else:
            sys.stdout.write(output)
        return 0
    if not args.document:
        parser.error(
            "a tender document is required (or run 'bidcheck demo')"
        )
    path = Path(args.document)
    if not path.is_file():
        print(f"bidcheck: no such file: {path}", file=sys.stderr)
        return 2

    try:
        text = read_document(path)
    except (OSError, PdfError) as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 2

    is_ted = args.ted or path.suffix.lower() in (".json", ".xml")
    use_grok = args.grok or (
        not args.offline and not is_ted and bool(os.environ.get("XAI_API_KEY"))
    )
    try:
        if is_ted:
            result = parse_ted_notice(text)
        elif use_grok:
            result = extract_with_grok(text, model=args.model)
        else:
            if not args.offline:
                print("bidcheck: XAI_API_KEY not set, using offline demo mode.", file=sys.stderr)
            result = extract_offline(text)
    except (GrokError, TedError) as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 1

    apply_countdowns(result, today)
    if not result.document_text:
        result.document_text = text

    assessment = None
    awards_analysis = None
    profile = None
    try:
        if args.awards:
            awards_analysis = analyse_awards(load_awards(args.awards), result.buyer)
        if args.profile:
            profile = load_profile(args.profile)
            assessment = assess(result, profile, awards_analysis)
    except (ProfileError, AwardsError) as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 2
    if args.win_guide and assessment is None:
        print(
            "bidcheck: --win-guide needs --profile (the guide is "
            "built from the fit assessment). Build one with "
            "'bidcheck profile build'.",
            file=sys.stderr,
        )
        return 2
    win_guide = (
        build_win_guide(result, assessment, profile, awards_analysis, today=today)
        if args.win_guide else None
    )

    board_pack = (
        render_board_pack(result, assessment, awards_analysis)
        if args.board_pack
        else None
    )
    if args.format == "json":
        output = render_json(
            result, assessment, awards_analysis, board_pack, win_guide
        )
    elif board_pack:
        output = board_pack
        if win_guide:
            output += "\n" + win_guide.render()
    else:
        output = render_markdown(result, assessment)
        if win_guide:
            output += "\n" + win_guide.render()
    if args.ics:
        events = events_for_qualification(result)
        Path(args.ics).write_text(render_ics(events), encoding="utf-8", newline="")
        print(f"Wrote {args.ics} ({len(events)} deadline event(s))", file=sys.stderr)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
