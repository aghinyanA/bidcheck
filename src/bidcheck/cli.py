from __future__ import annotations

import argparse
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
from .ted import TedError, parse_ted_notice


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
        "(.json/.xml). Or the word 'demo' for the zero-setup fictional "
        "demo, or 'mcp' to run the MCP server on stdio.",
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
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("-o", "--output", help="Write to this file instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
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
    try:
        if args.awards:
            awards_analysis = analyse_awards(load_awards(args.awards), result.buyer)
        if args.profile:
            assessment = assess(result, load_profile(args.profile), awards_analysis)
    except (ProfileError, AwardsError) as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 2

    board_pack = (
        render_board_pack(result, assessment, awards_analysis)
        if args.board_pack
        else None
    )
    if args.format == "json":
        output = render_json(result, assessment, awards_analysis, board_pack)
    elif board_pack:
        output = board_pack
    else:
        output = render_markdown(result, assessment)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
