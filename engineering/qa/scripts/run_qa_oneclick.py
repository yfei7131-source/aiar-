#!/usr/bin/env python3
"""Zero-install one-click validation wrapper for ZYD HALO QA-01."""
from __future__ import annotations

import sys
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parent.parent
if str(QA_ROOT) not in sys.path:
    sys.path.insert(0, str(QA_ROOT))

from zyd_qa.cli import main  # noqa: E402


if __name__ == "__main__":
    argv = sys.argv[1:]
    if not argv or argv[0].startswith("-"):
        argv = ["validate"] + argv
    sys.exit(main(argv))
