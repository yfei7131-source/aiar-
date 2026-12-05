#!/usr/bin/env python3
"""
ZYD HALO — Backward-Compatible Hardened Entrypoint (`apply_halo_v2_patch.py`, routed to `halo_patch_engine_v3.py` v3.1.1).

IC01-R1 Security Lockdown (Zero Alternative-CLI Bypass):
  - Delegates 100% of `export`, `apply`, `verify`, and `freeze-manifest` calls directly to
    `engineering/eda/EDA-03/tools/halo_patch_engine_v3.py` (`v3.1.1`).
  - Enforces unconditional external `--target-manifest` (P0-01) and independent MASTER-approved
    `--auth-manifest` + `--trusted-baseline` for any rip-up (P0-02). No bypass flags exist.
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


def export_patch_v2(
    base_pcb: Path,
    after_pcb: Path,
    out_patch: Path,
    patch_name: str = "halo_v3_patch",
    auth_manifest_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
) -> Dict[str, Any]:
    return export_patch_v3(base_pcb, after_pcb, out_patch, patch_name, auth_manifest_path, explicit_lib_root)


def apply_patch_v2(
    target_pcb: Path,
    patch_path: Path,
    output_pcb: Optional[Path] = None,
    nets_filter: Optional[Set[str]] = None,
    dry_run: bool = False,
    explicit_lib_root: Optional[Path] = None,
    target_manifest_path: Optional[Path] = None,
    auth_manifest_path: Optional[Path] = None,
    trusted_baseline_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Delegates unconditionally to v3.1.1 apply_patch_v3 (rejects if target_manifest_path is missing)."""
    return apply_patch_v3(
        target_pcb=target_pcb,
        patch_path=patch_path,
        output_pcb=output_pcb,
        nets_filter=nets_filter,
        dry_run=dry_run,
        explicit_lib_root=explicit_lib_root,
        target_manifest_path=target_manifest_path,
        auth_manifest_path=auth_manifest_path,
        trusted_baseline_path=trusted_baseline_path,
    )


if __name__ == "__main__":
    raise SystemExit(main())
