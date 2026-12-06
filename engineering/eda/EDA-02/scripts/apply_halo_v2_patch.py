#!/usr/bin/env python3
"""
ZYD HALO — Backward-Compatible Hardened Entrypoint (`apply_halo_v2_patch.py`, routed to `halo_patch_engine_v3.py` v3.2.0).

IC01-R1-C Security Lockdown (Zero Alternative-CLI Bypass):
  - Delegates 100% of `export`, `apply`, `verify`, and `freeze-manifest` calls directly to
    `engineering/eda/EDA-03/tools/halo_patch_engine_v3.py` (`v3.2.0`).
  - Enforces Ed25519 trust root verification, signed `--target-manifest`, signed `--auth-manifest`,
    signed `--trusted-baseline`, and anti-replay protection. No bypass flags exist.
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
    replay_ledger_path: Optional[Path] = None,
    isolated_test_mode: bool = False,
    isolated_test_trust_root: Optional[Path] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Delegates unconditionally to v3.2.4 apply_patch_v3."""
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
        replay_ledger_path=replay_ledger_path,
        isolated_test_mode=isolated_test_mode,
        isolated_test_trust_root=isolated_test_trust_root,
        platform_admission_path=platform_admission_path,
        formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root,
        replay_checkpoint_path=replay_checkpoint_path,
    )


if __name__ == "__main__":
    raise SystemExit(main())
