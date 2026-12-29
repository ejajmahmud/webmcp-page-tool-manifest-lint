import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from webmcp_page_tool_manifest_lint import (
    WebMCPLintError,
    audit_webmcp_manifest,
    is_origin_allowed,
    validate_origin,
    validate_tool_schema,
)
from webmcp_page_tool_manifest_lint.cli import main


class TestWebMCPPageToolManifestLint(unittest.TestCase):
    def _valid_manifest(self):
        return {
            "pageOrigin": "https://app.example.com",
            "allowedOrigins": ["https://app.example.com"],
            "domIsolation": {"shadowMode": "closed", "allowEval": False, "crossOriginIframes": False},
            "tools": [
                {
                    "name": "list_items",
                    "description": "List visible catalog items on the page",
                    "annotations": {"readOnlyHint": True, "destructiveHint": False},
                    "inputSchema": {
                        "type": "object",
                        "properties": {"category": {"type": "string"}},
                        "required": ["category"],
                    },
                },
                {
                    "name": "checkout_order",
                    "description": "Submit the finalized order with confirmation",
                    "annotations": {"readOnlyHint": False, "destructiveHint": True},
                    "userGestureRequired": True,
                    "inputSchema": {
                        "type": "object",
                        "properties": {"orderId": {"type": "string"}},
                        "required": ["orderId"],
                        "additionalProperties": False,
                    },
                },
            ],
        }

    def test_valid_manifest_passes(self):
        report = audit_webmcp_manifest(self._valid_manifest())
        self.assertTrue(report.valid)
        self.assertEqual(report.registered_tools, ["list_items", "checkout_order"])
        self.assertEqual(report.confirmed_tools, ["checkout_order"])

    def test_origin_validation_and_wildcard_subdomains(self):
        self.assertEqual(validate_origin("HTTPS://Shop.Example.COM:443/"), "https://shop.example.com")
        self.assertIsNone(validate_origin("*"))
        self.assertIsNone(validate_origin("null"))
        self.assertIsNone(validate_origin("http://public.example.com"))
        self.assertTrue(is_origin_allowed("https://pay.example.com", ["https://*.example.com"]))
        self.assertFalse(is_origin_allowed("https://example.com", ["https://*.example.com"]))

    def test_missing_confirmation_and_autosubmit_rejected(self):
        m = self._valid_manifest()
        m["tools"][1].pop("userGestureRequired")
        m["tools"][1]["declarativeAutoSubmit"] = True
        m["tools"][1]["inputSchema"].pop("additionalProperties")
        report = audit_webmcp_manifest(m)
        self.assertFalse(report.valid)
        codes = {f.code for f in report.findings}
        self.assertIn("MISSING_USER_GESTURE_CONFIRMATION", codes)
        self.assertIn("UNSAFE_TOOL_AUTOSUBMIT", codes)
        self.assertIn("OPEN_ADDITIONAL_PROPERTIES", codes)

    def test_dom_isolation_and_duplicate_tool_names(self):
        m = self._valid_manifest()
        m["domIsolation"] = {"shadowMode": "open", "allowEval": True, "crossOriginIframes": True}
        m["tools"].append(dict(m["tools"][0]))
        report = audit_webmcp_manifest(m)
        codes = {f.code for f in report.findings}
        self.assertIn("WEAK_SHADOW_DOM_MODE", codes)
        self.assertIn("EVAL_ENABLED", codes)
        self.assertIn("CROSS_ORIGIN_IFRAME_EXPOSED", codes)
        self.assertIn("DUPLICATE_TOOL_NAME", codes)

    def test_schema_required_property_validation(self):
        findings = validate_tool_schema(
            {"type": "object", "properties": {"a": {"type": "bogus"}}, "required": ["missing"]},
            "$.inputSchema",
        )
        codes = {f.code for f in findings}
        self.assertIn("UNKNOWN_PROPERTY_TYPE", codes)
        self.assertIn("REQUIRED_PROPERTY_UNDEFINED", codes)

        with self.assertRaises(WebMCPLintError):
            audit_webmcp_manifest(["not-a-dict"])

    def test_cli_demo_and_input(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--demo", "--json"])
        self.assertEqual(rc, 0)
        demo_out = json.loads(buf.getvalue())
        self.assertTrue(demo_out["reports"][0]["valid"])
        self.assertFalse(demo_out["reports"][1]["valid"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "webmcp.json"
            p.write_text(json.dumps(self._valid_manifest()), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                rc2 = main(["--input", str(p), "--json"])
            self.assertEqual(rc2, 0)
            self.assertTrue(json.loads(out.getvalue())["valid"])


if __name__ == "__main__":
    unittest.main()
