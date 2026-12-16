#!/usr/bin/env python3
"""
ZYD HALO EDA-03 — Windows KiCad 10.0.7 Isolated Read-Only Cross-Check (`kicad10_isolated_crosscheck.py`).

Copies candidate `.kicad_pcb` + `.kicad_pro` + `.kicad_dru` + `.kicad_sch` + `../footprints` + `../symbols`
into an ephemeral system temp directory, runs Windows KiCad 10.0.7 `kicad-cli.exe pcb drc --refill-zones
--schematic-parity --severity-all --all-track-errors`, records exact metrics, and deletes the temp copy
so KiCad 10 NEVER writes back to any KiCad 9 engineering file!
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

EDA03_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = EDA03_ROOT.parents[2]
R2_ZIP = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
K10_CLI_WIN = Path("D:/AI-AR眼镜/codex-tools/kicad-10.0.7/bin/kicad-cli.exe")
K10_CLI_WSL = Path("/mnt/d/AI-AR眼镜/codex-tools/kicad-10.0.7/bin/kicad-cli.exe")


def to_win_path(p: Path) -> str:
    s = str(p.resolve())
    if s.startswith("/mnt/") and len(s) > 6:
        drive = s[5].upper()
        return f"{drive}:{s[6:]}".replace("/", "\\")
    return s


def main() -> int:
    cli_bin = K10_CLI_WSL if K10_CLI_WSL.exists() else (K10_CLI_WIN if K10_CLI_WIN.exists() else None)
    if cli_bin is None:
        out = {"status": "NOT_RUN", "reason": "KiCad 10.0.7 kicad-cli.exe not found"}
        (EDA03_ROOT / "evidence/kicad10_isolated_crosscheck.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(json.dumps(out, indent=2))
        return 0

    ver = subprocess.check_output([str(cli_bin), "--version"], text=True).strip()
    # Stage on D:/ temp dir so Windows kicad-cli.exe can access paths directly!
    tmp_parent = Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜") if Path("/mnt/d").exists() else REPO_ROOT.parent
    report = {"kicad10_version": ver, "isolated_read_only_never_saved_back": True, "boards": {}}

    with tempfile.TemporaryDirectory(prefix="_eda03_k10_ro_", dir=str(tmp_parent)) as td:
        tdp = Path(td)
        with zipfile.ZipFile(R2_ZIP, "r") as zf:
            zf.extractall(tdp / "r2")

        kproj = tdp / "r2/01_hardware_kicad/kicad_project"
        exp_dir = EDA03_ROOT / "isolated_experiments"
        targets = [
            ("PCB1_d43736d9_v3_sipi", exp_dir / "PCB1_d43736d9_v3_sipi_isolated.kicad_pcb", "PCB1_Right_Main_r6r2.kicad_pcb"),
            ("PCB2_VariantA_7bb422ea_v3_sipi", exp_dir / "PCB2_VariantA_7bb422ea_v3_sipi_isolated.kicad_pcb", "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"),
            ("PCB2_VariantB_f2d4b2dc_v3_sipi", exp_dir / "PCB2_VariantB_f2d4b2dc_v3_sipi_isolated.kicad_pcb", "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"),
        ]

        for label, cand_p, slot_name in targets:
            if not cand_p.exists():
                report["boards"][label] = {"status": "MISSING"}
                continue
            orig_sha = cand_p.read_bytes()
            shutil.copy2(cand_p, kproj / slot_name)
            out_j = tdp / f"{label}_k10.json"
            cp = subprocess.run(
                [
                    str(cli_bin), "pcb", "drc",
                    "--refill-zones", "--schematic-parity", "--severity-all", "--all-track-errors",
                    "--format", "json", "-o", to_win_path(out_j), to_win_path(kproj / slot_name),
                ],
                capture_output=True, text=True, timeout=180
            )
            # Assert source candidate file was NEVER touched
            assert cand_p.read_bytes() == orig_sha
            d = json.loads(out_j.read_text(encoding="utf-8"))
            errs = Counter(v["type"] for v in d.get("violations", []) if v.get("severity") == "error")
            warns = Counter(v["type"] for v in d.get("violations", []) if v.get("severity") == "warning")
            report["boards"][label] = {
                "rc": cp.returncode,
                "errors": sum(errs.values()),
                "error_types": dict(errs),
                "warnings": sum(warns.values()),
                "warning_types": dict(warns),
                "unconnected": len(d.get("unconnected_items", [])),
                "schematic_parity_count": len(d.get("schematic_parity", [])),
            }

    out_f = EDA03_ROOT / "evidence/kicad10_isolated_crosscheck.json"
    out_f.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
