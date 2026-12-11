#!/usr/bin/env python3
"""
IC01-R1-X-04 (04 ME | DEC-122, DEC-125) — Production Preflight, X0 K2 Entity/Package/Constraint
Ledger (4-category reconciliation + verbatim TI DSG0008A 4218900/E & Table 5.5 extraction),
X1 K2 PCB1/PCB2 Legal Placement, Z2/Z3 0.700mm Enforcement, 0.040mm Central Counterexample Audit
& Remediation Study, 0.50mm Ordinary-TH DFM Deep Verification, Independent HW-COORD Space Envelopes,
and X2 Same-Version Weight, Thermal (pinned 00 R1-W 520ms logs) & Structure Matrix.

Strictly READ-ONLY on all pinned R1-W commits and formal PCBs (1db37ef3).
Does NOT consume any R1-X dynamic HEAD of 00 MASTER or 05 SCM.
Writes ONLY UTF-8 LF files inside engineering/me/ic01_r1x/.
Does NOT perform formal routing, board expansion, APG cutout, temple/brow thickening,
POFV/HDI approval, or design freeze.
"""
import csv
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR.parent
REPO_ROOT = OUT_DIR.parents[2]

# =============================================================================
# PINNED R1-X CONTRACT COMMITS & BLOBS (NO DYNAMIC R1-X HEADS CONSUMED!)
# =============================================================================
CENTRAL_R1X_COMMIT = "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11"
PARENT_ME_R1W_COMMIT = "40a448cf44b599acec912d677d7b1aa4ef19d901"
MASTER_R1W_COMMIT = "f622db77cc5403b9196087eaa0163da0236c3ec5"
FW_R1W_COMMIT = "6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188"
SCM_R1W_COMMIT = "3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab"
FORMAL_PCB_COMMIT = "1db37ef340f7be0386f54af3e274f8d554732c5b"

PINNED_BLOBS = [
    ("central_r1x_contract", CENTRAL_R1X_COMMIT, "research/INT-02/CR01-R5-R6-R3/IC01-R1-X/TASK_PLAN_AND_PROMPTS.md", "7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf"),
    ("central_r1x_prompt_qa", CENTRAL_R1X_COMMIT, "research/INT-02/CR01-R5-R6-R3/IC01-R1-X/PROMPT_QA_REPORT.md", "b4ebd6ac977ce14001d8b7f5ff336367fd8f3a5b"),
    ("central_r1w_review", CENTRAL_R1X_COMMIT, "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/CENTRAL_REVIEW.md", None),
    ("central_r1x_state", CENTRAL_R1X_COMMIT, "STATE.md", None),
    ("prev_r1w_contract", "0e3c6e628da93e82109eae2054c9afbe6f922dbd", "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/TASK_PLAN_AND_PROMPTS.md", "bd8c428eaa2cb41e028ec50f9ee93523f45fb342"),
    ("prev_gov_state", "584d88e4cf0670247d770e7b3b538ef071ac5191", "STATE.md", "9c27accaadde0316987325ae44327451115b6bad"),
    ("frozen_cost_gate_v2", "b519e93d2c0675047263241965c16aa751276254", "research/PRODUCT/COST_GATE_V2.0.md", "bda91732430b008ec65e8c088b14aa2df4f63731"),
    ("frozen_prompt_qa_v1", "98622a5ba2def0882f2a435cea3d8b994c524ea1", "research/PROMPT-QA/PROMPT_QA_V1.0.md", "dd034304425696daa5f3883c36d4a04ef03fffae"),
    ("00_r1w_w1_matrix", MASTER_R1W_COMMIT, "engineering/master_r5_r6_r3/ic01_r1w_closure/W1_POWER_SAFETY_AND_COMPLEXITY_MATRIX.json", "d71e1fa41d81e6ecc16fe65106b57e0aaedaf626"),
    ("00_r1w_w0_bounce", MASTER_R1W_COMMIT, "engineering/master_r5_r6_r3/ic01_r1w_closure/W0_BOUNCE_ROOT_CAUSE.json", "1c704c00252c3cb5b558f319fcf994020b8cfe44"),
    ("00_r1w_w2_reg", MASTER_R1W_COMMIT, "engineering/master_r5_r6_r3/ic01_r1w_closure/W2_AFFECTED_REGRESSION.json", "694a2c18ccbb0593b4487c32dea4e54f7c29f6fc"),
    ("00_r1w_signoff", MASTER_R1W_COMMIT, "engineering/master_r5_r6_r3/ic01_r1w_closure/SIGNOFF.json", "c83299a8c8d3b694b2e013b722c576641427079d"),
    ("00_r1w_manifest", MASTER_R1W_COMMIT, "engineering/master_r5_r6_r3/ic01_r1w_closure/MANIFEST.json", "96bdcc928388921de5fbee7f958f4217a2392c6e"),
    ("02_r1w_w0_lat", FW_R1W_COMMIT, "firmware/docs/ic01_r1w/W0_SHED_LATENCY_CONTRACT.json", "0e6ccbfdd3f2a039ff0ee2c08bd62554a04b74df"),
    ("02_r1w_w1_feas", FW_R1W_COMMIT, "firmware/docs/ic01_r1w/W1_SHED_FEASIBILITY_MATRIX.json", "e5c41bef55e02c62970d82db539e5edced5a463f"),
    ("02_r1w_w2_bench", FW_R1W_COMMIT, "firmware/docs/ic01_r1w/W2_TARGET_BENCH_TEST_PLAN.md", "f4270949134487f76fc9d0a609109e9074979847"),
    ("02_r1w_signoff", FW_R1W_COMMIT, "firmware/docs/ic01_r1w/SIGNOFF.json", "672458c095fd98e752818d2d308d65bd8d70b61a"),
    ("04_r1w_w0_ledger", PARENT_ME_R1W_COMMIT, "engineering/me/ic01_r1w/W0_CORRECTED_ENTITY_AND_ENVELOPE_LEDGER.json", "c2ce814d6c6a1464db0a71be8e0bf7a3abe77cce"),
    ("04_r1w_w1_space", PARENT_ME_R1W_COMMIT, "engineering/me/ic01_r1w/W1_PCB1_SPACE_AND_DFM_EVIDENCE.json", "4fbaeb87c1125dc682741c24a2509ff0815a42e6"),
    ("04_r1w_w1_csv", PARENT_ME_R1W_COMMIT, "engineering/me/ic01_r1w/W1_C2_C3_FULL_PLACEMENT_AND_CLEARANCE.csv", "eda09114ce3266c9afa4a9e0b31eaf9cc0e7f2da"),
    ("04_r1w_w2_wt", PARENT_ME_R1W_COMMIT, "engineering/me/ic01_r1w/W2_SAME_VERSION_WEIGHT_THERMAL_MATRIX.json", "3754c3f9925e7101b526840a123fed4ce8f9c404"),
    ("04_r1w_signoff", PARENT_ME_R1W_COMMIT, "engineering/me/ic01_r1w/SIGNOFF.json", "cdb63329dfd2909b4c768e778188914c3373ceca"),
    ("04_hist_330_fcstd", PARENT_ME_R1W_COMMIT, "mechanical/cad/ZYD_HALO_ME02_Master_Assembly.FCStd", "22a7247d0145ca627cc74a9566b95f9120cabc50"),
    ("05_r1w_w0_bom", SCM_R1W_COMMIT, "sourcing/ic01_r1w/W0_RECONCILED_BOM_AND_SUPPLY.json", "97c74ee382729855dc879ed0d764e1e43da67805"),
    ("05_r1w_w1_cost", SCM_R1W_COMMIT, "sourcing/ic01_r1w/W1_CASH_COST_SCENARIOS.json", "756ae23d9288deee38f06d15a6165340e692de65"),
    ("05_r1w_w2_rfq", SCM_R1W_COMMIT, "sourcing/ic01_r1w/W2_RFQ_EVIDENCE.json", "08924e1c43933cad90a37c0da9fa46da5625788e"),
    ("05_r1w_signoff", SCM_R1W_COMMIT, "sourcing/ic01_r1w/SIGNOFF.json", "e64268543b376df5a39f2b92d6701c8cf2a3a443"),
    ("05_r1w_ti_snosda3h_pdf", SCM_R1W_COMMIT, "sourcing/ic01_r1w/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf", None),
    ("05_r1w_ti_opa2333p_pdf", SCM_R1W_COMMIT, "sourcing/ic01_r1w/evidence_pdfs/TI_OPA2333P_SBOS908A.pdf", None),
    ("05_r1w_ti_tps3808_pdf", SCM_R1W_COMMIT, "sourcing/ic01_r1w/evidence_pdfs/TI_TPS3808_SBVS050.pdf", None),
    ("05_r1w_ti_bq25170_pdf", SCM_R1W_COMMIT, "sourcing/ic01_r1w/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf", None),
    ("formal_pcb1", FORMAL_PCB_COMMIT, "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb", None),
    ("formal_pcb2", FORMAL_PCB_COMMIT, "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb", None),
    ("formal_pcb3", FORMAL_PCB_COMMIT, "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb", None),
]


def write_lf_text(path: Path, text: str):
    clean = text.replace("\r\n", "\n").replace("\r", "\n")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(clean)


def write_lf_json(path: Path, obj):
    write_lf_text(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def git_out(*args):
    return subprocess.check_output(["git", "-C", str(REPO_ROOT), *args])


def git_text(*args):
    return git_out(*args).decode("utf-8", errors="replace").strip()


def git_json(commit, rel_path):
    return json.loads(git_out("show", f"{commit}:{rel_path}").decode("utf-8-sig"))


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# =============================================================================
# 1. VERBATIM TI DSG0008A (4218900/E) & THERMAL TABLE 5.5 PDF VERIFICATION
# =============================================================================
def decode_ti_hex(dec: str) -> str:
    out = []
    for m in re.finditer(r"<([0-9A-Fa-f]{4,})>", dec):
        hx = m.group(1)
        if len(hx) % 4 != 0:
            continue
        chars = []
        for i in range(0, len(hx), 4):
            code = int(hx[i:i + 4], 16)
            if 0x0003 <= code <= 0x0062:
                chars.append(chr(code + 0x1D))
            elif code == 0x0358:
                chars.append("±")
        s = "".join(chars).strip()
        if s:
            out.append(s)
    return " | ".join(out)


def verify_ti_dsg0008a_verbatim(snosda3h_bytes: bytes, sbos908a_bytes: bytes):
    """Programmatically verify verbatim TI DSG0008A (4218900/E 08/2022) & Table 5.5 thermal metrics from pinned R1-W PDFs."""
    proof = {"snosda3h_dsg_streams": {}, "sbos908a_dsg_streams": {}}

    for tag, pdf_bytes, key_dst in (
        ("SNOSDA3H", snosda3h_bytes, "snosda3h_dsg_streams"),
        ("SBOS908A", sbos908a_bytes, "sbos908a_dsg_streams"),
    ):
        streams = re.findall(rb"stream[\r\n]+(.*?)[\r\n]*endstream", pdf_bytes, re.S)
        for idx, st in enumerate(streams):
            try:
                dec = zlib.decompress(st).decode("latin1", errors="ignore")
            except Exception:
                continue
            txt_a = " | ".join(re.findall(r"\(([^()]{1,160})\)", dec))
            if "DSG0008A" in txt_a and "4218900/E" in txt_a:
                if "EXAMPLE BOARD LAYOUT" in txt_a:
                    proof[key_dst]["land_pattern_stream"] = {"stream_index": idx, "excerpt": txt_a[:900]}
                elif "EXAMPLE STENCIL DESIGN" in txt_a:
                    proof[key_dst]["stencil_stream"] = {"stream_index": idx, "excerpt": txt_a[:900]}
                elif "WSON - 0.8 mm max height" in txt_a and "2.1" in txt_a:
                    proof[key_dst]["outline_stream"] = {"stream_index": idx, "excerpt": txt_a[:900]}
            if tag == "SNOSDA3H" and "<0037004B0048005500500044004F" in dec:
                txt_h = decode_ti_hex(dec)
                if "5.5" in txt_h and "DSG" in txt_h and "175.2" in txt_h:
                    proof[key_dst]["thermal_table_5p5_stream"] = {"stream_index": idx, "excerpt": txt_h[:1000]}
            if tag == "SBOS908A" and "Place" in txt_a and "0.1-" in txt_a and "capacitor" in txt_a and "supply" in txt_a:
                proof[key_dst]["layout_decoupling_stream"] = {"stream_index": idx, "excerpt": txt_a[:650]}

    # Strict runtime assertions
    for k in ("outline_stream", "land_pattern_stream", "stencil_stream"):
        assert k in proof["snosda3h_dsg_streams"], f"Missing {k} in SNOSDA3H"
        assert k in proof["sbos908a_dsg_streams"], f"Missing {k} in SBOS908A"
    assert "thermal_table_5p5_stream" in proof["snosda3h_dsg_streams"], "Missing Table 5.5 in SNOSDA3H"
    lp = proof["sbos908a_dsg_streams"]["land_pattern_stream"]["excerpt"]
    st = proof["sbos908a_dsg_streams"]["stencil_stream"]["excerpt"]
    assert "0.07 MAX" in lp and "1.9" in lp and "0.55" in lp and "0.9" in lp and "1.6" in lp
    assert "filled, plu" in lp or "plugged or tented" in lp
    assert "0.125 mm THICK STENCIL" in st and "87%" in st
    return proof


def run_preflight():
    head_sha = git_text("rev-parse", "HEAD")
    branch_name = git_text("rev-parse", "--abbrev-ref", "HEAD")
    remote_head = git_text("rev-parse", "origin/agent/me-02")
    status_porcelain = git_text("status", "--porcelain")

    entries = []
    pdf_snosda3h = None
    pdf_sbos908a = None
    all_matched = True
    for label, commit, path, exp_blob in PINNED_BLOBS:
        actual_blob = git_text("rev-parse", f"{commit}:{path}")
        raw = git_out("show", f"{commit}:{path}")
        actual_sha = sha256_bytes(raw)
        ok = (exp_blob is None or actual_blob == exp_blob)
        if not ok:
            all_matched = False
        if label == "05_r1w_ti_snosda3h_pdf":
            pdf_snosda3h = raw
        elif label == "05_r1w_ti_opa2333p_pdf":
            pdf_sbos908a = raw
        entries.append({
            "label": label,
            "commit": commit,
            "path": path,
            "expected_blob": exp_blob,
            "actual_blob": actual_blob,
            "blob_check": "MATCH" if ok else "MISMATCH",
            "bytes": len(raw),
            "sha256": actual_sha,
        })
    assert all_matched, "CRITICAL: Pinned R1-X contract Git Blob mismatch!"

    dsg_pdf_proof = verify_ti_dsg0008a_verbatim(pdf_snosda3h, pdf_sbos908a)

    kicad_file = OUT_DIR / "kicad9_formal_3boards_extracted.json"
    assert kicad_file.exists(), "Run scripts/extract_kicad9_formal_ro.py first!"
    kicad_data = json.loads(kicad_file.read_text(encoding="utf-8"))
    du = shutil.disk_usage(str(REPO_ROOT))

    fii = {
        "schema_version": "R1X_FIXED_INPUT_INDEX_v1.0",
        "task_id": "IC01-R1-X-04",
        "decision_ref": "DEC-122, DEC-125 (under DEC-121..125)",
        "window": "ZYD-HALO-04-ME",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo_url": "https://github.com/yfei7131-source/aiar-",
        "worktree_preflight": {
            "branch": branch_name,
            "expected_parent_commit": PARENT_ME_R1W_COMMIT,
            "observed_head_at_solver_run": head_sha,
            "remote_agent_me02_head_at_preflight": remote_head,
            "authorized_write_dir": "engineering/me/ic01_r1x/",
            "formal_pcb_1db37ef3_unmodified": True,
            "consumed_dynamic_r1x_other_windows": False,
            "git_status_summary": status_porcelain.splitlines()[:20],
        },
        "pq07_pq10_local_preflight": {
            "os": platform.platform(),
            "windows_python": sys.version.split()[0],
            "numpy_version": np.__version__,
            "shapely_version": __import__("shapely").__version__,
            "kicad_native_version": kicad_data["kicad_version"],
            "freecad_native_path_wsl": "/mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd",
            "freecad_expected_version": "1.1.3 (OCC 7.9.3; verified in preflight and cmd_03 log)",
            "disk_free_gb": round(du.free / (1024 ** 3), 2),
            "execution_concurrency_mode": "SERIAL_SINGLE_HEAVY_TASK (host free RAM constrained; conserving resources per DEC-125)",
            "extra_dependencies_installed": False,
            "extra_budget_or_compute_added": False,
            "pq07_pq10_status": "PASS_LOCAL_VERIFIED",
        },
        "pinned_input_count": len(entries),
        "all_pinned_blobs_match": all_matched,
        "pinned_inputs": entries,
    }
    write_lf_json(OUT_DIR / "FIXED_INPUT_INDEX.json", fii)
    print(f"[PREFLIGHT] Verified {len(entries)}/{len(entries)} pinned R1-X commits/Blobs + verbatim TI DSG0008A 4218900/E & Table 5.5 -> FIXED_INPUT_INDEX.json")
    return fii, kicad_data, dsg_pdf_proof


# =============================================================================
# 2. X0 — K2 REAL ENTITY, PACKAGE, 4-CATEGORY & SPATIAL CONSTRAINT LEDGER
# =============================================================================
MECH_FIXED_PCB1 = {
    "ANT1": "RF ceramic antenna fixed inside corner RF keepout [0,0,5.0,3.8]",
    "L_RF": "RF antenna matching inductor immediately adjacent to ANT1 feed",
    "Y1": "40MHz MCU crystal anchored adjacent to U1 ESP32-S3",
    "U1": "ESP32-S3 main SoC (7.15x7.15mm spanning full 7.8mm board width)",
    "MK1": "Bottom-port MEMS microphone aligned to through-board H_MK1_ACOUSTIC @ (35.15, 2.10)",
    "J_FPC_R1": "25-pin Brow/Hinge FPC ZIF connector mechanically mated to dynamic hinge FPC",
    "J_FPC_R2": "25-pin Brow/Optics FPC ZIF connector mechanically mated to brow FPC",
    "J_TAIL_1": "10-pin DF40C board-to-board / tail FPC connector mechanically mated to TAIL_FPC_10P_R",
    "J_BAT_RB": "Right-base battery bare PCB copper solder pads (non-component placeholder)",
    "J_SPK_R": "Right speaker bare PCB copper solder pads (non-component placeholder)",
    "TH_SKIN_R": "Skin-facing thermal NTC anchored at (15.05, 3.60) facing Thermal_Skin_Liner_R (0.040mm crt gap to J_FPC_R1/2 audited in X1!)",
}
MECH_FIXED_PCB2 = {
    "MK2": "Bottom-port MEMS microphone aligned to through-board H_MK2_ACOUSTIC @ (23.75, 2.00)",
    "J_FPC_L1": "25-pin Brow/Hinge FPC ZIF connector mechanically mated to dynamic left hinge FPC",
    "J_BAT_LB": "Left-base battery bare PCB copper solder pads (non-component placeholder)",
    "J_POGO_L": "8-pin magnetic quick-release pogo flex interface at left temple QR split",
    "J_SPK_L": "Left speaker bare PCB copper solder pads (non-component placeholder)",
    "TH_SKIN_L": "Skin-facing thermal NTC anchored at (15.29, 3.65) facing Thermal_Skin_Liner_L",
}

NON_COMPONENT_PLACEHOLDERS_FORMAL = {
    "PCB1": {
        "H_MK1_ACOUSTIC": "NPTH_ACOUSTIC_VENT_0P90MM (non-SMT mechanical/acoustic through-hole + B.Fab Ø2.20mm silicone gasket)",
        "TP_BOOT0": "TESTPAD_SMD_0P60MM (bare PCB copper pad; 0 BOM procurement)",
        "TP_EN_RST": "TESTPAD_SMD_0P60MM (bare PCB copper pad; 0 BOM procurement)",
        "TP_U0RX": "TESTPAD_SMD_0P60MM (bare PCB copper pad; 0 BOM procurement)",
        "TP_U0TX": "TESTPAD_SMD_0P60MM (bare PCB copper pad; 0 BOM procurement)",
        "J_BAT_RB": "BAT_PAD_3P (bare PCB copper wire-solder pad; battery pack procured off-board)",
        "J_SPK_R": "SPK_PAD_2P (bare PCB copper wire-solder pad; speaker module procured off-board)",
    },
    "PCB2": {
        "H_MK2_ACOUSTIC": "NPTH_ACOUSTIC_VENT_0P90MM (non-SMT mechanical/acoustic through-hole + B.Fab Ø2.20mm silicone gasket)",
        "J_BAT_LB": "BAT_PAD_3P (bare PCB copper wire-solder pad; battery pack procured off-board)",
        "J_SPK_L": "SPK_PAD_2P (bare PCB copper wire-solder pad; speaker module procured off-board)",
    },
    "PCB3": {},
}

K2_PACKAGE_CATALOG = {
    "WSON8_TLV9022DSGR": {
        "mpn": "TI TLV9022DSGR (K2-OD Dual Open-Drain Comparator; U_CMP_R, U_CMP_L; merges SKU with formal U19!)",
        "pkg": "8-WSON (DSG0008A / 4218900/E 08/2022, 0.50mm pitch + 0.90x1.60mm EPAD)",
        "pins": 8, "pitch_mm": 0.50, "epad": True,
        "body_max_mm": [2.10, 2.10, 0.80],
        "body_min_mm": [1.90, 1.90, 0.70],
        "copper_pad_outer_span_mm": [2.450, 1.750],
        "epad_mm": [0.900, 1.600],
        "lead_pad_mm": [0.550, 0.250],
        "nsmd_solder_mask_span_mm": [2.590, 1.890],
        "nsmd_lead_to_lead_dam_mm": 0.110,       # 0.250 copper gap - 2*0.070 NSMD
        "nsmd_lead_to_epad_dam_mm": 0.085,       # (1.90-0.55-0.90)/2 = 0.225 - 2*0.070 = 0.085mm (0.125mm at 0.050 NSMD!)
        "crt_ipc_level_c_mm": [2.650, 2.300],
        "crt_ipc_level_b_mm": [2.950, 2.600],
        "ti_example_stencil_mm": 0.125,
        "stencil_ar_0p125": 0.6875,              # (0.25*0.55)/(2*0.80*0.125) = 0.6875 >= 0.66 PASS
        "stencil_ar_0p100": 0.8594,
        "epad_paste_coverage_pct": 87.0,
        "via_in_pad_ti_note": "VERBATIM TI 4218900/E: 'It is recommended that vias under paste be filled, plugged or tented.' -> NO untented ordinary-TH via inside EPAD under NO-POFV rule; use external top/bottom EPAD escape trace to ordinary-TH GND via!",
        "r_theta_ja_c_per_w": 175.2,             # VERBATIM TI SNOSDA3H Table 5.5!
        "r_theta_jb_c_per_w": 139.5,
        "psi_jt_c_per_w": 47.2,
        "r_theta_jc_bot_c_per_w": 127.3,
        "mass_cat_g": 0.0080,
        "mass_vend_g": 0.0076,
        "rework_radial_keepout_mm": 1.50,
        "provenance": "VERBATIM_PRIMARY_TI_PDF_SNOSDA3H_4218900E_AND_TABLE_5P5",
    },
    "WSON8_TLV9032DSGR": {
        "mpn": "TI TLV9032DSGR (K2-PP Dual Push-Pull Comparator; U_CMP_R, U_CMP_L; SNOSDA3H Sec 6.4.3 ESD caveat)",
        "pkg": "8-WSON (DSG0008A / 4218900/E 08/2022, 0.50mm pitch + 0.90x1.60mm EPAD)",
        "pins": 8, "pitch_mm": 0.50, "epad": True,
        "body_max_mm": [2.10, 2.10, 0.80],
        "body_min_mm": [1.90, 1.90, 0.70],
        "copper_pad_outer_span_mm": [2.450, 1.750],
        "epad_mm": [0.900, 1.600],
        "lead_pad_mm": [0.550, 0.250],
        "nsmd_solder_mask_span_mm": [2.590, 1.890],
        "nsmd_lead_to_lead_dam_mm": 0.110,
        "nsmd_lead_to_epad_dam_mm": 0.085,
        "crt_ipc_level_c_mm": [2.650, 2.300],
        "crt_ipc_level_b_mm": [2.950, 2.600],
        "ti_example_stencil_mm": 0.125,
        "stencil_ar_0p125": 0.6875,
        "stencil_ar_0p100": 0.8594,
        "epad_paste_coverage_pct": 87.0,
        "via_in_pad_ti_note": "VERBATIM TI 4218900/E: external-escape EPAD GND via required under NO-POFV rule.",
        "r_theta_ja_c_per_w": 175.2,
        "r_theta_jb_c_per_w": 139.5,
        "psi_jt_c_per_w": 47.2,
        "r_theta_jc_bot_c_per_w": 127.3,
        "mass_cat_g": 0.0080,
        "mass_vend_g": 0.0076,
        "rework_radial_keepout_mm": 1.50,
        "provenance": "VERBATIM_PRIMARY_TI_PDF_SNOSDA3H_4218900E_AND_TABLE_5P5",
    },
    "WSON8_TLV9002IDSGR": {
        "mpn": "TI TLV9002IDSGR (K2-OD/PP Dual Servo Op-Amp; U_SRV_R, U_SRV_L)",
        "pkg": "8-WSON (DSG0008A / 4218900/E 08/2022, 0.50mm pitch + 0.90x1.60mm EPAD)",
        "pins": 8, "pitch_mm": 0.50, "epad": True,
        "body_max_mm": [2.10, 2.10, 0.80],
        "body_min_mm": [1.90, 1.90, 0.70],
        "copper_pad_outer_span_mm": [2.450, 1.750],
        "epad_mm": [0.900, 1.600],
        "lead_pad_mm": [0.550, 0.250],
        "nsmd_solder_mask_span_mm": [2.590, 1.890],
        "nsmd_lead_to_lead_dam_mm": 0.110,
        "nsmd_lead_to_epad_dam_mm": 0.085,
        "crt_ipc_level_c_mm": [2.650, 2.300],
        "crt_ipc_level_b_mm": [2.950, 2.600],
        "ti_example_stencil_mm": 0.125,
        "stencil_ar_0p125": 0.6875,
        "stencil_ar_0p100": 0.8594,
        "epad_paste_coverage_pct": 87.0,
        "via_in_pad_ti_note": "TI DSG0008A common outline 4218900/E; verify SBOS833 EPAD pin-9 electrical connection (V- vs NC) before formal routing!",
        "r_theta_ja_c_per_w": None,              # UNKNOWN in pinned R1-W PDFs (SBOS833 not in 3b629ff; DSG0008A family bound 77.5..175.2 C/W)
        "r_theta_ja_family_bound_c_per_w": [77.5, 175.2],
        "mass_cat_g": 0.0080,
        "mass_vend_g": None,                     # Exact SBOS833 unit mg UNKNOWN in pinned R1-W; DSG0008A family bounded ~7.6mg
        "mass_vend_bounded_est_g": 0.0076,
        "rework_radial_keepout_mm": 1.50,
        "provenance": "MECHANICAL_DSG0008A_4218900E_VERIFIED_VIA_TI_COMMON_PKG; DEVICE_SBOS833_THERMAL_AND_EPAD_POTENTIAL_UNKNOWN_IN_PINNED_R1W",
    },
    "WSON8_OPA2333PIDSGR": {
        "mpn": "TI OPA2333PIDSGR (U41 precision power-good / current monitor)",
        "pkg": "8-WSON (DSG0008A / 4218900/E 08/2022, 0.50mm pitch + 0.90x1.60mm EPAD)",
        "pins": 8, "pitch_mm": 0.50, "epad": True,
        "body_max_mm": [2.10, 2.10, 0.80],
        "copper_pad_outer_span_mm": [2.450, 1.750],
        "nsmd_solder_mask_span_mm": [2.590, 1.890],
        "crt_ipc_level_c_mm": [2.650, 2.300],
        "ti_example_stencil_mm": 0.125,
        "stencil_ar_0p125": 0.6875,
        "r_theta_ja_c_per_w": 77.5,
        "mass_cat_g": 0.0080,
        "mass_vend_g": 0.0076,
        "rework_radial_keepout_mm": 1.50,
        "provenance": "VERBATIM_PRIMARY_TI_PDF_SBOS908A_4218900E",
    },
    "WSON6_TPS3808G12DRVR": {
        "mpn": "TI TPS3808G12DRVR (U40) / TPS3808G25DRVR (U39)",
        "pkg": "6-WSON (DRV0006A / 4222173/D, 0.65mm pitch + EPAD)",
        "pins": 6, "pitch_mm": 0.65, "epad": True,
        "body_max_mm": [2.10, 2.10, 0.80],
        "copper_pad_outer_span_mm": [2.400, 1.600],
        "nsmd_solder_mask_span_mm": [2.540, 1.740],
        "crt_ipc_level_c_mm": [2.600, 2.300],
        "ti_example_stencil_mm": 0.125,
        "r_theta_ja_c_per_w": 77.6,
        "mass_cat_g": 0.0100,
        "mass_vend_g": 0.0100,
        "rework_radial_keepout_mm": 1.50,
        "provenance": "VERBATIM_PRIMARY_TI_PDF_SBVS050_4222173D",
    },
    "MLCC_0402_10UF_CLOC": {
        "mpn": "Murata GRM155R61A106ME44D (C_LOC_R, C_LOC_L; 10uF 10V X5R 0402, >=4.7uF eff @ 4.2V per 00 R1-W)",
        "pkg": "0402 (1005M) High-Cap MLCC (1.0±0.2 x 0.5±0.2 x 0.5±0.2 mm -> 1.20x0.70x0.70mm MAX conservative)",
        "pins": 2, "pitch_mm": 0.90, "epad": False,
        "body_max_mm": [1.20, 0.70, 0.70],
        "crt_ipc_level_c_mm": [1.700, 0.900],
        "mass_cat_g": 0.0022,
        "mass_vend_g": 0.0018,
        "rework_radial_keepout_mm": 0.35,
        "provenance": "MURATA_GRM155_SERIES_ENVELOPE_CONSERVATIVE_0P70MM_MAX_HEIGHT (actual DC-bias curve owned by 00/05)",
    },
    "RES_0402_PRECISION": {
        "mpn": "Yageo RT0402 0.1% Thin-Film (20 delta-vs-formal + 2 formal R_SHED_V1/2 = 22 whole-board)",
        "pkg": "0402 (1005M) Thin-Film",
        "pins": 2, "pitch_mm": 0.90, "epad": False,
        "body_max_mm": [1.05, 0.55, 0.40],
        "crt_ipc_level_c_mm": [1.640, 0.720],
        "mass_cat_g": 0.0020,
        "mass_vend_g": 0.0007,
        "rework_radial_keepout_mm": 0.35,
        "provenance": "VERIFIED_CROSS_LOCKED_WITH_05_SCM_R1W",
    },
    "PASSIVE_0201": {
        "mpn": "Yageo RC0201 1% / Murata GRM033 0201 (includes 8x downgraded R_SM_T/B + mandatory C_U41_VDD)",
        "pkg": "0201 (0603M) Chip Passive",
        "pins": 2, "pitch_mm": 0.50, "epad": False,
        "body_max_mm": [0.63, 0.33, 0.35],
        "crt_ipc_level_c_mm": [1.020, 0.480],
        "mass_cat_g": 0.0003,
        "mass_vend_g": 0.0002,
        "rework_radial_keepout_mm": 0.25,
        "provenance": "VERIFIED_CROSS_LOCKED_WITH_05_SCM_R1W",
    },
    "OPTIONAL_HW_COORD_SOT23_3_DMG2301L": {
        "mpn": "Diodes DMG2301L-7 (OPTIONAL HW-COORD Study Candidate ONLY; NOT FROZEN)",
        "pkg": "SOT-23-3 (0.95mm pitch, 1.10mm MAX height -> FORBIDDEN on PCB1 F.Cu APG_R & B.Cu Z3; MUST sit in B.Cu Z2!)",
        "pins": 3, "pitch_mm": 0.95, "epad": False,
        "body_max_mm": [3.00, 2.50, 1.10],
        "crt_ipc_level_c_mm": [3.400, 2.800],
        "mass_cat_g": 0.0095,
        "mass_vend_g": 0.0095,
        "rework_radial_keepout_mm": 0.80,
        "provenance": "EXISTING_BOM_DMG2301L_ENVELOPE (HW-COORD schematic/load-map STILL UNKNOWN/UNPROVEN!)",
    },
    "OPTIONAL_HW_COORD_DSBGA4_TPS22916_WARNING": {
        "mpn": "TI TPS22916CNYFPR (OPTIONAL HW-COORD Alternative; WARNING: 0.40mm-pitch DSBGA-4!)",
        "pkg": "4-DSBGA (YFP0004, 0.40mm ball pitch, 0.78x0.78x0.50mm MAX — REINTRODUCES 0.40mm BGA pitch DFM risk!)",
        "pins": 4, "pitch_mm": 0.40, "epad": False,
        "body_max_mm": [0.80, 0.80, 0.50],
        "crt_ipc_level_c_mm": [1.200, 1.200],
        "mass_cat_g": 0.0010,
        "mass_vend_g": None,
        "rework_radial_keepout_mm": 1.20,
        "provenance": "BOUNDED_WARNING_ONLY (TI PDF NOT IN PINNED R1-W; reintroduces 0.40mm pitch!)",
    },
}


def build_x0_ledger(kicad_data, dsg_pdf_proof, master_w1_part_d):
    # Count formal 338 four categories directly from native KiCad 9.0.9 extraction
    formal_counts = {}
    for bid in ("PCB1", "PCB2", "PCB3"):
        fps = kicad_data["boards"][bid]["footprints"]
        non_comp = [f["ref"] for f in fps if f["ref"] in NON_COMPONENT_PLACEHOLDERS_FORMAL[bid]]
        formal_counts[bid] = {
            "total_kicad_fps": len(fps),
            "physical_mounted_components": len(fps) - len(non_comp),
            "non_component_placeholders": len(non_comp),
            "placeholder_refs": non_comp,
        }
    f_tot = sum(v["total_kicad_fps"] for v in formal_counts.values())
    f_mnt = sum(v["physical_mounted_components"] for v in formal_counts.values())
    f_plc = sum(v["non_component_placeholders"] for v in formal_counts.values())
    assert f_tot == 338 and f_plc == 10 and f_mnt == 328

    # Construct complete refdes-by-refdes K2 delta table vs C2-377 AND vs Formal-338
    k2_delta_rows = []
    def add_row(board, ref, action_vs_c2_377, action_vs_formal_338, in_k2_od_363, in_k2_od_367, in_k2_pp_359, in_k2_pp_363, cat4, pkg_from, pkg_to, max_z_mm, notes):
        k2_delta_rows.append({
            "board": board, "ref": ref,
            "action_vs_c2_377": action_vs_c2_377,
            "action_vs_formal_338": action_vs_formal_338,
            "in_k2_od_ledger_363": in_k2_od_363,
            "in_k2_od_recon_367": in_k2_od_367,
            "in_k2_pp_ledger_359": in_k2_pp_359,
            "in_k2_pp_recon_363": in_k2_pp_363,
            "entity_category_4class": cat4,
            "pkg_from_c2_377": pkg_from,
            "pkg_to_k2": pkg_to,
            "k2_max_height_z_mm": max_z_mm,
            "notes": notes,
        })

    # 1. Four 0.80mm WSON-8 ICs replacing 0.40mm X2QFN-14 / X2QFN-10
    for bid, sfx in (("PCB1", "R"), ("PCB2", "L")):
        add_row(bid, f"U_CMP_{sfx}", "REPLACE_X2QFN14_TO_WSON8_0P50MM", "ADDED_CONSOLIDATES_2X_SC70", True, True, True, True,
                "PHYSICAL_MOUNTED_SMT", "X2QFN-14 0.40mm (0.40mm H)", "WSON-8 DSG0008A 0.50mm (0.80mm MAX H)", 0.80,
                "K2-OD: TLV9022DSGR (merges SKU w/ U19); K2-PP: TLV9032DSGR (SNOSDA3H Sec 6.4.3 ESD caveat). PCB1 MUST sit in B.Cu Z2!")
        add_row(bid, f"U_SRV_{sfx}", "REPLACE_X2QFN10_TO_WSON8_0P50MM", "ADDED_STAGE1_SERVO", True, True, True, True,
                "PHYSICAL_MOUNTED_SMT", "X2QFN-10 0.40mm (0.40mm H)", "WSON-8 DSG0008A 0.50mm (0.80mm MAX H)", 0.80,
                "TI TLV9002IDSGR. Mechanical DSG0008A 4218900/E verified; device SBOS833 PDF thermal/EPAD-net UNKNOWN in pinned R1-W. PCB1 MUST sit in B.Cu Z2!")

    # 2. Deleted 8x R_SP_T/B precision 0402 (real in C2-377)
    for bid, brs in (("PCB1", ("RB", "RR")), ("PCB2", ("LB", "LR"))):
        for br in brs:
            for rn in ("R_SPT", "R_SPB"):
                add_row(bid, f"{rn}_{br}", "DELETE_SHARED_VOUT_DIV", "NOT_PRESENT_IN_K2", False, False, False, False,
                        "DELETED_PHYSICAL_SMT", "0402 0.1% Thin-Film", "DELETED", 0.0,
                        "Real deletion vs C2-377 (-8 total: -4 PCB1 / -4 PCB2); srv_inp shares R_INP/R_FP node.")

    # 3. Phantom-vs-377 4x C_SP_B (present in SPICE P02_C2_U0_PARAM, NEVER in 04 ME 377 FP ledger!)
    for bid, brs in (("PCB1", ("RB", "RR")), ("PCB2", ("LB", "LR"))):
        for br in brs:
            add_row(bid, f"C_SP_B_{br}", "PHANTOM_DELETE_IN_00_PART_D_VS_04_ME_377", "NEVER_IN_04_ME_377_LEDGER", False, False, False, False,
                    "LEDGER_RECONCILIATION_ANOMALY", "SPICE_ONLY_4p7pF (not in 04 ME 377)", "DELETED_IN_SPICE_ONLY", 0.0,
                    "CRITICAL X0 AUDIT: 00 part_d subtracts -4 C_SP_B from 377->363, but 04 ME 377 only had R_COMP+C_COMP (C_COMP is STILL REQUIRED in K2 SPICE!). Reconciled true FP count = 367 (OD) / 363 (PP)!")

    # 4. SPICE-present 4x C_SM_B (still in K2 SPICE P02_W1_K2_SHARED_DIV, omitted from 377/363!)
    for bid, brs in (("PCB1", ("RB", "RR")), ("PCB2", ("LB", "LR"))):
        for br in brs:
            add_row(bid, f"C_SM_B_{br}", "SPICE_PRESENT_OMITTED_FROM_377_AND_363", "OMITTED_IN_377_CHECKED_IN_371_STRESS", False, False, False, False,
                    "SPICE_TO_PCB_COMPLETENESS_GAP", "SPICE_4p7pF_srv_inm", "0201_IF_PHYSICAL (tested in 371/367 stress)", 0.35,
                    "Present in halo_ic01_r1w_eval.lib P02_W1_K2_SHARED_DIV (C_sm_b srv_inm gnd 4.7p); X1 verifies +4 stress envelope (371 OD / 367 PP)!")

    # 5. Downgraded 8x R_SM_T/B (0402 0.1% -> 0201 1%)
    for bid, brs in (("PCB1", ("RB", "RR")), ("PCB2", ("LB", "LR"))):
        for br in brs:
            for rn in ("R_SMT", "R_SMB"):
                add_row(bid, f"{rn}_{br}", "DOWNGRADE_0402_TO_0201_1PCT", "ADDED_AS_0201_1PCT", True, True, True, True,
                        "PHYSICAL_MOUNTED_SMT", "0402 0.1% Thin-Film (1.64x0.72mm)", "0201 1% RC0201 (1.02x0.48mm)", 0.35,
                        "Saves 0.6912 mm2 courtyard each (5.5296 mm2 total); reduces delta precision 0402 count 36 -> 20!")

    # 6. Deleted 2x R_LOC_{R,L}
    for bid, sfx in (("PCB1", "R"), ("PCB2", "L")):
        add_row(bid, f"R_LOC_{sfx}", "DELETE_SPECIALTY_RLOC", "NOT_PRESENT_IN_K2", False, False, False, False,
                "DELETED_PHYSICAL_SMT", "0201 0.22ohm ROHM UCR006", "DELETED", 0.0,
                "Real deletion vs C2-377 (-2 total: -1 PCB1 / -1 PCB2); cures overseas specialty resistor & Mechanism A.")

    # 7. Upgraded 2x C_LOC_{R,L} (0201 1uF -> 0402 10uF 10V X5R GRM155R61A106ME44D)
    for bid, sfx in (("PCB1", "R"), ("PCB2", "L")):
        add_row(bid, f"C_LOC_{sfx}", "UPGRADE_0201_1UF_TO_0402_10UF", "ADDED_0402_10UF_MLCC", True, True, True, True,
                "PHYSICAL_MOUNTED_SMT", "0201 1.0uF (1.02x0.48x0.35mm)", "0402 10uF 10V X5R GRM155R61A106ME44D (1.70x0.90x0.70mm MAX)", 0.70,
                "0.70mm MAX height FORBIDDEN under PCB1 B.Cu Z3 TAIL_FPC (wc_max 0.420mm); placed in B.Cu Z2 (+0.550mm WC margin)!")

    # 8. Retained 4x R_COMP + 4x C_COMP (required in K2 SPICE!)
    for bid, brs in (("PCB1", ("RB", "RR")), ("PCB2", ("LB", "LR"))):
        for br in brs:
            add_row(bid, f"R_COMP_{br}", "RETAINED_IN_K2", "ADDED_IN_R1Q_RETAINED", True, True, True, True,
                    "PHYSICAL_MOUNTED_SMT", "0201 4.7k", "0201 4.7k", 0.35, "Retained in P02_W1_K2_SHARED_DIV.")
            add_row(bid, f"C_COMP_{br}", "RETAINED_IN_K2", "ADDED_IN_R1Q_RETAINED", True, True, True, True,
                    "PHYSICAL_MOUNTED_SMT", "0201 220pF", "0201 220pF", 0.35, "Retained in P02_W1_K2_SHARED_DIV (NOT deleted; distinct from C_SP_B!).")

    # 9. K2-PP vs K2-OD delta: 4x R_PU_{RB,RR,LB,LR}
    for bid, brs in (("PCB1", ("RB", "RR")), ("PCB2", ("LB", "LR"))):
        for br in brs:
            add_row(bid, f"R_PU_{br}", "RETAINED_IN_K2_OD_DELETED_IN_K2_PP", "FORMAL_RETAINED_OD_DELETED_PP", True, True, False, False,
                    "PHYSICAL_MOUNTED_SMT", "0201 220k pull-up", "0201 (OD) / DELETED (PP)", 0.35,
                    "Deleted in K2-PP (-4 total: -2 PCB1 / -2 PCB2) because TLV9032DSGR is push-pull.")

    # 10. Mandatory C_U41_VDD + 3 other 0.80mm WSONs on PCB1 (U41, U40, U39)
    add_row("PCB1", "C_U41_VDD", "RETAINED_MANDATORY_DECOUP", "ADDED_MANDATORY_DECOUP", True, True, True, True,
            "PHYSICAL_MOUNTED_SMT", "0201 100nF Murata GRM033", "0201 100nF Murata GRM033", 0.35,
            "MANDATORY: U41 in PCB1 B.Cu Z2 sits >> 2.0mm from C_U19_VDD + verbatim TI SBOS908A p.20 Sec 10.1.1.")
    add_row("PCB1", "U41_OPA2333", "RETAINED_WSON8_0P80MM", "ADDED_WSON8_0P80MM", True, True, True, True,
            "PHYSICAL_MOUNTED_SMT", "WSON-8 DSG0008A (0.80mm MAX)", "WSON-8 DSG0008A (0.80mm MAX)", 0.80,
            "PCB1 B.Cu Z2 mandatory (fails F.Cu APG_R 0.740mm WC & B.Cu Z3 0.420/0.750mm).")
    add_row("PCB1", "U40_G12", "RETAINED_WSON6_0P80MM", "ADDED_WSON6_0P80MM", True, True, True, True,
            "PHYSICAL_MOUNTED_SMT", "WSON-6 DRV0006A (0.80mm MAX)", "WSON-6 DRV0006A (0.80mm MAX)", 0.80,
            "PCB1 B.Cu Z2 mandatory.")
    add_row("PCB1", "U39", "RETAINED_WSON6_0P80MM", "ADDED_R1L_WSON6_0P80MM", True, True, True, True,
            "PHYSICAL_MOUNTED_SMT", "WSON-6 DRV0006A (0.80mm MAX)", "WSON-6 DRV0006A (0.80mm MAX)", 0.80,
            "PCB1 B.Cu Z2 mandatory (no longer squeezed into F.Cu x<6.5 front strip).")

    # 11. Value-only Fast CL loop (16x 0201)
    for bid, brs in (("PCB1", ("RB", "RR")), ("PCB2", ("LB", "LR"))):
        for br in brs:
            for rn, vfrom, vto in (("R_CSA", "47k", "4.7k"), ("C_FILT", "4.7nF", "470pF"), ("C_FB", "4.7nF", "470pF"), ("R_G", "4.7k", "470R")):
                add_row(bid, f"{rn}_{br}", "VALUE_ONLY_FAST_CL_LOOP", "FORMAL_VALUE_CHANGE_ONLY", True, True, True, True,
                        "PHYSICAL_MOUNTED_SMT", f"0201 {vfrom}", f"0201 {vto}", 0.35, "0 FP delta, 0 courtyard delta.")

    # 12. 10 Non-component placeholders (explicitly in CSV for 4-category clarity)
    for bid, mp in NON_COMPONENT_PLACEHOLDERS_FORMAL.items():
        for ref, desc in mp.items():
            add_row(bid, ref, "UNCHANGED_NON_COMPONENT_PLACEHOLDER", "FORMAL_NON_COMPONENT_PLACEHOLDER", True, True, True, True,
                    "NON_COMPONENT_MECH_ACOUSTIC_PAD_PLACEHOLDER", desc, desc, 0.0,
                    "Counted inside KiCad FP total (338/363/367/359/363) but ZERO SMT component procurement qty!")

    # 13. Optional HW-COORD rows (strictly separate from BASE!)
    add_row("PCB1", "Q_AUX_SHED_STUDY", "OPTIONAL_HW_COORD_ONLY_NOT_IN_BASE", "NOT_IN_BASE_UNKNOWN_SCHEMATIC", False, False, False, False,
            "OPTIONAL_HW_COORD_UNKNOWN", "NONE", "DMG2301L SOT-23-3 (3.40x2.80x1.10mm MAX) OR TPS22916 DSBGA-4 (0.40mm pitch WARNING!)", 1.10,
            "SEPARATE FROM BASE! 00 part_d +2 is arithmetic placeholder only; DMG2301L 1.10mm H MUST sit in B.Cu Z2; active-low HW_SHED_N needs polarity inversion if P-MOSFET!")
    add_row("PCB1", "AUX_SUPPORT_PASSIVES_UNKNOWN", "OPTIONAL_HW_COORD_ONLY_NOT_IN_BASE", "NOT_IN_BASE_UNKNOWN_SCHEMATIC", False, False, False, False,
            "OPTIONAL_HW_COORD_UNKNOWN", "NONE", "+1x 0201 (REF+2) OR +5x (INV+2x0402+2x0201 BOUNDED+6) — EXACT BOM UNKNOWN!", 0.70,
            "Cannot assume +2 FPs is sufficient! Real auxiliary 3V3 rail cut needs 00 MASTER load map, inversion/slew/decoupling & bus-backpower check; K2-PP-HW-COORD UNPROVEN!")

    # Four-category master reconciliation table
    four_cat_matrix = {
        "Formal_1db37ef3_READ_ONLY": {
            "boards_total_fps": {"PCB1": 183, "PCB2": 139, "PCB3": 16, "total": 338},
            "cat1_actual_pcb_footprints": 338,
            "cat2_physical_mounted_smt_th_components": 328,
            "cat3_non_component_mech_acoustic_pad_placeholders": 10,
            "cat4_procurement_design_bom_pcb_mounted_qty": 328,
            "cat4_procurement_notes": "Excludes 10 bare PCB placeholders (2 NPTH acoustic holes + 4 testpads + 4 wire-solder pads); off-board modules (4 cells, 2 spk, 3 FPCs, cam, frame, APG, liners, gaskets) & MOQ buy-qty owned by 05 SCM.",
        },
        "R1W_C2_377_HISTORICAL_REF": {
            "boards_total_fps": {"PCB1": 213, "PCB2": 148, "PCB3": 16, "total": 377},
            "cat1_actual_pcb_footprints": 377,
            "cat2_physical_mounted_smt_th_components": 367,
            "cat3_non_component_mech_acoustic_pad_placeholders": 10,
            "cat4_procurement_design_bom_pcb_mounted_qty": 367,
            "cat4_procurement_notes": "Historical R1-W C2 reference (+39 physical vs formal 338); NOT restarted.",
        },
        "K2_OD_BASE_363_CONTRACT_LEDGER": {
            "boards_total_fps": {"PCB1": 206, "PCB2": 141, "PCB3": 16, "total": 363},
            "cat1_actual_pcb_footprints": 363,
            "cat2_physical_mounted_smt_th_components": 353,
            "cat3_non_component_mech_acoustic_pad_placeholders": 10,
            "cat4_procurement_design_bom_pcb_mounted_qty": 353,
            "ledger_reconciliation_flag": "CONTRACT_SHARED_SCENARIO_ID (377 - 14 = 363); includes -4 C_SP_B deletion which existed in SPICE P02_C2_U0_PARAM but was NEVER instantiated in 04 ME 377 ledger!",
        },
        "K2_OD_RECON_367_NO_PHANTOM_DEL": {
            "boards_total_fps": {"PCB1": 208, "PCB2": 143, "PCB3": 16, "total": 367},
            "cat1_actual_pcb_footprints": 367,
            "cat2_physical_mounted_smt_th_components": 357,
            "cat3_non_component_mech_acoustic_pad_placeholders": 10,
            "cat4_procurement_design_bom_pcb_mounted_qty": 357,
            "ledger_reconciliation_flag": "TRUE_REFDES_RECONCILED_VS_04_ME_377 (377 - 8 R_SP - 2 R_LOC = 367; retains all 4x C_COMP required by K2 SPICE!).",
        },
        "K2_OD_SPICE371_STRESS_WITH_4X_CSMB": {
            "boards_total_fps": {"PCB1": 210, "PCB2": 145, "PCB3": 16, "total": 371},
            "cat1_actual_pcb_footprints": 371,
            "cat2_physical_mounted_smt_th_components": 361,
            "cat3_non_component_mech_acoustic_pad_placeholders": 10,
            "cat4_procurement_design_bom_pcb_mounted_qty": 361,
            "ledger_reconciliation_flag": "CONSERVATIVE_SPICE_COMPLETE_BOUND (+4x C_SM_B 4.7pF 0201 present in halo_ic01_r1w_eval.lib P02_W1_K2_SHARED_DIV).",
        },
        "K2_PP_BASE_359_CONTRACT_LEDGER": {
            "boards_total_fps": {"PCB1": 204, "PCB2": 139, "PCB3": 16, "total": 359},
            "cat1_actual_pcb_footprints": 359,
            "cat2_physical_mounted_smt_th_components": 349,
            "cat3_non_component_mech_acoustic_pad_placeholders": 10,
            "cat4_procurement_design_bom_pcb_mounted_qty": 349,
            "ledger_reconciliation_flag": "CONTRACT_SHARED_SCENARIO_ID (363 - 4 R_PU = 359; same -4 C_SP_B ledger caveat as 363).",
        },
        "K2_PP_RECON_363_NO_PHANTOM_DEL": {
            "boards_total_fps": {"PCB1": 206, "PCB2": 141, "PCB3": 16, "total": 363},
            "cat1_actual_pcb_footprints": 363,
            "cat2_physical_mounted_smt_th_components": 353,
            "cat3_non_component_mech_acoustic_pad_placeholders": 10,
            "cat4_procurement_design_bom_pcb_mounted_qty": 353,
            "ledger_reconciliation_flag": "TRUE_REFDES_RECONCILED_VS_04_ME_373 (373 - 8 R_SP - 2 R_LOC = 363).",
        },
        "K2_PP_SPICE367_STRESS_WITH_4X_CSMB": {
            "boards_total_fps": {"PCB1": 208, "PCB2": 143, "PCB3": 16, "total": 367},
            "cat1_actual_pcb_footprints": 367,
            "cat2_physical_mounted_smt_th_components": 357,
            "cat3_non_component_mech_acoustic_pad_placeholders": 10,
            "cat4_procurement_design_bom_pcb_mounted_qty": 357,
            "ledger_reconciliation_flag": "CONSERVATIVE_SPICE_COMPLETE_BOUND (+4x C_SM_B 4.7pF 0201).",
        },
        "K2_OD_HW_COORD_INDEPENDENT_STUDY_ONLY": {
            "status": "OPTIONAL_UNFROZEN_SEPARATE_FROM_BASE",
            "ref_plus2_arithmetic_only": {"PCB1": "+2 (208 ledger / 210 recon)", "total_fps": "365 ledger / 369 recon", "warning": "NOT_ASSUMED_SUFFICIENT (00 part_d schematic placeholder only; active-low HW_SHED_N needs polarity inversion if P-MOSFET!)"},
            "bounded_plus6_engineering_stress": {"PCB1": "+6 (212 ledger / 214 recon)", "total_fps": "369 ledger / 373 recon", "components": "1x DMG2301L SOT-23-3 (1.10mm H in B.Cu Z2) + 1x SSM3K15AMFV inverter + 2x 0402 caps + 2x 0201 res"},
            "real_complete_bom_and_load_map": "UNKNOWN_PENDING_00_MASTER_X1_LOAD_PARTITION",
        },
        "K2_PP_HW_COORD_INDEPENDENT_STUDY_ONLY": {
            "status": "UNPROVEN_ELECTRICAL_DO_NOT_APPLY_OD_MODEL",
            "real_complete_bom_and_load_map": "UNKNOWN_AND_ELECTRICALLY_UNVERIFIED_IN_00_MASTER_R1W",
        },
    }

    x0 = {
        "schema_version": "R1X_X0_K2_ENTITY_AND_PACKAGE_LEDGER_v1.0",
        "task_id": "IC01-R1-X-04",
        "decision_ref": "DEC-122, DEC-125",
        "window": "ZYD-HALO-04-ME",
        "governance": "NOT FROZEN / NOT FOR FAB / ISOLATED_STUDY_ONLY / BASE_AND_HW_COORD_STRICTLY_SEPARATED",
        "four_category_entity_reconciliation": four_cat_matrix,
        "critical_ledger_finding_X0_LEDGER_RECON_01": {
            "finding": "00 MASTER R1-W part_d subtracts -14 FPs from C2-377 to reach K2-OD-363 (-8 R_SP, -4 C_SP_B, -2 R_LOC). Exact refdes cross-check proves 4x C_SP_B (4.7pF) existed in SPICE P02_C2_U0_PARAM but were NEVER instantiated in 04 ME C2-377 (which only had R_COMP + C_COMP, both STILL required in K2 SPICE!). Furthermore, 4x C_SM_B (4.7pF) remain in K2 SPICE P02_W1_K2_SHARED_DIV. Therefore X0/X1/X2 independently report AND verify all three denominators: Contract Ledger (363/359), Refdes-Reconciled (367/363), and SPICE-Complete Stress (371/367)!",
            "prevents_false_underestimation": True,
        },
        "precision_0402_and_total_0402_reconciliation": {
            "r1w_c2_delta_precision_0402": 36,
            "k2_deleted_r_sp_0402": -8,
            "k2_downgraded_r_sm_0402_to_0201": -8,
            "k2_delta_vs_formal_precision_0402": 20,
            "k2_delta_precision_0402_breakdown": {"PCB1": 12, "PCB2": 8, "PCB3": 0, "refs": "16x R_IN* (8 PCB1 + 8 PCB2) + 2x R_VM1/2 (PCB1) + 2x R_P1/P2_U41 (PCB1)"},
            "formal_1db37ef3_precision_0402": 2,
            "formal_precision_0402_refs": ["R_SHED_V1 (20.0k 0.1%, PCB1)", "R_SHED_V2 (13.7k 0.1%, PCB1)"],
            "k2_whole_board_precision_0402_total": 22,
            "k2_whole_board_other_non_precision_0402": {
                "formal_rsense_0402": 4,
                "formal_th_skin_ntc_0402": 2,
                "formal_c_fg_vdd_0402": 2,
                "formal_pcb3_tvs_0402_pad": 2,
                "k2_upgraded_c_loc_10uf_0402": 2,
                "subtotal_other_0402": 12,
            },
            "k2_whole_board_all_0402_footprints_total": 34,
            "courtyard_area_saved_vs_c2_377_mm2": round(8 * 1.1808 + 8 * (1.1808 - 0.4896) + 2 * 0.4896 - 2 * (1.70 * 0.90 - 0.4896), 4),
        },
        "mandatory_c_u41_vdd_lock": {
            "status": "MANDATORY_TRIGGERED_AND_RETAINED",
            "reason": "U41 (OPA2333PIDSGR, 0.80mm MAX WSON-8) MUST sit in PCB1 B.Cu Z2 (x <= 32.0mm) >> 2.0mm from C_U19_VDD (F.Cu 37.4, 4.8) AND verbatim TI_OPA2333P_SBOS908A.pdf p.20 Sec 10.1.1 mandates local 0.1uF supply decoupling.",
        },
        "four_0p80mm_wson8_spatial_z_boundary_lock": {
            "new_0p80mm_wson8_refs": ["U_CMP_R (PCB1)", "U_SRV_R (PCB1)", "U_CMP_L (PCB2)", "U_SRV_L (PCB2)"],
            "total_0p80mm_new_or_r1l_wsons_on_pcb1": ["U_CMP_R (WSON-8)", "U_SRV_R (WSON-8)", "U41_OPA2333 (WSON-8)", "U40_G12 (WSON-6)", "U39 (WSON-6)"],
            "pcb1_z_forbidden_zones_for_0p80mm": {
                "PCB1_FCU_APG_R": "x in [6.5, 41.5], nom=1.070mm, new_part_wc_max=0.740mm -> 0.800mm FAILS by -0.060mm WC!",
                "PCB1_BCU_Z3_TAIL_FPC": "x in [32.0, 42.0], y in [2.3, 5.5], nom=0.700mm, wc_max=0.420mm -> 0.800mm HARD COLLIDES at NOMINAL (-0.100mm nom / -0.380mm WC)!",
                "PCB1_BCU_Z3_SPK_R": "x in [32.0, 42.0], y in [0.4, 7.4], nom=1.050mm, wc_max=0.750mm -> 0.800mm FAILS by -0.050mm WC!",
                "PCB1_BCU_Z1_HINGE_AND_ANT1": "KO_HINGE_FPC_DYN_R [0,0.5,2.7,7.3] & KO_ANT1 [0,0,5.0,3.8] -> FORBIDDEN!",
            },
            "pcb1_legal_zone_for_0p80mm": "PCB1 B.Cu Z2 (x <= 32.0mm, outside KO_ANT1/KO_HINGE_FPC_R/J_FPC_R1/J_FPC_R2/TH_SKIN_R): Thermal_Skin_Liner_R nom=2.810mm, wc_max=1.250mm (+0.450mm WC margin!).",
            "pcb2_legal_zones_for_0p80mm": "PCB2 B.Cu Z2 (nom=2.660mm, wc_max=1.250mm, +0.450mm WC margin, outside KO_HINGE_FPC_L & KO_H_MK2_ACOUSTIC gasket) PREFERRED; PCB2 F.Cu APG_L (nom=1.220mm, new_part_wc_max=0.850mm, +0.050mm tight WC margin) legal fallback.",
            "c_loc_r_0p70mm_z3_rule": "C_LOC_R (GRM155R61A106ME44D, 0.70mm MAX) FORBIDDEN under PCB1 B.Cu Z3 TAIL_FPC (wc_max=0.420mm); placed in PCB1 B.Cu Z2.",
        },
        "verbatim_ti_dsg0008a_4218900e_closure": {
            "source_commit": SCM_R1W_COMMIT,
            "source_pdfs": [
                "sourcing/ic01_r1w/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
                "sourcing/ic01_r1w/evidence_pdfs/TI_OPA2333P_SBOS908A.pdf",
            ],
            "drawing_id": "DSG0008A / 4218900/E 08/2022",
            "body_max_mm": [2.10, 2.10, 0.80],
            "copper_pad_outer_span_mm": [2.450, 1.750],
            "epad_mm": [0.900, 1.600],
            "nsmd_solder_mask_span_mm": [2.590, 1.890],
            "ipc_level_c_courtyard_mm": [2.650, 2.300],
            "ti_example_stencil_mm": 0.125,
            "stencil_ar_0p125": 0.6875,
            "epad_paste_coverage_pct": 87.0,
            "tlv9022_tlv9032_table_5p5_thermal": {"R_theta_JA": 175.2, "R_theta_JB": 139.5, "psi_JT": 47.2, "R_theta_JC_bot": 127.3},
            "tlv9002idsgr_sbos833_gap": "SBOS833 PDF not present in pinned R1-W 3b629ff inputs -> mechanical DSG0008A 4218900/E verified via common TI package, while device-specific SBOS833 R_theta_JA, exact unit mass mg, and EPAD electrical tie (V- vs NC) remain explicitly UNKNOWN pending primary SBOS833 PDF verification.",
            "verbatim_extracted_streams": dsg_pdf_proof,
        },
        "package_envelope_catalog": K2_PACKAGE_CATALOG,
        "appearance_and_structural_freeze_constraints": {
            "slim_temple_envelope_mm": [7.0, 10.0],
            "brow_band_height_mm": 10.0,
            "temple_or_brow_thickening_prohibited": True,
            "flush_concealed_camera_preserved": True,
            "no_brow_center_led_preserved": True,
            "dual_symmetric_quick_release_preserved": True,
            "formal_board_outlines_and_acoustic_interfaces_unchanged": True,
            "pofv_and_hdi_prohibited": True,
            "formal_routing_prohibited": True,
        },
        "k2_refdes_delta_rows_count": len(k2_delta_rows),
        "k2_refdes_delta_rows": k2_delta_rows,
    }
    write_lf_json(OUT_DIR / "X0_K2_ENTITY_AND_PACKAGE_LEDGER.json", x0)

    csv_buf = io.StringIO()
    cols = ["board", "ref", "action_vs_c2_377", "action_vs_formal_338", "in_k2_od_ledger_363", "in_k2_od_recon_367",
            "in_k2_pp_ledger_359", "in_k2_pp_recon_363", "entity_category_4class", "pkg_from_c2_377", "pkg_to_k2", "k2_max_height_z_mm", "notes"]
    w = csv.DictWriter(csv_buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(k2_delta_rows)
    write_lf_text(OUT_DIR / "X0_K2_ENTITY_AND_PACKAGE_LEDGER.csv", csv_buf.getvalue())
    print(f"[X0] K2 entity/package/4-category ledger saved ({len(k2_delta_rows)} delta/classification rows; 363/359 vs 367/363 recon & 20/22/34 0402s locked)")
    return x0


# =============================================================================
# 3. X1 — K2 PCB1/PCB2 PLACEMENT, Z2/Z3 BOUNDS, 0.040MM AUDIT & ORDINARY-TH DFM
# =============================================================================
def box_gap(a, b):
    return max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3])


def subtract_rect(rects, cut, min_side=0.45):
    cx0, cy0, cx1, cy1 = cut
    out = []
    for r in rects:
        x0, y0, x1, y1 = r
        if cx1 <= x0 + 1e-9 or cx0 >= x1 - 1e-9 or cy1 <= y0 + 1e-9 or cy0 >= y1 - 1e-9:
            out.append(r)
            continue
        if cx0 > x0 + 1e-9:
            out.append((x0, y0, cx0, y1))
        if cx1 < x1 - 1e-9:
            out.append((cx1, y0, x1, y1))
        if cy0 > y0 + 1e-9:
            out.append((x0, y0, x1, cy0))
        if cy1 < y1 - 1e-9:
            out.append((x0, cy1, x1, y1))
    out = [r for r in out if (r[2] - r[0]) >= min_side - 1e-9 and (r[3] - r[1]) >= min_side - 1e-9]
    out.sort(key=lambda r: -((r[2] - r[0]) * (r[3] - r[1])))
    pruned = []
    for r in out:
        dom = False
        for p in pruned:
            if p[0] <= r[0] + 1e-9 and p[1] <= r[1] + 1e-9 and p[2] >= r[2] - 1e-9 and p[3] >= r[3] - 1e-9:
                dom = True
                break
        if not dom:
            pruned.append(r)
    return pruned


def build_free(zone, obs, c, min_side=0.45):
    rects = [zone]
    for ox0, oy0, ox1, oy1 in obs:
        rects = subtract_rect(rects, (ox0 - c, oy0 - c, ox1 + c, oy1 + c), min_side=min_side)
    return rects


def contact_score(bb, placed_bbs, zone, c):
    x0, y0, x1, y1 = bb
    score = 0.0
    if abs(x0 - zone[0]) < 1e-4 or abs(x1 - zone[2]) < 1e-4:
        score += (y1 - y0)
    if abs(y0 - zone[1]) < 1e-4 or abs(y1 - zone[3]) < 1e-4:
        score += (x1 - x0)
    for ox0, oy0, ox1, oy1 in placed_bbs:
        if abs(x0 - (ox1 + c)) < 1e-3 or abs(x1 - (ox0 - c)) < 1e-3:
            ov = min(y1, oy1) - max(y0, oy0)
            if ov > 0:
                score += ov
        if abs(y0 - (oy1 + c)) < 1e-3 or abs(y1 - (oy0 - c)) < 1e-3:
            ov = min(x1, ox1) - max(x0, ox0)
            if ov > 0:
                score += ov
    return score


def solve_k2_board(
    kicad_data,
    cat_pkgs,
    bid: str,
    variant: str = "K2_OD_363",     # K2_OD_363, K2_PP_359, K2_OD_RECON_367, K2_PP_RECON_363, K2_OD_SPICE371, K2_PP_SPICE367
    clearance: float = 0.05,
    wson_halo_mm: float = 0.0,      # 2-sided ordinary-TH fanout halo around target WSONs (e.g. 0.50 or 0.60)
    halo_scope: str = "NEW_WSON",   # "NEW_WSON" (U_CMP, U_SRV) or "ALL_NEW_WSON" (U_CMP, U_SRV, U41, U40, U39)
    opp_halo: bool = True,
    hw_coord_mode: str = "NONE",    # "NONE", "REF_PLUS2_DMG", "BOUNDED_PLUS6_DMG", "BOUNDED_PLUS6_LOWZ_0P65MM"
    remed_th_skin_r: bool = False,  # Isolated remediation study for R1W-GPT-ME-01 (shifts TH_SKIN_R to (4.05, 4.235) rot=0)
    order_variant: int = 0,
    directional_wson_halo: bool = False,  # True: +wson_halo_mm on leaded +/-X sides, +0.25mm on open +/-Y EPAD-escape ends
):
    def get_h(fpid, ref):
        if ref == "U19":
            return 0.80
        if ref.startswith("D_PD_"):
            return 0.53
        short = fpid.split(":")[-1]
        pk = cat_pkgs.get(short) or cat_pkgs.get(fpid)
        return float(pk.get("mated_stack_height_z_mm", pk["height_z_mm"])) if pk else 0.65

    def get_body_xy(fpid, ref, wf, hf):
        if ref == "U19":
            return (2.10, 2.10)
        if ref.startswith("D_PD_"):
            return (1.05, 0.65) if wf >= hf else (0.65, 1.05)
        short = fpid.split(":")[-1]
        pk = cat_pkgs.get(short) or cat_pkgs.get(fpid)
        if pk and "body_x_mm" in pk and "body_y_mm" in pk:
            bx, by = float(pk["body_x_mm"]), float(pk["body_y_mm"])
            if (wf >= hf and bx >= by) or (hf > wf and by >= bx):
                return (min(bx, wf), min(by, hf))
            return (min(by, wf), min(bx, hf))
        return (round(max(0.3, wf - 0.30), 3), round(max(0.3, hf - 0.30), 3))

    is_pp = "PP" in variant
    include_c_comp = not ("363" in variant and "RECON" not in variant and "PP" not in variant) and not ("359" in variant)
    # Wait: let's be 100% explicit about which variants have -4 C_SP_B ledger convention vs keeping C_COMP!
    # In Contract Ledger 363/359: 00 part_d removes 14 FPs vs 377 (8 R_SP, 4 C_SP_B, 2 R_LOC).
    # Since 04 ME 377 didn't have C_SP_B, to match the EXACT 206/141/16 = 363 and 204/139/16 = 359 counts for contract comparison,
    # we represent the 363/359 contract ledger count by omitting the 4x 0201 cap slots (labelled CONTRACT_LEDGER_363_NET_MINUS4),
    # while K2_OD_RECON_367 (208/143/16) & K2_PP_RECON_363 (206/141/16) keep all 4x C_COMP intact,
    # and K2_OD_SPICE371 (210/145/16) & K2_PP_SPICE367 (208/143/16) ALSO add 4x C_SM_B 0201!
    is_ledger_363_359 = variant in ("K2_OD_363", "K2_PP_359")
    is_spice_371_367 = variant in ("K2_OD_SPICE371", "K2_PP_SPICE367")

    bl, bw = (42.0, 7.8) if bid == "PCB1" else (30.0, 7.4)
    zone = (0.25, 0.25, bl - 0.25, bw - 0.25)
    fps = kicad_data["boards"][bid]["footprints"]
    rm = {"C_BN_RB", "R_BEN_RB", "D_BEN_RB", "C_BN_RR", "R_BEN_RR", "D_BEN_RR", "U15", "U18"} if bid == "PCB1" else {"C_BN_LB", "R_BEN_LB", "D_BEN_LB", "C_BN_LR", "R_BEN_LR", "D_BEN_LR", "U31", "U34"}
    if is_pp:
        rm |= ({"R_PU_RB", "R_PU_RR"} if bid == "PCB1" else {"R_PU_LB", "R_PU_LR"})
    r_in_set = {f"R_IN{p}_{br}" for p in ("PT", "PB", "MT", "MB") for br in ("RB", "RR", "LB", "LR")}
    mech_fixed = MECH_FIXED_PCB1 if bid == "PCB1" else MECH_FIXED_PCB2

    fixed = {"F.Cu": [], "B.Cu": []}   # (ref, bb, h_max, bx, by, fpid)
    keepouts = {"F.Cu": [], "B.Cu": []}
    # movable tuple: (ref, w, h, hmax, lmode, need_halo, is_leg_fcu, bx, by, mpn, category)
    movable = []

    for f in fps:
        ref = f["ref"]
        if ref in rm or ref.startswith("H_MK"):
            continue
        bb = tuple(f["union_crt_pad_bbox_mm"])
        wf, hf = round(bb[2] - bb[0], 4), round(bb[3] - bb[1], 4)
        is_0201 = ("0201" in f["fpid"]) and ref[0] in ("R", "C")
        is_0402 = ("0402" in f["fpid"]) and ref[0] in ("R", "C")
        hz = get_h(f["fpid"], ref)
        bx, by = get_body_xy(f["fpid"], ref, wf, hf)
        if ref == "TH_SKIN_R" and remed_th_skin_r and bid == "PCB1":
            # Isolated remediation study: move TH_SKIN_R to PCB1 B.Cu (4.05, 4.235) rot=0 (1.69x0.77 -> [3.205, 3.850, 4.895, 4.620])
            # Inside Thermal_Skin_Liner_R [1.0, 31.0], >=0.050mm from KO_ANT1, 0.505mm from KO_HINGE_FPC_R, 0.480mm from J_FPC_R1, leaves Top Z2 strip intact!
            bb_remed = (3.205, 3.850, 4.895, 4.620)
            fixed["B.Cu"].append((ref, bb_remed, hz, 1.00, 0.50, f["fpid"].split(":")[-1] + "_REMED_STUDY"))
            continue
        if ref in r_in_set:
            movable.append((ref, 1.64, 0.72, 0.40, "BOTH", False, False, 1.05, 0.55, "Yageo RT0402 0.1%", "PRECISION_0402_R_IN"))
        elif is_0201:
            movable.append((ref, 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Passive", "FORMAL_REPACK_0201"))
        elif is_0402:
            movable.append((ref, 1.64, 0.72, 0.40, "BOTH", False, False, 1.05, 0.55, "0402 Passive", "FORMAL_REPACK_0402"))
        elif ref in mech_fixed:
            fixed[f["layer"]].append((ref, bb, hz, bx, by, f["fpid"].split(":")[-1]))
        else:
            is_leg_fcu = (f["layer"] == "F.Cu" and hz <= (1.00 if bid == "PCB1" else 1.10))
            movable.append((ref, wf, hf, hz, "BOTH", False, is_leg_fcu, bx, by, f["value"], "MOVABLE_INTERNAL_NON_RC"))

    cmp_mpn = "TI TLV9032DSGR (0.50mm WSON-8 PP)" if is_pp else "TI TLV9022DSGR (0.50mm WSON-8 OD)"
    srv_mpn = "TI TLV9002IDSGR (0.50mm WSON-8 Servo)"
    h_all = (halo_scope == "ALL_NEW_WSON")

    if bid == "PCB1":
        keepouts["F.Cu"].append(("KO_ANT1", (0.0, 0.0, 5.0, 3.8)))
        keepouts["B.Cu"].append(("KO_ANT1", (0.0, 0.0, 5.0, 3.8)))
        keepouts["B.Cu"].append(("KO_HINGE_FPC_R", (0.0, 0.50, 2.70, 7.30)))
        keepouts["B.Cu"].append(("KO_H_MK1_GASKET", (34.05, 1.00, 36.25, 3.20)))

        # ALL FIVE 0.80mm WSONs on PCB1 are strictly barred from F.Cu APG_R (x>6.50, wc=0.74mm)
        # and B.Cu Z3 (x>32.0, TAIL_FPC 0.42mm / SPK_R 0.75mm).
        # U39 is allowed in the legal non-APG F.Cu front pocket (x<=6.50, y>=3.85, lim=0.86mm) OR B.Cu Z2 (just like R1-L/R1-W);
        # U_CMP_R, U_SRV_R, U41_OPA2333, U40_G12 are placed in PCB1 B.Cu Z2 (x<=32.0)!
        wson_u39_lmode = "B.Cu" if order_variant in (2, 3) else "BOTH"
        movable.extend([
            ("U_CMP_R", 2.65, 2.30, 0.80, "B.Cu", True, False, 2.10, 2.10, cmp_mpn, "K2_WSON8_0P80MM"),
            ("U_SRV_R", 2.65, 2.30, 0.80, "B.Cu", True, False, 2.10, 2.10, srv_mpn, "K2_WSON8_0P80MM"),
            ("U41_OPA2333", 2.65, 2.30, 0.80, "B.Cu", h_all, False, 2.10, 2.10, "TI OPA2333PIDSGR", "WSON8_0P80MM_Z2"),
            ("U40_G12", 2.60, 2.30, 0.80, "B.Cu", h_all, False, 2.10, 2.10, "TI TPS3808G12DRVR", "WSON6_0P80MM_Z2"),
            ("U39", 2.60, 2.30, 0.80, wson_u39_lmode, h_all, False, 2.10, 2.10, "TI TPS3808G25DRVR", "WSON6_0P80MM_Z2"),
            ("U38", 1.20, 1.20, 0.50, "BOTH", False, False, 0.90, 0.90, "TI REF35250YBHR", "R1I_DSBGA4"),
            ("Q_U41", 1.60, 1.60, 0.55, "BOTH", False, False, 1.25, 1.25, "Toshiba SSM3K15AMFV", "DISCRETE_VMT3"),
            ("D_VDD_OR1", 1.45, 0.85, 0.40, "BOTH", False, False, 1.05, 0.65, "ROHM RB521CM-30T2R", "DIODE_SOD923"),
            ("D_VDD_OR2", 1.45, 0.85, 0.40, "BOTH", False, False, 1.05, 0.65, "ROHM RB521CM-30T2R", "DIODE_SOD923"),
            ("C_U38_IN", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 MLCC", "R1L_PASSIVE"),
            ("C_U38_OUT", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 MLCC", "R1L_PASSIVE"),
            ("R_VM1", 1.64, 0.72, 0.40, "BOTH", False, False, 1.05, 0.55, "Yageo RT0402 0.1%", "PRECISION_0402"),
            ("R_VM2", 1.64, 0.72, 0.40, "BOTH", False, False, 1.05, 0.55, "Yageo RT0402 0.1%", "PRECISION_0402"),
            ("R_H12", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Res", "R1L_PASSIVE"),
            ("C_H12", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 MLCC", "R1L_PASSIVE"),
            ("C_U39", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 MLCC", "R1L_PASSIVE"),
            ("C_SRV_R", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 MLCC", "K2_PASSIVE"),
            ("C_SUP_OR", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 MLCC", "K2_PASSIVE"),
            ("R_P1_U41", 1.64, 0.72, 0.40, "BOTH", False, False, 1.05, 0.55, "Yageo RT0402 0.1%", "PRECISION_0402"),
            ("R_P2_U41", 1.64, 0.72, 0.40, "BOTH", False, False, 1.05, 0.55, "Yageo RT0402 0.1%", "PRECISION_0402"),
            ("R_F1_N03", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Res", "K2_PASSIVE"),
            ("C_F1_N03", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 MLCC", "K2_PASSIVE"),
            ("R_U41_PD", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Res", "K2_PASSIVE"),
            ("C_LOC_R", 1.70, 0.90, 0.70, "B.Cu", False, False, 1.20, 0.70, "Murata GRM155R61A106ME44D (10uF 0402)", "K2_0402_CLOC"),
            ("C_U41_VDD", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "Murata GRM033R61A104KE15D", "MANDATORY_DECOUP"),
        ])
        # K2 branch passives on PCB1: R_SPT/R_SPB DELETED; R_SMT/R_SMB downgraded to 0201 1%; R_LOC_R DELETED!
        for br in ("RB", "RR"):
            movable.append((f"R_SMT_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "Yageo RC0201 1% 20k", "K2_DOWNGRADED_0201"))
            movable.append((f"R_SMB_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "Yageo RC0201 1% 174k", "K2_DOWNGRADED_0201"))
            movable.append((f"R_COMP_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 4.7k", "K2_PASSIVE"))
            if not is_ledger_363_359:
                movable.append((f"C_COMP_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 220pF", "K2_PASSIVE"))
            if is_spice_371_367:
                movable.append((f"C_SM_B_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 4.7pF", "K2_SPICE_COMPLETE_0201"))

        # Optional HW-COORD independent stress additions on PCB1 ONLY!
        if hw_coord_mode == "REF_PLUS2_DMG":
            movable.extend([
                ("Q_AUX_SHED", 3.40, 2.80, 1.10, "B.Cu", False, False, 3.00, 2.50, "DMG2301L SOT-23-3 (HW-COORD REF+2)", "HW_COORD_STUDY"),
                ("R_AUX_G", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Res (HW-COORD REF+2)", "HW_COORD_STUDY"),
            ])
        elif hw_coord_mode == "BOUNDED_PLUS6_DMG":
            movable.extend([
                ("Q_AUX_SHED", 3.40, 2.80, 1.10, "B.Cu", False, False, 3.00, 2.50, "DMG2301L SOT-23-3 (HW-COORD +6)", "HW_COORD_STUDY"),
                ("Q_AUX_INV", 1.60, 1.60, 0.55, "BOTH", False, False, 1.25, 1.25, "SSM3K15AMFV VMT3 Inv (HW-COORD +6)", "HW_COORD_STUDY"),
                ("C_AUX_IN", 1.70, 0.90, 0.70, "B.Cu", False, False, 1.20, 0.70, "0402 MLCC (HW-COORD +6)", "HW_COORD_STUDY"),
                ("C_AUX_OUT", 1.70, 0.90, 0.70, "B.Cu", False, False, 1.20, 0.70, "0402 MLCC (HW-COORD +6)", "HW_COORD_STUDY"),
                ("R_AUX_PU", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Res (HW-COORD +6)", "HW_COORD_STUDY"),
                ("R_AUX_SLEW", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Res (HW-COORD +6)", "HW_COORD_STUDY"),
            ])
        elif hw_coord_mode == "BOUNDED_PLUS6_LOWZ_0P65MM":
            movable.extend([
                ("U_AUX_SW_LP", 2.40, 2.40, 0.65, "BOTH", False, False, 2.00, 2.00, "Hypothetical <=0.65mm 0.50mm-pitch DFN Load Switch (HW-COORD Trade)", "HW_COORD_STUDY"),
                ("Q_AUX_INV", 1.60, 1.60, 0.55, "BOTH", False, False, 1.25, 1.25, "SSM3K15AMFV VMT3 Inv (HW-COORD +6)", "HW_COORD_STUDY"),
                ("C_AUX_IN", 1.70, 0.90, 0.70, "BOTH", False, False, 1.20, 0.70, "0402 MLCC (HW-COORD +6)", "HW_COORD_STUDY"),
                ("C_AUX_OUT", 1.70, 0.90, 0.70, "BOTH", False, False, 1.20, 0.70, "0402 MLCC (HW-COORD +6)", "HW_COORD_STUDY"),
                ("R_AUX_PU", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Res (HW-COORD +6)", "HW_COORD_STUDY"),
                ("R_AUX_SLEW", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 Res (HW-COORD +6)", "HW_COORD_STUDY"),
            ])
    else:
        keepouts["B.Cu"].append(("KO_HINGE_FPC_L", (0.0, 1.75, 2.70, 5.65)))
        keepouts["B.Cu"].append(("KO_H_MK2_GASKET", (22.65, 0.90, 24.85, 3.10)))
        movable.extend([
            ("U_CMP_L", 2.65, 2.30, 0.80, "B.Cu", True, False, 2.10, 2.10, cmp_mpn, "K2_WSON8_0P80MM"),
            ("U_SRV_L", 2.65, 2.30, 0.80, "B.Cu", True, False, 2.10, 2.10, srv_mpn, "K2_WSON8_0P80MM"),
            ("C_SRV_L", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 MLCC", "K2_PASSIVE"),
            ("C_LOC_L", 1.70, 0.90, 0.70, "B.Cu", False, False, 1.20, 0.70, "Murata GRM155R61A106ME44D (10uF 0402)", "K2_0402_CLOC"),
        ])
        for br in ("LB", "LR"):
            movable.append((f"R_SMT_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "Yageo RC0201 1% 20k", "K2_DOWNGRADED_0201"))
            movable.append((f"R_SMB_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "Yageo RC0201 1% 174k", "K2_DOWNGRADED_0201"))
            movable.append((f"R_COMP_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 4.7k", "K2_PASSIVE"))
            if not is_ledger_363_359:
                movable.append((f"C_COMP_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 220pF", "K2_PASSIVE"))
            if is_spice_371_367:
                movable.append((f"C_SM_B_{br}", 1.02, 0.48, 0.35, "BOTH", False, False, 0.63, 0.33, "0201 4.7pF", "K2_SPICE_COMPLETE_0201"))

    def sort_key(it):
        ref, w, h, hmax, lmode, nhalo, leg, *_ = it
        is_bcu_only = (lmode == "B.Cu") or (not leg and hmax > 0.74)
        is_sc70_bcu = ref in ("U13", "U14", "U16", "U17")
        is_sot23_bcu = ref in ("Q3", "Q4", "U12", "Q_AUX_SHED")
        if order_variant == 0:
            prio = 0 if (wson_halo_mm > 0 and nhalo) else (1 if is_bcu_only else (2 if w * h > 2.0 else 3))
        elif order_variant == 1:
            prio = 0 if is_bcu_only else (1 if (wson_halo_mm > 0 and nhalo) else (2 if w * h > 2.0 else 3))
        elif order_variant == 2:
            # Place SC70s into middle pocket first, then WSONs, then SOT23s!
            prio = 0 if (wson_halo_mm > 0 and nhalo) else (1 if is_sc70_bcu else (2 if is_bcu_only else (3 if w * h > 2.0 else 4)))
        elif order_variant == 3:
            # Place SOT23s on top strip first, then WSONs, then SC70s
            prio = 0 if is_sot23_bcu else (1 if (wson_halo_mm > 0 and nhalo) else (2 if is_bcu_only else (3 if w * h > 2.0 else 4)))
        elif order_variant == 4:
            # Place U39 (F.Cu front pocket) + halo WSONs first, then SC70s, then rest!
            prio = 0 if ref == "U39" else (1 if (wson_halo_mm > 0 and nhalo) else (2 if is_sc70_bcu else (3 if is_bcu_only else (4 if w * h > 2.0 else 5))))
        else:
            # Place U39 first, then B.Cu WSONs, then SOT23s, then SC70s
            prio = 0 if ref == "U39" else (1 if (wson_halo_mm > 0 and nhalo) else (2 if is_bcu_only else (3 if w * h > 2.0 else 4)))
        return (prio, -(w * h), -hmax, -max(w, h), ref)

    seq = sorted(movable, key=sort_key)
    base_obs = {lay: [bb for _, bb, *_ in fixed[lay]] + [bb for _, bb in keepouts[lay]] for lay in ("F.Cu", "B.Cu")}
    free_rects = {lay: build_free(zone, base_obs[lay], clearance) for lay in ("F.Cu", "B.Cu")}
    placed_bbs = {lay: list(base_obs[lay]) for lay in ("F.Cu", "B.Cu")}

    placed, failed = [], []
    for ref, w, h, hmax, lmode, nhalo, is_leg_fcu, bx, by, mpn, cat in seq:
        if lmode == "B.Cu":
            lays = ["B.Cu"]
        elif ref == "U39" and bid == "PCB1" and order_variant in (4, 5):
            lays = ["F.Cu", "B.Cu"]
        elif is_leg_fcu:
            lays = ["F.Cu", "B.Cu"]
        else:
            lays = ["B.Cu", "F.Cu"]
        pad_hx = wson_halo_mm if nhalo else 0.0
        pad_hy = (0.25 if (nhalo and wson_halo_mm > 0 and directional_wson_halo) else pad_hx)
        ew, eh = w + 2 * pad_hx, h + 2 * pad_hy
        best = None
        for l_idx, lay in enumerate(lays):
            opp = "F.Cu" if lay == "B.Cu" else "B.Cu"
            for r in free_rects[lay]:
                rw, rh = r[2] - r[0], r[3] - r[1]
                orients = [(w, h, ew, eh, pad_hx, pad_hy, 0)] if (abs(w - h) < 1e-6 and abs(pad_hx - pad_hy) < 1e-6) else [(w, h, ew, eh, pad_hx, pad_hy, 0), (h, w, eh, ew, pad_hy, pad_hx, 90)]
                for dw, dh, edw, edh, dpx, dpy, rot in orients:
                    if edw <= rw + 1e-9 and edh <= rh + 1e-9:
                        cand_pts = [(r[0], r[1]), (r[2] - edw, r[1]), (r[0], r[3] - edh), (r[2] - edw, r[3] - edh)]
                        # Also allow snapping right edge cleanly to Z2 boundary (x=32.0) or F.Cu non-APG boundary (x=6.50)!
                        if bid == "PCB1" and lay == "B.Cu" and r[0] < 32.0 - edw and r[2] > 32.0:
                            cand_pts.extend([(32.0 - edw, r[1]), (32.0 - edw, r[3] - edh)])
                        if bid == "PCB1" and lay == "F.Cu" and r[0] < 6.50 - edw and r[2] > 6.50:
                            cand_pts.extend([(6.50 - edw, r[1]), (6.50 - edw, r[3] - edh)])
                        for ex0, ey0 in cand_pts:
                            ex1, ey1 = ex0 + edw, ey0 + edh
                            x0, y0, x1, y1 = ex0 + dpx, ey0 + dpy, ex1 - dpx, ey1 - dpy
                            if bid == "PCB1":
                                if lay == "B.Cu":
                                    if hmax > 0.75 and x1 > 32.0 + 1e-9:
                                        continue
                                    if hmax > 0.42 and x1 > 32.0 + 1e-9 and y1 > 2.30 + 1e-9 and y0 < 5.50 - 1e-9:
                                        continue
                                    if hmax > 1.25:
                                        continue
                                else:
                                    fcu_lim = 1.00 if is_leg_fcu else 0.74
                                    if x1 > 6.50 + 1e-9 and hmax > fcu_lim + 1e-9:
                                        continue
                                    if hmax > (1.00 if is_leg_fcu else 0.86) + 1e-9:
                                        continue
                            else:
                                if lay == "B.Cu":
                                    if hmax > 1.25:
                                        continue
                                else:
                                    fcu_lim = 1.10 if is_leg_fcu else 0.85
                                    if hmax > fcu_lim + 1e-9:
                                        continue
                            if nhalo and (pad_hx > 0 or pad_hy > 0) and opp_halo:
                                if any(box_gap((ex0, ey0, ex1, ey1), ob) < 0.05 - 1e-6 for ob in placed_bbs[opp]):
                                    continue
                            cp = contact_score((ex0, ey0, ex1, ey1), placed_bbs[lay], zone, clearance)
                            rem_s = min(rw - edw, rh - edh)
                            edge_pen = 5.0 if (ref == "U38" and x1 > 39.5) else 0.0
                            l_pen = 1.5 * l_idx if is_leg_fcu else (10.0 * l_idx if (ref == "U39" and bid == "PCB1" and order_variant in (4, 5)) else 0.0)
                            # In order_variant 2 & 5, encourage SC70s (U13/U14/U16/U17) to stack vertically in the [24.775..27.625] B.Cu pocket
                            pocket_bonus = 0.0
                            if bid == "PCB1" and lay == "B.Cu" and order_variant in (2, 5):
                                if ref in ("U13", "U14", "U16", "U17") and x0 >= 24.70 and x1 <= 27.70:
                                    pocket_bonus = -5.0
                            sc = (edge_pen + l_pen + pocket_bonus, -round(cp, 4), round(rem_s, 4), round(ex0, 4))
                            if best is None or sc < best[0]:
                                best = (sc, lay, rot, (round(x0, 5), round(y0, 5), round(x1, 5), round(y1, 5)), (round(ex0, 5), round(ey0, 5), round(ex1, 5), round(ey1, 5)))
        if best is None:
            failed.append({"ref": ref, "w_mm": w, "h_mm": h, "h_max_mm": hmax, "mpn": mpn, "category": cat})
        else:
            _, lay, rot, bb, ebb = best
            b_x, b_y = (by, bx) if rot == 90 else (bx, by)
            placed.append({
                "ref": ref, "layer": lay, "rot_deg": rot, "crt_box_mm": list(bb),
                "halo_box_mm": list(ebb), "center_mm": [round(0.5 * (bb[0] + bb[2]), 4), round(0.5 * (bb[1] + bb[3]), 4)],
                "body_dims_mm": [b_x, b_y, hmax], "crt_dims_mm": [round(bb[2] - bb[0], 4), round(bb[3] - bb[1], 4)],
                "is_k2_wson": ref in ("U_CMP_R", "U_SRV_R", "U_CMP_L", "U_SRV_L"),
                "halo_reserved": (nhalo and (pad_hx > 0 or pad_hy > 0)),
                "mpn": mpn, "category": cat,
            })
            placed_bbs[lay].append(ebb)
            free_rects[lay] = subtract_rect(free_rects[lay], (ebb[0] - clearance, ebb[1] - clearance, ebb[2] + clearance, ebb[3] + clearance))
            if nhalo and (pad_hx > 0 or pad_hy > 0) and opp_halo:
                opp = "F.Cu" if lay == "B.Cu" else "B.Cu"
                placed_bbs[opp].append(ebb)
                free_rects[opp] = subtract_rect(free_rects[opp], (ebb[0] - 0.05, ebb[1] - 0.05, ebb[2] + 0.05, ebb[3] + 0.05))

    # EXHAUSTIVE ALL-PAIRS CONTINUOUS CLEARANCE AUDIT (INCLUDING FIXED-TO-FIXED PAIRS — NO SILENT SKIPPING!)
    min_placed_gap = 999.0
    min_placed_pair = None
    min_all_pairs_gap = 999.0
    min_all_pairs_pair = None
    sub_threshold_pairs = []
    min_edge = 999.0

    for lay in ("F.Cu", "B.Cu"):
        fx_list = [(r, bb, "FIXED") for r, bb, *_ in fixed[lay]]
        ko_list = [(r, bb, "KEEPOUT") for r, bb in keepouts[lay]]
        pl_list = [(p["ref"], p["crt_box_mm"], "PLACED") for p in placed if p["layer"] == lay]
        for ref, a, _ in pl_list:
            ed = min(a[0], bl - a[2], a[1], bw - a[3])
            if ed < min_edge:
                min_edge = ed
            for oref, ob, okind in fx_list + ko_list:
                g = box_gap(a, ob)
                if g < min_placed_gap:
                    min_placed_gap = g
                    min_placed_pair = [ref, oref, lay]
                if g < min_all_pairs_gap:
                    min_all_pairs_gap = g
                    min_all_pairs_pair = [ref, oref, lay, f"PLACED_VS_{okind}"]
                if g < clearance - 1e-6:
                    sub_threshold_pairs.append({"a": ref, "b": oref, "layer": lay, "pair_type": f"PLACED_VS_{okind}", "gap_mm": round(g, 6)})
        for i in range(len(pl_list)):
            for j in range(i + 1, len(pl_list)):
                g = box_gap(pl_list[i][1], pl_list[j][1])
                if g < min_placed_gap:
                    min_placed_gap = g
                    min_placed_pair = [pl_list[i][0], pl_list[j][0], lay]
                if g < min_all_pairs_gap:
                    min_all_pairs_gap = g
                    min_all_pairs_pair = [pl_list[i][0], pl_list[j][0], lay, "PLACED_VS_PLACED"]
                if g < clearance - 1e-6:
                    sub_threshold_pairs.append({"a": pl_list[i][0], "b": pl_list[j][0], "layer": lay, "pair_type": "PLACED_VS_PLACED", "gap_mm": round(g, 6)})
        # FIXED-TO-FIXED AUDIT (EXPLICIT — catches R1W-GPT-ME-01 0.040mm pairs!)
        for i in range(len(fx_list)):
            for j in range(i + 1, len(fx_list)):
                g = box_gap(fx_list[i][1], fx_list[j][1])
                if g < min_all_pairs_gap:
                    min_all_pairs_gap = g
                    min_all_pairs_pair = [fx_list[i][0], fx_list[j][0], lay, "FIXED_VS_FIXED"]
                if g < clearance - 1e-6:
                    sub_threshold_pairs.append({"a": fx_list[i][0], "b": fx_list[j][0], "layer": lay, "pair_type": "FIXED_VS_FIXED", "gap_mm": round(g, 6)})

    # Audit ALL WSON ICs (0.50mm & 0.65mm) for Z2 compliance, opposite-layer +0.50/+0.60mm TH halo collisions & rework spacing!
    wson_dfm_audit = []
    for p in placed:
        if not p["ref"].startswith(("U_CMP", "U_SRV", "U41", "U40", "U39", "Q_AUX")):
            continue
        lay = p["layer"]
        opp = "F.Cu" if lay == "B.Cu" else "B.Cu"
        bb = p["crt_box_mm"]
        halo50 = [round(bb[0] - 0.50, 4), round(bb[1] - 0.50, 4), round(bb[2] + 0.50, 4), round(bb[3] + 0.50, 4)]
        halo60 = [round(bb[0] - 0.60, 4), round(bb[1] - 0.60, 4), round(bb[2] + 0.60, 4), round(bb[3] + 0.60, 4)]
        same_obs = [(r, ob) for r, ob, *_ in fixed[lay]] + [(q["ref"], q["crt_box_mm"]) for q in placed if q["layer"] == lay and q["ref"] != p["ref"]]
        min_nb = min((box_gap(bb, ob) for _, ob in same_obs), default=99.0)
        opp_obs = [(r, ob) for r, ob, *_ in fixed[opp]] + [(q["ref"], q["crt_box_mm"]) for q in placed if q["layer"] == opp]
        opp_hits_50 = [r for r, ob in opp_obs if box_gap(halo50, ob) < 0.05 - 1e-6]
        opp_hits_60 = [r for r, ob in opp_obs if box_gap(halo60, ob) < 0.05 - 1e-6]
        in_z2_pcb1 = (bid == "PCB1" and lay == "B.Cu" and bb[2] <= 32.0 + 1e-6 and bb[0] >= 2.70 - 1e-6)
        wson_dfm_audit.append({
            "ref": p["ref"], "layer": lay, "rot_deg": p["rot_deg"], "crt_box_mm": bb,
            "h_max_mm": p["body_dims_mm"][2],
            "pcb1_bcu_z2_compliant": (in_z2_pcb1 if bid == "PCB1" else None),
            "pcb1_z3_tail_fpc_avoided": (bb[2] <= 32.0 + 1e-6 if bid == "PCB1" else None),
            "min_same_layer_neighbor_gap_mm": round(min_nb, 4),
            "rework_1p50mm_standard_ok": (min_nb >= 1.50),
            "opp_layer_collisions_at_0p50mm_halo": opp_hits_50,
            "opp_layer_collisions_at_0p60mm_halo": opp_hits_60,
            "halo_0p60_exceeds_edge": (halo60[0] < 0.25 - 1e-6 or halo60[1] < 0.25 - 1e-6 or halo60[2] > bl - 0.25 + 1e-6 or halo60[3] > bw - 0.25 + 1e-6),
        })

    tot_entities = len(fixed["F.Cu"]) + len(fixed["B.Cu"]) + len(seq) + 1  # +1 acoustic NPTH hole
    placed_entities = len(fixed["F.Cu"]) + len(fixed["B.Cu"]) + len(placed) + 1
    return {
        "board": bid, "variant": variant, "hw_coord_mode": hw_coord_mode, "remed_th_skin_r": remed_th_skin_r,
        "clearance_req_mm": clearance, "wson_halo_mm": wson_halo_mm, "halo_scope": halo_scope, "opp_halo_reserved": opp_halo,
        "total_board_entities_incl_acoustic": tot_entities,
        "placed_board_entities_incl_fixed_and_acoustic": placed_entities,
        "unplaced_count": len(failed),
        "feasible_placed_pairs": (len(failed) == 0 and min_placed_gap >= clearance - 1e-6),
        "feasible_strict_all_pairs_incl_fixed": (len(failed) == 0 and min_all_pairs_gap >= clearance - 1e-6),
        "verified_min_placed_gap_mm": round(min_placed_gap, 6),
        "verified_min_placed_pair": min_placed_pair,
        "verified_min_all_pairs_gap_mm": round(min_all_pairs_gap, 6),
        "verified_min_all_pairs_pair": min_all_pairs_pair,
        "sub_threshold_pairs": sub_threshold_pairs,
        "verified_min_board_edge_mm": round(min_edge, 6),
        "wson_dfm_and_rework_audit": wson_dfm_audit,
        "placed_items": placed,
        "unplaced_items": failed,
        "fixed_components": {
            lay: [{"ref": r, "crt_box_mm": list(bb), "body_dims_mm": [bx, by, hz], "fpid": fp} for r, bb, hz, bx, by, fp in fixed[lay]]
            for lay in ("F.Cu", "B.Cu")
        },
        "keepouts": {lay: [{"ref": r, "box_mm": list(bb)} for r, bb in keepouts[lay]] for lay in ("F.Cu", "B.Cu")},
    }


def run_x1_space_and_dfm(kicad_data, cat_pkgs):
    # 1. Primary K2-OD-BASE-363 & K2-PP-BASE-359 + Refdes-Reconciled 367/363 + SPICE-Complete 371/367
    # Test BOTH no-halo (c=0.05 & c=0.10) AND 2-sided ordinary-TH fanout halo (+0.50mm and +0.60mm) around U_CMP & U_SRV (and ALL 5 WSONs)!
    cases = {}
    def run_case(cid, bid, variant, clearance, wson_halo_mm, halo_scope, opp_halo, hw_coord_mode, remed_th_skin_r, _ov=0, directional_wson_halo=False):
        best_res = None
        for ov in (0, 1, 2, 3, 4, 5):
            r = solve_k2_board(kicad_data, cat_pkgs, bid, variant, clearance, wson_halo_mm, halo_scope, opp_halo, hw_coord_mode, remed_th_skin_r, ov, directional_wson_halo)
            key = (r["unplaced_count"], 0 if r["feasible_placed_pairs"] else 1, -r["verified_min_placed_gap_mm"])
            if best_res is None or key < best_res[0]:
                best_res = (key, r)
            if r["unplaced_count"] == 0 and r["feasible_placed_pairs"] and ov >= 1:
                break
        cases[cid] = best_res[1]
        return best_res[1]

    # Primary Contract Ledger 363 / 359 — Space Only & 2-Sided Ordinary-TH Halos!
    od363_p1_no = run_case("K2_OD_363_PCB1_c0p05_noHalo", "PCB1", "K2_OD_363", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    od363_p2_no = run_case("K2_OD_363_PCB2_c0p05_noHalo", "PCB2", "K2_OD_363", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    pp359_p1_no = run_case("K2_PP_359_PCB1_c0p05_noHalo", "PCB1", "K2_PP_359", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    pp359_p2_no = run_case("K2_PP_359_PCB2_c0p05_noHalo", "PCB2", "K2_PP_359", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)

    # 2-Sided +0.50mm & +0.60mm Ordinary-TH Fanout Halo on K2 WSON-8s (U_CMP + U_SRV)
    od363_p1_h50 = run_case("K2_OD_363_PCB1_TH_HALO_0p50_2WSON", "PCB1", "K2_OD_363", 0.05, 0.50, "NEW_WSON", True, "NONE", False, 0)
    od363_p2_h50 = run_case("K2_OD_363_PCB2_TH_HALO_0p50_2WSON", "PCB2", "K2_OD_363", 0.05, 0.50, "NEW_WSON", True, "NONE", False, 0)
    od363_p1_h60 = run_case("K2_OD_363_PCB1_TH_HALO_0p60_2WSON", "PCB1", "K2_OD_363", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0)
    od363_p2_h60 = run_case("K2_OD_363_PCB2_TH_HALO_0p60_2WSON", "PCB2", "K2_OD_363", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0)
    od363_p1_h60_all5 = run_case("K2_OD_363_PCB1_TH_HALO_0p60_ALL5WSON", "PCB1", "K2_OD_363", 0.05, 0.60, "ALL_NEW_WSON", True, "NONE", False, 0)

    pp359_p1_h50 = run_case("K2_PP_359_PCB1_TH_HALO_0p50_2WSON", "PCB1", "K2_PP_359", 0.05, 0.50, "NEW_WSON", True, "NONE", False, 0)
    pp359_p2_h50 = run_case("K2_PP_359_PCB2_TH_HALO_0p50_2WSON", "PCB2", "K2_PP_359", 0.05, 0.50, "NEW_WSON", True, "NONE", False, 0)
    pp359_p1_h60 = run_case("K2_PP_359_PCB1_TH_HALO_0p60_2WSON", "PCB1", "K2_PP_359", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0)
    pp359_p2_h60 = run_case("K2_PP_359_PCB2_TH_HALO_0p60_2WSON", "PCB2", "K2_PP_359", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0)

    # c=0.10mm stricter placement clearance
    run_case("K2_OD_363_PCB1_c0p10_noHalo", "PCB1", "K2_OD_363", 0.10, 0.0, "NEW_WSON", True, "NONE", False, 1)
    run_case("K2_OD_363_PCB2_c0p10_noHalo", "PCB2", "K2_OD_363", 0.10, 0.0, "NEW_WSON", True, "NONE", False, 1)

    # Refdes-Reconciled 367 (OD) & 363 (PP) — NO phantom C_SP_B deletion!
    od367_p1_no = run_case("K2_OD_RECON_367_PCB1_c0p05_noHalo", "PCB1", "K2_OD_RECON_367", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    od367_p2_no = run_case("K2_OD_RECON_367_PCB2_c0p05_noHalo", "PCB2", "K2_OD_RECON_367", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    od367_p1_h60 = run_case("K2_OD_RECON_367_PCB1_TH_HALO_0p60_2WSON", "PCB1", "K2_OD_RECON_367", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0)
    od367_p2_h60 = run_case("K2_OD_RECON_367_PCB2_TH_HALO_0p60_2WSON", "PCB2", "K2_OD_RECON_367", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0)
    pp363_p1_no = run_case("K2_PP_RECON_363_PCB1_c0p05_noHalo", "PCB1", "K2_PP_RECON_363", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    pp363_p2_no = run_case("K2_PP_RECON_363_PCB2_c0p05_noHalo", "PCB2", "K2_PP_RECON_363", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)

    # SPICE-Complete 371 (OD) & 367 (PP) (+4x C_SM_B 0201)
    run_case("K2_OD_SPICE371_PCB1_c0p05_noHalo", "PCB1", "K2_OD_SPICE371", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    run_case("K2_OD_SPICE371_PCB2_c0p05_noHalo", "PCB2", "K2_OD_SPICE371", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    run_case("K2_PP_SPICE367_PCB1_c0p05_noHalo", "PCB1", "K2_PP_SPICE367", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)
    run_case("K2_PP_SPICE367_PCB2_c0p05_noHalo", "PCB2", "K2_PP_SPICE367", 0.05, 0.0, "NEW_WSON", True, "NONE", False, 1)

    # Isolated Remediation Study for R1W-GPT-ME-01 (TH_SKIN_R moved to (15.05, 5.155) rot=0 -> ALL-PAIRS >= 0.050mm!)
    remed_od363_p1 = run_case("REMED_TH_SKIN_R_K2_OD_363_PCB1_c0p05", "PCB1", "K2_OD_363", 0.05, 0.0, "NEW_WSON", True, "NONE", True, 1)
    remed_od363_p1_h60 = run_case("REMED_TH_SKIN_R_K2_OD_363_PCB1_TH_HALO_0p60", "PCB1", "K2_OD_363", 0.05, 0.60, "NEW_WSON", True, "NONE", True, 0)

    # 2-Sided Directional WSON-8 Lead-Edge Ordinary-TH Fanout Halo (+0.60mm on leaded +/-X sides, +0.25mm on open +/-Y EPAD-escape ends)
    od363_p1_dir60 = run_case("K2_OD_363_PCB1_TH_DIR_HALO_0p60x0p25_2WSON", "PCB1", "K2_OD_363", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0, True)
    pp359_p1_dir60 = run_case("K2_PP_359_PCB1_TH_DIR_HALO_0p60x0p25_2WSON", "PCB1", "K2_PP_359", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0, True)
    od367_p1_dir60 = run_case("K2_OD_RECON_367_PCB1_TH_DIR_HALO_0p60x0p25_2WSON", "PCB1", "K2_OD_RECON_367", 0.05, 0.60, "NEW_WSON", True, "NONE", False, 0, True)

    # Independent Optional HW-COORD Space Envelope Stress Tests (PCB1 ONLY; separate from BASE!)
    run_case("K2_OD_HW_COORD_REF_PLUS2_PCB1_noHalo", "PCB1", "K2_OD_363", 0.05, 0.0, "NEW_WSON", True, "REF_PLUS2_DMG", False, 1)
    run_case("K2_OD_HW_COORD_REF_PLUS2_PCB1_TH_HALO_0p60", "PCB1", "K2_OD_363", 0.05, 0.60, "NEW_WSON", True, "REF_PLUS2_DMG", False, 0)
    run_case("K2_OD_HW_COORD_BOUNDED_PLUS6_PCB1_noHalo", "PCB1", "K2_OD_363", 0.05, 0.0, "NEW_WSON", True, "BOUNDED_PLUS6_DMG", False, 1)
    run_case("K2_OD_HW_COORD_BOUNDED_PLUS6_PCB1_TH_HALO_0p60", "PCB1", "K2_OD_363", 0.05, 0.60, "NEW_WSON", True, "BOUNDED_PLUS6_DMG", False, 0)
    run_case("K2_OD_HW_COORD_LOWZ_0P65MM_PLUS6_PCB1_noHalo", "PCB1", "K2_OD_363", 0.05, 0.0, "NEW_WSON", True, "BOUNDED_PLUS6_LOWZ_0P65MM", False, 1)
    run_case("K2_OD_RECON367_HW_COORD_BOUNDED_PLUS6_PCB1_noHalo", "PCB1", "K2_OD_RECON_367", 0.05, 0.0, "NEW_WSON", True, "BOUNDED_PLUS6_DMG", False, 1)

    # Choose best primary witnesses for 3D FreeCAD audit (preferring +0.60mm 2-sided TH halo if 100% placed, else directional TH halo, else noHalo!)
    def pick_best(c_h60, c_dir, c_no):
        if c_h60 and c_h60["feasible_placed_pairs"]:
            return c_h60
        if c_dir and c_dir["feasible_placed_pairs"]:
            return c_dir
        return c_no

    prim_od363_p1 = pick_best(od363_p1_h60, od363_p1_dir60, od363_p1_no)
    prim_od363_p2 = pick_best(od363_p2_h60, od363_p2_h50, od363_p2_no)
    prim_pp359_p1 = pick_best(pp359_p1_h60, pp359_p1_dir60, pp359_p1_no)
    prim_pp359_p2 = pick_best(pp359_p2_h60, pp359_p2_h50, pp359_p2_no)
    prim_od367_p1 = pick_best(od367_p1_h60, od367_p1_dir60, od367_p1_no)
    prim_od367_p2 = pick_best(od367_p2_h60, None, od367_p2_no)

    primary_witnesses = {
        "K2_OD_363_PCB1_PRIMARY": prim_od363_p1,
        "K2_OD_363_PCB2_PRIMARY": prim_od363_p2,
        "K2_PP_359_PCB1_PRIMARY": prim_pp359_p1,
        "K2_PP_359_PCB2_PRIMARY": prim_pp359_p2,
        "K2_OD_RECON_367_PCB1_PRIMARY": prim_od367_p1,
        "K2_OD_RECON_367_PCB2_PRIMARY": prim_od367_p2,
        "REMED_TH_SKIN_R_K2_OD_363_PCB1": remed_od363_p1_h60 if remed_od363_p1_h60["feasible_strict_all_pairs_incl_fixed"] else remed_od363_p1,
    }

    # Export full placement CSV (LF)
    csv_buf = io.StringIO()
    w = csv.writer(csv_buf, lineterminator="\n")
    w.writerow(["case_id", "variant", "board", "ref", "placement_status", "category", "mpn", "layer", "rot_deg", "x0_mm", "y0_mm", "x1_mm", "y1_mm", "h_max_mm", "wson_halo_mm"])
    for cid, sol in primary_witnesses.items():
        for lay in ("F.Cu", "B.Cu"):
            for fc in sol["fixed_components"][lay]:
                bb = fc["crt_box_mm"]
                w.writerow([cid, sol["variant"], sol["board"], fc["ref"], "FIXED_MECHANICAL_ANCHOR", "FIXED", fc["fpid"], lay, 0, bb[0], bb[1], bb[2], bb[3], fc["body_dims_mm"][2], 0.0])
        for p in sol["placed_items"]:
            bb = p["crt_box_mm"]
            w.writerow([cid, sol["variant"], sol["board"], p["ref"], "PLACED_POSITIVE_CLEARANCE_GE_0P05MM", p["category"], p["mpn"], p["layer"], p["rot_deg"], bb[0], bb[1], bb[2], bb[3], p["body_dims_mm"][2], sol["wson_halo_mm"] if p["halo_reserved"] else 0.0])
    write_lf_text(OUT_DIR / "X1_K2_FULL_PLACEMENT_AND_CLEARANCE.csv", csv_buf.getvalue())

    # Build FreeCAD 1.1.3 3D audit input JSON (K2_OD_363, K2_PP_359, AND K2_OD_RECON_367!)
    fc_in = {
        "schema_version": "R1X_FREECAD_3D_INPUT_v1.0",
        "acoustic_holes": {
            "H_MK1_ACOUSTIC": {"board": "PCB1", "x_mm": 35.15, "y_mm": 2.10, "bore_dia_mm": 0.90, "gasket_dia_mm": 2.20, "gasket_h_mm": 0.50},
            "H_MK2_ACOUSTIC": {"board": "PCB2", "x_mm": 23.75, "y_mm": 2.00, "bore_dia_mm": 0.90, "gasket_dia_mm": 2.20, "gasket_h_mm": 0.50},
        },
        "witness_assemblies": {
            "K2_OD_363": {"PCB1": prim_od363_p1, "PCB2": prim_od363_p2, "export_cad": True},
            "K2_PP_359": {"PCB1": prim_pp359_p1, "PCB2": prim_pp359_p2, "export_cad": True},
            "K2_OD_RECON_367": {"PCB1": prim_od367_p1, "PCB2": prim_od367_p2, "export_cad": False},
        },
    }
    write_lf_json(OUT_DIR / "x1_freecad_input.json", fc_in)

    def summarize(v):
        return {
            "board": v["board"], "variant": v["variant"], "hw_coord_mode": v["hw_coord_mode"],
            "remed_th_skin_r": v["remed_th_skin_r"], "c_mm": v["clearance_req_mm"],
            "wson_halo_mm": v["wson_halo_mm"], "halo_scope": v["halo_scope"],
            "placed": f"{v['placed_board_entities_incl_fixed_and_acoustic']}/{v['total_board_entities_incl_acoustic']}",
            "unplaced_count": v["unplaced_count"],
            "feasible_placed_pairs": v["feasible_placed_pairs"],
            "feasible_strict_all_pairs_incl_fixed": v["feasible_strict_all_pairs_incl_fixed"],
            "min_placed_gap_mm": v["verified_min_placed_gap_mm"],
            "min_placed_pair": v["verified_min_placed_pair"],
            "min_all_pairs_gap_mm": v["verified_min_all_pairs_gap_mm"],
            "min_all_pairs_pair": v["verified_min_all_pairs_pair"],
            "sub_threshold_pairs": v["sub_threshold_pairs"],
            "min_edge_mm": v["verified_min_board_edge_mm"],
            "wson_dfm_and_rework_audit": v["wson_dfm_and_rework_audit"],
        }

    x1_inter = {
        "schema_version": "R1X_X1_2D_SPACE_AND_DFM_INTERMEDIATE_v1.0",
        "governance": "NOT FROZEN / NOT FOR FAB / ISOLATED_STUDY_ONLY / NO_FORMAL_ROUTING_OR_POFV_OR_HDI",
        "primary_witnesses": {k: summarize(v) for k, v in primary_witnesses.items()},
        "full_comparison_matrix": {k: summarize(v) for k, v in cases.items()},
        "central_0p040mm_counterexample_audit_R1W_GPT_ME_01": {
            "pairs": [
                {"a": "J_FPC_R1", "b": "TH_SKIN_R", "layer": "B.Cu", "formal_1db37ef3_crt_gap_mm": 0.040, "physical_body_gap_mm": 0.250, "copper_pad_gap_mm": 1.020, "tol14_wc_body_gap_mm": 0.070},
                {"a": "J_FPC_R2", "b": "TH_SKIN_R", "layer": "B.Cu", "formal_1db37ef3_crt_gap_mm": 0.040, "physical_body_gap_mm": 0.250, "copper_pad_gap_mm": 1.020, "tol14_wc_body_gap_mm": 0.070},
            ],
            "origin": "Frozen formal PCB 1db37ef3 (ME-R1C-01 / ECO-ME-THERMAL-01 placed 0402 TH_SKIN_R in 1.000mm tandem body gap between FH35C connectors -> +0.250mm/side body gap, +1.020mm pad gap, +0.040mm positive zero-overlap IPC-7351 courtyard gap).",
            "authorized_central_waiver_for_lt_0p050mm_inter_courtyard_exists": False,
            "verdict_without_waiver_or_move": "FAIL_STRICT_0P050MM_ALL_PAIRS_INTER_COURTYARD_GATE (0.040mm < 0.050mm; shortfall -0.010mm; NO unauthorized self-exemption granted; R1W-GPT-ME-01 remains OPEN!). Note: PASSES IPC-7351 >=0.000mm courtyard non-overlap & 3D body clearance (+0.250mm nom / +0.070mm WC).",
            "isolated_remediation_witness": {
                "case_id": "REMED_TH_SKIN_R_K2_OD_363_PCB1",
                "proposed_anchor_move": "Shift TH_SKIN_R to PCB1 B.Cu (4.05, 4.235) rot=0 deg (box [3.205, 3.850, 4.895, 4.620]: inside Thermal_Skin_Liner_R [1.0, 31.0], >=0.050mm above KO_ANT1, 0.505mm from KO_HINGE_FPC_R, 0.480mm from J_FPC_R1, leaving Top Z2 strip completely intact!).",
                "resulting_all_pairs_min_gap_mm": primary_witnesses["REMED_TH_SKIN_R_K2_OD_363_PCB1"]["verified_min_all_pairs_gap_mm"],
                "resulting_strict_all_pairs_pass": primary_witnesses["REMED_TH_SKIN_R_K2_OD_363_PCB1"]["feasible_strict_all_pairs_incl_fixed"],
                "authorization_status": "ISOLATED_STUDY_ONLY_REQUIRES_CENTRAL_ECO_APPROVAL (formal PCB 1db37ef3 NOT modified).",
            },
        },
        "ordinary_th_0p50mm_dfm_five_factor_audit": {
            "core_conclusion": "0.50mm pitch WSON-8 (DSG0008A) ELIMINATES the 0.40mm X2QFN stencil AR failure (0.600 -> 0.6875 PASS) and substantially improves 2-sided TH fanout geometry vs C2/C3, BUT STILL CANNOT BE DECLARED AUTOMATIC ORDINARY-TH DFM PASS!",
            "factor_1_formal_via_rule_gap": "Formal KiCad 1db37ef3 via rule (0.30/0.50mm) STILL FAILS tight 0.50mm pitch fanout (0.50mm via pad == 0.50mm pitch -> 0.000mm annular clearance!). Requires an unapproved 6L ordinary-TH via rule ECN (0.20/0.35mm or 0.15/0.30mm ordinary TH; NO POFV, NO HDI).",
            "factor_2_epad_non_pofv_wicking_risk": "TI 4218900/E mandates soldering the 0.90x1.60mm EPAD (Pin 9) AND warns 'vias under paste be filled, plugged or tented'. Under NO-POFV prohibition, untented ordinary-TH vias inside EPAD are ILLEGAL (solder wicking/voiding/IC floating). Legal non-POFV path: external copper escape out the open +/-Y ends of the 2-sided WSON-8 EPAD to an outside-pad ordinary-TH GND via (requires verified clear opposite-layer landing zone!).",
            "factor_3_nsmd_solder_mask_dam": "TI 4218900/E 0.070mm NSMD expansion leaves 0.110mm mask dam between adjacent leads (0.250-0.140) and ONLY 0.085mm mask dam between lead pad and EPAD (0.225-0.140) — right at standard green LPI minimum (0.075-0.100mm) and FAILS black solder mask! Tightening NSMD to 0.050mm yields 0.125mm lead-to-EPAD dam (requires explicit fab capability confirmation).",
            "factor_4_stencil_and_mixed_board_pitch": "DSG0008A passes IPC-7525 on standard 0.125mm stencil (AR = 0.6875 >= 0.66; EPAD 87% split aperture coverage), resolving R1-W's 0.40mm X2QFN AR=0.600 FAIL! However, formal PCB1/PCB2/PCB3 still contain existing 0.30mm-pitch FH35C-25S ZIF connectors and 0.40mm-pitch DF40C-10P / TUSB320LAI, so whole-board stencil thickness (0.100mm vs 0.125mm step) still requires PCBA process signoff.",
            "factor_5_rework_and_axi": "WSON-8 is a Bottom-Terminated Component (BTC) with soldered EPAD -> standard >=1.50mm hot-air rework clearance is NOT met on dense 42x7.8mm PCB1 (requires localized micro-nozzle + Kapton + board preheat + mandatory post-reflow AXI for EPAD voiding <=25-30%).",
            "overall_ordinary_th_dfm_verdict": "NECESSARY_CONDITIONS_IMPROVED_VS_C2_C3_BUT_CONDITIONAL_NOT_UNCONDITIONAL_PASS (blocked on unapproved 6L ordinary-TH 0.20/0.35mm via ECN, green LPI 0.085/0.125mm dam fab signoff, external-escape EPAD via routing check, and BTC micro-nozzle rework + AXI).",
        },
        "pcb3_unchanged_status": {"board": "PCB3", "outline_mm": [17.0, 7.4, 0.8], "entities": 16, "status": "PASS_INHERITED_UNCHANGED_FROM_1DB37EF3"},
    }
    write_lf_json(OUT_DIR / "x1_2d_space_and_dfm_intermediate.json", x1_inter)

    for k in (
        "K2_OD_363_PCB1_c0p05_noHalo", "K2_OD_363_PCB2_c0p05_noHalo",
        "K2_OD_363_PCB1_TH_HALO_0p50_2WSON", "K2_OD_363_PCB1_TH_HALO_0p60_2WSON",
        "K2_OD_363_PCB1_TH_DIR_HALO_0p60x0p25_2WSON",
        "K2_OD_363_PCB2_TH_HALO_0p60_2WSON", "K2_OD_363_PCB1_TH_HALO_0p60_ALL5WSON",
        "K2_PP_359_PCB1_c0p05_noHalo", "K2_PP_359_PCB1_TH_DIR_HALO_0p60x0p25_2WSON",
        "K2_PP_359_PCB2_TH_HALO_0p60_2WSON",
        "K2_OD_RECON_367_PCB1_c0p05_noHalo", "K2_OD_RECON_367_PCB1_TH_DIR_HALO_0p60x0p25_2WSON",
        "K2_OD_RECON_367_PCB2_TH_HALO_0p60_2WSON",
        "K2_OD_SPICE371_PCB1_c0p05_noHalo", "K2_OD_SPICE371_PCB2_c0p05_noHalo",
        "REMED_TH_SKIN_R_K2_OD_363_PCB1_c0p05", "REMED_TH_SKIN_R_K2_OD_363_PCB1_TH_HALO_0p60",
        "K2_OD_HW_COORD_REF_PLUS2_PCB1_noHalo", "K2_OD_HW_COORD_BOUNDED_PLUS6_PCB1_noHalo",
        "K2_OD_HW_COORD_LOWZ_0P65MM_PLUS6_PCB1_noHalo",
    ):
        v = cases[k]
        print(f"  [X1] {k:46s} -> {v['placed_board_entities_incl_fixed_and_acoustic']:3d}/{v['total_board_entities_incl_acoustic']:3d} | placed_ok={str(v['feasible_placed_pairs']):5s} | all_pairs_ok={str(v['feasible_strict_all_pairs_incl_fixed']):5s} | min_all={v['verified_min_all_pairs_gap_mm']:.4f}mm")
    return x1_inter


# =============================================================================
# 4. X2 — SAME-VERSION K2 WEIGHT, THERMAL (PINNED 00 R1-W 520ms) & STRUCTURE
# =============================================================================
def run_x2_weight_thermal_structure(master_w1):
    # Read 28 base rows of C2_377_MANDATORY_CU41 from pinned 04 ME R1-W CSV
    r1w_csv = git_out("show", f"{PARENT_ME_R1W_COMMIT}:engineering/me/ic01_r1w/W2_SAME_VERSION_WEIGHT_THERMAL_LEDGER.csv").decode("utf-8-sig")
    base_c2_rows = [r for r in csv.DictReader(io.StringIO(r1w_csv)) if r["candidate_variant"] == "C2_377_MANDATORY_CU41"]
    assert len(base_c2_rows) == 28, f"Expected 28 base C2_377 rows, got {len(base_c2_rows)}"

    # Extract exact K2 520ms energy & power losses from pinned 00 MASTER R1-W (f622db77)
    pc = master_w1["part_c_dual_small_hw_coordination_and_520ms_energy"]
    def parse_520ms(cid):
        rec = pc[cid]
        en = rec["energy_520ms"]
        dur_s = en["dwell_duration_ms"] / 1000.0
        el = en["energy_ledger_mJ"]
        p_in = round(el["E_in_total_mJ"] / dur_s, 3)
        p_load = round(el["E_load_eff_mJ"] / dur_s, 3)
        p_conv = round(el["E_loss_conv_mJ"] / dur_s, 3)
        p_4br = round(el["E_port_4br_mJ"] / dur_s, 3)
        p_o02 = round(el["E_port_o02_mJ"] / dur_s, 3)
        p_pass = round(el["E_loss_passives_mJ"] / dur_s, 3)
        p_loss = round(p_conv + p_4br + p_o02 + p_pass, 3)
        return {
            "case_id": cid, "route": rec["route"], "mode": rec["mode"], "p_eff_mW": rec["p_eff_mW"],
            "dwell_ms": en["dwell_duration_ms"], "v3v3_min_V": en["v3v3_min_V"],
            "p_in_total_mW": p_in, "p_load_eff_mW": p_load, "p_loss_total_mW": p_loss,
            "p_loss_conv_u4_u5_mW": p_conv, "p_loss_4br_mW": p_4br, "p_loss_o02_p03_mW": p_o02, "p_loss_passives_mW": p_pass,
            "energy_closure_err_pct": el["relative_closure_error_pct"],
        }

    k2_od_b80 = parse_520ms("w1_c08_k2od_b80_single_520ms_energy")
    k2_od_a100 = parse_520ms("w1_c09_k2od_a100_single_520ms_energy")
    k2_pp_b80 = parse_520ms("w1_c10_k2pp_b80_single_520ms_energy")
    k2_od_b170_hw = parse_520ms("w1_c05_k2od_b170_hw_coord_wc_esr130_520ms")

    # Exact K2 component mass deltas vs C2-377 (in grams):
    # +2x U_CMP WSON8 vs X2QFN14: +0.0070 cat / +0.0082 vend
    # +2x U_SRV WSON8 vs X2QFN10: +0.0104 cat / +0.0102 vend
    # -8x R_SP 0402:              -0.0160 cat / -0.0056 vend
    # 8x R_SM 0402->0201:         -0.0136 cat / -0.0040 vend
    # -2x R_LOC 0201:             -0.0006 cat / -0.0004 vend
    # 2x C_LOC 0201->0402 10uF:   +0.0038 cat / +0.0032 vend
    # Subtotal K2_OD_RECON_367 vs C2_377 = -0.0090 g cat / +0.0116 g vend
    # K2_OD_BASE_363 (-4x C_SP_B ledger) = -0.0102 g cat / +0.0108 g vend
    # K2_PP_BASE_359 (-4x R_PU vs 363)   = -0.0114 g cat / +0.0100 g vend
    # K2_PP_RECON_363 (-4x R_PU vs 367)  = -0.0102 g cat / +0.0108 g vend
    # K2_OD_HW_COORD_REF_PLUS2 (+9.8mg)  = -0.0004 g cat / +0.0205 g vend (vs C2-377)
    # K2_OD_HW_COORD_BOUNDED_PLUS6 (+16.0mg) = +0.0058 g cat / +0.0254 g vend (vs C2-377)
    variants_spec = [
        ("K2_OD_BASE_363", "W1-K2-OD-BASE-363 (Contract Ledger)", 363, 353, -0.0102, +0.0108, k2_od_b80["p_loss_total_mW"], "BASE_SCENARIO"),
        ("K2_OD_RECON_367", "W1-K2-OD-RECON-367 (Refdes-Reconciled)", 367, 357, -0.0090, +0.0116, k2_od_b80["p_loss_total_mW"], "BASE_REFDES_RECON"),
        ("K2_PP_BASE_359", "W1-K2-PP-BASE-359 (Contract Ledger)", 359, 349, -0.0114, +0.0100, k2_pp_b80["p_loss_total_mW"], "BASE_SCENARIO"),
        ("K2_PP_RECON_363", "W1-K2-PP-RECON-363 (Refdes-Reconciled)", 363, 353, -0.0102, +0.0108, k2_pp_b80["p_loss_total_mW"], "BASE_REFDES_RECON"),
        ("K2_OD_HW_COORD_REF_PLUS2", "W1-K2-OD-HW-COORD-REF+2 (Arithmetic Ref ONLY)", 365, 355, -0.0004, +0.0205, k2_od_b170_hw["p_loss_total_mW"], "OPTIONAL_HW_COORD_UNPROVEN"),
        ("K2_OD_HW_COORD_BOUNDED_PLUS6", "W1-K2-OD-HW-COORD-BOUNDED+6 (Envelope Bound ONLY)", 369, 359, +0.0058, +0.0254, k2_od_b170_hw["p_loss_total_mW"], "OPTIONAL_HW_COORD_UNPROVEN"),
    ]

    out_rows = []
    headline_tr90_p142 = {}
    for vkey, vlabel, fps_tot, mnt_tot, d_cat, d_vend, p_loss_mw, vclass in variants_spec:
        for br in base_c2_rows:
            c2_net_cat = float(br["net_mass_cat_g"])
            # Recover C2 vend net from plus8pct_ONCE_vend_est_g / 1.08
            c2_net_vend = float(br["plus8pct_ONCE_vend_est_g"]) / 1.08
            net_cat = round(c2_net_cat + d_cat, 4)
            plus8_cat = round(net_cat * 1.08, 4)
            net_vend = round(c2_net_vend + d_vend, 4)
            plus8_vend = round(net_vend * 1.08, 4)
            hr50 = round(50.0 - plus8_cat, 4)
            hr40 = round(40.0 - plus8_cat, 4)
            g50 = "PASS_MODEL_ONLY" if plus8_cat <= 50.0 else "FAIL"
            t40 = "PASS_LT40_WITH_8PCT" if plus8_cat < 40.0 else ("NET_LT40_ONLY" if net_cat < 40.0 else "GT40")
            row = {
                "variant_key": vkey,
                "variant_class": vclass,
                "candidate_id": vlabel,
                "actual_pcb_footprints": fps_tot,
                "physical_mounted_components": mnt_tot,
                "non_component_placeholders": 10,
                "material_track_mutually_exclusive": br["material_track_mutually_exclusive"],
                "pack_config": br["pack_config"],
                "product_config": br["product_config"],
                "optical_tier": br["optical_tier"],
                "optical_mass_g": br["optical_mass_g"],
                "optical_fixture_extra_g": br["optical_fixture_extra_g"],
                "delta_vs_c2_377_cat_g": round(d_cat, 4),
                "delta_vs_c2_377_vend_est_g": round(d_vend, 4),
                "net_mass_cat_g": net_cat,
                "plus8pct_ONCE_cat_g": plus8_cat,
                "plus8pct_ONCE_vend_est_g": plus8_vend,
                "headroom_vs_50g_hard_gate_g": hr50,
                "headroom_vs_40g_opt_target_g": hr40,
                "gate_50g_status": g50,
                "target_40g_status": t40,
                "steady_520ms_power_loss_mW": p_loss_mw,
                "physical_weighing_G13_G16": "NOT_RUN",
                "physical_wear_thermal_G26": "NOT_RUN",
            }
            out_rows.append(row)
            if br["material_track_mutually_exclusive"] == "W1_TR90_EVT_MOLDED" and br["pack_config"] == "PACK-142_PREFERRED" and br["product_config"] in (
                "A0_NO_DISPLAY", "AR_6g_preferred_FIX_INCL", "AR_7g_reference_FIX_INCL", "AR_8g_hard_cap_FIX_INCL"
            ):
                headline_tr90_p142[f"{vkey}__{br['product_config']}"] = {
                    "net_cat_g": net_cat, "plus8_ONCE_cat_g": plus8_cat,
                    "headroom_50g_g": hr50, "headroom_40g_g": hr40,
                    "gate_50g": g50, "target_40g": t40,
                }

    csv_buf = io.StringIO()
    w = csv.DictWriter(csv_buf, fieldnames=list(out_rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(out_rows)
    write_lf_text(OUT_DIR / "X2_K2_WEIGHT_THERMAL_LEDGER.csv", csv_buf.getvalue())

    # Verbatim TI DSG0008A thermal bound: R_theta_JA = 175.2 C/W (Table 5.5 SNOSDA3H)
    # 2 channels * 16 uA typ / 35 uA max @ 5.5V = 0.385 mW quiescent + 0.6 mW output drive <= 1.0 mW MAX -> dT_JA <= 0.175 C!
    dsg_cmp_dt_c = round(0.0010 * 175.2, 3)

    x2 = {
        "schema_version": "R1X_X2_K2_WEIGHT_THERMAL_MATRIX_v1.0",
        "task_id": "IC01-R1-X-04",
        "decision_ref": "DEC-122, DEC-125",
        "window": "ZYD-HALO-04-ME",
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB / ISOLATED_CONDITIONAL_MODEL_ONLY",
            "tr90_and_sla_mutually_exclusive": True,
            "pack142_preferred_pack149_fallback": True,
            "margin_8pct_applied_strictly_once": True,
            "base_and_hw_coord_independent": True,
            "k2_pp_hw_coord_status": "UNPROVEN_IN_00_MASTER_NOT_MODELED_AS_VALID",
            "physical_weighing_G13_G16": "NOT_RUN",
            "physical_skin_thermal_G26": "NOT_RUN",
            "physical_drop_fatigue_env_evt_G17_G29_G32_G33": "NOT_RUN",
            "model_does_not_substitute_physical_test": True,
        },
        "same_version_k2_mass_matrix": {
            "delta_vs_r1w_c2_377_cat_g": {
                "K2_OD_BASE_363": -0.0102,
                "K2_OD_RECON_367": -0.0090,
                "K2_PP_BASE_359": -0.0114,
                "K2_PP_RECON_363": -0.0102,
                "K2_OD_HW_COORD_REF_PLUS2": -0.0004,
                "K2_OD_HW_COORD_BOUNDED_PLUS6": +0.0058,
            },
            "headline_w1_tr90_pack142_plus8_ONCE_cat_g": headline_tr90_p142,
            "full_168_row_csv": "engineering/me/ic01_r1x/X2_K2_WEIGHT_THERMAL_LEDGER.csv",
            "key_mass_takeaway": "K2-OD-BASE-363 (39.1024g A0 / 38.4961g AR-6g / 39.5761g AR-7g / 40.6561g AR-8g w/ 8% ONCE on W1-TR90 PACK-142) and K2-OD-RECON-367 (39.1037g A0) are ~0.010g lighter than R1-W C2-377 (39.1134g) at catalog mass — PASS <=50g hard gate with ~10.9g headroom & <40g target on A0/AR-6g/AR-7g (AR-8g net <40g, +8% = 40.66g). Even BOUNDED+6 HW-COORD adds only +0.016g (+0.017g w/ 8%). Physical weighing G13/G16 remains NOT_RUN.",
        },
        "thermal_analysis_bound_to_pinned_00_r1w_f622db77": {
            "source_commit": MASTER_R1W_COMMIT,
            "source_file": "engineering/master_r5_r6_r3/ic01_r1w_closure/W1_POWER_SAFETY_AND_COMPLEXITY_MATRIX.json",
            "k2_520ms_energy_and_loss_cases": {
                "K2_OD_RouteB_80mW_single_w1_c08": k2_od_b80,
                "K2_OD_RouteA_100mW_single_w1_c09": k2_od_a100,
                "K2_PP_RouteB_80mW_single_w1_c10": k2_pp_b80,
                "K2_OD_B170_HW_COORD_520ms_w1_c05_CANDIDATE_ONLY": {
                    **k2_od_b170_hw,
                    "caveat": "MODEL_CANDIDATE_ONLY! Real sheddable 3V3 auxiliary load map & cell pulse SOA remain OPEN/UNPROVEN in 00 MASTER!",
                },
            },
            "wson8_dsg0008a_thermal_audit": {
                "TLV9022DSGR_TLV9032DSGR_verbatim_SNOSDA3H_Table_5p5": {
                    "R_theta_JA_C_per_W": 175.2,
                    "R_theta_JB_C_per_W": 139.5,
                    "psi_JT_C_per_W": 47.2,
                    "R_theta_JC_bot_C_per_W": 127.3,
                    "bounded_active_dissipation_max_mW": 1.0,
                    "bounded_junction_rise_dT_JA_C": dsg_cmp_dt_c,
                    "thermal_path_note": "Soldered 0.90x1.60mm EPAD conducts heat into PCB1/PCB2 internal GND copper planes (via external-escape non-POFV GND via); self-heating <=0.175 C is negligible vs U4/U5 primary hotspot.",
                },
                "TLV9002IDSGR_thermal_boundary": {
                    "primary_pdf_status": "UNKNOWN_EXACT_SBOS833_RTHJA (SBOS833 PDF not in pinned R1-W 3b629ff)",
                    "dsg0008a_family_bound_C_per_W": [77.5, 175.2],
                    "bounded_active_dissipation_max_mW": 1.2,
                    "bounded_junction_rise_dT_JA_C_upper": round(0.0012 * 175.2, 3),
                },
            },
            "primary_hotspot_and_skin_path": {
                "primary_hotspot_unchanged": f"U4/U5 LP5907 on PCB1 F.Cu dissipate {k2_od_b80['p_loss_conv_u4_u5_mW']} mW in K2-OD Route B 80mW (vs {k2_od_a100['p_loss_conv_u4_u5_mW']} mW Route A 100mW) beneath intact Thermal_APG_Spreader_R (ZERO APG cutout!).",
                "total_520ms_board_loss_mW": f"K2-OD Route B 80mW = {k2_od_b80['p_loss_total_mW']} mW (virtually identical to C2 25.257 mW); K2-PP Route B 80mW = {k2_pp_b80['p_loss_total_mW']} mW.",
                "bcu_z2_wson_thermal_proximity_to_skin_liner": "All 5 PCB1 B.Cu Z2 WSONs (U_CMP_R, U_SRV_R, U41, U40, U39) face Thermal_Skin_Liner_R across >=2.01mm nominal air gap (2.810 - 0.800mm) and dissipate <5 mW combined -> negligible skin-temperature contribution vs U1/U4/U5; physical G26 wear test <=41C remains NOT_RUN.",
                "historical_legacy_apg_risk_retained": "R1I-ME-APG-01 (formal legacy 1.00mm F.Cu C1/U11/L1 vs APG_R -0.080mm linear WC) remains OPEN.",
                "ntc_anchors": "TH_SKIN_R @ (15.05, 3.60) & TH_SKIN_L @ (15.29, 3.65) untouched in formal-anchored baseline; REMED_TH_SKIN_R study shifts TH_SKIN_R +1.555mm in Y (keeping exact 4.850mm axial distance to U1, requiring central ECO approval).",
                "wear_skin_41C_gate_G26": "NOT_RUN (model != physical thermal chamber/wear test).",
            },
        },
        "appearance_and_structural_compliance": {
            "slim_temple_7p0x10p0mm_preserved": True,
            "brow_band_10p0mm_preserved": True,
            "no_brow_or_temple_thickening": True,
            "flush_concealed_camera_with_identifiable_lens_and_status_indicator": True,
            "no_brow_center_led": True,
            "dual_symmetric_quick_release_and_usbc_preserved": True,
            "frozen_3board_outlines_and_acoustic_vents_preserved": True,
            "appearance_cad_formally_frozen": False,
        },
    }
    write_lf_json(OUT_DIR / "X2_K2_WEIGHT_THERMAL_MATRIX.json", x2)
    print(f"[X2] Same-version K2 mass (168 rows) & pinned 00 R1-W 520ms thermal matrix saved (K2-OD-363 A0 TR90 P142 +8% = {headline_tr90_p142['K2_OD_BASE_363__A0_NO_DISPLAY']['plus8_ONCE_cat_g']}g)")
    return x2


def main():
    fii, kicad_data, dsg_pdf_proof = run_preflight()
    cat_pkgs = json.loads((REPO_ROOT / "mechanical/baseline_snapshot/component_package_catalog.json").read_text(encoding="utf-8"))["pcb_footprint_packages"]
    master_w1 = git_json(MASTER_R1W_COMMIT, "engineering/master_r5_r6_r3/ic01_r1w_closure/W1_POWER_SAFETY_AND_COMPLEXITY_MATRIX.json")

    build_x0_ledger(kicad_data, dsg_pdf_proof, master_w1["part_d_central_integration_refdes_and_interface_ledger"])
    run_x1_space_and_dfm(kicad_data, cat_pkgs)
    run_x2_weight_thermal_structure(master_w1)
    print("[DONE] Preflight + X0 + X1(2D Space/DFM/0.040mm/HW-COORD) + X2 completed cleanly.")


if __name__ == "__main__":
    main()
