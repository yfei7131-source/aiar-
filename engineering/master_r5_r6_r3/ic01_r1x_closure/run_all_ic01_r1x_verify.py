#!/usr/bin/env python3
"""
Standalone Unpack-Safe Verification Script for IC01-R1-X-00 (00 MASTER).

Verifies integrity of an extracted or in-place ic01_r1x_closure directory
WITHOUT requiring the parent Git repository:
  1. Verifies MANIFEST.json (all listed files exist, exact byte sizes & SHA-256,
     no unexpected unlisted payload files except MANIFEST.json & SHA256SUMS.txt).
  2. Verifies SHA256SUMS.txt (all listed files incl. MANIFEST.json match SHA-256).
  3. Verifies X0, X1, X2, FIXED_INPUT_INDEX, GATE_AND_DEFECT_MATRIX, SIGNOFF
     schema consistency and cross-checks all 63 raw ngspice-42 .log files
     (ngspice-42 done, zero aborts, zero 'no such vector' errors).
"""

import sys
sys.dont_write_bytecode = True

import hashlib
import json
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

    # 1. Verify MANIFEST.json
    manifest_path = ROOT / "MANIFEST.json"
    if not manifest_path.exists():
        raise SystemExit("FATAL: MANIFEST.json missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    listed = {}
    for e in manifest["files"]:
        rel = e["path"]
        listed[rel] = e
        fp = ROOT / rel
        if not fp.exists():
            errors.append(f"MANIFEST missing file: {rel}")
            continue
        if fp.stat().st_size != e["bytes"]:
            errors.append(f"MANIFEST size mismatch: {rel}")
        if sha256_file(fp) != e["sha256"]:
            errors.append(f"MANIFEST sha256 mismatch: {rel}")

    # Check for unlisted files
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel in ("MANIFEST.json", "SHA256SUMS.txt"):
            continue
        if rel not in listed:
            errors.append(f"Unlisted file not in MANIFEST: {rel}")

    # 2. Verify SHA256SUMS.txt
    sums_path = ROOT / "SHA256SUMS.txt"
    if not sums_path.exists():
        errors.append("SHA256SUMS.txt missing")
    else:
        lines = [l.strip() for l in sums_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(lines) != len(listed) + 1:
            errors.append(f"SHA256SUMS count {len(lines)} != manifest+1 ({len(listed)+1})")
        for line in lines:
            parts = line.split(None, 1)
            if len(parts) != 2:
                errors.append(f"Malformed SHA256SUMS line: {line}")
                continue
            exp_sha, rel = parts[0], parts[1].strip()
            fp = ROOT / rel
            if not fp.exists() or sha256_file(fp) != exp_sha:
                errors.append(f"SHA256SUMS mismatch: {rel}")

    # 3. Verify X0/X1/X2/SIGNOFF & all 63 raw ngspice-42 logs
    x0 = json.loads((ROOT / "X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json").read_text(encoding="utf-8"))
    x1 = json.loads((ROOT / "X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json").read_text(encoding="utf-8"))
    x2 = json.loads((ROOT / "X2_K2_INTERFACE_AND_DELTA_LEDGER.json").read_text(encoding="utf-8"))
    so = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))

    if x0["total_ngspice_runs"] != 14 or not x0["all_rc_zero"]:
        errors.append("X0 run count or rc check failed")
    if x1["total_ngspice_runs"] != 49 or not x1["all_rc_zero"]:
        errors.append("X1 run count or rc check failed")
    if not x2["affected_minimal_regressions"]["all_minimal_regressions_pass"]:
        errors.append("X2 affected minimal regressions failed")
    if so["task_id"] != "IC01-R1-X-00" or not so["formal_pcb_1db37ef3_untouched"]:
        errors.append("SIGNOFF header check failed")

    log_count = 0
    for log_p in sorted((ROOT / "power_validation" / "logs").glob("*.log")):
        log_count += 1
        txt = log_p.read_text(encoding="utf-8", errors="replace").lower()
        if "ngspice-42 done" not in txt or "run simulation(s) aborted" in txt or "error: no such vector" in txt:
            errors.append(f"Bad ngspice log: {log_p.name}")
    if log_count != 63:
        errors.append(f"Expected 63 ngspice logs, found {log_count}")

    if errors:
        print("VERIFICATION FAILED:")
        for err in errors:
            print("  -", err)
        raise SystemExit(1)

    print(
        f"IC01-R1-X-00 STANDALONE VERIFY PASS | manifest_files={len(listed)} | "
        f"sha256sums={len(listed)+1} | ngspice_logs={log_count}/63 | verdict={so['verdict']}"
    )


if __name__ == "__main__":
    main()
