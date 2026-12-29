"""W3C WebMCP Page Tool Manifest Linter and DOM Isolation Auditor."""
from .core import (
    WebMCPAuditReport,
    WebMCPFinding,
    WebMCPLintError,
    audit_webmcp_manifest,
    is_origin_allowed,
    validate_origin,
    validate_tool_schema,
)

__version__ = "0.1.0"
__all__ = [
    "WebMCPAuditReport",
    "WebMCPFinding",
    "WebMCPLintError",
    "audit_webmcp_manifest",
    "is_origin_allowed",
    "validate_origin",
    "validate_tool_schema",
]
