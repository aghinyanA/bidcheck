import io
import json
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bidcheck.cli import main
from bidcheck.pdf import PdfError, extract_pdf_text

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "sample_tender.md"


def make_pdf(lines: list[str]) -> bytes:
    content = "BT /F1 12 Tf 72 720 Td " + " ".join(
        f"({line}) Tj 0 -16 Td" for line in lines
    ) + " ET"
    stream = zlib.compress(content.encode("latin-1"))
    return (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n"
        b"2 0 obj<</Length " + str(len(stream)).encode() + b"/Filter/FlateDecode>>stream\n"
        + stream + b"\nendstream endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
    )


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_offline_markdown(self):
        code, out, _ = self.run_cli([str(SAMPLE), "--offline"])
        self.assertEqual(code, 0)
        self.assertIn("# Bid qualification:", out)
        self.assertIn("## Go / no-go questions", out)
        self.assertIn("- [ ]", out)

    def test_offline_json(self):
        code, out, _ = self.run_cli([str(SAMPLE), "--offline", "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["reference"], "PNA-2027-014")
        self.assertEqual(data["source_mode"], "offline")

    def test_missing_file(self):
        code, _, err = self.run_cli(["does-not-exist.md", "--offline"])
        self.assertEqual(code, 2)
        self.assertIn("no such file", err)

    def test_grok_without_key_fails_cleanly(self):
        import os
        from unittest.mock import patch

        with patch.dict(os.environ, {}, clear=True):
            code, _, err = self.run_cli([str(SAMPLE), "--grok"])
        self.assertEqual(code, 1)
        self.assertIn("XAI_API_KEY", err)


class PdfTests(unittest.TestCase):
    def test_extracts_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tender.pdf"
            path.write_bytes(make_pdf(["Buyer: Example Council", "Deadline: 2027-01-01"]))
            text = extract_pdf_text(path)
        self.assertIn("Buyer: Example Council", text)
        self.assertIn("Deadline: 2027-01-01", text)

    def test_rejects_non_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tender.pdf"
            path.write_text("not a pdf", encoding="utf-8")
            with self.assertRaises(PdfError):
                extract_pdf_text(path)


if __name__ == "__main__":
    unittest.main()
