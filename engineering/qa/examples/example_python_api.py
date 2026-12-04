#!/usr/bin/env python3
"""Runnable Python API example for Agent 0, Agent 4, and Agent 6."""
from __future__ import annotations

import json
import sys
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parent.parent
if str(QA_ROOT) not in sys.path:
    sys.path.insert(0, str(QA_ROOT))

from zyd_qa import (  # noqa: E402
    ValidationReport,
    check_jlceda_project,
    detect_tools,
)


def main() -> int:
    # 1. Tool discovery (supports native Windows/Linux and Windows->WSL2 bridge)
    tools = {k: v.to_dict() for k, v in detect_tools().items()}

    # 2. Verify an Agent 6 JLCEDA public export payload
    sample_export = QA_ROOT / "examples" / "sample_agent6_jlceda_export.json"
    jlc_result = check_jlceda_project(sample_export)

    report = ValidationReport(
        command="example_python_api",
        checks=[jlc_result],
        tools=tools,
    )
    print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
