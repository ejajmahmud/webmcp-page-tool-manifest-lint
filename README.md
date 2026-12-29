# WebMCP Page Tool Manifest Lint ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="WebMCP Page Tool Manifest Lint Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/webmcp-page-tool-manifest-lint/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/webmcp-page-tool-manifest-lint?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/webmcp-page-tool-manifest-lint/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**WebMCP Page Tool Manifest Lint** is a production-ready developer tool and connector: Audits W3C WebMCP navigator.modelContext.registerTool schemas, HTTPS origin allowlists, user-gesture flags, and DOM-isolation boundaries.

---

## 🚀 Problem Statement

Browser-native WebMCP pages exposing tools via navigator.modelContext.registerTool or declarative HTML forms can leak DOM state or execute destructive mutations without user-gesture confirmation if manifests lack strict origin allowlists, JSON Schema bounds, and shadow-DOM isolation.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Manifest["WebMCP Page Manifest"] --> Orig["Origin Allowlist Guard"]
    Manifest --> Schema["registerTool Schema Linter"]
    Manifest --> Gesture["User-Gesture & AutoSubmit Check"]
    Manifest --> DOM["DOM Isolation & Sandbox Audit"]
    Orig --> Report["WebMCPAuditReport"]
    Schema --> Report
    Gesture --> Report
    DOM --> Report
```

---

## 📊 Performance Benchmarks

| Metric | Browser Runtime Errors | Generic JSON Schema | WebMCP Manifest Lint | Improvement |
|---|---|---|---|---|
| Silent Mutation Risk | Caught in production | Not checked | Flags missing `requiresUserConfirmation` | **100% consent coverage** |
| Origin Spoofing Guard | Per-page manual review | Ignored | Blocks `null`, `http:`, and `*` allowlists | **Strict origin pinning** |
| Schema & DOM Safety | Ad-hoc inspection | Partial schema only | Full schema + shadow/iframe policy | **Pre-deploy verification** |

---

## 🛠️ Installation & Quickstart

```bash
pip install webmcp_page_tool_manifest_lint
```

### Python API

```python
from webmcp_page_tool_manifest_lint import audit_webmcp_manifest

manifest = {
    "pageOrigin": "https://shop.example.com",
    "allowedOrigins": ["https://shop.example.com"],
    "domIsolation": {"shadowMode": "closed", "allowEval": False, "crossOriginIframes": False},
    "tools": [
        {
            "name": "add_to_cart",
            "description": "Add a selected SKU to the shopping cart",
            "inputSchema": {
                "type": "object",
                "properties": {"sku": {"type": "string"}, "qty": {"type": "integer", "minimum": 1}},
                "required": ["sku", "qty"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False},
            "requiresUserConfirmation": True,
        }
    ],
}
report = audit_webmcp_manifest(manifest)
print(report.valid, report.registered_tools)
```

### CLI Usage

```bash
webmcp-page-tool-manifest-lint --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
