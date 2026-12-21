import io
import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))

from bidcheck.cli import main
from bidcheck.demo import render_demo, run_demo
from bidcheck.mcp_server import TOOLS, call_tool, handle_request, serve
from bidcheck.profile import load_profile
from run_evals import ACCURACY_THRESHOLD, accuracy, run_evals

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 21)


class DemoTests(unittest.TestCase):
    def test_demo_verdict_and_summary(self):
        q, assessment, awards, today = run_demo()
        self.assertEqual(today, TODAY)
        self.assertEqual(assessment.verdict, "QUALIFY")
        self.assertEqual(assessment.total, 74)
        self.assertEqual(awards.repeat_winner_wins, 2)
        text = render_demo()
        self.assertIn("Verdict: QUALIFY (74/100)", text)
        self.assertIn("Board pack summary", text)
        self.assertIn("not a prediction of award", text)

    def test_demo_cli_keyword_and_flag(self):
        for argv in (["demo"], ["--demo"]):
            with self.subTest(argv=argv):
                out = io.StringIO()
                old = sys.stdout
                sys.stdout = out
                try:
                    code = main(argv)
                finally:
                    sys.stdout = old
                self.assertEqual(code, 0)
                self.assertIn("QUALIFY", out.getvalue())


class ProfilePackTests(unittest.TestCase):
    PACKS = ("eo-ir-supplier", "c-uas-supplier", "naval-systems",
             "cyber-security", "facilities-services")

    def test_all_packs_load_and_are_complete(self):
        for name in self.PACKS:
            with self.subTest(pack=name):
                profile = load_profile(ROOT / "profiles" / f"{name}.json")
                self.assertGreaterEqual(len(profile.products), 2)
                for product in profile.products:
                    self.assertGreaterEqual(len(product.keywords), 3)
                self.assertTrue(profile.cpv_codes)
                for code in profile.cpv_codes:
                    self.assertRegex(code, r"^\d{8}$")
                self.assertTrue(profile.countries)
                self.assertTrue(profile.exclusions)


class McpTests(unittest.TestCase):
    def rpc(self, method, params=None, request_id=1):
        return handle_request({"jsonrpc": "2.0", "id": request_id,
                               "method": method, "params": params or {}})

    def test_initialize_and_tools_list(self):
        init = self.rpc("initialize", {"protocolVersion": "2024-11-05"})
        self.assertEqual(init["result"]["serverInfo"]["name"], "bidcheck")
        self.assertEqual(init["result"]["protocolVersion"], "2024-11-05")
        listed = self.rpc("tools/list")
        names = [t["name"] for t in listed["result"]["tools"]]
        self.assertEqual(names, ["qualify_tender", "qualify_ted_notice",
                                 "board_pack"])
        for tool in TOOLS:
            self.assertIn("never submits a bid", tool["description"])
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_notification_gets_no_response(self):
        self.assertIsNone(handle_request(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_unknown_method_is_protocol_error(self):
        response = self.rpc("resources/list")
        self.assertEqual(response["error"]["code"], -32601)

    def test_qualify_tender_with_profile_pack(self):
        result = call_tool("qualify_tender", {
            "path": str(ROOT / "examples/sample_tender.md"),
            "profile_path": str(ROOT / "examples/sample_profile.json"),
            "awards_path": str(ROOT / "examples/sample_awards.json"),
            "today": "2026-12-21",
        })
        self.assertFalse(result["isError"])
        payload = result["structuredContent"]
        self.assertEqual(payload["assessment"]["verdict"], "QUALIFY")
        self.assertEqual(payload["days_to_deadline"], 84)

    def test_qualify_ted_notice_text(self):
        text = (ROOT / "examples/sample_ted_notice.json").read_text()
        result = call_tool("qualify_ted_notice", {
            "text": text,
            "profile_path": str(ROOT / "examples/sample_profile.json"),
            "today": "2026-12-21",
        })
        self.assertFalse(result["isError"])
        self.assertIn("assessment", result["structuredContent"])

    def test_board_pack_tool(self):
        result = call_tool("board_pack", {
            "path": str(ROOT / "examples/sample_tender.md"),
            "profile": {"company": "Example (fictional)",
                        "products": [{"name": "Harbour lighting",
                                      "keywords": ["harbour lighting"]}],
                        "countries": ["NO"]},
            "today": "2026-12-21",
        })
        self.assertFalse(result["isError"])
        self.assertIn("# Bid board pack:", result["content"][0]["text"])

    def test_tool_errors_are_is_error_results(self):
        response = self.rpc("tools/call", {
            "name": "qualify_tender", "arguments": {}})
        self.assertTrue(response["result"]["isError"])
        response = self.rpc("tools/call", {
            "name": "nope", "arguments": {}})
        self.assertTrue(response["result"]["isError"])

    def test_serve_stdio_round_trip(self):
        requests = "\n".join(json.dumps(r) for r in [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        ]) + "\n"
        out = io.StringIO()
        self.assertEqual(serve(io.StringIO(requests), out), 0)
        lines = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual([line["id"] for line in lines], [1, 2])


class EvalTests(unittest.TestCase):
    def test_eval_accuracy_meets_threshold(self):
        results = run_evals()
        self.assertEqual(len(results), 20)
        misses = [r["id"] for r in results if not r["ok"]]
        self.assertGreaterEqual(
            accuracy(results), ACCURACY_THRESHOLD,
            f"eval misses: {misses}")


if __name__ == "__main__":
    unittest.main()
