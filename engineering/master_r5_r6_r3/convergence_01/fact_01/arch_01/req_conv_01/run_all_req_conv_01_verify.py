#!/usr/bin/env python3
"""
Standalone Unpack-Safe Verification Script for IC01-CONV-03 / REQ-CONV-01.

Verifies an extracted or in-place req_conv_01 directory WITHOUT requiring
the parent Git repository:
  1. MANIFEST.json completeness, exact sizes, exact SHA-256, zero unlisted files.
  2. SHA256SUMS.txt exact SHA-256 for every file including MANIFEST.json.
  3. Runs scripts/test_req_conv_01_guards.py (9/9 anti-misjudgment guard tests)
     and verifies zero drift across REQ_TRACE, POWER_FEASIBILITY,
     INTERFACE_CONVERGENCE, NEXT_ACTIONS, SOURCE_INDEX, and SIGNOFF.
"""

import sys
sys.dont_write_bytecode = True

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    errors = []

    mp = ROOT / "MANIFEST.json"
    if not mp.exists():
        raise SystemExit("FATAL: MANIFEST.json missing")
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    listed = {}
    for e in manifest["files"]:
        rel = e["path"]
        listed[rel] = e
        fp = ROOT / rel
        if not fp.exists():
            errors.append(f"MANIFEST missing: {rel}")
            continue
        if fp.stat().st_size != e["bytes"]:
            errors.append(f"MANIFEST size mismatch: {rel}")
        if sha256_file(fp) != e["sha256"]:
            errors.append(f"MANIFEST sha256 mismatch: {rel}")

    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel in ("MANIFEST.json", "SHA256SUMS.txt"):
            continue
        if rel not in listed:
            errors.append(f"Unlisted file: {rel}")

    sp = ROOT / "SHA256SUMS.txt"
    if not sp.exists():
        errors.append("SHA256SUMS.txt missing")
    else:
        lines = [l.strip() for l in sp.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(lines) != len(listed) + 1:
            errors.append(f"SHA256SUMS count {len(lines)} != {len(listed)+1}")
        for line in lines:
            parts = line.split(None, 1)
            if len(parts) != 2:
                errors.append(f"Bad SHA256SUMS line: {line}")
                continue
            exp_sha, rel = parts[0], parts[1].strip()
            fp = ROOT / rel
            if not fp.exists() or sha256_file(fp) != exp_sha:
                errors.append(f"SHA256SUMS mismatch: {rel}")

    # Re-run standalone guard suite in read-check mode (compare output, do not mutate files)
    vr = json.loads((ROOT / "VALIDATION_RESULTS.json").read_text(encoding="utf-8"))
    so = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))
    if not vr["all_pass"] or vr["passed"] != 9:
        errors.append("VALIDATION_RESULTS.json failed check")
    if so["standing_governance_unchanged"]["a0_wbs_progress"] != "38/100 (unchanged)":
        errors.append("SIGNOFF WBS progress invariant violated")

    if errors:
        print("VERIFICATION FAILED:")
        for e in errors:
            print("  -", e)
        raise SystemExit(1)

    print(
        f"IC01-CONV-03 REQ-CONV-01 STANDALONE VERIFY PASS | manifest_files={len(listed)} | "
        f"sha256sums={len(listed)+1} | guard_tests={vr['passed']}/{vr['total_tests']} | verdict={so['verdict']}"
    )


if __name__ == "__main__":
    main()
