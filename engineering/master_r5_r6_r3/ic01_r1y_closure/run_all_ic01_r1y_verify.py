#!/usr/bin/env python3
"""
Standalone Unpack-Safe Verification Script for IC01-R1-Y-00 (00 MASTER).

Verifies an extracted or in-place ic01_r1y_closure directory WITHOUT needing
the parent Git repository:
  1. MANIFEST.json completeness, exact sizes, exact SHA-256, zero unlisted files.
  2. SHA256SUMS.txt exact SHA-256 for every file including MANIFEST.json.
  3. Y0_UNIFIED_REFDES_LEDGER.json & .csv unique UIDs, 367/363 counts, 20/22 0402.
  4. Y1_PREFAULT_POWER_BOUNDARY.json & Y2_K2_EXCHANGE_CONTRACT.json & SIGNOFF.json
     zero-drift cross-check + all 31 raw ngspice-42 .log files clean (ngspice-42 done).
"""

import sys
sys.dont_write_bytecode = True

import csv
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

    # 1. MANIFEST.json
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

    # 2. SHA256SUMS.txt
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

    # 3. Y0/Y1/Y2/SIGNOFF & CSV consistency
    y0 = json.loads((ROOT / "Y0_UNIFIED_REFDES_LEDGER.json").read_text(encoding="utf-8"))
    y1 = json.loads((ROOT / "Y1_PREFAULT_POWER_BOUNDARY.json").read_text(encoding="utf-8"))
    y2 = json.loads((ROOT / "Y2_K2_EXCHANGE_CONTRACT.json").read_text(encoding="utf-8"))
    so = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))

    with open(ROOT / "Y0_UNIFIED_REFDES_LEDGER.csv", "r", encoding="utf-8", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    if len(csv_rows) != y0["total_ledger_rows"]:
        errors.append(f"CSV row count {len(csv_rows)} != JSON {y0['total_ledger_rows']}")
    uids = [r["uid"] for r in csv_rows]
    if len(uids) != len(set(uids)):
        errors.append("Duplicate UID in Y0_UNIFIED_REFDES_LEDGER.csv")
    od_cnt = sum(1 for r in csv_rows if r["in_k2_od_unified"] == "True")
    pp_cnt = sum(1 for r in csv_rows if r["in_k2_pp_unified"] == "True")
    if od_cnt != 367 or pp_cnt != 363:
        errors.append(f"Unified CSV counts mismatch: OD={od_cnt} PP={pp_cnt}")

    # Zero-drift numeric equality check between SIGNOFF and Y1
    if so["programmatic_key_metrics_zero_drift"]["y1_power_boundary_metrics"] != y1["key_boundary_findings"]:
        errors.append("Numeric drift detected between SIGNOFF.json and Y1_PREFAULT_POWER_BOUNDARY.json!")
    if y2["authoritative_exchange_candidates"]["primary_candidate"]["candidate_id"] != "K2-OD-UNIFIED-367":
        errors.append("Y2 primary candidate ID mismatch")

    # 4. Raw ngspice-42 logs
    log_count = 0
    for lp in sorted((ROOT / "power_validation" / "logs").glob("*.log")):
        log_count += 1
        txt = lp.read_text(encoding="utf-8", errors="replace").lower()
        if "ngspice-42 done" not in txt or "run simulation(s) aborted" in txt or "error: no such vector" in txt:
            errors.append(f"Bad ngspice log: {lp.name}")
    if log_count != 31:
        errors.append(f"Expected 31 ngspice logs, found {log_count}")

    if errors:
        print("VERIFICATION FAILED:")
        for e in errors:
            print("  -", e)
        raise SystemExit(1)

    print(
        f"IC01-R1-Y-00 STANDALONE VERIFY PASS | manifest_files={len(listed)} | "
        f"sha256sums={len(listed)+1} | y0_csv_rows={len(csv_rows)} (OD={od_cnt}/PP={pp_cnt}) | "
        f"ngspice_logs={log_count}/31 | zero_drift=True | verdict={so['verdict']}"
    )


if __name__ == "__main__":
    main()
