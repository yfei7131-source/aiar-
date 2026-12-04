#!/usr/bin/env python3
"""Generate MANIFEST.json and SHA256SUMS.txt covering contracts/ and engineering/master_r5_r6_r3/."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MASTER_DIR = REPO_ROOT / "engineering" / "master_r5_r6_r3"
CONTRACTS_DIR = REPO_ROOT / "contracts"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    exclude_names = {"MANIFEST.json", "SHA256SUMS.txt"}
    files = []
    for base in (CONTRACTS_DIR, MASTER_DIR):
        for p in sorted(base.rglob("*")):
            if p.is_file() and p.name not in exclude_names and "__pycache__" not in p.parts:
                files.append(p)

    entries = []
    sha_lines = []
    tot_bytes = 0
    for p in files:
        rel = p.relative_to(REPO_ROOT).as_posix()
        sz = p.stat().st_size
        h = sha256_file(p)
        tot_bytes += sz
        entries.append({"path": rel, "bytes": sz, "sha256": h})
        sha_lines.append(f"{h}  {rel}")

    manifest = {
        "package_id": "ZYD-HALO-INT02-CR01-R5-R6-R3-IC01-00-MASTER",
        "version": "1.1.0-ic01",
        "date": "2026-12-04",
        "branch": "agent/master-r5-r6-r3",
        "base_management_anchor": "81b03afa7c0262f8b7ad2db6edc483978b0614c8",
        "prior_management_anchor": "f5246ac7ec02c99c6141a1f518358347410feaa0",
        "r2_engineering_anchor": "366076e02ee057fcca0ee8e22cde7943366c8b95",
        "governance_status": "NOT FROZEN / NOT FOR FAB",
        "ic01_exit_status": "WAIT_INPUT",
        "snapshot_states": {
            "PRE_SNAP": "PUBLISHED_READONLY_NOT_FOR_FAB",
            "SNAP_0": "NOT_GENERATED / WAIT_01_QA_ADMISSION_JSON",
            "ECO_STAGING_CANDIDATE": "IC01_PRE_SNAP1_CONVERGED_CANDIDATE_NOT_SNAP1",
            "SNAP_1": "BLOCKED / WAIT_01_QA_ADMISSION_AND_02_04_05_IC01_AND_OWNER_D08B",
            "FINAL": "NOT_GENERATED / WAIT_SNAP1_AND_IC01_3_ROUTING_AND_QA_FINAL",
        },
        "total_files": len(entries),
        "total_bytes": tot_bytes,
        "files": entries,
    }
    (MASTER_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (MASTER_DIR / "SHA256SUMS.txt").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")
    print(f"Manifest generated: {len(entries)} files, {tot_bytes/1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
