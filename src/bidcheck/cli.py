from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .grok import GrokError, extract_with_grok
from .offline import extract_offline
from .pdf import PdfError, extract_pdf_text
from .render import render_json, render_markdown


def read_document(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        return extract_pdf_text(path)
    return path.read_text(encoding="utf-8", errors="replace")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bidcheck",
        description="Turn a tender document into a structured bid/no-bid qualification checklist.",
    )
    parser.add_argument("document", help="Tender document: .md, .txt or .pdf")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Rule-based extraction, no API key needed")
    mode.add_argument("--grok", action="store_true", help="Use the xAI Grok API (needs XAI_API_KEY)")
    parser.add_argument("--model", help="Grok model name (default: $XAI_MODEL or grok-4)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("-o", "--output", help="Write to this file instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    path = Path(args.document)
    if not path.is_file():
        print(f"bidcheck: no such file: {path}", file=sys.stderr)
        return 2
    try:
        text = read_document(path)
    except (OSError, PdfError) as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 2

    use_grok = args.grok or (not args.offline and bool(os.environ.get("XAI_API_KEY")))
    try:
        if use_grok:
            result = extract_with_grok(text, model=args.model)
        else:
            if not args.offline:
                print("bidcheck: XAI_API_KEY not set, using offline demo mode.", file=sys.stderr)
            result = extract_offline(text)
    except GrokError as exc:
        print(f"bidcheck: {exc}", file=sys.stderr)
        return 1

    output = render_json(result) if args.format == "json" else render_markdown(result)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
