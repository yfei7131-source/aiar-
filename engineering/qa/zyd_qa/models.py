"""Core data models, strict verdict semantics, and schema serialization for ZYD HALO QA-01."""
from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

SCHEMA_VERSION = "2.0.0"
COMPATIBLE_SCHEMA_VERSIONS = ["1.0.0", "2.0.0"]
TOOL_VERSION = "2.0.0"


class Status(str, Enum):
    """Canonical verification verdicts.

    Strict semantics:
      - PASS: Verified by required checks/native tool with zero mandatory failures.
      - FAIL: One or more mandatory assertions failed or native execution errored.
      - NOT_RUN: Check or required native tool was not executed / output absent without execution.
      - BLOCKED: Required tool, input, or external dependency is missing/unusable/timed out.
      - UNKNOWN: Checker cannot natively or mathematically prove the claim (never promoted to PASS).
    """

    PASS = "PASS"
    FAIL = "FAIL"
    NOT_RUN = "NOT_RUN"
    BLOCKED = "BLOCKED"
    UNKNOWN = "UNKNOWN"


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


EXIT_CODES: Dict[Status, int] = {
    Status.PASS: 0,
    Status.FAIL: 1,
    Status.NOT_RUN: 2,
    Status.BLOCKED: 3,
    Status.UNKNOWN: 4,
}


def normalize_status(raw: str) -> Status:
    """Normalize legacy status strings (e.g. 'NOT RUN', 'NOT_RUN_PARTIAL') into canonical Status."""
    if isinstance(raw, Status):
        return raw
    s = str(raw or "").strip().upper().replace(" ", "_").replace("-", "_")
    if s == "PASS":
        return Status.PASS
    if s in ("FAIL", "FAILED", "ERROR"):
        return Status.FAIL
    if s in ("NOT_RUN", "NOT_RUN_PARTIAL", "SKIPPED", "UNRUN"):
        return Status.NOT_RUN
    if s in ("BLOCKED", "TIMEOUT", "TOOL_MISSING", "BLOCKED_NO_TOOL", "UNAVAILABLE"):
        return Status.BLOCKED
    return Status.UNKNOWN


@dataclass
class Finding:
    code: str
    severity: Severity
    category: str
    message: str
    board: Optional[str] = None
    component: Optional[str] = None
    net: Optional[str] = None
    pin: Optional[str] = None
    coord: Optional[Dict[str, float]] = None
    file: Optional[str] = None
    evidence: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "code": self.code,
            "severity": self.severity.value if isinstance(self.severity, Severity) else str(self.severity),
            "category": self.category,
            "message": self.message,
        }
        if self.board is not None:
            out["board"] = self.board
        if self.component is not None:
            out["component"] = self.component
        if self.net is not None:
            out["net"] = self.net
        if self.pin is not None:
            out["pin"] = self.pin
        if self.coord is not None:
            out["coord"] = self.coord
        if self.file is not None:
            out["file"] = self.file
        if self.evidence:
            out["evidence"] = self.evidence
        return out


@dataclass
class CheckResult:
    check_id: str
    name: str
    domain: str
    status: Status
    summary: str
    mandatory: bool = True
    proven_by: str = "static_parser"  # native_tool | static_parser | diff_engine | unproven
    metrics: Dict[str, Any] = field(default_factory=dict)
    findings: List[Finding] = field(default_factory=list)
    unknown_items: List[str] = field(default_factory=list)
    inputs: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "check_id": self.check_id,
            "name": self.name,
            "domain": self.domain,
            "mandatory": self.mandatory,
            "status": self.status.value if isinstance(self.status, Status) else str(self.status),
            "proven_by": self.proven_by,
            "summary": self.summary,
            "metrics": self.metrics,
            "finding_counts": {
                "error": sum(1 for f in self.findings if f.severity == Severity.ERROR),
                "warning": sum(1 for f in self.findings if f.severity == Severity.WARNING),
                "info": sum(1 for f in self.findings if f.severity == Severity.INFO),
            },
            "findings": [f.to_dict() for f in self.findings],
            "unknown_items": list(self.unknown_items),
            "inputs": list(self.inputs),
        }


def rollup_status(checks: List[CheckResult]) -> Status:
    """Compute strict overall verdict across checks.

    Guarantees:
      - Any mandatory FAIL -> overall FAIL.
      - Any mandatory BLOCKED -> overall BLOCKED (unless another mandatory check is FAIL).
      - Any mandatory NOT_RUN -> overall NOT_RUN (unless FAIL/BLOCKED).
      - Any mandatory UNKNOWN -> overall UNKNOWN (unless FAIL/BLOCKED/NOT_RUN).
      - Empty mandatory check list -> UNKNOWN (never rubber-stamp empty run as PASS).
      - Overall PASS requires >= 1 mandatory check and ALL mandatory checks == PASS.
    """
    mandatory = [c for c in checks if c.mandatory]
    if not mandatory:
        return Status.UNKNOWN
    statuses = {c.status for c in mandatory}
    if Status.FAIL in statuses:
        return Status.FAIL
    if Status.BLOCKED in statuses:
        return Status.BLOCKED
    if Status.NOT_RUN in statuses:
        return Status.NOT_RUN
    if Status.UNKNOWN in statuses:
        return Status.UNKNOWN
    if statuses == {Status.PASS}:
        return Status.PASS
    return Status.UNKNOWN


@dataclass
class ValidationReport:
    command: str
    checks: List[CheckResult]
    provenance: Dict[str, Any] = field(default_factory=dict)
    tools: Dict[str, Any] = field(default_factory=dict)
    extra_unknown_items: List[str] = field(default_factory=list)
    waits: List[Dict[str, Any]] = field(default_factory=list)
    generated_utc: str = field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    @property
    def overall_status(self) -> Status:
        return rollup_status(self.checks)

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.overall_status]

    def to_dict(self) -> Dict[str, Any]:
        overall = self.overall_status
        all_unknown: List[str] = list(self.extra_unknown_items)
        for c in self.checks:
            for u in c.unknown_items:
                entry = f"[{c.check_id}] {u}"
                if entry not in all_unknown:
                    all_unknown.append(entry)

        counts_by_status = {s.value: 0 for s in Status}
        mandatory_by_status = {s.value: 0 for s in Status}
        total_errors = 0
        total_warnings = 0
        for c in self.checks:
            counts_by_status[c.status.value] = counts_by_status.get(c.status.value, 0) + 1
            if c.mandatory:
                mandatory_by_status[c.status.value] = mandatory_by_status.get(c.status.value, 0) + 1
            total_errors += sum(1 for f in c.findings if f.severity == Severity.ERROR)
            total_warnings += sum(1 for f in c.findings if f.severity == Severity.WARNING)

        return {
            "schema_version": SCHEMA_VERSION,
            "tool_version": TOOL_VERSION,
            "generated_utc": self.generated_utc,
            "command": self.command,
            "overall_status": overall.value,
            "exit_code": EXIT_CODES[overall],
            "provenance": self.provenance,
            "tools": self.tools,
            "summary": {
                "total_checks": len(self.checks),
                "mandatory_checks": sum(1 for c in self.checks if c.mandatory),
                "checks_by_status": counts_by_status,
                "mandatory_by_status": mandatory_by_status,
                "total_error_findings": total_errors,
                "total_warning_findings": total_warnings,
                "unknown_count": len(all_unknown),
                "wait_count": len(self.waits),
            },
            "checks": [c.to_dict() for c in self.checks],
            "unknown_items": all_unknown,
            "waits": list(self.waits),
        }
