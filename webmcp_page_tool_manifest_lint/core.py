"""Core linter for W3C WebMCP navigator.modelContext tool registrations."""
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse


TOOL_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{1,63}$")
LOCALHOST_HOSTS: Set[str] = {"localhost", "127.0.0.1", "::1"}
VALID_JSON_TYPES: Set[str] = {"object", "array", "string", "number", "integer", "boolean", "null"}


class WebMCPLintError(ValueError):
    """Raised when a WebMCP manifest cannot be parsed as a JSON object."""


@dataclass(frozen=True)
class WebMCPFinding:
    """Single finding emitted during WebMCP manifest linting."""

    code: str
    severity: str
    path: str
    message: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "code": self.code,
            "severity": self.severity,
            "path": self.path,
            "message": self.message,
        }


@dataclass
class WebMCPAuditReport:
    """Aggregate report for a WebMCP page manifest."""

    valid: bool
    page_origin: Optional[str]
    registered_tools: List[str] = field(default_factory=list)
    confirmed_tools: List[str] = field(default_factory=list)
    findings: List[WebMCPFinding] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "page_origin": self.page_origin,
            "registered_tools": self.registered_tools,
            "confirmed_tools": self.confirmed_tools,
            "findings": [f.to_dict() for f in self.findings],
        }


def validate_origin(origin: str, allow_wildcard_sub: bool = False) -> Optional[str]:
    """Validate an HTTPS origin (or loopback HTTP), returning normalized origin or None."""
    if not isinstance(origin, str):
        return None
    raw = origin.strip()
    if not raw or raw in {"*", "null"}:
        return None
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment or parsed.username or parsed.password:
        return None
    if not host:
        return None
    if host.startswith("*."):
        if not allow_wildcard_sub or host.count("*") > 1 or len(host) < 4:
            return None
    elif "*" in host:
        return None
    if scheme == "https":
        pass
    elif scheme == "http" and host in LOCALHOST_HOSTS:
        pass
    else:
        return None

    port = parsed.port
    default_port = 443 if scheme == "https" else 80
    host_part = f"[{host}]" if ":" in host else host
    return f"{scheme}://{host_part}" if (port is None or port == default_port) else f"{scheme}://{host_part}:{port}"


def is_origin_allowed(page_origin: str, allowlist: List[str]) -> bool:
    """Check whether normalized page_origin matches at least one allowlist entry."""
    norm_page = validate_origin(page_origin, allow_wildcard_sub=False)
    if not norm_page:
        return False
    p_parsed = urlparse(norm_page)
    p_host = p_parsed.hostname or ""
    p_port = p_parsed.port or (443 if p_parsed.scheme == "https" else 80)

    for entry in allowlist:
        norm_entry = validate_origin(entry, allow_wildcard_sub=True)
        if not norm_entry:
            continue
        e_parsed = urlparse(norm_entry)
        e_host = e_parsed.hostname or ""
        e_port = e_parsed.port or (443 if e_parsed.scheme == "https" else 80)
        if e_parsed.scheme != p_parsed.scheme or e_port != p_port:
            continue
        if e_host == p_host:
            return True
        if e_host.startswith("*."):
            suffix = e_host[1:]  # '.example.com'
            if p_host.endswith(suffix) and len(p_host) > len(suffix):
                return True
    return False


def validate_tool_schema(schema: Any, path: str, require_closed: bool = False) -> List[WebMCPFinding]:
    """Validate an inputSchema object for a WebMCP tool."""
    findings: List[WebMCPFinding] = []
    if not isinstance(schema, dict):
        findings.append(WebMCPFinding("INVALID_INPUT_SCHEMA", "ERROR", path, "inputSchema must be a JSON Schema object."))
        return findings

    schema_type = schema.get("type")
    if schema_type != "object":
        findings.append(
            WebMCPFinding(
                "SCHEMA_ROOT_NOT_OBJECT",
                "ERROR",
                f"{path}.type",
                f"WebMCP tool inputSchema root type must be 'object', got {schema_type!r}.",
            )
        )
        return findings

    props = schema.get("properties", {})
    if not isinstance(props, dict):
        findings.append(WebMCPFinding("INVALID_SCHEMA_PROPERTIES", "ERROR", f"{path}.properties", "properties must be an object."))
        props = {}

    for prop_name, prop_def in props.items():
        if not isinstance(prop_def, dict):
            findings.append(
                WebMCPFinding(
                    "INVALID_PROPERTY_SCHEMA",
                    "ERROR",
                    f"{path}.properties.{prop_name}",
                    "Property schema must be an object.",
                )
            )
            continue
        p_type = prop_def.get("type")
        if p_type is not None and p_type not in VALID_JSON_TYPES:
            findings.append(
                WebMCPFinding(
                    "UNKNOWN_PROPERTY_TYPE",
                    "ERROR",
                    f"{path}.properties.{prop_name}.type",
                    f"Unknown JSON Schema type {p_type!r}.",
                )
            )

    required = schema.get("required", [])
    if not isinstance(required, list):
        findings.append(WebMCPFinding("INVALID_REQUIRED_LIST", "ERROR", f"{path}.required", "required must be a list of strings."))
    else:
        for req_name in required:
            if not isinstance(req_name, str) or req_name not in props:
                findings.append(
                    WebMCPFinding(
                        "REQUIRED_PROPERTY_UNDEFINED",
                        "ERROR",
                        f"{path}.required",
                        f"Required property {req_name!r} is missing from properties.",
                    )
                )

    if require_closed and schema.get("additionalProperties", True) is not False:
        findings.append(
            WebMCPFinding(
                "OPEN_ADDITIONAL_PROPERTIES",
                "ERROR",
                f"{path}.additionalProperties",
                "Mutating or destructive tools must set additionalProperties: false.",
            )
        )
    return findings


def audit_webmcp_manifest(manifest: Dict[str, Any]) -> WebMCPAuditReport:
    """Audit a WebMCP page manifest for origin, schema, gesture, and DOM-isolation compliance."""
    if not isinstance(manifest, dict):
        raise WebMCPLintError("WebMCP manifest must be a JSON object.")

    findings: List[WebMCPFinding] = []
    raw_origin = manifest.get("pageOrigin")
    norm_origin = validate_origin(raw_origin, allow_wildcard_sub=False) if isinstance(raw_origin, str) else None
    if not norm_origin:
        findings.append(
            WebMCPFinding(
                "INVALID_PAGE_ORIGIN",
                "ERROR",
                "$.pageOrigin",
                f"pageOrigin must be a secure HTTPS (or loopback) origin, got {raw_origin!r}.",
            )
        )

    allowlist = manifest.get("allowedOrigins")
    if not isinstance(allowlist, list) or not allowlist:
        findings.append(
            WebMCPFinding(
                "MISSING_ORIGIN_ALLOWLIST",
                "ERROR",
                "$.allowedOrigins",
                "allowedOrigins must be a non-empty list of explicit origins.",
            )
        )
    else:
        for idx, entry in enumerate(allowlist):
            if validate_origin(entry, allow_wildcard_sub=True) is None:
                findings.append(
                    WebMCPFinding(
                        "INSECURE_ALLOWLIST_ENTRY",
                        "ERROR",
                        f"$.allowedOrigins[{idx}]",
                        f"Disallowed origin allowlist pattern: {entry!r}",
                    )
                )
        if norm_origin and not is_origin_allowed(norm_origin, allowlist):
            findings.append(
                WebMCPFinding(
                    "PAGE_ORIGIN_NOT_ALLOWED",
                    "ERROR",
                    "$.pageOrigin",
                    f"pageOrigin {norm_origin!r} is not covered by allowedOrigins.",
                )
            )

    dom_iso = manifest.get("domIsolation")
    if not isinstance(dom_iso, dict):
        findings.append(
            WebMCPFinding(
                "MISSING_DOM_ISOLATION",
                "ERROR",
                "$.domIsolation",
                "domIsolation policy block is required.",
            )
        )
    else:
        if dom_iso.get("shadowMode") != "closed":
            findings.append(
                WebMCPFinding(
                    "WEAK_SHADOW_DOM_MODE",
                    "ERROR",
                    "$.domIsolation.shadowMode",
                    "domIsolation.shadowMode must be 'closed' to isolate agent widget state.",
                )
            )
        if dom_iso.get("allowEval", False) is not False:
            findings.append(
                WebMCPFinding(
                    "EVAL_ENABLED",
                    "ERROR",
                    "$.domIsolation.allowEval",
                    "domIsolation.allowEval must be false.",
                )
            )
        if dom_iso.get("crossOriginIframes", False) is not False:
            findings.append(
                WebMCPFinding(
                    "CROSS_ORIGIN_IFRAME_EXPOSED",
                    "ERROR",
                    "$.domIsolation.crossOriginIframes",
                    "Cross-origin iframe access must be disabled for WebMCP tool handlers.",
                )
            )

    tools = manifest.get("tools")
    registered: List[str] = []
    confirmed: List[str] = []
    seen_names: Set[str] = set()
    if not isinstance(tools, list) or not tools:
        findings.append(WebMCPFinding("MISSING_TOOLS", "ERROR", "$.tools", "Manifest must register at least one tool."))
        tools = []

    for idx, tool in enumerate(tools):
        t_path = f"$.tools[{idx}]"
        if not isinstance(tool, dict):
            findings.append(WebMCPFinding("INVALID_TOOL_ENTRY", "ERROR", t_path, "Tool entry must be an object."))
            continue
        name = tool.get("name")
        if not isinstance(name, str) or not TOOL_NAME_RE.match(name):
            findings.append(WebMCPFinding("INVALID_TOOL_NAME", "ERROR", f"{t_path}.name", f"Invalid WebMCP tool name: {name!r}"))
        else:
            if name in seen_names:
                findings.append(WebMCPFinding("DUPLICATE_TOOL_NAME", "ERROR", f"{t_path}.name", f"Duplicate tool name {name!r}."))
            seen_names.add(name)
            registered.append(name)

        desc = tool.get("description")
        if not isinstance(desc, str) or len(desc.strip()) < 8:
            findings.append(
                WebMCPFinding("WEAK_TOOL_DESCRIPTION", "WARNING", f"{t_path}.description", "Tool description should be >= 8 chars.")
            )

        annotations = tool.get("annotations") if isinstance(tool.get("annotations"), dict) else {}
        read_only = bool(annotations.get("readOnlyHint", False))
        destructive = bool(annotations.get("destructiveHint", False))
        has_confirmation = bool(tool.get("requiresUserConfirmation") or tool.get("userGestureRequired"))
        if has_confirmation and isinstance(name, str):
            confirmed.append(name)

        if (destructive or not read_only) and not has_confirmation:
            findings.append(
                WebMCPFinding(
                    "MISSING_USER_GESTURE_CONFIRMATION",
                    "ERROR",
                    t_path,
                    f"Mutating tool {name!r} must require user gesture or confirmation.",
                )
            )

        if tool.get("declarativeAutoSubmit", False) is True and not has_confirmation:
            findings.append(
                WebMCPFinding(
                    "UNSAFE_TOOL_AUTOSUBMIT",
                    "ERROR",
                    f"{t_path}.declarativeAutoSubmit",
                    "Declarative toolautosubmit cannot bypass user confirmation.",
                )
            )

        findings.extend(validate_tool_schema(tool.get("inputSchema"), f"{t_path}.inputSchema", require_closed=not read_only))

    has_error = any(f.severity == "ERROR" for f in findings)
    return WebMCPAuditReport(
        valid=not has_error,
        page_origin=norm_origin,
        registered_tools=registered,
        confirmed_tools=confirmed,
        findings=findings,
    )
