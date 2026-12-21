"""Minimal PDF text extraction using only the standard library.

Handles the common case of text drawn with Tj/TJ operators in plain or
FlateDecode-compressed content streams. It is deliberately small: scanned
or encrypted PDFs need a real OCR/parser pipeline and will raise here.
"""

from __future__ import annotations

import re
import zlib
from pathlib import Path


class PdfError(RuntimeError):
    pass


def _unescape(raw: bytes) -> str:
    out = bytearray()
    i = 0
    while i < len(raw):
        byte = raw[i]
        if byte == 0x5C and i + 1 < len(raw):  # backslash
            nxt = raw[i + 1 : i + 2]
            mapping = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"(": b"(", b")": b")", b"\\": b"\\"}
            if nxt in mapping:
                out += mapping[nxt]
                i += 2
                continue
            if nxt.isdigit():  # up to 3 octal digits
                j = i + 1
                digits = b""
                while j < len(raw) and len(digits) < 3 and raw[j : j + 1].isdigit():
                    digits += raw[j : j + 1]
                    j += 1
                out.append(int(digits, 8) & 0xFF)
                i = j
                continue
            i += 1
            continue
        out.append(byte)
        i += 1
    return out.decode("latin-1", errors="replace")


def _stream_text(stream: bytes) -> list[str]:
    lines: list[str] = []
    # (text) Tj  and  [(a) 10 (b)] TJ
    for match in re.finditer(rb"\((?:\\.|[^\\()])*\)\s*Tj|\[(?:[^\]])*\]\s*TJ", stream, re.S):
        chunk = match.group(0)
        parts = re.findall(rb"\((?:\\.|[^\\()])*\)", chunk, re.S)
        text = "".join(_unescape(part[1:-1]) for part in parts)
        if text.strip():
            lines.append(text.strip())
    return lines


def extract_pdf_text(path: str | Path) -> str:
    data = Path(path).read_bytes()
    if not data.startswith(b"%PDF"):
        raise PdfError(f"{path} is not a PDF file")
    lines: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        raw = match.group(1).rstrip(b"\r\n")
        try:
            stream = zlib.decompress(raw)
        except zlib.error:
            stream = raw
        lines.extend(_stream_text(stream))
    text = "\n".join(lines).strip()
    if not text:
        raise PdfError(
            "No extractable text found. The PDF may be scanned or encrypted; "
            "run OCR first or supply a text/markdown version."
        )
    return text
