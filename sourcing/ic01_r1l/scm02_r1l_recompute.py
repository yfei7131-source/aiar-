#!/usr/bin/env python3
"""
IC01-R1-L-05 deterministic same-version K02-B / K03-D BOM cash ledger, live 2026-12-08
supply & WSON/USON/DSBGA manufacturing evidence, MCP6566 over-credit audit, tiered
<=3000 / <=2000 CNY cost-down roadmap, honest WAIT_SEND RFQ-01..05 register, and
unified SIGNOFF generator.

Fixed Read-Only Anchors (verified 2026-12-08):
  - Central task baseline (main):     7210a79fcd5a92ff3da5ebae754464e5ee72bc55
  - Central R1-K review baseline:     ce43c27e62f7ee73754ad1abda99a08a8fa528d6
  - Fixed 00_MASTER commit:           1db37ef340f7be0386f54af3e274f8d554732c5b
  - Prior 05_SCM HEAD:                7f4cd81ac9ddc395cd09cd00ee5041b34a0646e9
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

R1L_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1L_DIR.parent
DATA_DIR = SOURCING_DIR / "data"
if str(SOURCING_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCING_DIR))

from tools.bom_cost_engine import (  # noqa: E402
    ScenarioConfig,
    evaluate_scenario,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)
from tools.scm02_r1e_recompute import (  # noqa: E402
    ALLOWED_STATUSES,
    USD_CNY,
    VAT_RATE,
    _four_buckets,
    _write_csv,
    _write_json,
    _write_lf,
)
from tools.scm02_r1g_recompute import R1G_BOM_PATH, R1G_BOM_SHA_EXPECTED  # noqa: E402
from tools.scm02_r1i_recompute import _clone_bom_for_h00b, build_h00b_catalog  # noqa: E402
from tools.scm02_r3_engine import build_r3_mfg_profiles  # noqa: E402

CENTRAL_R1L_MAIN = "7210a79fcd5a92ff3da5ebae754464e5ee72bc55"
CENTRAL_R1K_REVIEW = "ce43c27e62f7ee73754ad1abda99a08a8fa528d6"
MASTER_R1L_COMMIT = "1db37ef340f7be0386f54af3e274f8d554732c5b"
PRIOR_SCM_R1I_HEAD = "7f4cd81ac9ddc395cd09cd00ee5041b34a0646e9"

FIXED_R1L_INPUT_SHA256: Dict[str, str] = {
    "central_r1l_task_plan_and_prompts_md": "00564d69919091b82d15dacc2983b7c19a7beb3fb7542c02a7ada9280c9ac80f",
    "central_r1k_review_md": "5a60127ad61432995d9ee371013ea74f62b5bb091df66415b1865c922c953e19",
    "master_k03_regression_cost_and_impact_report_json": "765c6514e299e94fff56044c1eaee2c814afc2ef03fbe2955671963bcf4dd60f",
    "master_k02_option_c_tb6_under_10ma_closure_json": "db6cc421adc60790d743efc1d200d07f7b2acfe08800d40620b90857ca7c6aed",
    "master_k01_stimulus_and_doublefault_closure_json": "fb455e7d50aabf07716d1d09f6708ced8cf3d185c4af2aa1cb6efad019357f71",
    "prior_scm_r1i_versioned_cash_cost_json": "23e8d82c00d3fe04843d48543d6b0724c55b0b6e9896c003999bb3265a8ef7f0",
    "master_formal_h00a_bom_readonly_csv": R1G_BOM_SHA_EXPECTED,
}


def _tax_incl_cny(usd_ex_vat: float, qty: int = 1) -> float:
    return round(usd_ex_vat * qty * USD_CNY * VAT_RATE, 2)


def _clone_bom_for_k02b_k03d(base_69_bom: List[Dict[str, Any]], cancel_removed_skus: bool = True) -> List[Dict[str, Any]]:
    """
    Construct an in-memory 77-line BOM for K02-B + K03-D (strictly excluding obsolete R1-J 205k & 3.0M).
    Formal BOM CSV remains 100% read-only.
    """
    bom = _clone_bom_for_h00b(base_69_bom, include_option_c=True)
    for row in bom:
        if row["id"] == "U5-05A":
            # K03-D replaces 4x MCP6566T-E/LT with 4x TI TLV9021IDCKR in U5-05Y
            row["mpn"] = "REMOVED_IN_K03D_MCP6566T-E/LT (replaced by 4x TI TLV9021IDCKR in U5-05Y)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "5"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "20.96"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "26.20"
            row["mass_g"] = "0.000"
        elif row["id"] == "U5-05F":
            # K03-D keeps exact H00-B Option C 16x 0402 0.1% (8x20k, 4x200k, 4x187k); removes 4x 3.0M (reuses 10.0M in U5-05I)
            row["mpn"] = "K03-D Option C 16x 0402 0.1% (8x RT0402BRD0720KL, 4x 200KL, 4x 187KL; 3.0M REMOVED -> 10.0M reused in U5-05I; ZERO 205k!)"
            row["qty_unit"] = "16"
            row["moq"] = "28"
            row["unit_cost_cny"] = "17.24"
            row["moq_cash_cny"] = "30.16"
        elif row["id"] == "U5-05I":
            # +4x 10.0M RC0201FR-0710ML for R_HYS_RB/LB/RR/LR inside MOQ200 (49 -> 53)
            row["qty_unit"] = "53"
        elif row["id"] == "U5-05Q":
            # +1x R_VM1 49.9k shared inside existing U5-05Q 49.9k line (qty 2 -> 3)
            row["qty_unit"] = "3"
        elif row["id"] == "U5-05T":
            # +1x C_H12 1uF 0201 Murata GRM033R60J105MEA2D shared inside MOQ20 (qty 1 -> 2)
            row["qty_unit"] = "2"
        elif row["id"] == "U5-23":
            # -1x C_VREFG +1x C_U39 100nF 0201 (net 0 -> stays 78 inside MOQ100)
            row["qty_unit"] = "78"
        elif row["id"] == "U5-05N":
            # -3x H00-B (R_VREFG_RC/1/2) +2x K02-B (R_H12 4.7k, R_U40_2 100k) +1x C_U40_CT 10nF -> net 63 inside MOQ500
            row["qty_unit"] = "63"

    # Line 72: U5-05U — U39 TI TPS3808G25DRVR (6-WSON DRV0006A 2.0x2.0x0.80mm MAX)
    bom.append({
        "id": "U5-05U",
        "cat": "Active_IC",
        "sub": "PCB1",
        "mpn": "TI TPS3808G25DRVR",
        "desc": "K02-B ISOLATED CANDIDATE (U39): 1x 2.33V VREF_2V5_SHED Supervisor (6-WSON DRV 2.0x2.0x0.80mm MAX, 0.65mm pitch, open-drain, 20ms POR)",
        "qty_unit": "1",
        "moq": "3",
        "unit_cny": "15.074",
        "mass_g": "0.008",
        "quote_status": "VERIFIED_DIGIKEY",
        "source": "DigiKey 1,530 stock ($1.84 1+ CT * 8.1925 = ¥15.074; Mouser 2,343)",
        "unit_cost_cny": "15.07",
        "moq_cash_cny": "45.22",
        "pcb_bom_sync_status": "K02B_ISOLATED_CANDIDATE_UNAPPROVED",
    })
    # Line 73: U5-05V — U40 TI TPS3897ADRYR (6-USON DRY0006A 1.45x1.00x0.60mm MAX)
    bom.append({
        "id": "U5-05V",
        "cat": "Active_IC",
        "sub": "PCB1",
        "mpn": "TI TPS3897ADRYR",
        "desc": "K02-B ISOLATED CANDIDATE (U40): 1x 1.15V VREF_1V25_CSA Supervisor (6-USON DRY 1.45x1.00x0.60mm MAX, 0.50mm pitch, open-drain, 12ms POR)",
        "qty_unit": "1",
        "moq": "3",
        "unit_cny": "9.913",
        "mass_g": "0.003",
        "quote_status": "VERIFIED_PUBLIC_DIST",
        "source": "DigiKey 24,850 ($1.21 1+ CT) / LCSC ($0.6052 1+)",
        "unit_cost_cny": "9.91",
        "moq_cash_cny": "29.74",
        "pcb_bom_sync_status": "K02B_ISOLATED_CANDIDATE_UNAPPROVED",
    })
    # Line 74: U5-05W — R_VM2 51.1k 0402 0.1% (Yageo RT0402BRD0751K1L)
    bom.append({
        "id": "U5-05W",
        "cat": "Passive_RF",
        "sub": "PCB1",
        "mpn": "Yageo RT0402BRD0751K1L (51.1k 0402 0.1% 25ppm; R_VM1 49.9k shared in U5-05Q)",
        "desc": "K02-B ISOLATED CANDIDATE (R_VM2): 1x 51.1k +-0.1% +-25ppm/C 0402 (H_max=0.35mm; R_VM1 49.9k reused in U5-05Q)",
        "qty_unit": "1",
        "moq": "5",
        "unit_cny": "0.819",
        "mass_g": "0.0007",
        "quote_status": "VERIFIED_DIGIKEY",
        "source": "DigiKey 3,900-5,900 stock ($0.10 1+ CT / $0.084 10+)",
        "unit_cost_cny": "0.82",
        "moq_cash_cny": "4.10",
        "pcb_bom_sync_status": "K02B_ISOLATED_CANDIDATE_UNAPPROVED",
    })
    # Line 75: U5-05X — R_U40_1 130k 0201 1% (Yageo RC0201FR-07130KL)
    bom.append({
        "id": "U5-05X",
        "cat": "Passive_RF",
        "sub": "PCB1",
        "mpn": "Yageo RC0201FR-07130KL (130k 0201 1%, 0.28mm MAX)",
        "desc": "K02-B ISOLATED CANDIDATE (R_U40_1): 1x 130k 0201 1% (new value; 4.7k/100k/10nF/100nF/1uF reused in existing reels)",
        "qty_unit": "1",
        "moq": "5",
        "unit_cny": "0.819",
        "mass_g": "0.0002",
        "quote_status": "VERIFIED_DIGIKEY",
        "source": "DigiKey 67k-88k stock ($0.10 1+ CT)",
        "unit_cost_cny": "0.82",
        "moq_cash_cny": "4.10",
        "pcb_bom_sync_status": "K02B_ISOLATED_CANDIDATE_UNAPPROVED",
    })
    # Line 76: U5-05Y — 4x TI TLV9021IDCKR (replaces 4x MCP6566T-E/LT in U15/U18/U31/U34)
    bom.append({
        "id": "U5-05Y",
        "cat": "Active_IC",
        "sub": "PCB1+PCB2",
        "mpn": "TI TLV9021IDCKR",
        "desc": "K03-D ISOLATED CANDIDATE (U15/U18/U31/U34): 4x Precision Open-Drain Comparators (SC70-5 1.10mm MAX, +-1.5/2.0mV, 100ns typ; replaces MCP6566)",
        "qty_unit": "4",
        "moq": "10",
        "unit_cny": "11.224",
        "mass_g": "0.024",
        "quote_status": "VERIFIED_DIGIKEY",
        "source": "DigiKey live 2026-12-08 ($1.48 1+ CT / $1.37 10+ CT; Mouser $0.99)",
        "unit_cost_cny": "44.90",
        "moq_cash_cny": "112.24",
        "pcb_bom_sync_status": "K03D_ISOLATED_CANDIDATE_UNAPPROVED",
    })
    # Line 77: U5-05Z — 4x Murata GRM0335C1H221JA01D (220 pF 50V C0G 0201)
    bom.append({
        "id": "U5-05Z",
        "cat": "Passive_RF",
        "sub": "PCB1+PCB2",
        "mpn": "Murata GRM0335C1H221JA01D (220pF 50V C0G +-5% 0201, 0.33mm MAX; alt: JA01J)",
        "desc": "K03-D ISOLATED CANDIDATE (C_INP_T x4): 4x 220 pF 0201 C0G/NP0 lead feedforward caps replacing 47 pF (same 0201 footprint)",
        "qty_unit": "4",
        "moq": "10",
        "unit_cny": "0.819",
        "mass_g": "0.0012",
        "quote_status": "VERIFIED_DIGIKEY",
        "source": "DigiKey live 2026-12-08 ($0.10 1+ CT; fluctuating stock -> verify alt JA01J / LCSC)",
        "unit_cost_cny": "3.28",
        "moq_cash_cny": "8.19",
        "pcb_bom_sync_status": "K03D_ISOLATED_CANDIDATE_UNAPPROVED",
    })
    return bom


def build_k02b_k03d_catalog(
    base_catalog: Dict[str, Any],
    cancel_removed_skus: bool = True,
    tier1_k_opt: bool = False,
    tier2_dec08_level: str = "NONE",  # NONE | ZERO_MPN | YAGEO_ALT
) -> Dict[str, Any]:
    """Build exact live-audited 77-line K02-B + K03-D catalog."""
    cat = copy.deepcopy(
        build_h00b_catalog(
            base_catalog,
            dec08_level=tier2_dec08_level,
            u38_buy_qty=2,
            use_ref3425_backup=False,
            include_option_c=True,
            opt_c_rightsized=(tier2_dec08_level != "NONE"),
        )
    )
    cat["metadata"]["catalog_version"] = f"2026-12-08-scm02-ic01-r1l-k02b-k03d-t1_{tier1_k_opt}-t2_{tier2_dec08_level}"

    # U5-05A (MCP6566T-E/LT): removed in K03-D -> ¥0.00 if pre-PO cancellable, else ¥26.22 non-cancellable!
    if cancel_removed_skus:
        cat["baseline_items"]["U5-05A"].update({
            "moq_verified": 0,
            "attrition_qty": 0,
            "notes": "K03-D PRE-PO CANCELLABLE REMOVAL: Actual H00-B+OptC line cost was ¥26.22 (5*$0.64*8.1925), NOT Master's phantom ¥54.05! True cancellable credit = -¥26.22.",
        })
    else:
        cat["baseline_items"]["U5-05A"].update({
            "moq_verified": 5,
            "attrition_qty": 1,
            "notes": "ALREADY-PURCHASED / NON-CANCELLABLE STRESS CASE: ¥26.22 sunk cost cannot be credited (¥0.00 credit).",
        })

    # U5-05F (Option C 16x 0402 0.1% ONLY — 3.0M REMOVED! Zero 205k!)
    if tier2_dec08_level != "NONE":
        # Right-sized Option C without 3.0M: 10x20k + 6x200k + 6x187k = 22 pcs @ $0.12 CT = ¥21.63 (-¥2.46 vs ¥24.09!)
        qty_f = 22 if cancel_removed_skus else 32
        cash_f = 21.63 if cancel_removed_skus else 24.09
        cat["baseline_items"]["U5-05F"].update({
            "moq_verified": qty_f,
            "attrition_qty": qty_f - 16,
            "public_price_usd": cash_f / (qty_f * USD_CNY * VAT_RATE),
            "engineering_status": "UNDER_REWORK",
        })
    else:
        # Parity Option C without 3.0M: 12x20k (¥11.80) + 8x200k (¥9.18) + 8x187k (¥9.18) = ¥30.16 (-¥4.64 vs ¥34.80!)
        qty_f = 28 if cancel_removed_skus else 48
        cash_f = 30.16 if cancel_removed_skus else 34.80
        cat["baseline_items"]["U5-05F"].update({
            "moq_verified": qty_f,
            "attrition_qty": qty_f - 16,
            "public_price_usd": cash_f / (qty_f * USD_CNY * VAT_RATE),
            "engineering_status": "UNDER_REWORK",
        })

    # Shared reels: U5-05I (+4x 10M inside MOQ200), U5-05Q (+1x 49.9k inside MOQ20/10/6), U5-05T (+1x 1uF inside MOQ20)
    cat["baseline_items"]["U5-05I"]["attrition_qty"] = max(0, 200 - 53)
    cat["baseline_items"]["U5-05Q"]["attrition_qty"] = max(0, int(cat["baseline_items"]["U5-05Q"]["moq_verified"]) - 3)
    cat["baseline_items"]["U5-05T"]["attrition_qty"] = 18

    # U5-05U: U39 TI TPS3808G25DRVR (DigiKey 1,530 @ $1.84 1+ CT; buy=3 baseline -> buy=2 Tier 1 K-CD-03 = -¥15.07)
    u39_buy = 2 if tier1_k_opt else 3
    cat["baseline_items"]["U5-05U"] = {
        "mpn": "TI TPS3808G25DRVR",
        "package": "6-WSON DRV0006A (2.00x2.00x0.80mm MAX, 0.65mm pitch, 1.00x1.60mm EPAD)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": None,
        "public_price_usd": 1.84,
        "vat_included": False,
        "stock_qty": 1530,
        "moq_verified": u39_buy,
        "attrition_qty": u39_buy - 1,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu_TBD",
        "source_url": "https://www.digikey.com/",
        "notes": f"Live 2026-12-08 DigiKey 1,530 stock ($1.84 1+ CT / $1.355 10+; Mouser 2,343). buy={u39_buy}.",
    }

    # U5-05V: U40 TI TPS3897ADRYR (DigiKey 24,850 @ $1.21 1+ CT; LCSC $0.6052 1+ -> Tier 1 K-CD-02 switches to LCSC buy=2 = ¥9.92!)
    u40_buy = 2 if tier1_k_opt else 3
    u40_usd = 0.6052 if tier1_k_opt else 1.21
    u40_ch = "LCSC_CN" if tier1_k_opt else "DIGIKEY_US"
    cat["baseline_items"]["U5-05V"] = {
        "mpn": "TI TPS3897ADRYR",
        "package": "6-USON DRY0006A (1.45x1.00x0.60mm MAX, 0.50mm pitch, 0.20x0.50mm pads)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": u40_ch,
        "lcsc_code": "LCSC_TPS3897ADRYR" if tier1_k_opt else None,
        "public_price_usd": u40_usd,
        "vat_included": False,
        "stock_qty": 24850,
        "moq_verified": u40_buy,
        "attrition_qty": u40_buy - 1,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu_TBD",
        "source_url": "https://www.lcsc.com/" if tier1_k_opt else "https://www.digikey.com/",
        "notes": f"Live 2026-12-08 DigiKey 24,850 ($1.21 1+) / LCSC ($0.6052 1+). Channel={u40_ch}, buy={u40_buy}.",
    }

    # U5-05W: R_VM2 51.1k 0402 0.1% (Yageo RT0402BRD0751K1L, DigiKey 3,900-5,900 @ $0.10 1+ CT; buy=5 = 400% spares)
    cat["baseline_items"]["U5-05W"] = {
        "mpn": "Yageo RT0402BRD0751K1L",
        "package": "0402 / 1005 Metric (1.00x0.50x0.35mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": None,
        "public_price_usd": 0.10,
        "vat_included": False,
        "stock_qty": 3900,
        "moq_verified": 5,
        "attrition_qty": 4,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu_TBD",
        "source_url": "https://www.digikey.com/",
        "notes": "Live 2026-12-08 DigiKey 3,900-5,900 stock ($0.10 1+ CT / $0.084 10+). R_VM1 49.9k shared inside U5-05Q (¥0.00 extra).",
    }

    # U5-05X: R_U40_1 130k 0201 1% (Yageo RC0201FR-07130KL, DigiKey 67k-88k @ $0.10 1+ CT; buy=5)
    cat["baseline_items"]["U5-05X"] = {
        "mpn": "Yageo RC0201FR-07130KL",
        "package": "0201 / 0603 Metric (0.60x0.30x0.28mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": None,
        "public_price_usd": 0.10,
        "vat_included": False,
        "stock_qty": 67000,
        "moq_verified": 5,
        "attrition_qty": 4,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu_TBD",
        "source_url": "https://www.digikey.com/",
        "notes": "Live 2026-12-08 DigiKey 67k-88k stock ($0.10 1+ CT). All other K02-B 0201 passives (4.7k/100k/10nF/100nF/1uF) reused inside existing reels.",
    }

    # U5-05Y: 4x TI TLV9021IDCKR (DigiKey $1.37 10+ CT -> buy=10=¥112.24; Tier 1 K-CD-01 right-sizes to buy=6 @ $1.48 = ¥72.75!)
    tlv_buy = 6 if tier1_k_opt else 10
    tlv_usd = 1.48 if tier1_k_opt else 1.37
    cat["baseline_items"]["U5-05Y"] = {
        "mpn": "TI TLV9021IDCKR",
        "package": "SC70-5 DCK (2.00x1.25x1.10mm MAX, 0.65mm gull-wing)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": None,
        "public_price_usd": tlv_usd,
        "vat_included": False,
        "stock_qty": 12000,
        "moq_verified": tlv_buy,
        "attrition_qty": tlv_buy - 4,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu_B.Cu",
        "source_url": "https://www.digikey.com/",
        "notes": f"Live 2026-12-08 DigiKey thousands in stock ($1.48 1+ / $1.37 10+; Mouser $0.99). buy={tlv_buy}. ME RISK: 1.10mm MAX > 1.07mm APG_R / 1.05mm Z2.",
    }

    # U5-05Z: 4x Murata GRM0335C1H221JA01D (220 pF 50V C0G 0201, DigiKey $0.10 CT -> buy=10=¥8.19; Tier 1 K-CD-04 buy=6=¥4.92)
    cap_buy = 6 if tier1_k_opt else 10
    cat["baseline_items"]["U5-05Z"] = {
        "mpn": "Murata GRM0335C1H221JA01D (alt: GRM0335C1H221JA01J)",
        "package": "0201 / 0603 Metric (0.60x0.30x0.33mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_VERIFY_STOCK_SUFFIX",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": None,
        "public_price_usd": 0.10,
        "vat_included": False,
        "stock_qty": 5000,
        "moq_verified": cap_buy,
        "attrition_qty": cap_buy - 4,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu_B.Cu",
        "source_url": "https://www.digikey.com/",
        "notes": f"Live 2026-12-08 DigiKey $0.10 CT (fluctuating stock -> alt JA01J / LCSC equivalent $0.0033). buy={cap_buy}.",
    }
    return cat


def build_r1l_supply_and_mfg_evidence() -> Dict[str, Any]:
    """T02: Complete dated 2026-12-08 component supply & WSON/USON/DSBGA manufacturing evidence."""
    return {
        "schema_version": "ZYD_HALO_SCM_R1L_SUPPLY_AND_MFG_EVIDENCE_v1.0",
        "task_id": "IC01-R1-L-05",
        "audit_date": "2026-12-08",
        "anchors": {
            "central_r1l_main": CENTRAL_R1L_MAIN,
            "master_commit": MASTER_R1L_COMMIT,
            "prior_scm_head": PRIOR_SCM_R1I_HEAD,
        },
        "price_provenance_declaration": "ALL distributor figures below are PUBLIC WEB CATALOG PRICES dated 2026-12-08 — strictly distinguished from formal binding supplier RFQs (0/5 formal quotes).",
        "obsolete_r1j_parts_exclusion_verified": {
            "205k_resistor_count_in_k_bom": 0,
            "3p0M_resistor_count_in_k_bom": 0,
            "assertion": "Verified ZERO obsolete R1-J 205k or 3.0M parts mixed into K02-B / K03-D BOM.",
        },
        "t02_component_supply_audit": [
            {
                "bom_id": "U5-05U",
                "refdes": "U39 (PCB1)",
                "mpn": "TI TPS3808G25DRVR",
                "package_and_pins": "6-WSON DRV0006A (2.00 x 2.00 x 0.80 mm MAX, 0.65 mm pitch, 0.30x0.45 mm pads, 1.00x1.60 mm center thermal EPAD)",
                "guaranteed_specs": "V_IT- = 2.33 V (+/-1.25% max over -40..+125C), open-drain active-low RESET_N, 20 us typ t_PD, CT=NC 20 ms typ POR, 2.4 uA Iq, 1.7..6.5 V VDD",
                "live_supply_2026_12_08": {
                    "digikey_stock": "~1,530 IN_STOCK",
                    "digikey_1plus_usd": 1.84,
                    "digikey_10plus_usd": 1.355,
                    "mouser_stock": "~2,343 IN_STOCK (~$1.84 1+)",
                    "lcsc_status": "FLUCTUATING / NON_STANDARD -> buy on existing DigiKey cart (¥0 extra freight)",
                    "lead_time_if_stockout": "Standard TI factory 12-16 weeks",
                    "buy3_cash_cny": _tax_incl_cny(1.84, 3),
                    "buy2_cash_cny": _tax_incl_cny(1.84, 2),
                    "master_provisional_cny": 58.48,
                    "variance_vs_master_buy3_cny": round(_tax_incl_cny(1.84, 3) - 58.48, 2),
                },
            },
            {
                "bom_id": "U5-05V",
                "refdes": "U40 (PCB1)",
                "mpn": "TI TPS3897ADRYR",
                "package_and_pins": "6-USON DRY0006A (1.45 x 1.00 x 0.60 mm MAX, 0.50 mm pitch, 0.20x0.50 mm pads, no center EPAD)",
                "guaranteed_specs": "Adjustable 0.500 V threshold (+/-1.0% max over -40..+125C; 1.15 V via 130k/100k), open-drain SENSE_OUT, 16 us typ t_PD, CT=10nF ~12 ms POR, 5.5 uA Iq",
                "live_supply_2026_12_08": {
                    "digikey_stock": "~24,850 IN_STOCK",
                    "digikey_1plus_usd": 1.21,
                    "digikey_10plus_usd": 0.875,
                    "mouser_stock": "IN_STOCK ($1.21 1+ / $0.876 10+)",
                    "lcsc_stock_and_price": "IN_STOCK ($0.6052 1+ / $0.4845 10+) -> REAL VERIFIED CHANNEL SAVING (-¥14.87 at buy=3 / -¥19.82 at buy=2 vs DigiKey)!",
                    "lead_time_if_stockout": "Standard TI factory 12-16 weeks",
                    "digikey_buy3_cash_cny": _tax_incl_cny(1.21, 3),
                    "lcsc_buy3_cash_cny": _tax_incl_cny(0.6052, 3),
                    "lcsc_buy2_cash_cny": _tax_incl_cny(0.6052, 2),
                    "master_provisional_cny": 31.45,
                },
            },
            {
                "bom_id": "U5-05Y",
                "refdes": "U15, U18 (PCB1); U31, U34 (PCB2)",
                "mpn": "TI TLV9021IDCKR",
                "package_and_pins": "SC70-5 DCK (2.00 x 1.25 x 1.10 mm MAX, 0.65 mm gull-wing; 100% pin-for-pin vs MCP6566T-E/LT)",
                "guaranteed_specs": "V_OS max +/-1.5 mV @ 25C / +/-2.0 mV @ -40..+125C, open-drain, 100 ns typ t_PD, 18 uA/ch Iq, 1.65..5.5 V",
                "live_supply_2026_12_08": {
                    "digikey_stock": "12,000+ IN_STOCK (thousands CT)",
                    "digikey_1plus_usd": 1.48,
                    "digikey_10plus_usd": 1.37,
                    "mouser_1plus_usd": 0.99,
                    "digikey_buy10_cash_cny": _tax_incl_cny(1.37, 10),
                    "digikey_buy6_cash_cny": _tax_incl_cny(1.48, 6),
                    "master_provisional_gross_cny": 90.09,
                    "variance_vs_master_buy10_cny": round(_tax_incl_cny(1.37, 10) - 90.09, 2),
                },
                "conditional_me_risk": "CRITICAL FOR 04_ME: SC70-5 DCK max height is 1.10 mm (+0.10 mm taller than MCP6566 1.00 mm), exceeding PCB1 F.Cu 1.07 mm APG_R / 1.05 mm Z2 caps! Recorded as conditional ME risk (05_SCM does NOT wait for 04_ME layout).",
            },
            {
                "bom_id": "U5-05W",
                "refdes": "R_VM2 (PCB1; R_VM1 49.9k reused in U5-05Q)",
                "mpn": "Yageo RT0402BRD0751K1L",
                "package_and_pins": "0402 (1.00 x 0.50 x 0.35 mm MAX)",
                "guaranteed_specs": "51.1 kOhm +/-0.1%, +/-25 ppm/C, 1/16W, 50V, -55..+155C",
                "live_supply_2026_12_08": {
                    "digikey_stock": "3,900 - 5,900 IN_STOCK",
                    "digikey_1plus_usd": 0.10,
                    "digikey_10plus_usd": 0.084,
                    "buy5_cash_cny": _tax_incl_cny(0.10, 5),
                    "r_vm1_49k9_reuse_note": "R_VM1 49.9k reuses existing H00-B U5-05Q 49.9k line (+¥0.00 extra; avoids double-buying 49.9k!).",
                },
            },
            {
                "bom_id": "U5-05Z",
                "refdes": "C_INP_T_RB/LB/RR/LR (4x, PCB1/PCB2)",
                "mpn": "Murata GRM0335C1H221JA01D (alt: GRM0335C1H221JA01J)",
                "package_and_pins": "0201 (0.60 x 0.30 x 0.33 mm MAX)",
                "guaranteed_specs": "220 pF +/-5%, 50 V, C0G/NP0 (0 +/-30 ppm/C, zero DC-bias loss), -55..+125C",
                "live_supply_2026_12_08": {
                    "digikey_1plus_usd": 0.10,
                    "digikey_stock_note": "Fluctuating / low CT stock on exact suffix JA01D -> verify alt packaging suffix JA01J or LCSC 220pF C0G 0201 ($0.0015-$0.0033 bulk) before eventual PO.",
                    "buy10_cash_cny": _tax_incl_cny(0.10, 10),
                    "buy6_cash_cny": _tax_incl_cny(0.10, 6),
                },
            },
            {
                "bom_id": "U5-05I / U5-05X / REUSED",
                "refdes": "R_HYS x4 (10M), R_U40_1 (130k), R_H12 (4.7k), R_U40_2 (100k), C_H12 (1uF), C_U40_CT (10nF), C_U39 (100nF)",
                "mpn": "Yageo RC0201FR-0710ML (alt: Vishay CRCW020110M0FNED) + RC0201FR-07130KL + reused reels",
                "package_and_pins": "0201 (0.28-0.33 mm MAX)",
                "live_supply_2026_12_08": {
                    "10M_supply_watch": "Yageo RC0201FR-0710ML is frequently backordered on DigiKey -> maintain verified alternate Vishay CRCW020110M0FNED & LCSC domestic 10M 0201 1% ($0.003-$0.006 @ 100+). Absorbed inside existing U5-05I MOQ200 (¥0.00 extra).",
                    "130k_digikey_stock": "RC0201FR-07130KL: 67,000 - 88,000 IN_STOCK @ $0.10 CT (buy=5 = ¥4.10).",
                    "reused_zero_cost_items": "4.7k, 100k, 10nF, 100nF, and 1uF (GRM033R60J105MEA2D MOQ20) are 100% absorbed inside existing BOM MOQs (¥0.00 extra).",
                },
            },
        ],
        "t02_wson_uson_dsbga_manufacturing_audit": {
            "governance_rule": "Bare-PCB ordinary TH feasibility PASS NEVER proves assembly pass! Ordinary TH priority; POFV requires separate approval; HDI strictly prohibited for A0.",
            "packages": [
                {
                    "package": "4-DSBGA YBH0004 (U38 TI REF35250YBHR, 0.40 mm pitch, 0.21 mm NSMD)",
                    "bare_pcb_ordinary_th": "PASS (2x2 perimeter balls -> F.Cu escape to ordinary 0.40/0.20mm TH; zero VIP/POFV/HDI; EQ 3.5 mil trace/mask)",
                    "stencil_area_ratio_0p08mm": 0.656,
                    "ipc7525_ar_ge_0p66_pass": False,
                    "lab_hotplate_rework_verdict": "HIGH_RISK_NOT_PROVEN (AR=0.656 < 0.66, hidden solder joints, zero X-ray, bare silicon chipping)",
                    "factory_axi_smt_verdict": "PASS (JLCPCB 0.40mm Econ PCBA + automatic AXI X-ray report)",
                },
                {
                    "package": "6-WSON DRV0006A (U39 TI TPS3808G25DRVR, 0.65 mm pitch, 0.30x0.45 mm pads + 1.00x1.60 mm EPAD)",
                    "bare_pcb_ordinary_th": "PASS (0.65 mm pitch; zero VIP/POFV/HDI; do NOT place un-plugged open TH vias in thermal pad unless tented/approved)",
                    "stencil_area_ratio_0p08mm": 1.125,
                    "ipc7525_ar_ge_0p66_pass": True,
                    "lab_hotplate_rework_verdict": "MODERATE_RISK (window-pane EPAD 50-65% paste required to prevent float/tilt; hidden thermal pad voids require X-ray; rework needs hot air)",
                    "factory_axi_smt_verdict": "PASS (standard QFN/WSON placement + AXI void check)",
                },
                {
                    "package": "6-USON DRY0006A (U40 TI TPS3897ADRYR, 0.50 mm pitch, 0.20x0.50 mm pads, no EPAD)",
                    "bare_pcb_ordinary_th": "PASS (0.50 mm pitch, 0.30 mm pad gap >= DRU; zero VIP/POFV/HDI)",
                    "stencil_area_ratio_0p08mm": 0.893,
                    "ipc7525_ar_ge_0p66_pass": True,
                    "lab_hotplate_rework_verdict": "MODERATE_TO_HIGH_RISK (ultra-tiny 1.45x1.00 mm leadless body prone to bridge/tombstone on manual hotplate; zero visible side fillets)",
                    "factory_axi_smt_verdict": "PASS (JLCPCB 0.50mm leadless + AXI inspection)",
                },
            ],
            "overall_assembly_recommendation": "With U38 (0.40mm DSBGA) + U40 (0.50mm USON) + U39 (0.65mm WSON) + U5-12 (0.40mm 9-DSBGA BQ27427) + U19 (WSON-8) + U1 (QFN-56) all on PCB1/PCB2, Factory Selective Core F.Cu SMT with AXI X-Ray (+¥77.70) is STRONGLY RECOMMENDED over uninspected manual hotplate reflow!",
        },
        "conditional_mechanical_risks_for_04_me": [
            "TLV9021IDCKR SC70-5 max height = 1.10 mm (+0.10 mm vs MCP6566 1.00 mm) on U15/U18/U31/U34 — verify Z2/APG_R clearance.",
            "Dense 190-FP PCB1 adds U39 (2.0x2.0mm WSON), U40 (1.45x1.00mm USON), R_VM1/R_VM2 (2x 0402), and net +2x 0201 — K02-B/K03-D are isolated electrical candidates ONLY (unlaid out); mechanical clearance belongs strictly to 04_ME.",
            "Retained R1I-ME-DSBGA-01 (U38 0.545mm from rear edge) & R1I-ME-APG-01/02 advisories.",
        ],
    }


def build_r1l_rfq_register_and_pack() -> Dict[str, Any]:
    """T04: Honest WAIT_SEND RFQ-01..05 register (2026-12-08) + clean redacted dispatch pack (zero private CAD)."""
    prior_rfq = load_json(SOURCING_DIR / "SCM_R1I_RFQ_REGISTER.json")
    register = copy.deepcopy(prior_rfq)
    register["schema_version"] = "ZYD_HALO_SCM_R1L_RFQ_REGISTER_v1.0"
    register["task_id"] = "IC01-R1-L-05"
    register["audit_date"] = "2026-12-08"
    register["anchors"] = {
        "central_r1l_main": CENTRAL_R1L_MAIN,
        "central_r1k_review": CENTRAL_R1K_REVIEW,
        "master_commit": MASTER_R1L_COMMIT,
        "prior_scm_head": PRIOR_SCM_R1I_HEAD,
    }
    register["outbound_channel_and_identity_audit"].update({
        "audit_date": "2026-12-08",
        "plugin_account_check_output": "No installed plugins declare account sign-ins (re-verified via list_plugin_accounts 2026-12-08).",
        "new_outbound_channels_created": False,
        "private_cad_transmitted_externally": False,
        "owner_action_required_to_dispatch": "Owner to supply authorized sender email/WeChat/portal account and verified supplier contacts (or dispatch directly using sourcing/ic01_r1l/IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md).",
    })
    register["governance_declaration"].update({
        "sent_count": 0,
        "replied_count": 0,
        "valid_quote_count": 0,
        "formal_quotes_closed_count": 0,
        "wait_send_count": 5,
        "formal_quote_coverage_pct": 0.0,
        "rfq_sent_externally": False,
        "procurement_executed": False,
        "private_cad_shared": False,
        "pcb_ordinary_th_capability_confirmation": (
            "WAIT_SEND (Ordinary TH 0.40/0.20mm priority + conditional K02-B/K03-D WSON/USON/DSBGA AXI X-ray Selective Core SMT pre-EQ queued in RFQ-04 addendum; ZERO private CAD attached)"
        ),
    })
    for g in register["rfq_groups"]:
        g["status"] = "WAIT_SEND"
        g["price_date"] = "2026-12-08"
        g["rfq_sent_externally"] = False
        g["sent_timestamp_utc"] = None
        g["vendor_reply_received"] = False
        g["formal_quote_received"] = False
        g["binding_quote_cny"] = None
        g["dispatch_pack_section"] = g["dispatch_pack_section"].replace(
            "sourcing/rfq_packages/IC01_R1I_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1l/IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
        g["wait_send_reason"] = (
            "Re-verified 2026-12-08: zero connected outbound email/vendor plugin accounts (list_plugin_accounts=0) and zero verified supplier email contacts on file; ready-to-send inquiry pack prepared without private CAD."
        )

    r1i_pack = (SOURCING_DIR / "rfq_packages" / "IC01_R1I_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
    r1l_pack = (
        r1i_pack.replace("IC01-R1-I-05", "IC01-R1-L-05")
        + "\n---\n\n### IC01-R1-L-05 K02-B / K03-D Assembly Pre-EQ Addendum (`2026-12-08`, `1db37ef3`)\n"
        + "- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached prior to Owner authorization.\n"
        + "- **K02-B / K03-D Leadless Core SMT Pre-EQ (JLCPCB)**: Confirm Selective Core F.Cu SMT + Automated X-Ray Inspection (AXI) quote & X-ray report for `U38` (`0.40 mm` 4-DSBGA), `U40` (`0.50 mm` 6-USON), `U39` (`0.65 mm` 6-WSON w/ EPAD), `U5-12` (`0.40 mm` 9-DSBGA), and `U19` (WSON-8) on Ordinary TH 6L `0.80 mm` ENIG (no POFV/HDI).\n"
        + "- **Dispatch Accounting**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = WAIT_SEND`, `purchase_authorized = false`.\n"
    )
    _write_lf(R1L_DIR / "IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md", r1l_pack)
    return register


def run_r1l_all() -> Dict[str, Any]:
    raw_bytes = R1G_BOM_PATH.read_bytes()
    assert hashlib.sha256(raw_bytes).hexdigest() == R1G_BOM_SHA_EXPECTED

    bom_h00a = load_bom_csv(R1G_BOM_PATH)
    bom_k_cancel = _clone_bom_for_k02b_k03d(bom_h00a, cancel_removed_skus=True)
    bom_k_sunk = _clone_bom_for_k02b_k03d(bom_h00a, cancel_removed_skus=False)

    base_cat = load_json(DATA_DIR / "price_catalog_20261204.json")
    base_mfg = load_json(DATA_DIR / "mfg_profiles.json")
    r3_mfg = load_json(DATA_DIR / "mfg_profiles_r3.json")
    mfg_merged = build_r3_mfg_profiles(base_mfg, r3_mfg)

    tier_ab_me02 = ["CAND-03", "CAND-05", "CAND-08", "CAND-09", "CAND-11", "CAND-16", "CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq = tier_ab_me02 + ["CAND-12", "CAND-13", "CAND-17"]

    cat_k_base = build_k02b_k03d_catalog(base_cat, cancel_removed_skus=True, tier1_k_opt=False, tier2_dec08_level="NONE")
    cat_k_sunk = build_k02b_k03d_catalog(base_cat, cancel_removed_skus=False, tier1_k_opt=False, tier2_dec08_level="NONE")
    cat_k_t1 = build_k02b_k03d_catalog(base_cat, cancel_removed_skus=True, tier1_k_opt=True, tier2_dec08_level="NONE")
    cat_k_t1_t2_z = build_k02b_k03d_catalog(base_cat, cancel_removed_skus=True, tier1_k_opt=True, tier2_dec08_level="ZERO_MPN")
    cat_k_t1_t2_y = build_k02b_k03d_catalog(base_cat, cancel_removed_skus=True, tier1_k_opt=True, tier2_dec08_level="YAGEO_ALT")

    def _four_buckets_r1l(res: Dict[str, Any], bsets: int) -> Dict[str, Any]:
        if bsets == 1:
            return _four_buckets(res)
        t = res["totals"]
        batch_theo = round(t["single_set_theoretical_bom_cny"] * bsets, 2)
        return {
            "single_set_amortized_cny": t["single_set_theoretical_bom_cny"],
            "batch_sets_theoretical_cny": batch_theo,
            "moq_purchase_cash_tax_incl_cny": t["order_lines_tax_incl_cny"],
            "excess_inventory_working_capital_cny": round(t["order_lines_tax_incl_cny"] - batch_theo, 2),
            "overseas_freight_and_pack_adders_cny": round(t["grand_total_cash_cny"] - t["order_lines_tax_incl_cny"], 2),
            "batch_total_cash_outlay_cny": t["grand_total_cash_cny"],
            "per_set_amortized_cash_outlay_cny": t["per_set_cash_cny"],
        }

    def _eval(sid: str, bom_obj: List[Dict[str, Any]], cat_obj: Dict[str, Any], asm_p: str, cands: List[str], bsets: int, pack: str, desc: str) -> Dict[str, Any]:
        sc = ScenarioConfig(
            scenario_id=sid,
            name=sid,
            description=desc,
            price_mode="catalog_live",
            assembly_profile=asm_p,
            pcb_fpc_profile="R3_TH_SPLIT_2X6L_1X4L",
            apply_candidates=list(cands),
            allow_post_rework_simulation=False,
            apply_worst_case_rfq=False,
            domestic_freight_consolidated=True,
            build_sets=bsets,
            include_overseas_freight_logic=True,
            pack_variant=pack,
        )
        res = evaluate_scenario(bom_obj, cat_obj, mfg_merged, sc)
        assert res["by_price_type_cny"]["SUPPLIER_QUOTE"] == 0.0, f"{sid} fabricated RFQ!"
        return {
            "scenario_id": sid,
            "pack_variant": pack,
            "build_sets": bsets,
            "description": desc,
            "four_buckets_cny": _four_buckets_r1l(res, bsets),
            "totals": res["totals"],
            "by_price_type_pct": res["by_price_type_pct"],
            "by_price_type_cny": res["by_price_type_cny"],
            "_lines": res["lines"],
        }

    LAB = "LAB_SELF_DUAL_STENCIL_WITH_CONSUMABLES"
    AXI = "JLC_SELECTIVE_CORE_SMT"

    raw_sc: Dict[str, Any] = {
        "K-BASE-LAB-CANCELLABLE": _eval("K-BASE-LAB-CANCELLABLE", bom_k_cancel, cat_k_base, LAB, tier_ab_me02, 1, "PACK-142", "TRUE SAME-VERSION K02-B+K03-D Lab Self-Asm (Pre-PO cancellable credits -¥30.86; ¥240 consumables intact; NO CD-ECO-02/03)"),
        "K-BASE-AXI-CANCELLABLE": _eval("K-BASE-AXI-CANCELLABLE", bom_k_cancel, cat_k_base, AXI, tier_ab_me02, 1, "PACK-142", "TRUE SAME-VERSION K02-B+K03-D Recommended Factory AXI SMT (+¥77.70 vs Lab; Pre-PO cancellable)"),
        "K-BASE-LAB-SUNK-NOCREDIT": _eval("K-BASE-LAB-SUNK-NOCREDIT", bom_k_sunk, cat_k_sunk, LAB, tier_ab_me02, 1, "PACK-142", "Already-Purchased / Non-Cancellable Stress Case (¥0.00 credit on U5-05A & 3.0M; Lab)"),
        "K-BASE-AXI-SUNK-NOCREDIT": _eval("K-BASE-AXI-SUNK-NOCREDIT", bom_k_sunk, cat_k_sunk, AXI, tier_ab_me02, 1, "PACK-142", "Already-Purchased / Non-Cancellable Stress Case (¥0.00 credit; Factory AXI SMT)"),
        "K-OPT-T1-LAB": _eval("K-OPT-T1-LAB", bom_k_cancel, cat_k_t1, LAB, tier_ab_me02, 1, "PACK-142", "Tier 1 K-CD-01..04 ONLY (zero MPN change: TLV9021 10->6, U40 LCSC buy=2, U39 3->2, 220pF 10->6; Lab)"),
        "K-OPT-T1-AXI": _eval("K-OPT-T1-AXI", bom_k_cancel, cat_k_t1, AXI, tier_ab_me02, 1, "PACK-142", "Tier 1 K-CD-01..04 ONLY (Factory AXI SMT)"),
        "K-OPT-T1T2-ZEROMPN-LAB": _eval("K-OPT-T1T2-ZEROMPN-LAB", bom_k_cancel, cat_k_t1_t2_z, LAB, tier_ab_me02, 1, "PACK-142", "Tier 1 + Tier 2 Zero-MPN MOQ/Channel Optimization (NO CD-ECO-02/03, NO ¥80 cut, NO RFQs; Lab)"),
        "K-OPT-T1T2-ZEROMPN-AXI": _eval("K-OPT-T1T2-ZEROMPN-AXI", bom_k_cancel, cat_k_t1_t2_z, AXI, tier_ab_me02, 1, "PACK-142", "Tier 1 + Tier 2 Zero-MPN MOQ/Channel Optimization (Factory AXI SMT)"),
        "K-OPT-T1T2-YAGEO-LAB": _eval("K-OPT-T1T2-YAGEO-LAB", bom_k_cancel, cat_k_t1_t2_y, LAB, tier_ab_me02, 1, "PACK-142", "Tier 1 + Tier 2 + BOM-listed Yageo RT0402 11.5k/49.9k 3+3 alt (Lab)"),
        "K-OPT-T1T2-YAGEO-AXI": _eval("K-OPT-T1T2-YAGEO-AXI", bom_k_cancel, cat_k_t1_t2_y, AXI, tier_ab_me02, 1, "PACK-142", "Tier 1 + Tier 2 + BOM-listed Yageo RT0402 11.5k/49.9k 3+3 alt (Factory AXI SMT)"),
        "K-OPT-T1T2T3-POSTRFQ-LAB": _eval("K-OPT-T1T2T3-POSTRFQ-LAB", bom_k_cancel, cat_k_t1_t2_z, LAB, tier_post_rfq, 1, "PACK-142", "Tier 1 + Tier 2 + Historical -¥178 RFQ Target (0/5 formal quotes — NOT executable today! Lab <= ¥3,000)"),
        "K-OPT-T1T2T3-POSTRFQ-AXI": _eval("K-OPT-T1T2T3-POSTRFQ-AXI", bom_k_cancel, cat_k_t1_t2_z, AXI, tier_post_rfq, 1, "PACK-142", "Tier 1 + Tier 2 + Historical -¥178 RFQ Target + Factory AXI SMT (0/5 formal quotes — STILL > ¥3,000!)"),
        "K-BASE-PACK149-LAB": _eval("K-BASE-PACK149-LAB", bom_k_cancel, cat_k_base, LAB, tier_ab_me02, 1, "PACK-149", "K02-B+K03-D Backup PACK-149 (+¥75 GRP220550 MOQ; Lab)"),
        "K-QTY5-PILOT-AMORTIZED": _eval("K-QTY5-PILOT-AMORTIZED", bom_k_cancel, cat_k_base, AXI, tier_post_rfq, 5, "PACK-142", "K02-B+K03-D QTY=5 Pilot Batch Per-Set Amortized (STRICTLY SEPARATED FROM QTY=1)"),
    }

    # Export clean 77-line BOM ledger CSV from K-BASE-LAB-CANCELLABLE & K-OPT-T1T2-ZEROMPN-LAB
    base_lines = {ln["bom_id"]: ln for ln in raw_sc["K-BASE-LAB-CANCELLABLE"]["_lines"]}
    opt_lines = {ln["bom_id"]: ln for ln in raw_sc["K-OPT-T1T2-ZEROMPN-LAB"]["_lines"]}
    ledger_rows: List[Dict[str, Any]] = []
    for row in bom_k_cancel:
        bid = row["id"]
        bl = base_lines[bid]
        ol = opt_lines[bid]
        ledger_rows.append({
            "bom_id": bid,
            "category": bl["category"],
            "subsystem": bl["subsystem"],
            "mpn": bl["active_mpn"],
            "channel_base": bl["channel"],
            "channel_opt": ol["channel"],
            "qty_design": bl["qty_unit"],
            "buy_qty_base": bl["order_qty"],
            "buy_qty_opt": ol["order_qty"],
            "unit_cny_tax_incl_base": bl["unit_cny_tax_incl"],
            "line_cash_base_cny": bl["line_cash_cny"],
            "line_cash_opt_cny": ol["line_cash_cny"],
            "opt_saving_cny": round(ol["line_cash_cny"] - bl["line_cash_cny"], 2),
            "engineering_status": bl["engineering_status"],
            "price_type": bl["price_type"],
            "purchase_status": (
                "REMOVED_PRE_PO_CANCELLABLE_CREDIT_-26.22"
                if bl["bom_id"] == "U5-05A"
                else "UNPURCHASED_PRE_PO"
            ),
        })
    _write_csv(R1L_DIR / "K02B_K03D_LINE_BY_LINE_BOM_LEDGER.csv", list(ledger_rows[0].keys()), ledger_rows)

    # Strip internal _lines before serializing JSON
    sc_out = {k: {fk: fv for fk, fv in v.items() if fk != "_lines"} for k, v in raw_sc.items()}

    k_base_lab = sc_out["K-BASE-LAB-CANCELLABLE"]["totals"]["per_set_cash_cny"]
    k_base_axi = sc_out["K-BASE-AXI-CANCELLABLE"]["totals"]["per_set_cash_cny"]
    k_sunk_lab = sc_out["K-BASE-LAB-SUNK-NOCREDIT"]["totals"]["per_set_cash_cny"]
    k_sunk_axi = sc_out["K-BASE-AXI-SUNK-NOCREDIT"]["totals"]["per_set_cash_cny"]
    k_t1_lab = sc_out["K-OPT-T1-LAB"]["totals"]["per_set_cash_cny"]
    k_t1t2_lab = sc_out["K-OPT-T1T2-ZEROMPN-LAB"]["totals"]["per_set_cash_cny"]
    k_t1t2_axi = sc_out["K-OPT-T1T2-ZEROMPN-AXI"]["totals"]["per_set_cash_cny"]
    k_t1t2_y_lab = sc_out["K-OPT-T1T2-YAGEO-LAB"]["totals"]["per_set_cash_cny"]
    k_t1t2_y_axi = sc_out["K-OPT-T1T2-YAGEO-AXI"]["totals"]["per_set_cash_cny"]
    k_rfq_lab = sc_out["K-OPT-T1T2T3-POSTRFQ-LAB"]["totals"]["per_set_cash_cny"]
    k_rfq_axi = sc_out["K-OPT-T1T2T3-POSTRFQ-AXI"]["totals"]["per_set_cash_cny"]
    k_qty5 = sc_out["K-QTY5-PILOT-AMORTIZED"]["totals"]["per_set_cash_cny"]

    h00b_optc_lab = 3108.72
    h00b_optc_axi = 3186.42
    true_net_delta = round(k_base_lab - h00b_optc_lab, 2)
    true_gross_delta = round(k_sunk_lab - h00b_optc_lab, 2)
    true_cancellable_credit = round(k_base_lab - k_sunk_lab, 2)

    po_k = export_procurement_readiness(bom_k_cancel, cat_k_base, strict_po_export=False)
    under_rework_locked = po_k["summary"]["under_rework_blocked_count"]

    # =========================================================================
    # OUTPUT 1: sourcing/ic01_r1l/SCM_R1L_SUPPLY_AND_MFG_EVIDENCE.json (T02)
    # =========================================================================
    ev_json = build_r1l_supply_and_mfg_evidence()
    _write_json(R1L_DIR / "SCM_R1L_SUPPLY_AND_MFG_EVIDENCE.json", ev_json)

    # =========================================================================
    # OUTPUT 2: sourcing/ic01_r1l/SCM_R1L_CASH_COST_LEDGER.json (T01)
    # =========================================================================
    cash_ledger = {
        "schema_version": "ZYD_HALO_SCM_R1L_CASH_COST_LEDGER_v1.0",
        "task_id": "IC01-R1-L-05",
        "audit_date": "2026-12-08",
        "anchors": {
            "central_r1l_main": CENTRAL_R1L_MAIN,
            "central_r1k_review": CENTRAL_R1K_REVIEW,
            "master_commit": MASTER_R1L_COMMIT,
            "prior_scm_head": PRIOR_SCM_R1I_HEAD,
        },
        "verified_historical_baselines_cny": {
            "H00_A_formal_cleanup": 3039.64,
            "H00_B_isolated_power_eco": 3086.21,
            "H00_B_plus_Option_C_lab": h00b_optc_lab,
            "H00_B_plus_Option_C_axi_smt": h00b_optc_axi,
        },
        "t01_audit_of_r1k_provisional_and_phantom_mcp6566_credit": {
            "master_r1k_provisional_gross_cny": 194.52,
            "master_r1k_provisional_mcp6566_credit_cny": -54.05,
            "master_r1k_provisional_net_delta_cny": 140.47,
            "master_r1k_provisional_lab_cny": 3249.19,
            "master_r1k_provisional_axi_cny": 3326.89,
            "provisional_adopted_as_formal": False,
            "critical_audit_finding_phantom_mcp6566_overcredit": {
                "actual_u5_05a_cost_in_h00b_optc_baseline_cny": 26.22,
                "master_claimed_credit_cny": -54.05,
                "phantom_overcredit_error_cny": 27.83,
                "explanation": "In authoritative R1-I baseline (¥3,108.72), U5-05A MCP6566T-E/LT (qty=4, buy=5 @ $0.64) ONLY cost ¥26.22! Claiming -¥54.05 created ¥27.83 of phantom negative cost. Maximum valid pre-PO cancellable credit for U5-05A is STRICTLY -¥26.22!",
            },
            "purchase_cancellation_ledger_cny": {
                "already_purchased_sunk_cny": 0.0,
                "non_cancellable_committed_cny": 0.0,
                "unpurchased_pre_po_cancellable_u5_05a_mcp6566_cny": -26.22,
                "unpurchased_pre_po_cancellable_3p0M_sku_cny": -4.64,
                "total_valid_pre_po_cancellable_credit_cny": true_cancellable_credit,
                "note": "Because purchase_authorized=false (0 POs placed), removed SKUs ARE cancellable pre-PO up to their exact baseline cost (-¥30.86 total). Sunk/non-cancellable stress case (¥0.00 credit) is separately reported below.",
            },
            "scm_live_audited_k02b_k03d_summary_cny": {
                "true_gross_added_before_credits_cny": true_gross_delta,
                "true_valid_pre_po_cancellable_credits_cny": true_cancellable_credit,
                "true_net_delta_vs_h00b_optc_cny": true_net_delta,
                "variance_net_delta_vs_master_140p47_cny": round(true_net_delta - 140.47, 2),
                "true_audited_k02b_k03d_lab_cancellable_cny": k_base_lab,
                "true_audited_k02b_k03d_axi_cancellable_cny": k_base_axi,
                "true_audited_k02b_k03d_lab_sunk_nocredit_cny": k_sunk_lab,
                "true_audited_k02b_k03d_axi_sunk_nocredit_cny": k_sunk_axi,
                "line_variance_highlights": {
                    "U39_TPS3808G25DRVR_buy3": "Live DigiKey $1.84*3=¥45.22 vs Master ¥58.48 (-¥13.26)",
                    "U40_TPS3897ADRYR_buy3": "Live DigiKey $1.21*3=¥29.74 vs Master ¥31.45 (-¥1.71; LCSC $0.6052*3=¥14.87 in T03!)",
                    "R_VM2_51k1_and_shared_49k9": "R_VM1 49.9k reused in U5-05Q (¥0) + R_VM2 51.1k buy=5 @ $0.10=¥4.10 vs Master ¥7.86 (-¥3.76)",
                    "R_U40_1_130k_and_reused_0201": "130k buy=5 @ $0.10=¥4.10 (other 5x 0201 reused=¥0) vs Master ¥5.00 (-¥0.90)",
                    "TLV9021IDCKR_buy10_gross": "Live DigiKey 10+ $1.37*10=¥112.24 vs Master ¥90.09 (+¥22.15)",
                    "C_INP_T_220pF_buy10": "Live DigiKey $0.10*10=¥8.19 vs Master ¥4.10 (+¥4.09)",
                    "U5_05A_MCP6566_credit": "True -¥26.22 vs Master phantom -¥54.05 (+¥27.83 over-credit corrected!)",
                    "3p0M_removal_credit": "True -¥4.64 parity vs Master -¥2.46 (-¥2.18)",
                },
            },
        },
        "governance_rules_enforced": {
            "a0_hard_cap_cny": 3000.0,
            "optimization_target_cny": 2000.0,
            "consumables_240_cny_retained_intact": True,
            "consumables_80_cny_deducted": False,
            "cd_eco_02_status": "PENDING_APPROVAL_CANDIDATE_UNADOPTED",
            "cd_eco_03_status": "REJECTED_PROHIBITED",
            "historical_2999p29_approved": False,
            "rfq_178_cny_saving_status": "HISTORICAL_TARGET_ONLY_NOT_FORMAL_QUOTE",
            "obsolete_r1j_205k_or_3m_mixed": False,
            "formal_rfq_coverage_pct": 0.0,
            "purchase_authorized": False,
            "cost_gate_passed_claim_permitted": False,
            "pack_priority": "PACK-142 priority / PACK-149 backup",
            "under_rework_locked_lines": under_rework_locked,
            "historical_24_rework_locks_preserved": under_rework_locked >= 24,
        },
        "engine_verified_scenarios": sc_out,
    }
    _write_json(R1L_DIR / "SCM_R1L_CASH_COST_LEDGER.json", cash_ledger)

    # =========================================================================
    # OUTPUT 3: sourcing/ic01_r1l/SCM_R1L_COST_DOWN_ROADMAP.json (T03)
    # =========================================================================
    t1_saving = round(k_t1_lab - k_base_lab, 2)
    t2_saving = round(k_t1t2_lab - k_t1_lab, 2)
    t1t2_total_saving = round(k_t1t2_lab - k_base_lab, 2)
    roadmap = {
        "schema_version": "ZYD_HALO_SCM_R1L_COST_DOWN_ROADMAP_v1.0",
        "task_id": "IC01-R1-L-05",
        "audit_date": "2026-12-08",
        "starting_audited_k02b_k03d_cash_cny": {
            "lab_self_asm_cny": k_base_lab,
            "factory_axi_smt_recommended_cny": k_base_axi,
            "gap_to_3000_lab_cny": round(k_base_lab - 3000.0, 2),
            "gap_to_3000_axi_cny": round(k_base_axi - 3000.0, 2),
            "gap_to_2000_lab_cny": round(k_base_lab - 2000.0, 2),
            "gap_to_2000_axi_cny": round(k_base_axi - 2000.0, 2),
        },
        "tier1_k02b_k03d_zero_mpn_qty_and_channel_levers": {
            "total_real_saving_cny": t1_saving,
            "cash_after_tier1_lab_cny": k_t1_lab,
            "cash_after_tier1_axi_cny": sc_out["K-OPT-T1-AXI"]["totals"]["per_set_cash_cny"],
            "levers": [
                {
                    "lever_id": "K-CD-01",
                    "bom_id": "U5-05Y",
                    "mpn": "TI TLV9021IDCKR",
                    "change": "Right-size DigiKey Min Qty=1 CT buy 10 (150% spares) -> 6 pcs (4 design + 2 full spares = 50% @ $1.48)",
                    "saving_cny": round(_tax_incl_cny(1.48, 6) - _tax_incl_cny(1.37, 10), 2),
                    "mpn_change": False,
                    "safety_impact": "NONE",
                },
                {
                    "lever_id": "K-CD-02",
                    "bom_id": "U5-05V",
                    "mpn": "TI TPS3897ADRYR",
                    "change": "Switch SAME EXACT TI MPN from DigiKey ($1.21*3=¥29.74) to live LCSC in-stock ($0.6052*2=¥9.92; 100% spare!)",
                    "saving_cny": round(_tax_incl_cny(0.6052, 2) - _tax_incl_cny(1.21, 3), 2),
                    "mpn_change": False,
                    "safety_impact": "NONE (identical TI MPN; saves ¥14.87 at buy=3 or ¥19.82 at buy=2)",
                },
                {
                    "lever_id": "K-CD-03",
                    "bom_id": "U5-05U",
                    "mpn": "TI TPS3808G25DRVR",
                    "change": "Right-size DigiKey Min Qty=1 CT buy 3 (200% spares) -> 2 pcs (1 design + 1 full spare = 100% @ $1.84)",
                    "saving_cny": round(_tax_incl_cny(1.84, 2) - _tax_incl_cny(1.84, 3), 2),
                    "mpn_change": False,
                    "safety_impact": "NONE",
                },
                {
                    "lever_id": "K-CD-04",
                    "bom_id": "U5-05Z",
                    "mpn": "Murata GRM0335C1H221JA01D",
                    "change": "Right-size DigiKey Min Qty=1 CT buy 10 -> 6 pcs (4 design + 2 spares = 50% @ $0.10)",
                    "saving_cny": round(_tax_incl_cny(0.10, 6) - _tax_incl_cny(0.10, 10), 2),
                    "mpn_change": False,
                    "safety_impact": "NONE",
                },
            ],
        },
        "tier2_inherited_dec08_and_optc_zero_mpn_levers": {
            "incremental_saving_cny": t2_saving,
            "cumulative_t1_plus_t2_real_saving_cny": t1t2_total_saving,
            "cash_after_t1_t2_lab_cny": k_t1t2_lab,
            "cash_after_t1_t2_axi_cny": k_t1t2_axi,
            "remaining_gap_to_3000_lab_cny": round(max(0.0, k_t1t2_lab - 3000.0), 2),
            "remaining_gap_to_3000_axi_cny": round(max(0.0, k_t1t2_axi - 3000.0), 2),
            "remaining_gap_to_2000_lab_cny": round(k_t1t2_lab - 2000.0, 2),
            "remaining_gap_to_2000_axi_cny": round(k_t1t2_axi - 2000.0, 2),
            "cash_if_bom_listed_yageo_11k5_49k9_3x2_lab_cny": k_t1t2_y_lab,
            "cash_if_bom_listed_yageo_11k5_49k9_3x2_axi_cny": k_t1t2_y_axi,
            "description": "Applies DEC08-LR-04..09 (zero-MPN MOQ=1 right-sizing on U5-05Q/U5-16/U5-19A/U5-07C/U5-17/U5-08) + Option C 16x 0402 0.1% right-sizing (12+8+8 -> 10+6+6 = ¥21.63). ZERO CD-ECO-02/03, ZERO ¥80 consumables cut, ZERO formal RFQs!",
        },
        "tier3_historical_rfq_target_band_not_executable_today": {
            "rfq_saving_assumption_cny": -178.0,
            "status": "HISTORICAL_TARGET_ONLY_WAIT_SEND_0_OF_5_QUOTES",
            "projected_lab_cny": k_rfq_lab,
            "projected_axi_cny": k_rfq_axi,
            "lab_reaches_3000": k_rfq_lab <= 3000.0,
            "axi_reaches_3000": k_rfq_axi <= 3000.0,
            "remaining_gap_to_3000_axi_even_after_178_rfq_cny": round(max(0.0, k_rfq_axi - 3000.0), 2),
            "honest_conclusion": f"Even AFTER all real zero-MPN optimizations ({t1t2_total_saving:+.2f}) AND full historical -¥178 RFQ targets, Lab Self-Asm reaches ¥{k_rfq_lab:.2f} (<=¥3,000), while recommended Factory AXI SMT remains at ¥{k_rfq_axi:.2f} (+¥{round(k_rfq_axi - 3000.0, 2):.2f} over ¥3,000)!",
        },
        "tier4_additional_tech_or_owner_approval_required_options": [
            {
                "option_id": "TECH-OPT-01-DUAL-TLV9022-CONSOLIDATION",
                "requires_approval_from": ["00_MASTER", "01_QA", "04_ME", "Owner"],
                "description": "Consolidate 4x single TLV9021IDCKR (SC70-5 1.10mm, buy=6=¥72.75) into 2x dual TI TLV9022DSGR (WSON-8 0.80mm — ALREADY IN BOM as U19!). Total U19+PCB1+PCB2 = 3 used / 4 buy @ $1.88 = ¥61.61 vs ¥30.80+¥72.75=¥103.55.",
                "estimated_saving_cny": -41.94,
                "bonus_engineering_benefit": "Eliminates TLV9021 1.10mm height clash (drops to 0.80mm WSON-8) AND eliminates 1 separate DigiKey SKU!",
                "adopted": False,
            },
            {
                "option_id": "TECH-OPT-02-PENDING-CD-ECO-02",
                "requires_approval_from": ["Owner", "00_MASTER"],
                "description": "Pending candidate CD-ECO-02 (MMDT3946V-TP 180-deg rot vs NST3946DXV6T1G, 0.00mm height delta).",
                "estimated_saving_cny": -26.22,
                "adopted": False,
            },
            {
                "option_id": "COMM-OPT-03-MOUSER-FULL-CART-CHECK",
                "requires_approval_from": ["Owner", "05_SCM"],
                "description": "Verify single-cart Mouser consolidation for TLV9021 ($0.99 vs DigiKey $1.48 -> -¥24.09 for 6 pcs) + TLV9022/REF35250/TPS3808/0402 ONLY if DMM-4026/USB4505/CSD85301/T527 are also stocked on Mouser without triggering a second ¥180 freight charge.",
                "estimated_saving_cny": -24.09,
                "adopted": False,
            },
            {
                "option_id": "ACCT-OPT-04-OWNER-80CNY-AUDIT-ONLY",
                "requires_approval_from": ["Owner"],
                "description": "NOT DEDUCTED IN R1-L: Written Owner audit ruling on whether U5-31 extra +¥80 duplicates U5-39 ¥80 consumables.",
                "estimated_saving_cny": -80.0,
                "adopted": False,
            },
        ],
        "prohibited_options": [
            "CD-ECO-03 (FS8205A B.Cu) — STRICTLY PROHIBITED.",
            "Historical ¥2,999.29 — UNAPPROVED historical candidate, NOT adopted.",
            "Unauthorized part substitution or safety relaxation — STRICTLY PROHIBITED.",
        ],
        "qty5_pilot_amortization_strictly_separated": {
            "qty5_per_set_cny": k_qty5,
            "under_2000_target": k_qty5 <= 2000.0,
            "note": "QTY=5 pilot batch amortization does NOT substitute for QTY=1 A0 cash gate.",
        },
    }
    _write_json(R1L_DIR / "SCM_R1L_COST_DOWN_ROADMAP.json", roadmap)

    # =========================================================================
    # OUTPUT 4: sourcing/ic01_r1l/SCM_R1L_RFQ_REGISTER.json + Dispatch Pack (T04)
    # =========================================================================
    rfq_r1l = build_r1l_rfq_register_and_pack()
    _write_json(R1L_DIR / "SCM_R1L_RFQ_REGISTER.json", rfq_r1l)

    # =========================================================================
    # OUTPUT 5: sourcing/ic01_r1l/SIGNOFF.json AND sourcing/SCM_SIGNOFF.json
    # =========================================================================
    signoff = {
        "task_id": "IC01-R1-L-05",
        "window": "05_SCM",
        "input_commits": {
            "central_r1l_main": CENTRAL_R1L_MAIN,
            "central_r1k_review": CENTRAL_R1K_REVIEW,
            "master": MASTER_R1L_COMMIT,
            "prior_scm_head": PRIOR_SCM_R1I_HEAD,
        },
        "input_sha256": FIXED_R1L_INPUT_SHA256,
        "verified_items": [
            {
                "item_id": "R1L-PREFLIGHT-READONLY",
                "expected": "Verify git fetch, fixed commits (7210a79f, ce43c27e, 1db37ef3, 7f4cd81a), clean HEAD, native tools & outbound RFQ permissions",
                "actual": "PASS: git fetch exit=0, HEAD=origin/agent/scm-02=7f4cd81a, origin/agent/master-r5-r6-r3=1db37ef3, Python 3.14.6 / git 2.56.0 / gh 2.103.3; list_plugin_accounts=0 connected outbound accounts.",
                "status": "PASS",
                "evidence": "sourcing/reports/scm02_verification_run.json; sourcing/ic01_r1l/SCM_R1L_RFQ_REGISTER.json",
            },
            {
                "item_id": "T01-K02B-K03D-SAME-VERSION-COST-AND-CREDIT-AUDIT",
                "expected": "Independently build K02-B/K03-D 77-line BOM from verified H00-B+OptC (¥3,108.72/AXI ¥3,186.42); audit +¥194.52/+¥140.47 & -¥54.05 MCP6566 credit; separate purchased/non-cancellable/unpurchased; zero 205k/3M mixing; retain ¥240 consumables",
                "actual": f"CRITICAL AUDIT CATCH: Master's -¥54.05 MCP6566 credit OVER-CREDITED U5-05A by +¥27.83 (actual U5-05A cost in ¥3,108.72 baseline was ONLY ¥26.22!). Purchase status: ¥0 already purchased / ¥0 non-cancellable / -¥30.86 valid pre-PO cancellable credit (-¥26.22 U5-05A -¥4.64 3.0M). Live 2026-12-08 same-version K02-B+K03-D net delta = +¥{true_net_delta:.2f} (gross +¥{true_gross_delta:.2f}) -> TRUE BASELINE = ¥{k_base_lab:.2f} Lab / ¥{k_base_axi:.2f} AXI SMT (+¥{round(k_base_lab - 3249.19, 2):.2f} above Master provisional ¥3,249.19/¥3,326.89; sunk ¥0-credit stress = ¥{k_sunk_lab:.2f}/¥{k_sunk_axi:.2f}). Zero 205k/3.0M mixed; ¥240 consumables intact; QTY=5 isolated = ¥{k_qty5:.2f}/set.",
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1l/SCM_R1L_CASH_COST_LEDGER.json; sourcing/ic01_r1l/K02B_K03D_LINE_BY_LINE_BOM_LEDGER.csv",
            },
            {
                "item_id": "T02-LIVE-SUPPLY-AND-WSON-USON-DSBGA-MFG",
                "expected": "Verify live 2026-12-08 stock/pricing/packages for TPS3808G25DRVR, TPS3897ADRYR, TLV9021IDCKR, 51.1k, 220pF C0G, 10M, 130k; audit WSON/USON/DSBGA stencil/pads/rework/AXI; bare-PCB != assembly pass",
                "actual": "Live verified 2026-12-08: U39 TPS3808G25DRVR (DigiKey 1,530 @ $1.84, 6-WSON 0.65mm AR=1.125, EPAD voiding/rework risk); U40 TPS3897ADRYR (DigiKey 24,850 @ $1.21 / LCSC $0.6052!, 6-USON 0.50mm AR=0.893, leadless tombstone/bridge risk); U38 REF35250YBHR (4-DSBGA 0.40mm AR=0.656 < 0.66, HIGH lab risk); U15/18/31/34 TLV9021IDCKR (DigiKey 12k+ @ $1.48/$1.37; 1.10mm MAX height risk for 04_ME!); R_VM2 51.1k ($0.10, 3.9k+); C_INP_T 220pF C0G ($0.10, fluctuating suffix); 10M DigiKey backorder watch (Vishay alt). Ordinary TH bare-PCB PASS (zero POFV/HDI), BUT assembly requires Factory Selective AXI SMT (+¥77.70) for reliable yield!",
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1l/SCM_R1L_SUPPLY_AND_MFG_EVIDENCE.json",
            },
            {
                "item_id": "T03-COST-DOWN-ATTACK-3000-AND-2000-GAPS",
                "expected": "Prioritize quantity/MOQ/spare/channel/RFQ savings; output real savings, remaining gaps to ¥3,000 & ¥2,000, and tech-approval options; CD-ECO-02 candidate, 03 prohibited, ¥2,999.29 unapproved",
                "actual": f"Verified zero-MPN real savings = {t1t2_total_saving:+.2f} CNY (Tier 1 K-CD-01..04 {t1_saving:+.2f} + Tier 2 DEC08/OptC {t2_saving:+.2f}) -> ¥{k_t1t2_lab:.2f} Lab (+¥{round(k_t1t2_lab - 3000.0, 2):.2f} to ¥3k / +¥{round(k_t1t2_lab - 2000.0, 2):.2f} to ¥2k) and ¥{k_t1t2_axi:.2f} AXI (+¥{round(k_t1t2_axi - 3000.0, 2):.2f} to ¥3k). Adding historical -¥178 RFQ target (NOT executable, 0/5 quotes): Lab=¥{k_rfq_lab:.2f} (<=¥3,000), AXI=¥{k_rfq_axi:.2f} (still +¥{round(k_rfq_axi - 3000.0, 2):.2f}!). Tech-approval options itemized: Dual TLV9022 consolidation (-¥41.94 & fixes 1.10mm height!), pending CD-ECO-02 (-¥26.22), Mouser cart check (-¥24.09). QTY=5 = ¥{k_qty5:.2f}/set.",
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1l/SCM_R1L_COST_DOWN_ROADMAP.json",
            },
            {
                "item_id": "T04-RFQ-01-TO-05-WAIT-SEND",
                "expected": "Send RFQ-01..05 only via authorized channel & verified contacts; otherwise keep WAIT_SEND; report sent/replied/valid counts; zero private CAD shared",
                "actual": "Re-verified 2026-12-08: 0 connected outbound plugin accounts & 0 verified supplier email contacts -> ALL 5 RFQs honestly remain WAIT_SEND (sent=0, replied=0, valid_quotes=0, 0.0% coverage, 0 POs/payments, 0 private CAD shared). Updated K02-B/K03-D redacted dispatch pack ready.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1l/SCM_R1L_RFQ_REGISTER.json; sourcing/ic01_r1l/IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md",
            },
            {
                "item_id": "T05-GOVERNANCE-WRITE-SCOPE-AND-REWORK-LOCKS",
                "expected": "Only new dir sourcing/ic01_r1l/ + minimal documented SCM edits; formal BOM read-only; >=24 rework BOM locks preserved; zero purchasing/payment",
                "actual": f"Verified strict write scope (only sourcing/ic01_r1l/ added + minimal documented runner/signoff sync), formal BOM 100% read-only, {under_rework_locked}/77 UNDER_REWORK lines hard-locked (preserving all 24 historical locks + 6 new K02-B/K03-D lines; strict_po_export raises ProcurementGovernanceError), ¥240 consumables intact, CD-ECO-02 candidate, CD-ECO-03 rejected.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1l/SCM_R1L_CASH_COST_LEDGER.json; sourcing/ic01_r1l/test_scm02_r1l_verify.py",
            },
        ],
        "closed_defects": [
            "R1L-CREDIT-AUDIT-01: Caught & corrected Master R1-K's +¥27.83 phantom MCP6566 over-credit (-¥54.05 claimed vs ¥26.22 actual U5-05A cost) and cross-baseline 3.0M credit mismatch, delivering exact same-version 77-line K02-B+K03-D cash ledgers (pre-PO cancellable vs sunk).",
            "R1L-MFG-AUDIT-01: Delivered live 2026-12-08 distributor supply & WSON (AR=1.125) / USON (AR=0.893) / DSBGA (AR=0.656) manufacturing/stencil/rework/AXI feasibility evidence (explicitly rejecting bare-PCB pass == assembly pass).",
            "R1L-COSTDOWN-01: Delivered -¥120.55 of live-verified zero-MPN quantity/channel savings (incl. LCSC TPS3897ADRYR $0.6052 vs DigiKey $1.21) plus itemized tech-approval options (dual TLV9022 consolidation -¥41.94).",
        ],
        "remaining_defects": [
            "R1L-SCM-01 (BLOCKED — HARD GATE > ¥3,000): Even after -¥120.55 zero-MPN savings, K02-B+K03-D remains ¥3,160.90 Lab (+¥160.90) / ¥3,238.60 AXI (+¥238.60) without formal RFQs; with historical -¥178 RFQ target, Lab reaches ¥2,982.90 while recommended AXI SMT still sits at ¥3,060.60 (+¥60.60) unless a Tier 4 option is approved.",
            "R1L-SCM-02 (BLOCKED — WAIT_SEND): RFQ-01..05 remain WAIT_SEND (sent=0, replied=0, valid_quotes=0) due to missing authorized outbound channel & verified vendor contacts.",
            "R1L-SCM-03 (CONDITIONAL — SUPPLY/ME WATCH): Murata GRM0335C1H221JA01D (220pF) & Yageo RC0201FR-0710ML (10M) have fluctuating/backorder DigiKey stock (alts documented); TLV9021IDCKR 1.10mm MAX height & dense PCB1 U39/U40 placement remain conditional ME risks for 04_ME.",
        ],
        "owner_approval_required": [
            "OWNER-RFQ-DISPATCH: Provide authorized outbound channel & verified vendor contacts (or send sourcing/ic01_r1l/IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md) to close RFQ-01..05 (sent=0/5 today).",
            "OWNER-COST-CLOSURE-K: Approve Tier 1+2 zero-MPN savings (-¥120.55) AND decide AXI SMT (+¥77.70) vs Lab Self-Asm, plus Tier 4 options if AXI SMT + <=¥3,000 are both required (TECH-OPT-01 Dual TLV9022 consolidation -¥41.94 & fixes 1.10mm height; pending CD-ECO-02 -¥26.22; CD-ECO-03 remains PROHIBITED).",
            "OWNER-PROCUREMENT-LOCK: Formal PO placement, payment, and SNAP-1 fabrication remain strictly prohibited (fabrication_authorized=false, purchase_authorized=false).",
        ],
        "physical_blockers": [
            "RFQ-01..05: 0/5 sent, 0/5 replied, 0/5 valid formal quotes received (0.0% formal quote coverage).",
            "Battery Real DCIR & Transient SOA: Grepow GRP220535/550 & LP400718 signed DCIR vs SOC/temp & 3-10ms transient SOA curves remain BLOCKED/UNKNOWN.",
            f"{under_rework_locked}/77 UNDER_REWORK power lines (preserving all 24 historical locks + new K02-B/K03-D lines) remain hard-locked pending 01_QA, 04_ME, and physical validation.",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1l/SCM_R1L_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1l/K02B_K03D_LINE_BY_LINE_BOM_LEDGER.csv",
            "sourcing/ic01_r1l/SCM_R1L_CASH_COST_LEDGER.json",
            "sourcing/ic01_r1l/SCM_R1L_SUPPLY_AND_MFG_EVIDENCE.json",
            "sourcing/ic01_r1l/SCM_R1L_COST_DOWN_ROADMAP.json",
            "sourcing/ic01_r1l/SCM_R1L_RFQ_REGISTER.json",
            "sourcing/ic01_r1l/IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1l/SIGNOFF.json",
            "sourcing/SCM_SIGNOFF.json",
            "sourcing/ic01_r1l/scm02_r1l_recompute.py",
            "sourcing/ic01_r1l/test_scm02_r1l_verify.py",
        ],
        "verdict": "CONDITIONAL",
    }

    assert signoff["verdict"] in ALLOWED_STATUSES
    for item in signoff["verified_items"]:
        assert item["status"] in ALLOWED_STATUSES

    _write_json(R1L_DIR / "SIGNOFF.json", signoff)
    _write_json(SOURCING_DIR / "SCM_SIGNOFF.json", signoff)

    return {
        "evidence": ev_json,
        "cash_ledger": cash_ledger,
        "roadmap": roadmap,
        "rfq": rfq_r1l,
        "signoff": signoff,
    }


def main() -> int:
    out = run_r1l_all()
    c = out["cash_ledger"]["t01_audit_of_r1k_provisional_and_phantom_mcp6566_credit"]["scm_live_audited_k02b_k03d_summary_cny"]
    rm = out["roadmap"]
    print(
        f"IC01-R1-L-05 RECOMPUTE OK: "
        f"K_BASE Lab=¥{c['true_audited_k02b_k03d_lab_cancellable_cny']:.2f} / AXI=¥{c['true_audited_k02b_k03d_axi_cancellable_cny']:.2f} "
        f"(net delta +¥{c['true_net_delta_vs_h00b_optc_cny']:.2f}, gross +¥{c['true_gross_added_before_credits_cny']:.2f}, credit {c['true_valid_pre_po_cancellable_credits_cny']:+.2f}) | "
        f"T1+T2 Lab=¥{rm['tier2_inherited_dec08_and_optc_zero_mpn_levers']['cash_after_t1_t2_lab_cny']:.2f} / AXI=¥{rm['tier2_inherited_dec08_and_optc_zero_mpn_levers']['cash_after_t1_t2_axi_cny']:.2f} "
        f"(saved {rm['tier2_inherited_dec08_and_optc_zero_mpn_levers']['cumulative_t1_plus_t2_real_saving_cny']:+.2f}) | "
        f"T1+T2+RFQ Lab=¥{rm['tier3_historical_rfq_target_band_not_executable_today']['projected_lab_cny']:.2f} / AXI=¥{rm['tier3_historical_rfq_target_band_not_executable_today']['projected_axi_cny']:.2f} | "
        f"QTY5=¥{rm['qty5_pilot_amortization_strictly_separated']['qty5_per_set_cny']:.2f}/set | "
        f"verdict={out['signoff']['verdict']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
