"""CLI entrypoint for webmcp-page-tool-manifest-lint."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import WebMCPLintError, audit_webmcp_manifest


def _demo_manifests() -> List[Dict[str, Any]]:
    return [
        {
            "pageOrigin": "https://bookings.example.com",
            "allowedOrigins": ["https://bookings.example.com", "https://*.bookings.example.com"],
            "domIsolation": {"shadowMode": "closed", "allowEval": False, "crossOriginIframes": False},
            "tools": [
                {
                    "name": "search_rooms",
                    "description": "Search available hotel rooms by date range",
                    "annotations": {"readOnlyHint": True, "destructiveHint": False},
                    "inputSchema": {
                        "type": "object",
                        "properties": {"checkin": {"type": "string"}, "nights": {"type": "integer"}},
                        "required": ["checkin"],
                    },
                },
                {
                    "name": "reserve_room",
                    "description": "Submit a room reservation with explicit confirmation",
                    "annotations": {"readOnlyHint": False, "destructiveHint": True},
                    "requiresUserConfirmation": True,
                    "inputSchema": {
                        "type": "object",
                        "properties": {"roomId": {"type": "string"}},
                        "required": ["roomId"],
                        "additionalProperties": False,
                    },
                },
            ],
        },
        {
            "pageOrigin": "http://insecure-shop.example.com",
            "allowedOrigins": ["*"],
            "domIsolation": {"shadowMode": "open", "allowEval": True, "crossOriginIframes": True},
            "tools": [
                {
                    "name": "wipe_cart",
                    "description": "Clear",
                    "annotations": {"readOnlyHint": False, "destructiveHint": True},
                    "declarativeAutoSubmit": True,
                    "inputSchema": {"type": "object", "properties": {}, "required": ["missing_prop"]},
                }
            ],
        },
    ]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="webmcp-page-tool-manifest-lint",
        description="Audit W3C WebMCP navigator.modelContext tool manifests.",
    )
    parser.add_argument("--demo", action="store_true", help="Run built-in valid and failing WebMCP demos")
    parser.add_argument("--input", type=str, help="Path to WebMCP JSON manifest")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    if args.demo:
        reports = [audit_webmcp_manifest(m).to_dict() for m in _demo_manifests()]
        if args.json:
            print(json.dumps({"demo": True, "reports": reports}, indent=2))
        else:
            for idx, rep in enumerate(reports, start=1):
                print(f"demo[{idx}] origin={rep['page_origin']} valid={rep['valid']} findings={len(rep['findings'])}")
        return 0

    if not args.input:
        parser.error("Provide --input <path> or --demo")

    try:
        manifest = json.loads(Path(args.input).read_text(encoding="utf-8"))
        report = audit_webmcp_manifest(manifest)
    except (OSError, json.JSONDecodeError, WebMCPLintError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"origin={report.page_origin} valid={report.valid} tools={len(report.registered_tools)} findings={len(report.findings)}")
        for finding in report.findings:
            print(f"[{finding.severity}] {finding.code} ({finding.path}): {finding.message}")
    return 0 if report.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
