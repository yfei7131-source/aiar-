#!/usr/bin/env python3
"""
ZYD HALO — Backward-Compatible Hardened Entrypoint (`apply_halo_v2_patch.py`).

EDA-03 Phase A Remediation:
  1. Fixes CLI parameter mismatch noted in R3 review: `apply` now accepts BOTH `--target` and `--pcb`
     interchangeably, and `--out` is optional when `--dry-run` is passed.
  2. Delegates all `export` and `apply` operations directly to the hardened atomic engine
     (`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py`), enforcing unconditional target PCB SHA-256,
     sidecar/schematic/library/process manifest verification, mandatory `--schematic-parity`, controlled
     KiCad 9 `ZONE_FILLER` pre/post SHA logging, and 7-gate zero-regression atomic rollback.

Usage:
  python3 apply_halo_v2_patch.py export --base BASE.kicad_pcb --after AFTER.kicad_pcb --out PATCH.json
  python3 apply_halo_v2_patch.py apply  --pcb BASE.kicad_pcb --patch PATCH.json --dry-run
  python3 apply_halo_v2_patch.py apply  --target BASE.kicad_pcb --patch PATCH.json --out OUT.kicad_pcb
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional, Set

EDA03_TOOLS = Path(__file__).resolve().parents[2] / "EDA-03" / "tools"
if str(EDA03_TOOLS) not in sys.path:
    sys.path.insert(0, str(EDA03_TOOLS))

from halo_patch_engine_v3 import (  # noqa: E402
    apply_patch_v3,
    export_patch_v3,
    main,
)


def export_patch_v2(base_pcb: Path, after_pcb: Path, out_patch: Path, patch_name: str = "halo_v3_patch") -> Dict[str, Any]:
    return export_patch_v3(base_pcb, after_pcb, out_patch, patch_name)


def apply_patch_v2(
    target_pcb: Path,
    patch_path: Path,
    output_pcb: Optional[Path] = None,
    nets_filter: Optional[Set[str]] = None,
    dry_run: bool = False,
    explicit_lib_root: Optional[Path] = None,
) -> Dict[str, Any]:
    return apply_patch_v3(target_pcb, patch_path, output_pcb, nets_filter, dry_run, explicit_lib_root)


if __name__ == "__main__":
    raise SystemExit(main())
