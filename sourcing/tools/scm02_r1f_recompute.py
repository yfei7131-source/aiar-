#!/usr/bin/env python3
"""
IC01-R1-F-05 deterministic supply-chain remediation, targeted component evidence (M01),
DEC-04 purchase quantity optimization LR-CD-01..03 (M02), honest formal RFQ dispatch
register (M03), post-ECO QTY=1 cash cost closure (M04), and unified SCM_SIGNOFF generator.

Fixed Read-Only Anchors:
  - Central authorization baseline (main): a4ff595f6e62352c9c8c6b3e89e215a176f6051d
  - Latest 00_MASTER commit (unchanged):   67e2810503ec2b385ebcaf5bdb4c1f163d13fdb4 (67-line BOM, 337 FPs)
  - Prior 05_SCM baseline (agent/scm-02):  a42f1f81330d54567654200a9c803b0bfb69c13d
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SOURCING_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SOURCING_DIR / "data"
RFQ_PACK_DIR = SOURCING_DIR / "rfq_packages"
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
    R1E_BOM_PATH,
    R1E_BOM_SHA_EXPECTED,
    USD_CNY,
    VAT_RATE,
    _four_buckets,
    _write_json,
    _write_lf,
    build_ic01_r1e_audited_catalog,
)
from tools.scm02_r3_engine import build_r3_mfg_profiles  # noqa: E402

CENTRAL_R1F_MAIN = "a4ff595f6e62352c9c8c6b3e89e215a176f6051d"
MASTER_R1E_COMMIT = "67e2810503ec2b385ebcaf5bdb4c1f163d13fdb4"
PRIOR_SCM_R1E_HEAD = "a42f1f81330d54567654200a9c803b0bfb69c13d"

# Fixed verified SHA-256 hashes of read-only inputs (verified 2026-12-06)
FIXED_INPUT_SHA256: Dict[str, str] = {
    "central_owner_decisions_json": "20f0940cfd3e2849edd97a792df1438fbdce548751d142151b8b66d22a252f2c",
    "central_task_plan_md": "77eecfe74b3b063a59176f2f5c7e65d2dd25ecb5a8cdb309827263ebeb5ae1d4",
    "central_agent_index_json": "c7079d65bc8100ab4721533cdba5ff51dd57b779184c76a9416b70c9021777d3",
    "central_admission_state_json": "d58e5867f1dff080a242f731779aa869e9a8e7f16a0583b8870014d669924c8b",
    "master_67e28105_updated_bom_csv": R1E_BOM_SHA_EXPECTED,
    "prior_scm_r1e_minimal_cost_closure_json": "a199245bea0dc4395258d8a666f4ec638494bf1b19ffce1a249a4c48283dd002",
    "prior_scm_r1e_rfq_readiness_json": "72102aad3cf20f3692ae829a4c798532986470ab6578d987354a363501422605",
    "prior_scm_r1e_cash_cost_json": "81cfb6c673033580daee276d038f977eba7130a2f7ea8dbb9e713b54b5f81e91",
}


def _tax_incl_cny(usd_ex_vat: float, qty: int = 1) -> float:
    return round(usd_ex_vat * qty * USD_CNY * VAT_RATE, 2)


def build_ic01_r1f_lr_catalog(base_catalog: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build IC01-R1-F audited catalog implementing ONLY DEC-04 approved purchase quantity
    optimizations (LR-CD-01..03). Zero device ECOs adopted (CD-ECO-02 pending, CD-ECO-03 rejected).
    """
    cat = copy.deepcopy(build_ic01_r1e_audited_catalog(base_catalog))
    cat["metadata"]["catalog_version"] = "2026-12-06-scm02-ic01-r1f-dec04-lr01-03"

    # LR-CD-01 (DEC-04 APPROVED): Consolidate BQ25170DSGR LCSC C5208201 across Glasses (4x) + Dock (2x)
    # from 6 + 4 = 10 pcs (4 spares) -> 5 + 3 = 8 pcs (6 used + 2 full spares = 33.3% spare margin; LCSC MOQ=1).
    cat["baseline_items"]["U5-04"].update({
        "moq_verified": 5,
        "attrition_qty": 1,
        "notes": "DEC-04 APPROVED LR-CD-01: Consolidated LCSC C5208201 BQ25170DSGR order with U5-36 (total 8 pcs = 6 design + 2 full spares = 33.3% spare; LCSC MOQ=1). Allocated 5 pcs to U5-04 (4+1) + 3 pcs to U5-36 (2+1).",
    })
    cat["baseline_items"]["U5-36"].update({
        "moq_verified": 3,
        "attrition_qty": 1,
        "notes": "DEC-04 APPROVED LR-CD-01: Consolidated LCSC C5208201 BQ25170DSGR order with U5-04 (total 8 pcs vs prior 10 pcs -> -¥17.79 tax-incl). Zero schematic/PCB/ME/reliability change.",
    })

    # LR-CD-02 (DEC-04 APPROVED): PUI Audio DMM-4026-B-I2S-R DigiKey Cut Tape (Min Qty=1)
    # 4 pcs (2 spares = 100% overbuy) -> 3 pcs (2 used + 1 full spare = 50% spare margin; MUST order Cut Tape, NOT Digi-Reel).
    cat["baseline_items"]["U5-14"].update({
        "moq_verified": 3,
        "attrition_qty": 1,
        "notes": "DEC-04 APPROVED LR-CD-02: DigiKey Cut Tape (Min Qty=1) right-sized 4 -> 3 pcs (2 design + 1 spare = 50% spare; -¥26.87). SPARE RISK: LGA-7 bottom-port mic is reflow-flux sensitive; only 1 spare remains -> enforce 1st-article inspection on PCB1 before PCB2 reflow & confirm Cut Tape (zero Digi-Reel fee).",
    })

    # LR-CD-03 (DEC-04 APPROVED): GCT USB4505-03-0-A DigiKey Cut Tape (Min Qty=1)
    # 5 pcs (4 spares = 400% overbuy for 1 connector) -> 3 pcs (1 used + 2 full spares = 200% spare margin).
    cat["baseline_items"]["U5-16"].update({
        "moq_verified": 3,
        "attrition_qty": 2,
        "notes": "DEC-04 APPROVED LR-CD-03: DigiKey Cut Tape (Min Qty=1) right-sized 5 -> 3 pcs (1 design + 2 spares = 200% spare margin; -¥11.80). Order Cut Tape (zero Digi-Reel fee).",
    })
    return cat


def build_m01_component_evidence() -> Dict[str, Any]:
    """M01: Real purchasable component engineering & supply evidence for 00_MASTER & 04_ME."""
    tlv9021_dk_unit_cny = _tax_incl_cny(1.48, 1)
    tlv9021_dk_buy2_cny = _tax_incl_cny(1.48, 2)
    tlv9021_dk_buy3_cny = _tax_incl_cny(1.48, 3)
    tps3700_dk_buy2_cny = _tax_incl_cny(2.52, 2)
    tlv4021_dk_buy3_cny = _tax_incl_cny(1.52, 3)
    mcp6566_minus1_cny = _tax_incl_cny(0.64, 1)

    rt0402_102k_buy5_cny = _tax_incl_cny(0.14, 5)
    tnpw_69k8_buy5_cny = _tax_incl_cny(0.28, 5)
    cpf_69k8_buy5_cny = _tax_incl_cny(0.33, 5)
    cl05a_moq50_cny = _tax_incl_cny(0.012, 50)

    return {
        "schema_version": "ZYD_HALO_SCM_R1F_COMPONENT_EVIDENCE_v1.0",
        "task_id": "IC01-R1-F-05",
        "audit_date": "2026-12-06",
        "fx_and_vat_basis": {
            "usd_to_cny": USD_CNY,
            "china_vat_multiplier": VAT_RATE,
            "price_type_declaration": "PUBLIC_CATALOG_DISTRIBUTOR_PRICES_NOT_FORMAL_RFQ",
            "governance_note": "Engineering & supply candidate evidence shared with 00_MASTER & 04_ME ONLY. 05_SCM does NOT modify formal BOM/schematic/PCB; once 00_MASTER locks its exact R1-F ECO MPNs, 05_SCM will re-quote only the exact locked delta.",
        },
        "u19_high_precision_comparator_candidates": {
            "baseline_replaced_mpn": "Microchip MCP6566T-E/LT (SC70-5, open-drain, V_OS max +/-10 mV over temp -> TOO WIDE for V_fall>3.05V & V_rise<=3.10V window!)",
            "target_design_window_dec03": "V_fall > 3.05 V, V_rise <= 3.10 V, reliable release at 3.12 V across full guaranteed datasheet tolerances (V_OS, V_REF, R_div, temp); open-drain output required for wired-OR HW_SHED_N.",
            "recommended_primary": {
                "rank": 1,
                "route": "EXTERNAL_REF_DROP_IN_SC70_5",
                "manufacturer": "Texas Instruments",
                "mpn": "TLV9021IDCKR",
                "package": "SC70-5 / SOT-353 (TI DCK)",
                "pinout_compatibility_vs_mcp6566": "PIN-FOR-PIN COMPATIBLE (Pin 1=OUT, Pin 2=GND/V-, Pin 3=IN+, Pin 4=IN-, Pin 5=VDD/V+ — 00_MASTER must verify exact schematic symbol mapping in KiCad).",
                "output_topology": "Open-Drain (supports wired-OR HW_SHED_N pull-up)",
                "guaranteed_specs": {
                    "supply_voltage_v": "1.65 V to 5.5 V",
                    "vos_typ_25c_mv": 0.3,
                    "vos_max_25c_mv": 1.5,
                    "vos_max_full_temp_mv": 2.0,
                    "propagation_delay_typ_ns": 100,
                    "operating_temp_c": "-40 to +125",
                    "improvement_vs_mcp6566": "5x tighter guaranteed worst-case offset (+/-2.0 mV vs +/-10.0 mV max).",
                },
                "mechanical_dimensions_mm": {
                    "body_lxw_mm": "2.00 x 1.25 nom (2.15 x 2.40 max incl. leads)",
                    "max_height_mm": 1.10,
                    "me04_height_alert": "CRITICAL FOR 04_ME: TI DCK (SC70-5) JEDEC max seated height is 1.10 mm (0.90-1.00 mm nom), which exceeds PCB1 F.Cu 1.05 mm cap by +0.05 mm! Confirm Z2 clearance with 04_ME or place U19 on B.Cu (<=1.50 mm cap).",
                },
                "supply_and_pricing_live_2026_12_06": {
                    "lifecycle": "ACTIVE",
                    "digikey_stock": "IN_STOCK (thousands available globally; Cut Tape Min Qty=1)",
                    "digikey_1plus_usd_ex_vat": 1.48,
                    "mouser_1plus_usd_ex_vat": 0.99,
                    "recommended_channel_for_a0": "DIGIKEY_US (consolidate onto existing A0 DigiKey cart to avoid extra ¥180 Mouser overseas freight)",
                    "moq_cut_tape": 1,
                    "recommended_a0_buy_qty": 2,
                    "recommended_a0_spare_policy": "1 design + 1 full spare (100% spare margin); optional 3 pcs = 200% spare margin",
                    "unit_cny_tax_incl_digikey": tlv9021_dk_unit_cny,
                    "buy2_cash_cny_tax_incl_digikey": tlv9021_dk_buy2_cny,
                    "buy3_cash_cny_tax_incl_digikey": tlv9021_dk_buy3_cny,
                    "net_delta_vs_u5_05a_minus1_buy2_cny": round(tlv9021_dk_buy2_cny - mcp6566_minus1_cny, 2),
                    "net_delta_vs_u5_05a_minus1_buy3_cny": round(tlv9021_dk_buy3_cny - mcp6566_minus1_cny, 2),
                    "source_urls": [
                        "https://www.ti.com/product/TLV9021",
                        "https://www.digikey.com/",
                        "https://www.mouser.com/",
                    ],
                },
            },
            "alternatives": [
                {
                    "rank": 2,
                    "route": "INTEGRATED_REF_THIN_TSOT23_6_PASSES_1P05MM_FCU",
                    "manufacturer": "Texas Instruments",
                    "mpn": "TPS3700DDCR",
                    "package": "TSOT-23-6 (TI DDC, 2.90 x 1.60 mm body)",
                    "output_topology": "Open-Drain (dual window comparator; can configure under-voltage UV channel for HW_SHED_N)",
                    "guaranteed_specs": {
                        "supply_voltage_v": "1.8 V to 18 V",
                        "internal_vref_v": 0.400,
                        "threshold_accuracy_typ_25c_pct": 0.25,
                        "threshold_accuracy_max_full_temp_pct": 1.0,
                        "propagation_delay_typ_us": 18.0,
                        "propagation_delay_max_us": 29.0,
                        "operating_temp_c": "-40 to +125",
                    },
                    "mechanical_dimensions_mm": {
                        "max_height_mm": 1.00,
                        "me04_height_alert": "PASSES PCB1 F.Cu <=1.05 mm cap (1.00 mm max height!). Requires new 6-pin footprint & schematic change vs SC70-5.",
                    },
                    "supply_and_pricing_live_2026_12_06": {
                        "lifecycle": "ACTIVE",
                        "digikey_stock": 42620,
                        "digikey_1plus_usd_ex_vat": 2.52,
                        "moq_cut_tape": 1,
                        "recommended_a0_buy_qty": 2,
                        "buy2_cash_cny_tax_incl_digikey": tps3700_dk_buy2_cny,
                        "net_delta_vs_u5_05a_minus1_buy2_cny": round(tps3700_dk_buy2_cny - mcp6566_minus1_cny, 2),
                        "engineering_caveat_for_master": "Slower propagation delay (18 us typ / 29 us max vs 100 ns TLV9021); 00_MASTER must verify against fast-shed transient budget in SPICE.",
                        "source_urls": [
                            "https://www.ti.com/product/TPS3700",
                            "https://www.digikey.com/",
                        ],
                    },
                },
                {
                    "rank": 3,
                    "route": "INTEGRATED_REF_ULTRA_THIN_DSBGA",
                    "manufacturer": "Texas Instruments",
                    "mpn": "TLV4021R1YKAR",
                    "package": "4-DSBGA (0.73 x 0.73 mm, 0.40 mm ball pitch)",
                    "output_topology": "Open-Drain",
                    "guaranteed_specs": {
                        "supply_voltage_v": "1.5 V to 5.5 V",
                        "internal_vref_v": 1.226,
                        "threshold_accuracy_max_25c_pct": 0.5,
                        "threshold_accuracy_max_full_temp_pct": 1.0,
                        "propagation_delay_typ_ns": 450,
                        "operating_temp_c": "-40 to +125",
                    },
                    "mechanical_dimensions_mm": {
                        "max_height_mm": 0.35,
                        "me04_height_alert": "Ultra-thin 0.35 mm max height passes all ME zones. WARNING: 0.40 mm pitch 4-DSBGA is HIGH RISK for A0 Lab Self-Assembly hotplate (requires factory SMT/X-ray); SOT-23 variant (1.45 mm) is too tall for F.Cu.",
                    },
                    "supply_and_pricing_live_2026_12_06": {
                        "lifecycle": "ACTIVE",
                        "digikey_stock": 20592,
                        "digikey_1plus_usd_ex_vat": 1.52,
                        "moq_cut_tape": 1,
                        "recommended_a0_buy_qty": 3,
                        "buy3_cash_cny_tax_incl_digikey": tlv4021_dk_buy3_cny,
                        "net_delta_vs_u5_05a_minus1_buy3_cny": round(tlv4021_dk_buy3_cny - mcp6566_minus1_cny, 2),
                        "source_urls": [
                            "https://www.ti.com/product/TLV4021",
                            "https://www.digikey.com/",
                        ],
                    },
                },
                {
                    "rank": 4,
                    "route": "BACKUP_EXTERNAL_REF_SOT23_5",
                    "manufacturer": "Texas Instruments",
                    "mpn": "LMV7275MF/NOPB",
                    "package": "SOT-23-5 (1.45 mm max height -> B.Cu ONLY)",
                    "output_topology": "Open-Drain",
                    "guaranteed_specs": {
                        "vos_max_25c_mv": 4.0,
                        "propagation_delay_typ_ns": 880,
                        "propagation_delay_max_us": 2.1,
                        "operating_temp_c": "-40 to +85",
                    },
                    "mechanical_dimensions_mm": {
                        "max_height_mm": 1.45,
                        "me04_height_alert": "Exceeds F.Cu 1.05 mm cap; B.Cu (<=1.50 mm) ONLY. Inferior Vos (+/-4 mV vs +/-2 mV TLV9021) and higher cost ($2.02).",
                    },
                    "supply_and_pricing_live_2026_12_06": {
                        "lifecycle": "ACTIVE",
                        "digikey_1plus_usd_ex_vat": 2.02,
                        "moq_cut_tape": 1,
                        "source_urls": ["https://www.ti.com/product/LMV7275"],
                    },
                },
            ],
            "explicitly_rejected_candidates": [
                {
                    "mpn": "TI TLV1811DBVR",
                    "reason": "REJECTED FOR WIRED-OR HW_SHED_N: Push-Pull output (NOT open-drain); open-drain sibling is TLV1821.",
                },
                {
                    "mpn": "Microchip MCP6566T-E/LT (kept for U15/U18/U31/U34 only)",
                    "reason": "REJECTED FOR U19 PRECISION THRESHOLD: +/-10 mV max Vos over temp breaks DEC-03 V_fall>3.05V / V_rise<=3.10V window.",
                },
            ],
        },
        "precision_0p1pct_resistor_candidates": {
            "critical_supply_findings_for_master": [
                "INVALID MPN ALERT (R1E-SCM-02): Master R1-E BOM U5-05F lists Panasonic ERA-1AEB1023C (102k) and ERA-1AEB6982C (69.8k) — Panasonic ERA-1A (0201 0.1%) officially tops out at 10 kOhm; these MPNs DO NOT EXIST!",
                "CATALOG CEILING ALERT: Yageo RT0201 (0201 0.1% thin-film) officially tops out at 75 kOhm. Values >=102 kOhm (102k, 150k, 1.40M, 1.50M in U5-05F) CANNOT be purchased as 0201 0.1% and MUST either scale <=75 kOhm in 0201 OR upgrade footprint to 0402 0.1%!",
                "LIVE OOS CATCH (2026-12-06): On DigiKey, 0402 69.8 kOhm 0.1% Yageo RT0402BRD0769K8L, Panasonic ERA-2AEB6982X, and Susumu RG1005P-6982-B-T5 are ALL currently Out of Stock! Use verified in-stock Vishay Dale TNPW040269K8BEED (67k+ stock) or TE CPF0402B69K8E1 (5.7k+ stock)!",
            ],
            "option_a_0402_stocked_102k_and_69p8k_exact_values": {
                "recommended_for_master_if_0402_layout_fits": True,
                "parts": [
                    {
                        "designator_role": "R_SHED_V1 (102 kOhm +/-0.1%)",
                        "manufacturer": "Yageo",
                        "mpn": "RT0402BRD07102KL",
                        "package": "0402 (1005 Metric)",
                        "resistance_ohm": 102000,
                        "tolerance_pct": 0.1,
                        "tcr_ppm_c": 25,
                        "power_w": 0.0625,
                        "max_working_voltage_v": 50,
                        "operating_temp_c": "-55 to +155",
                        "max_height_mm": 0.35,
                        "digikey_stock_2026_12_06": "10,900+ IN_STOCK",
                        "moq_cut_tape": 1,
                        "recommended_a0_buy_qty": 5,
                        "digikey_1plus_usd_ex_vat": 0.14,
                        "buy5_cash_cny_tax_incl": rt0402_102k_buy5_cny,
                        "source_urls": ["https://www.digikey.com/"],
                    },
                    {
                        "designator_role": "R_SHED_V2 (69.8 kOhm +/-0.1%) — PRIMARY IN-STOCK",
                        "manufacturer": "Vishay Dale",
                        "mpn": "TNPW040269K8BEED",
                        "package": "0402 (1005 Metric, AEC-Q200 sulfur-resistant thin film)",
                        "resistance_ohm": 69800,
                        "tolerance_pct": 0.1,
                        "tcr_ppm_c": 25,
                        "power_w": 0.10,
                        "max_working_voltage_v": 50,
                        "operating_temp_c": "-55 to +155",
                        "max_height_mm": 0.40,
                        "digikey_stock_2026_12_06": "67,000+ IN_STOCK",
                        "moq_cut_tape": 1,
                        "recommended_a0_buy_qty": 5,
                        "digikey_1plus_usd_ex_vat": 0.28,
                        "buy5_cash_cny_tax_incl": tnpw_69k8_buy5_cny,
                        "source_urls": ["https://www.digikey.com/"],
                    },
                    {
                        "designator_role": "R_SHED_V2 (69.8 kOhm +/-0.1%) — SECOND SOURCE IN-STOCK",
                        "manufacturer": "TE Connectivity",
                        "mpn": "CPF0402B69K8E1",
                        "package": "0402 (1005 Metric)",
                        "resistance_ohm": 69800,
                        "tolerance_pct": 0.1,
                        "tcr_ppm_c": 25,
                        "power_w": 0.063,
                        "max_working_voltage_v": 25,
                        "operating_temp_c": "-55 to +155",
                        "max_height_mm": 0.35,
                        "digikey_stock_2026_12_06": "5,700+ IN_STOCK",
                        "moq_cut_tape": 1,
                        "recommended_a0_buy_qty": 5,
                        "digikey_1plus_usd_ex_vat": 0.33,
                        "buy5_cash_cny_tax_incl": cpf_69k8_buy5_cny,
                        "source_urls": ["https://www.digikey.com/"],
                    },
                ],
                "oos_0402_69k8_mpns_avoided": [
                    "Yageo RT0402BRD0769K8L (DigiKey OOS as of 2026-12-06)",
                    "Panasonic ERA-2AEB6982X (DigiKey OOS as of 2026-12-06)",
                    "Susumu RG1005P-6982-B-T5 (DigiKey OOS as of 2026-12-06)",
                ],
                "combined_buy5_each_cash_cny_tax_incl": round(rt0402_102k_buy5_cny + tnpw_69k8_buy5_cny, 2),
                "net_delta_vs_r1e_u5_05f_4p40_placeholder_cny": round(rt0402_102k_buy5_cny + tnpw_69k8_buy5_cny - 4.40, 2),
            },
            "option_b_0201_scaled_down_pair_le_75kohm": {
                "recommended_if_zero_footprint_change_mandatory": True,
                "note": "Keeps 0201 footprint (0.26 mm max height) by scaling divider <=75 kOhm (quiescent current ~36 uA @ 3.1V vs ~18 uA at 102k+69.8k — 00_MASTER must verify Iq & hysteresis feedback scaling).",
                "verified_stocked_0201_candidates": [
                    {
                        "mpn": "Yageo RT0201BRD0749K9L",
                        "resistance_ohm": 49900,
                        "tolerance_pct": 0.1,
                        "tcr_ppm_c": 25,
                        "max_height_mm": 0.26,
                        "operating_temp_c": "-55 to +155",
                        "digikey_stock_2026_12_06": "IN_STOCK (Cut Tape ~0.33 USD 1+ / ~0.28 USD 10+)",
                    },
                    {
                        "mpn": "Yageo RT0201BRD0751K1L",
                        "resistance_ohm": 51100,
                        "tolerance_pct": 0.1,
                        "tcr_ppm_c": 25,
                        "max_height_mm": 0.26,
                        "operating_temp_c": "-55 to +155",
                        "digikey_stock_2026_12_06": "ACTIVE / AVAILABLE (confirm exact live CT stock before lock; pair with stocked 33.2k/34.8k RT0201 value)",
                    },
                ],
                "legacy_u5_05f_audit_alert": "00_MASTER should also audit the remaining 16x U5-05F resistors (8x 150k, 4x 1.50M, 4x 1.40M) which still list non-existent ERA-1A 0201 0.1% >10k MPNs.",
            },
        },
        "cap_0402_4p7uf_10v_x5r_candidates": {
            "target_bom_line": "U5-05P (C_FG_VDD_R, C_FG_VDD_L — 2x BQ27427 VDD decoupling, TI SLUSEB5B min >= 2.2 uF effective @ 1.8V DC bias)",
            "master_r1e_oos_mpn": "Murata GRM155R61A475MEAAD (OOS at LCSC & DigiKey; 17-week factory lead time; ALSO datasheet max thickness is 0.65 mm [0.50+/-0.15mm], NOT 0.55 mm as written in R1-E BOM!)",
            "recommended_primary": {
                "rank": 1,
                "manufacturer": "Samsung Electro-Mechanics",
                "mpn": "CL05A475MP5NRNC",
                "package": "0402 (1005 Metric)",
                "capacitance_uf_nominal": 4.7,
                "tolerance_pct": 20,
                "rated_voltage_v": 10.0,
                "dielectric": "X5R (+/-15% over -55 to +85 C)",
                "operating_temp_c": "-55 to +85",
                "effective_capacitance_at_1p8v_dc_bias_uf": "3.3 to 4.0 uF typical (70-85% retention at 1.8V DC; stays >= 2.2 uF TI BQ27427 minimum even after -20% tol & temp derating — 00_MASTER/01_QA to verify worst-case corner with Samsung CL05A475MP5NRNC SPICE/DC-bias curve)",
                "mechanical_dimensions_mm": {
                    "length_mm": "1.00 +/- 0.15",
                    "width_mm": "0.50 +/- 0.15",
                    "thickness_nominal_mm": 0.50,
                    "thickness_tolerance_mm": 0.15,
                    "max_height_mm": 0.65,
                    "me04_height_alert": "CRITICAL CORRECTION FOR 04_ME & 00_MASTER: Datasheet MAX thickness is 0.65 mm (0.50 +/- 0.15 mm), NOT 0.55 mm! Still passes B.Cu <=1.50 mm cap with 0.85 mm margin, but 04_ME must update Z-clearance/FPC 0.01 mm stack check.",
                },
                "supply_and_pricing_live_2026_12_06": {
                    "lifecycle": "ACTIVE (JLCPCB Basic Part)",
                    "lcsc_stock": "1,000,000+ IN_STOCK",
                    "moq": 50,
                    "lcsc_unit_usd_ex_vat_conservative": 0.012,
                    "moq50_cash_cny_tax_incl": cl05a_moq50_cny,
                    "delta_vs_r1e_u5_05p_6p21_cny": round(cl05a_moq50_cny - 6.21, 2),
                    "source_urls": [
                        "https://www.lcsc.com/",
                        "https://www.samsungsem.com/",
                    ],
                },
            },
            "second_source": {
                "rank": 2,
                "manufacturer": "Taiyo Yuden",
                "mpn": "LMK105BJ475MV-F",
                "package": "0402 (1005 Metric)",
                "capacitance_uf_nominal": 4.7,
                "tolerance_pct": 20,
                "rated_voltage_v": 10.0,
                "dielectric": "X5R (-55 to +85 C)",
                "max_height_mm": 0.65,
                "supply_and_pricing_live_2026_12_06": {
                    "lifecycle": "ACTIVE (verify exact LMK105BJ475MV-F / successor LMK105BJ475MVHF stock on DigiKey/Mouser)",
                    "digikey_1plus_usd_ex_vat_band": "0.15 - 0.22",
                    "moq_cut_tape": 1,
                    "source_urls": ["https://www.digikey.com/"],
                },
            },
        },
        "estimated_r1f_m01_eco_cash_deltas_cny": {
            "note": "Model sensitivity pending 00_MASTER formal R1-F ECO commit; 05_SCM does NOT modify formal BOM.",
            "path_a_tlv9021_buy2_plus_0402_0p1pct_buy5x2_plus_cl05a": {
                "u19_comparator_net_delta_cny": round(tlv9021_dk_buy2_cny - mcp6566_minus1_cny, 2),
                "precision_resistors_net_delta_cny": round(rt0402_102k_buy5_cny + tnpw_69k8_buy5_cny - 4.40, 2),
                "u5_05p_samsung_cl05a_delta_cny": round(cl05a_moq50_cny - 6.21, 2),
                "total_eco_net_delta_cny": round(
                    (tlv9021_dk_buy2_cny - mcp6566_minus1_cny)
                    + (rt0402_102k_buy5_cny + tnpw_69k8_buy5_cny - 4.40)
                    + (cl05a_moq50_cny - 6.21),
                    2,
                ),
            },
            "path_b_tps3700_buy2_plus_0402_0p1pct_buy5x2_plus_cl05a": {
                "u19_comparator_net_delta_cny": round(tps3700_dk_buy2_cny - mcp6566_minus1_cny, 2),
                "precision_resistors_net_delta_cny": round(rt0402_102k_buy5_cny + tnpw_69k8_buy5_cny - 4.40, 2),
                "u5_05p_samsung_cl05a_delta_cny": round(cl05a_moq50_cny - 6.21, 2),
                "total_eco_net_delta_cny": round(
                    (tps3700_dk_buy2_cny - mcp6566_minus1_cny)
                    + (rt0402_102k_buy5_cny + tnpw_69k8_buy5_cny - 4.40)
                    + (cl05a_moq50_cny - 6.21),
                    2,
                ),
            },
            "path_c_tlv4021_dsbga_buy3_plus_0402_0p1pct_buy5x2_plus_cl05a": {
                "u19_comparator_net_delta_cny": round(tlv4021_dk_buy3_cny - mcp6566_minus1_cny, 2),
                "precision_resistors_net_delta_cny": round(rt0402_102k_buy5_cny + tnpw_69k8_buy5_cny - 4.40, 2),
                "u5_05p_samsung_cl05a_delta_cny": round(cl05a_moq50_cny - 6.21, 2),
                "total_eco_net_delta_cny": round(
                    (tlv4021_dk_buy3_cny - mcp6566_minus1_cny)
                    + (rt0402_102k_buy5_cny + tnpw_69k8_buy5_cny - 4.40)
                    + (cl05a_moq50_cny - 6.21),
                    2,
                ),
            },
        },
    }


def build_m03_rfq_register_and_pack() -> Dict[str, Any]:
    """M03: Honest WAIT_SEND formal RFQ register (RFQ-01..05) + PCB TH addendum & redacted pack."""
    prior_rfq = load_json(SOURCING_DIR / "RFQ_READINESS_R1E.json")
    prior_map = {g["rfq_id"]: g for g in prior_rfq["rfq_groups"]}

    channel_audit = {
        "audit_date": "2026-12-06",
        "dec04_rfq_authorized": True,
        "dec04_purchase_authorized": False,
        "connected_outbound_plugin_accounts": [],
        "plugin_account_check_output": "No installed plugins declare account sign-ins (verified via list_plugin_accounts 2026-12-06).",
        "authorized_sender_identity_present": False,
        "verified_vendor_email_or_portal_contacts_on_file": False,
        "honest_dispatch_status": "WAIT_SEND",
        "anti_fabrication_assertion": "ZERO fabricated sends, ZERO fabricated contact persons, ZERO fabricated supplier quotes, ZERO purchase orders/payments/terms accepted.",
        "owner_action_required_to_dispatch": "Owner to supply authorized sender email/WeChat/portal account and verified supplier contacts (or dispatch directly using sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md).",
    }

    r1f_groups: List[Dict[str, Any]] = []
    extra_specs = {
        "RFQ-01": {
            "priority": "P0_SAFETY_AND_MASS_CRITICAL",
            "target_vendors_public": ["Grepow (格瑞普电池 — ultra-narrow HV LiPo factory)"],
            "critical_technical_questions": [
                "Signed datasheet for GRP220535 (31mAh 4.35V HV 2C) [PACK-142 priority] & GRP220550 (47mAh 4.35V) [PACK-149 backup].",
                "Real DCIR (mOhm) vs SOC (100%/50%/20%/5%) and temperature (0C/25C/45C), PLUS 3-10 ms & 50-200 ms transient pulse SOA discharge curves (max pulse current & voltage sag limit).",
                "Folded-PCM overall dimensions (GRP220535 L<=39.2mm, W<=5.75mm, T<=2.50mm; GRP220550 L<=51.5mm, W<=5.75mm, T<=2.75mm) & weighed bare+PCM sample mass (g).",
                "Confirm 0 CNY public-mold NRE, domestic MOQ (4 pcs PACK-142 / +2 pcs PACK-149), 13% VAT-incl CNY sample price, lead time, and domestic hazmat shipping fee.",
            ],
            "dispatch_pack_section": "sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md#rfq-01",
        },
        "RFQ-02": {
            "priority": "P0_SAFETY_AND_MASS_CRITICAL",
            "target_vendors_public": ["Shenzhen domestic soft-pack LiPo manufacturers (e.g., EEMB / DataPower / JHY / verified 1688 OEM factory)"],
            "critical_technical_questions": [
                "Signed datasheet for LP400718 (40mAh 4.20V 1C) with folded-PCM mechanical drawing verifying L<=19.5mm, H<=7.60mm, T<=4.10mm.",
                "Real DCIR vs SOC/temperature (0C/25C/45C) AND 3-10 ms / 50-200 ms transient pulse SOA curves (public page only lists fresh AC ESR <200 mOhm — insufficient for M09/T02 closure!).",
                "Confirm internal PCM cutoff thresholds vs external TI BQ29700 non-duplication, weighed sample mass (g), domestic MOQ5 13% VAT-incl CNY quote (avoiding PolyBattery $10/ea + ¥160 overseas hazmat air freight).",
            ],
            "dispatch_pack_section": "sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md#rfq-02",
        },
        "RFQ-03": {
            "priority": "P1_ME_INTERFACE_AND_COST",
            "target_vendors_public": ["Shenzhen pogo-pin OEMs (e.g., CFE / Pomagtor / LCSC pogo vendors) + JLC3DP carrier"],
            "critical_technical_questions": [
                "Specific MPN & STEP 3D for 2x4 1.27mm low-profile SMT pogo strip + ENIG flat target mating inside <=4.80x5.50x6.40mm 3DP carrier (MECH-11 zero-mold path).",
                "Confirm Pin7 DET_INT# recess 0.18+/-0.05mm, working stroke 0.48mm, contact resistance <=50 mOhm, 10,000-cycle durability, IPX4 wet creepage suitability, and 2-set sample 13% VAT-incl CNY quote.",
            ],
            "dispatch_pack_section": "sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md#rfq-03",
        },
        "RFQ-04": {
            "priority": "P1_ENCLOSURE_DFM_AND_PCB_TH_CAPABILITY",
            "target_vendors_public": ["JLC3DP (嘉立创3D打印 — enclosures) & JLCPCB / HQPCB (华秋电路 — PCB TH capability addendum)"],
            "critical_technical_questions": [
                "JLC3DP (MECH-05 Hybrid SLA+SLS Glasses Shells 2 sets + MECH-08 SLA Dock Shell 1 set): formal DFM clearance on frozen ME-02 STLs (min wall >=0.90mm, 3201PA-F SLS main temple inner Z=8.10+/-0.10mm), 13% VAT-incl CNY checkout quote.",
                "PCB Capability Pre-Inquiry Addendum (JLCPCB & HQPCB, non-binding pending SNAP-1 Gerbers): confirm zero-EQ capability & 5-pc prototype CNY quote for PCB1+PCB2 6L 0.80mm FR-4 ENIG + PCB3 4L 0.80mm FR-4 ENIG using ORDINARY TH 0.40/0.20mm (0.10mm annular ring) priority vs conditional localized 6L POFV (+¥60 JLC / +¥600-1,000 HQPCB).",
            ],
            "dispatch_pack_section": "sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md#rfq-04",
        },
        "RFQ-05": {
            "priority": "P1_ACOUSTIC_AND_ME_ENVELOPE",
            "target_vendors_public": ["Shenzhen micro-acoustic speaker OEMs (e.g., Soberton / Goertek distributors / verified 0712 micro-box factories)"],
            "critical_technical_questions": [
                "Signed PDF datasheet & STEP 3D for 0712 ultra-slim rectangular micro-box speaker strictly <=12.0(Y) x 7.0(Z) x 2.00(X) mm, 8 Ohm, 0.5W (NO Dia 12mm round substitutions!).",
                "Impedance curve, SPL frequency response, thickness tolerance, weighed sample mass (g), and 2-4 pc sample 13% VAT-incl CNY quote.",
            ],
            "dispatch_pack_section": "sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md#rfq-05",
        },
    }

    for rid in ("RFQ-01", "RFQ-02", "RFQ-03", "RFQ-04", "RFQ-05"):
        base = copy.deepcopy(prior_map[rid])
        base["status"] = "WAIT_SEND"
        base["rfq_sent_externally"] = False
        base["sent_timestamp_utc"] = None
        base["vendor_reply_received"] = False
        base["formal_quote_received"] = False
        base["binding_quote_cny"] = None
        base["wait_send_reason"] = "No authorized outbound email/vendor channel or verified supplier contact credentials in Agent environment (list_plugin_accounts returned 0 connected accounts); ready-to-send inquiry pack prepared."
        base.update(extra_specs[rid])
        r1f_groups.append(base)

    register = {
        "schema_version": "ZYD_HALO_SCM_R1F_RFQ_REGISTER_v1.0",
        "task_id": "IC01-R1-F-05",
        "audit_date": "2026-12-06",
        "anchors": {
            "central_r1f_main": CENTRAL_R1F_MAIN,
            "master_commit": MASTER_R1E_COMMIT,
            "prior_scm_head": PRIOR_SCM_R1E_HEAD,
        },
        "governance_declaration": {
            "dec04_rfq_authorized": True,
            "dec04_purchase_authorized": False,
            "total_rfq_groups": 5,
            "sent_count": 0,
            "replied_count": 0,
            "formal_quotes_closed_count": 0,
            "wait_send_count": 5,
            "formal_quote_coverage_pct": 0.0,
            "rfq_sent_externally": False,
            "procurement_executed": False,
            "fabricated_sends_count": 0,
            "fabricated_quotes_count": 0,
            "pack_priority": "PACK-142 priority / PACK-149 backup",
            "battery_esr_soa_evidence_gap": "RETAINED_BLOCKED (0/2 cell families have signed DCIR + 3-10ms transient SOA curves)",
            "pcb_ordinary_th_capability_confirmation": "WAIT_SEND (JLCPCB & HQPCB formal EQ confirmation for 6L/4L 0.80mm ENIG 0.40/0.20mm Ordinary TH queued in RFQ-04 PCB addendum; binding quote waits for SNAP-1 Gerbers)",
        },
        "outbound_channel_and_identity_audit": channel_audit,
        "rfq_groups": r1f_groups,
    }

    pack_md = """# ZYD HALO｜IC01-R1-F-05 Formal RFQ Dispatch Pack (RFQ-01 ~ RFQ-05 + PCB TH Addendum)

> **GOVERNANCE & NON-BINDING NOTICE (`DEC-04`)**
> - **Status**: **`WAIT_SEND`** (0/5 sent externally; Agent environment has zero connected email/vendor plugin accounts via `list_plugin_accounts` and zero verified supplier email contacts on file — zero sends/quotes fabricated).
> - **Scope**: **FORMAL TECHNICAL & PRICE INQUIRY ONLY** (`rfq_authorized: true`, `purchase_authorized: false`).
> - **STRICT PROHIBITIONS**: This dispatch pack is **NOT** a Purchase Order (PO), does **NOT** authorize ordering, payment, prepayment, tooling start, or acceptance of supplier commercial terms.
> - **Redaction**: All personal names, sender emails, phone numbers, and delivery addresses are redacted as `[OWNER_REDACTED_*]` for Owner insertion upon authorized dispatch.

---

## Common Header for All 5 Inquiries

- **Project Reference**: ZYD HALO A0 Engineering Prototype (QTY=1 evaluation; optional QTY=5 pilot reference)
- **Authorized Sender**: `[OWNER_REDACTED_NAME / COMPANY]` (`[OWNER_REDACTED_EMAIL]`)
- **Required Quote Terms**: Itemized CNY unit price, MOQ, 13% China VAT status (含税/不含税), NRE/tooling fee (`0 CNY` public-mold confirmation where applicable), domestic express/hazmat freight, lead time (working days), and quote validity period.
- **Commercial Disclaimer**: *This inquiry is for engineering DFM verification and formal quotation only; it does not constitute a purchase order, payment commitment, or acceptance of commercial terms.*

---

<a id="rfq-01"></a>
## RFQ-01｜Ultra-Narrow HV LiPo Cells (`GRP220535` Priority / `GRP220550` Backup) — **P0 SAFETY & MASS CRITICAL**

- **Target Supplier**: Grepow (格瑞普电池 — Official Sales / FAE)
- **Public Reference**: `https://www.grepow.com/shaped-battery/ultra-narrow-battery.html`
- **BOM Line / Gates**: `U5-28` (`G30`, `G13`, `G14`, `G16`)
- **Requested Sample Qty**:
  - **Priority (`PACK-142`)**: `4 pcs` `GRP220535` (31 mAh, 4.35 V HV, 2C; 2 design + 2 spares)
  - **Backup (`PACK-149`)**: `+2 pcs` `GRP220550` (47 mAh, 4.35 V HV, 2C; optional quotation line)
- **Mandatory Technical & Safety Data Requested (Required to Close M09/T02 & Mass Gate)**:
  1. Signed manufacturer PDF specification sheet for `GRP220535` (and `GRP220550`), explicitly confirming **4.35 V charge voltage** and **2C continuous/pulse discharge rating**.
  2. **Real DCIR (mΩ) vs SOC (100% / 50% / 20% / 5%) & Temperature (`0°C / 25°C / 45°C`)**.
  3. **Transient Pulse SOA Curve (`3–10 ms` and `50–200 ms` peak discharge current & minimum terminal voltage limits)** to verify hardware fast-shed safety margin.
  4. **Folded-PCM Mechanical Envelope**: confirm `GRP220535 <= 39.2(L) × 5.75(W) × 2.50(T) mm` (38.0 mm nom) and `GRP220550 <= 51.5(L) × 5.75(W) × 2.75(T) mm` (50.0 mm nom), plus **weighed bare + PCM mass (g)**.
  5. Confirm **0 CNY public-mold NRE**, exact MOQ, 13% VAT-incl CNY sample price, lead time, and domestic hazardous-goods shipping fee.

---

<a id="rfq-02"></a>
## RFQ-02｜Base 40 mAh Mini LiPo Cell (`LP400718`) — **P0 SAFETY & MASS CRITICAL**

- **Target Supplier**: Shenzhen Domestic Soft-Pack LiPo Factory (e.g., EEMB / DataPower / JHY / verified Shenzhen OEM)
- **Public Reference**: `https://www.li-polymer-battery.com/lp400718-3-7v-40mah-lipo-battery/`
- **BOM Line / Gates**: `U5-27` (`G14`, `G13`, `G16`)
- **Requested Sample Qty**: `5 pcs` (MOQ5 domestic sample lot; 2 design under `PACK-142` / 1 under `PACK-149`)
- **Mandatory Technical & Safety Data Requested**:
  1. Signed manufacturer PDF datasheet for `LP400718` (40 mAh, 3.7 V nom / 4.20 V max, 1C) with folded-PCM mechanical drawing confirming **`L <= 19.5 mm`, `H <= 7.60 mm`, `T <= 4.10 mm`**.
  2. **Real DCIR (mΩ) vs SOC & Temperature (`0°C / 25°C / 45°C`)** AND **`3–10 ms` / `50–200 ms` transient pulse SOA curves** (public catalog only states fresh 1 kHz AC ESR `<200 mΩ`, which is NOT sufficient for transient brownout/safety sign-off).
  3. Internal PCM IC model & OV/UV/OC thresholds (to confirm non-duplication / compatibility with external TI `BQ29700`), plus **actual weighed sample mass (g)** (~0.80 g target).
  4. Shenzhen domestic 13% VAT-incl CNY MOQ5 sample quote & domestic freight (explicitly avoiding overseas `$10/pc + ¥160` hazmat air freight).

---

<a id="rfq-03"></a>
## RFQ-03｜8-Pin Magnetic Quick-Release Pogo Assembly (`MECH-11` Zero-Mold)

- **Target Supplier**: Shenzhen Pogo-Pin OEM (e.g., CFE / Pomagtor / LCSC pogo supplier)
- **BOM Lines / Gates**: `U5-18`, `U5-37` (`G18`, `G09`, `G14`)
- **Requested Sample Qty**: `2 sets` (Glasses L+R + Dual-Slot Dock mating interfaces) + spares
- **Mandatory Technical Specifications**:
  1. Low-profile **`2×4` `1.27 mm` pitch SMT pogo-pin header** + matching **ENIG flat target pad strip** fitting inside `<= 4.80(X) × 5.50(Y) × 6.40(Z) mm` 3DP carrier with `2× N52SH Ø2.0 × 1.5 mm` magnets (zero custom plastic mold NRE).
  2. **Pin 7 (`DET_INT#`) last-mate / first-break recess `0.18 ± 0.05 mm`**, working stroke `0.48 mm`, rated contact resistance **`<= 50 mΩ`**, durability `>= 10,000 cycles`, IPX4 wet-creepage / gold-plating thickness spec.
  3. Exact vendor MPN, STEP 3D model, 13% VAT-incl CNY quote, MOQ, and lead time.

---

<a id="rfq-04"></a>
## RFQ-04｜Zero-Tooling A0 Enclosures (`MECH-05` / `MECH-08`) + **PCB Ordinary TH Capability Addendum**

### Part 4A — 3D Printed Enclosures (`U5-32`, `U5-38`; Gates `G19`, `G34`, `G14`)
- **Target Supplier**: JLC3DP (嘉立创3D打印 — `https://jlc3dp.com/3d-printing-quote`)
- **Requested Qty**: `2 sets` Glasses Shells (`MECH-05` Hybrid: Front Frame JLC Black SLA `±0.15 mm` + Main/Detachable Temples `3201PA-F` PA12 SLS HDT `147°C`) + `1 set` Dual-Slot Dock Shell (`MECH-08` SLA).
- **Mandatory Verification**: Upload frozen SNAP-1-regressed ME-02 STLs for formal DFM clearance (minimum wall `>= 0.90 mm`, main temple inner U1 optical slot `Z = 8.10 ± 0.10 mm`), 13% VAT-incl CNY checkout quote, and lead time.

### Part 4B — PCB Ordinary TH Capability & Pre-EQ Inquiry Addendum (JLCPCB & HQPCB)
- **Target Suppliers**: JLCPCB (嘉立创) & HQPCB (华秋电路 — Domestic Second Source)
- **Scope**: Pre-EQ capability verification (non-binding until `00_MASTER` freezes SNAP-1 Gerbers after `DEC-01` whitelist cleanup):
  1. **Priority Ordinary TH Spec**: `PCB1 + PCB2` **6-Layer `0.80 mm` FR-4 ENIG** (stamp-hole panelized) + `PCB3` **4-Layer `0.80 mm` FR-4 ENIG**, minimum mechanical via **`0.40 mm` pad / `0.20 mm` drill (`0.10 mm` annular ring)**, `0` BGA via-in-pad, `0` HDI microvias. Confirm zero-EQ manufacturability, `0.80 mm` 6L warpage tolerance, and 5-pc prototype 13% VAT-incl CNY quote (paid tier, no free coupons).
  2. **Conditional Backup Quote (Reference Only)**: Localized IPC-4761 Type VII **POFV (resin plug + copper cap)** on 6L `PCB1+PCB2` ONLY (keeping `PCB3` 4L ordinary TH) — confirm exact special-process surcharge (`+¥60` JLC vs `+¥600–1,000` HQPCB benchmark) and lead-time delta.

---

<a id="rfq-05"></a>
## RFQ-05｜`0712` Ultra-Slim Open-Ear Micro-Box Speakers (`12.0 × 7.0 × <=2.0 mm`)

- **Target Supplier**: Shenzhen Micro-Acoustic Speaker OEM (verified `0712` rectangular micro-box factory)
- **BOM Line / Gates**: `U5-15` (`G04`, `G13`, `G14`)
- **Requested Sample Qty**: `2–4 pcs` (`2` design + up to `2` spares)
- **Mandatory Technical Specifications**:
  1. Rectangular micro-box strictly **`<= 12.0(Y) × 7.0(Z) × 2.00(X) mm`**, **`8 Ω`**, **`0.5 W`** rated (**DO NOT substitute `Ø12 mm` round speakers**).
  2. Signed manufacturer PDF datasheet (impedance curve, SPL frequency response, THD, thickness tolerance), STEP 3D model, weighed sample mass (g), 13% VAT-incl CNY sample quote, MOQ, and lead time.
"""
    _write_lf(RFQ_PACK_DIR / "IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md", pack_md)
    return register


def run_r1f_all(write_signoff: bool = False) -> Dict[str, Any]:
    raw_bytes = R1E_BOM_PATH.read_bytes()
    bom_sha = hashlib.sha256(raw_bytes).hexdigest()
    assert bom_sha == R1E_BOM_SHA_EXPECTED, f"R1-E BOM SHA mismatch: {bom_sha}"

    r1e_bom = load_bom_csv(R1E_BOM_PATH)
    base_cat = load_json(DATA_DIR / "price_catalog_20261204.json")
    base_mfg = load_json(DATA_DIR / "mfg_profiles.json")
    r3_mfg = load_json(DATA_DIR / "mfg_profiles_r3.json")
    mfg_merged = build_r3_mfg_profiles(base_mfg, r3_mfg)

    cat_r1e = build_ic01_r1e_audited_catalog(base_cat)
    cat_r1f_lr = build_ic01_r1f_lr_catalog(base_cat)

    tier_ab_me02 = ["CAND-03", "CAND-05", "CAND-08", "CAND-09", "CAND-11", "CAND-16", "CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq = tier_ab_me02 + ["CAND-12", "CAND-13", "CAND-17"]

    # Evaluate R1-E pre-LR baseline vs DEC-04 LR-CD-01..03 optimized scenarios directly in bom_cost_engine
    scenario_specs = [
        ("R1F-S2C-BASE-BEFORE-LR", cat_r1e, "R3_TH_SPLIT_2X6L_1X4L", "LAB_SELF_DUAL_STENCIL_WITH_CONSUMABLES", tier_ab_me02, True, 1, "PACK-142",
         "R1-E conservative baseline BEFORE DEC-04 LR-CD-01..03 (U5-31 ¥160 + U5-39 ¥80 intact = ¥3,056.45)"),
        ("R1F-S2C-LR01-03-PRE-ECO-REF", cat_r1f_lr, "R3_TH_SPLIT_2X6L_1X4L", "LAB_SELF_DUAL_STENCIL_WITH_CONSUMABLES", tier_ab_me02, True, 1, "PACK-142",
         "DEC-04 approved LR-CD-01..03 applied on 67e28105 BEFORE R1-F component ECOs (REFERENCE ONLY — NOT frozen as final budget; retains ¥80 U5-31 + ¥80 U5-39 consumables)"),
        ("R1F-S2B-LR01-03-SEL-SMT-PRE-ECO", cat_r1f_lr, "R3_TH_SPLIT_2X6L_1X4L", "JLC_SELECTIVE_CORE_SMT", tier_ab_me02, True, 1, "PACK-142",
         "DEC-04 LR-CD-01..03 + Split TH (¥560) + Selective Core SMT (¥237.70) BEFORE R1-F ECOs"),
        ("R1F-S2E-LR01-03-MIN-POFV-PRE-ECO", cat_r1f_lr, "R3_MIN_POFV_PCB12_SPLIT4L", "LAB_SELF_DUAL_STENCIL_WITH_CONSUMABLES", tier_ab_me02, True, 1, "PACK-142",
         "DEC-04 LR-CD-01..03 + Conditional Localized 6L POFV (¥620) BEFORE R1-F ECOs"),
        ("R1F-S2C-LR01-03-PACK149-PRE-ECO", cat_r1f_lr, "R3_TH_SPLIT_2X6L_1X4L", "LAB_SELF_DUAL_STENCIL_WITH_CONSUMABLES", tier_ab_me02, True, 1, "PACK-149",
         "DEC-04 LR-CD-01..03 + Backup PACK-149 Ordinary TH BEFORE R1-F ECOs"),
        ("R1F-S3-LR01-03-POST-RFQ-TARGET", cat_r1f_lr, "R3_TH_SPLIT_2X6L_1X4L", "LAB_SELF_DUAL_STENCIL_WITH_CONSUMABLES", tier_post_rfq, True, 1, "PACK-142",
         "Post-RFQ Domestic Target Assumption + LR-CD-01..03 BEFORE R1-F ECOs (0/5 formal quotes — NOT executable!)"),
        ("R1F-S5-PILOT-QTY5-LR01-03", cat_r1f_lr, "R3_TH_SPLIT_2X6L_1X4L", "JLC_SELECTIVE_CORE_SMT", tier_post_rfq, True, 5, "PACK-142",
         "QTY=5 Pilot Batch Per-Set Amortized Cash (STRICTLY SEPARATED FROM QTY=1)"),
    ]

    scenarios_out: Dict[str, Any] = {}
    line_maps: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for sid, cat_obj, pcb_p, asm_p, cands, dom_c, bsets, pack, desc in scenario_specs:
        sc = ScenarioConfig(
            scenario_id=sid,
            name=sid,
            description=desc,
            price_mode="catalog_live",
            assembly_profile=asm_p,
            pcb_fpc_profile=pcb_p,
            apply_candidates=list(cands),
            allow_post_rework_simulation=False,
            apply_worst_case_rfq=False,
            domestic_freight_consolidated=dom_c,
            build_sets=bsets,
            include_overseas_freight_logic=True,
            pack_variant=pack,
        )
        res = evaluate_scenario(r1e_bom, cat_obj, mfg_merged, sc)
        assert res["by_price_type_cny"]["SUPPLIER_QUOTE"] == 0.0, f"{sid} fabricated RFQ!"
        line_maps[sid] = {ln["bom_id"]: ln for ln in res["lines"]}
        scenarios_out[sid] = {
            "scenario_id": sid,
            "pack_variant": pack,
            "build_sets": bsets,
            "description": desc,
            "four_buckets_cny": _four_buckets(res),
            "totals": res["totals"],
            "by_price_type_pct": res["by_price_type_pct"],
            "by_price_type_cny": res["by_price_type_cny"],
        }

    # Exact line-level verification of LR-CD-01..03 savings from the engine
    base_lines = line_maps["R1F-S2C-BASE-BEFORE-LR"]
    lr_lines = line_maps["R1F-S2C-LR01-03-PRE-ECO-REF"]
    lr01_saving = round(
        (lr_lines["U5-04"]["line_cash_cny"] + lr_lines["U5-36"]["line_cash_cny"])
        - (base_lines["U5-04"]["line_cash_cny"] + base_lines["U5-36"]["line_cash_cny"]),
        2,
    )
    lr02_saving = round(lr_lines["U5-14"]["line_cash_cny"] - base_lines["U5-14"]["line_cash_cny"], 2)
    lr03_saving = round(lr_lines["U5-16"]["line_cash_cny"] - base_lines["U5-16"]["line_cash_cny"], 2)
    total_lr_saving = round(
        scenarios_out["R1F-S2C-LR01-03-PRE-ECO-REF"]["totals"]["per_set_cash_cny"]
        - scenarios_out["R1F-S2C-BASE-BEFORE-LR"]["totals"]["per_set_cash_cny"],
        2,
    )
    pre_eco_lr_cash = scenarios_out["R1F-S2C-LR01-03-PRE-ECO-REF"]["totals"]["per_set_cash_cny"]

    # M01 component evidence & post-ECO sensitivity
    m01 = build_m01_component_evidence()
    deltas = m01["estimated_r1f_m01_eco_cash_deltas_cny"]
    path_a_delta = deltas["path_a_tlv9021_buy2_plus_0402_0p1pct_buy5x2_plus_cl05a"]["total_eco_net_delta_cny"]
    path_b_delta = deltas["path_b_tps3700_buy2_plus_0402_0p1pct_buy5x2_plus_cl05a"]["total_eco_net_delta_cny"]
    path_c_delta = deltas["path_c_tlv4021_dsbga_buy3_plus_0402_0p1pct_buy5x2_plus_cl05a"]["total_eco_net_delta_cny"]

    path_a_cash = round(pre_eco_lr_cash + path_a_delta, 2)
    path_b_cash = round(pre_eco_lr_cash + path_b_delta, 2)
    path_c_cash = round(pre_eco_lr_cash + path_c_delta, 2)
    cd_eco_02_saving = -26.22
    path_a_with_pending_cd02 = round(path_a_cash + cd_eco_02_saving, 2)
    path_a_with_post_rfq = round(
        scenarios_out["R1F-S3-LR01-03-POST-RFQ-TARGET"]["totals"]["per_set_cash_cny"] + path_a_delta,
        2,
    )

    po_lr = export_procurement_readiness(r1e_bom, cat_r1f_lr, strict_po_export=False)

    # =========================================================================
    # OUTPUT 1: sourcing/SCM_R1F_COMPONENT_EVIDENCE.json (M01)
    # =========================================================================
    _write_json(SOURCING_DIR / "SCM_R1F_COMPONENT_EVIDENCE.json", m01)

    # =========================================================================
    # OUTPUT 2: sourcing/SCM_R1F_CASH_COST.json (M02 + M04)
    # =========================================================================
    cash_r1f = {
        "schema_version": "ZYD_HALO_SCM_R1F_CASH_COST_v1.0",
        "task_id": "IC01-R1-F-05",
        "audit_date": "2026-12-06",
        "anchors": {
            "central_r1f_main": CENTRAL_R1F_MAIN,
            "master_commit": MASTER_R1E_COMMIT,
            "prior_scm_head": PRIOR_SCM_R1E_HEAD,
            "master_bom_sha256": R1E_BOM_SHA_EXPECTED,
        },
        "governance_rules_enforced": {
            "dec04_lr_cd_01_to_03_approved": True,
            "cd_eco_02_status": "PENDING_APPROVAL_UNADOPTED",
            "cd_eco_03_status": "REJECTED_FOR_DIRECT_ADOPTION",
            "consumables_80_cny_deducted": False,
            "consumables_retention_reason": "U5-31 (¥160: ¥80 dual 0.08mm stencils + ¥80 extra tooling/consumables buffer) and U5-39 (¥80 rework consumables) are BOTH retained intact (¥240 total); zero explicit double-billing ruling/proof exists yet, so ¥80 is NOT deducted.",
            "pre_eco_2999p99_frozen_as_final_budget": False,
            "pre_eco_2999p99_note": "¥2,999.99 is strictly the pre-ECO reference after applying DEC-04 LR-CD-01..03 to 67e28105; it EXCLUDES the mandatory R1-F precision U19 + stocked 0.1% resistor ECO cost delta (+¥30.52 Path A -> ¥3,030.51) and is NEVER frozen as final A0 budget!",
            "a0_hard_cap_cny": 3000.0,
            "optimization_target_cny": 2000.0,
            "formal_rfq_coverage_pct": 0.0,
            "purchase_authorized": False,
            "cost_gate_passed_claim_permitted": False,
            "pack_priority": "PACK-142 priority / PACK-149 backup",
            "under_rework_locked_lines": po_lr["summary"]["under_rework_blocked_count"],
        },
        "m02_dec04_purchase_quantity_optimizations": {
            "total_lr_cd_saving_cny": total_lr_saving,
            "baseline_before_lr_cny": scenarios_out["R1F-S2C-BASE-BEFORE-LR"]["totals"]["per_set_cash_cny"],
            "pre_eco_reference_after_lr_cny": pre_eco_lr_cash,
            "levers": [
                {
                    "lever_id": "LR-CD-01",
                    "approval_status": "DEC-04_APPROVED_IMPLEMENTED_IN_SCM_MODEL",
                    "target_bom_ids": ["U5-04", "U5-36"],
                    "mpn": "TI BQ25170DSGR (LCSC C5208201, identical IC on Glasses 4x + Dock 2x)",
                    "before_qty_and_spares": "6 + 4 = 10 pcs (6 design + 4 spares = 66.7% spare)",
                    "after_qty_and_spares": "5 + 3 = 8 pcs consolidated single LCSC line (6 design + 2 full spares = 33.3% spare; LCSC MOQ=1)",
                    "engine_verified_saving_cny": lr01_saving,
                    "spare_and_engineering_risk": "ZERO_ENGINEERING_RISK: Zero schematic/PCB/ME/reliability change; retains 2 full spares for 6x WSON-8 chargers across LCSC MOQ=1.",
                },
                {
                    "lever_id": "LR-CD-02",
                    "approval_status": "DEC-04_APPROVED_IMPLEMENTED_IN_SCM_MODEL",
                    "target_bom_ids": ["U5-14"],
                    "mpn": "PUI Audio DMM-4026-B-I2S-R (DigiKey 27,008 stock, Min Qty=1 Cut Tape)",
                    "before_qty_and_spares": "4 pcs (2 design + 2 spares = 100% spare)",
                    "after_qty_and_spares": "3 pcs (2 design + 1 full spare = 50% spare; DigiKey Cut Tape)",
                    "engine_verified_saving_cny": lr02_saving,
                    "spare_and_engineering_risk": "LOW_TO_MODERATE_SPARE_RISK (EXPLICITLY RETAINED): Bottom-port LGA-7 MEMS mic is sensitive to flux ingress/over-temp during manual hotplate reflow; reducing spares 2->1 leaves zero margin if BOTH L+R mics are damaged on first reflow. Mitigation: order DigiKey Cut Tape (avoid $7 Digi-Reel fee), use Sn42Bi58 low-temp paste & no-wash flux, verify PCB1 mic before reflowing PCB2.",
                },
                {
                    "lever_id": "LR-CD-03",
                    "approval_status": "DEC-04_APPROVED_IMPLEMENTED_IN_SCM_MODEL",
                    "target_bom_ids": ["U5-16"],
                    "mpn": "GCT USB4505-03-0-A (DigiKey 27,550 stock, Min Qty=1 Cut Tape)",
                    "before_qty_and_spares": "5 pcs (1 design + 4 spares = 400% spare)",
                    "after_qty_and_spares": "3 pcs (1 design + 2 full spares = 200% spare; DigiKey Cut Tape)",
                    "engine_verified_saving_cny": lr03_saving,
                    "spare_and_engineering_risk": "ZERO_ENGINEERING_RISK / LOW_SPARE_RISK: Retains 200% spare margin (2 spares for 1 mid-mount USB-C); confirm DigiKey Cut Tape (zero Digi-Reel fee).",
                },
            ],
        },
        "engine_verified_pre_eco_scenarios": scenarios_out,
        "m04_post_r1f_eco_cash_closure_matrix_cny": {
            "status_note": "00_MASTER has NOT pushed an R1-F ECO commit yet (origin/agent/master-r5-r6-r3 remains 67e28105). Figures below integrate M01 verified live DigiKey/LCSC component ECO deltas on top of engine-verified R1F-S2C-LR01-03-PRE-ECO-REF (¥2,999.99) while preserving ALL ¥240 consumables (U5-31 ¥160 + U5-39 ¥80) and keeping CD-ECO-02 unadopted and CD-ECO-03 rejected.",
            "path_a_recommended_tlv9021_0402_0p1pct_cl05a": {
                "pre_eco_lr_cash_cny": pre_eco_lr_cash,
                "m01_eco_net_delta_cny": path_a_delta,
                "projected_qty1_cash_cny": path_a_cash,
                "under_3000_cap": path_a_cash <= 3000.0,
                "remaining_gap_above_3000_cny": round(max(0.0, path_a_cash - 3000.0), 2),
                "gap_vs_2000_target_cny": round(path_a_cash - 2000.0, 2),
                "cd_eco_02_included": False,
                "cd_eco_03_included": False,
                "consumables_deleted_cny": 0.0,
                "note": "Primary M01 route: TLV9021IDCKR buy=2 DigiKey CT (+¥19.01 net vs U5-05A -1) + RT0402BRD07102KL buy=5 & TNPW040269K8BEED buy=5 (+¥12.80 net vs ¥4.40 placeholder) + Samsung CL05A475MP5NRNC MOQ50 (-¥1.29 vs ¥6.21) = +¥30.52 -> ¥3,030.51.",
            },
            "path_b_tps3700_1p00mm_0402_0p1pct_cl05a": {
                "pre_eco_lr_cash_cny": pre_eco_lr_cash,
                "m01_eco_net_delta_cny": path_b_delta,
                "projected_qty1_cash_cny": path_b_cash,
                "under_3000_cap": path_b_cash <= 3000.0,
                "remaining_gap_above_3000_cny": round(max(0.0, path_b_cash - 3000.0), 2),
                "gap_vs_2000_target_cny": round(path_b_cash - 2000.0, 2),
                "cd_eco_02_included": False,
                "cd_eco_03_included": False,
                "consumables_deleted_cny": 0.0,
                "note": "Integrated-ref TSOT-23-6 (1.00 mm max passes F.Cu <=1.05 mm cap; 18 us typ / 29 us max delay requires 00_MASTER SPICE sign-off).",
            },
            "path_c_tlv4021_dsbga_0p35mm_0402_0p1pct_cl05a": {
                "pre_eco_lr_cash_cny": pre_eco_lr_cash,
                "m01_eco_net_delta_cny": path_c_delta,
                "projected_qty1_cash_cny": path_c_cash,
                "under_3000_cap": path_c_cash <= 3000.0,
                "remaining_gap_above_3000_cny": round(max(0.0, path_c_cash - 3000.0), 2),
                "gap_vs_2000_target_cny": round(path_c_cash - 2000.0, 2),
                "cd_eco_02_included": False,
                "cd_eco_03_included": False,
                "consumables_deleted_cny": 0.0,
                "note": "Integrated-ref 4-DSBGA (0.35 mm max height; buy=3 due to 0.40 mm ball-pitch lab-reflow risk).",
            },
            "unadopted_what_if_path_a_plus_pending_cd_eco_02": {
                "adopted": False,
                "cd_eco_02_saving_cny": cd_eco_02_saving,
                "projected_qty1_cash_cny": path_a_with_pending_cd02,
                "remaining_gap_above_3000_cny": round(max(0.0, path_a_with_pending_cd02 - 3000.0), 2),
                "note": "PENDING OWNER APPROVAL ONLY: Approving CD-ECO-02 (MMDT3946V-TP 180-deg rot, -¥26.22) cuts Path A gap from +¥30.51 down to ONLY +¥4.29 WITHOUT CD-ECO-03 and WITHOUT deleting consumables!",
            },
            "non_executable_what_if_path_a_plus_post_rfq_targets": {
                "executable": False,
                "formal_quotes_received": 0,
                "projected_qty1_cash_cny": path_a_with_post_rfq,
                "headroom_vs_3000_cny": round(3000.0 - path_a_with_post_rfq, 2),
                "note": "NOT EXECUTABLE (0/5 formal quotes): Illustrates that closing RFQ-01..05 at target domestic bands (-¥178 combined) pulls Path A well below ¥3,000 (to ¥2,852.51) EVEN WITHOUT CD-ECO-02 or consumables deduction!",
            },
        },
        "minimal_remaining_gap_and_safe_recommendations": {
            "minimal_remaining_gap_above_3000_path_a_cny": round(max(0.0, path_a_cash - 3000.0), 2),
            "safe_closure_options_ranked": [
                "1. [PREFERRED — ZERO ECO RISK] Dispatch formal RFQ-01..05 via Owner-authorized channel (sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md). Closing even ONE domestic RFQ (e.g., RFQ-04 JLC3DP frozen STL -¥65..-¥140, or RFQ-03 pogo -¥54) closes the entire +¥30.51 gap while keeping zero device ECOs and zero consumables cuts.",
                "2. [LOW-RISK OWNER-APPROVED ECO] Approve pending CD-ECO-02 (MMDT3946V-TP 180-deg rot, -¥26.22, 0.00 mm height delta) -> shrinks Path A gap from +¥30.51 to just +¥4.29 (closed immediately by any domestic RFQ quote or minor MOQ=1 spare alignment). Keep CD-ECO-03 REJECTED.",
                "3. [ACCOUNTING RULING ONLY — NOT APPLIED HERE] Owner audit of whether U5-31's extra +¥80 consumables buffer duplicates U5-39 (¥80 rework consumables). Until explicitly verified & ruled as double-counted, ¥80 remains 100% intact in the budget.",
            ],
            "honest_assessment_of_2000_target": "QTY=1 cannot reach the ¥2,000 optimization target without cutting mandatory hardware/freight/fab floors (gap ~¥1,030.51 on Path A); QTY=5 pilot batch amortization achieves ~¥1,551-¥1,562/set (<=¥2,000) and is strictly separated from QTY=1.",
        },
    }
    _write_json(SOURCING_DIR / "SCM_R1F_CASH_COST.json", cash_r1f)

    # =========================================================================
    # OUTPUT 3: sourcing/SCM_R1F_RFQ_REGISTER.json (M03) + Dispatch Pack
    # =========================================================================
    rfq_r1f = build_m03_rfq_register_and_pack()
    _write_json(SOURCING_DIR / "SCM_R1F_RFQ_REGISTER.json", rfq_r1f)

    # =========================================================================
    # OUTPUT 4: sourcing/SCM_SIGNOFF.json (Strict Unified Schema)
    # =========================================================================
    signoff = {
        "task_id": "IC01-R1-F-05",
        "window": "05_SCM",
        "input_commits": {
            "central_r1f_main": CENTRAL_R1F_MAIN,
            "master": MASTER_R1E_COMMIT,
            "prior_scm_head": PRIOR_SCM_R1E_HEAD,
        },
        "input_sha256": FIXED_INPUT_SHA256,
        "verified_items": [
            {
                "item_id": "M01-U19-HIGH-PRECISION-COMPARATOR",
                "expected": "Provide real purchasable open-drain high-precision U19 comparator candidates with stock, MOQ, guaranteed Vos/temp/delay, max height & pricing for 00_MASTER & 04_ME",
                "actual": f"Verified 4 active open-drain candidates: #1 TI TLV9021IDCKR (SC70-5 pin-for-pin vs MCP6566, +/-1.5mV@25C / +/-2.0mV@-40..125C, 100ns typ, DigiKey $1.48 CT / Mouser $0.99; buy=2 DigiKey=¥24.25, net +¥19.01; 1.10mm max height alert for 04_ME vs 1.05mm F.Cu); #2 TI TPS3700DDCR (TSOT-23-6, 1.00mm max <=1.05mm F.Cu, +/-1.0% internal 400mV ref, 42,620 DigiKey @ $2.52, 18us typ / 29us max SPICE check); #3 TI TLV4021R1YKAR (4-DSBGA 0.35mm, +/-1.0% ref, 20,592 DigiKey @ $1.52, high lab-reflow risk). Rejected push-pull TLV1811DBVR.",
                "status": "PASS",
                "evidence": "sourcing/SCM_R1F_COMPONENT_EVIDENCE.json (u19_high_precision_comparator_candidates); live DigiKey/Mouser/TI 2026-12-06 verification",
            },
            {
                "item_id": "M01-PRECISION-0P1PCT-RESISTORS",
                "expected": "Provide real purchasable 102k, 69.8k (+/-0.1%) & scaled 0201 candidates resolving R1E-SCM-02 non-existent ERA-1A >10k MPNs",
                "actual": "Verified live IN-STOCK 0402 0.1% 25ppm: Yageo RT0402BRD07102KL (102k, DigiKey 10,900+ @ $0.14 CT, 0.35mm max) + Vishay Dale TNPW040269K8BEED (69.8k, DigiKey 67,000+ @ $0.28 CT, 0.40mm max; 2nd source TE CPF0402B69K8E1 5,700+ @ $0.33); flagged RT0402BRD0769K8L / ERA-2AEB6982X / RG1005P-6982-B-T5 currently OOS on DigiKey! Also supplied 0201 <=75k scaled candidates (RT0201BRD0749K9L stocked / RT0201BRD0751K1L active, 0.26mm max).",
                "status": "PASS",
                "evidence": "sourcing/SCM_R1F_COMPONENT_EVIDENCE.json (precision_0p1pct_resistor_candidates); live DigiKey 2026-12-06 verification",
            },
            {
                "item_id": "M01-0402-4P7UF-10V-X5R-CAP",
                "expected": "Provide real purchasable 0402 4.7uF 10V X5R candidates with 1.8V DC-bias effective capacitance, max thickness, temp & price",
                "actual": "Verified IN-STOCK primary Samsung CL05A475MP5NRNC (LCSC 1,000,000+ stock, JLCPCB Basic, ~3.3-4.0uF @ 1.8V DC >=2.2uF TI min, -55..+85C, MOQ50=¥4.92 tax-incl vs ¥6.21 OOS Murata) + 2nd source Taiyo Yuden LMK105BJ475MV-F. CRITICAL 04_ME ALERT: Datasheet max thickness is 0.65mm (0.50+/-0.15mm), NOT 0.55mm!",
                "status": "PASS",
                "evidence": "sourcing/SCM_R1F_COMPONENT_EVIDENCE.json (cap_0402_4p7uf_10v_x5r_candidates); live LCSC/Samsung 2026-12-06 verification",
            },
            {
                "item_id": "M02-DEC04-LR-CD-01-TO-03",
                "expected": "Implement DEC-04 approved LR-CD-01..03 in SCM cost model with verified MOQ, spare margins & risk notes; do NOT adopt CD-ECO-02/03 or freeze ¥2,999.99",
                "actual": f"Engine-verified LR-CD-01 (BQ25170DSGR 10->8, {lr01_saving:+.2f}), LR-CD-02 (DMM-4026 4->3 CT, {lr02_saving:+.2f}, reflow spare risk documented), LR-CD-03 (USB4505 5->3 CT, {lr03_saving:+.2f}); total saving {total_lr_saving:+.2f} CNY -> pre-ECO reference ¥{pre_eco_lr_cash:.2f} (NOT frozen as final budget). CD-ECO-02 unadopted; CD-ECO-03 rejected; ¥80 consumables NOT deducted.",
                "status": "PASS",
                "evidence": "sourcing/SCM_R1F_CASH_COST.json (m02_dec04_purchase_quantity_optimizations); sourcing/tools/scm02_r1f_recompute.py",
            },
            {
                "item_id": "M03-FORMAL-RFQ-01-TO-05-WAIT-SEND",
                "expected": "Execute DEC-04 authorized formal RFQ-01..05 using existing authorized identity/channel; if channel/contacts missing, honestly report WAIT_SEND with ready-to-send inquiry specs (zero fabrication, zero purchasing)",
                "actual": "Audited environment via list_plugin_accounts (0 connected outbound accounts) & repo contacts (0 verified supplier emails on file) -> ALL 5 RFQs honestly marked WAIT_SEND (0/5 sent, 0/5 quotes, 0 fabricated sends/quotes, 0 POs/payments). Delivered redacted ready-to-send dispatch pack covering cell DCIR/transient SOA & JLCPCB/HQPCB 6L/4L 0.40/0.20mm Ordinary TH pre-EQ addendum.",
                "status": "BLOCKED",
                "evidence": "sourcing/SCM_R1F_RFQ_REGISTER.json; sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md",
            },
            {
                "item_id": "M04-POST-ECO-CASH-CLOSURE-AND-GAP",
                "expected": "Compute complete QTY=1 cash budget including R1-F ECO deltas, VAT, freight, spares & full consumables; keep ¥3,000 hard cap & ¥2,000 target; report minimal remaining gap & safe recommendations",
                "actual": f"Pre-ECO LR ref=¥{pre_eco_lr_cash:.2f} (NOT frozen). Adding M01 Path A ECO delta (+¥{path_a_delta:.2f}) -> ¥{path_a_cash:.2f} (+¥{round(path_a_cash - 3000.0, 2):.2f} above ¥3,000 cap; ¥240 consumables intact, CD-ECO-02 unadopted, CD-ECO-03 rejected). Path B (TPS3700)=¥{path_b_cash:.2f}; Path C (TLV4021)=¥{path_c_cash:.2f}. Pending CD-ECO-02 alone cuts Path A gap to +¥{round(path_a_with_pending_cd02 - 3000.0, 2):.2f}; closing any domestic RFQ closes gap without ECOs. QTY=1 vs ¥2,000 gap=¥{round(path_a_cash - 2000.0, 2):.2f} (QTY=5 pilot=¥{scenarios_out['R1F-S5-PILOT-QTY5-LR01-03']['totals']['per_set_cash_cny']:.2f}/set).",
                "status": "CONDITIONAL",
                "evidence": "sourcing/SCM_R1F_CASH_COST.json (m04_post_r1f_eco_cash_closure_matrix_cny)",
            },
            {
                "item_id": "M04-GOVERNANCE-AND-REGRESSION-INTEGRITY",
                "expected": "Zero formal BOM/PCB/ME edits, zero ordering/payment, zero fabricated quotes, PACK-142 priority / PACK-149 backup, 20 UNDER_REWORK locked lines preserved",
                "actual": "All DEC-04 guardrails verified: 0 formal hardware files touched, 0 POs/payments, 0.0% SUPPLIER_QUOTE in all scenarios, PACK-142 priority / PACK-149 backup preserved, 20/67 UNDER_REWORK lines hard-locked (strict_po_export raises ProcurementGovernanceError).",
                "status": "PASS",
                "evidence": "sourcing/SCM_R1F_CASH_COST.json; sourcing/tests/test_scm02_r1f_verify.py",
            },
        ],
        "closed_defects": [
            "R1F-M01-COMP-01: Delivered verified live in-stock MPNs, guaranteed datasheet specs, DC-bias, max thickness, temp range & pricing for high-precision U19 comparators (TLV9021IDCKR / TPS3700DDCR / TLV4021R1YKAR), 0402 0.1% resistors (RT0402BRD07102KL + TNPW040269K8BEED / CPF0402B69K8E1) + 0201 <=75k alternatives, and 0402 4.7uF 10V X5R (Samsung CL05A475MP5NRNC w/ 0.65mm max thickness correction).",
            "R1F-M02-LR-01: Implemented DEC-04 approved LR-CD-01..03 in deterministic SCM cost engine (-¥56.46 total) with explicit MOQ, spare margin, and LGA-7 mic reflow risk documentation.",
            "R1F-M03-PACK-01: Prepared redacted, non-binding ready-to-send formal RFQ-01..05 + PCB Ordinary TH capability dispatch pack targeting cell real DCIR/transient SOA and 6L/4L 0.40/0.20mm TH pre-EQ.",
        ],
        "remaining_defects": [
            "R1F-SCM-01 (BLOCKED — WAIT_SEND): RFQ-01..05 remain WAIT_SEND (0/5 sent, 0/5 formal quotes) because the Agent environment has no connected outbound email/portal accounts or verified vendor contacts.",
            "R1F-SCM-02 (CONDITIONAL — POST-ECO GAP): Including M01 Path A precision U19 + stocked 0.1% resistor ECO (+¥30.52) lifts conservative QTY=1 cash from ¥2,999.99 (pre-ECO ref) to ¥3,030.51 (+¥30.51 over ¥3,000 hard cap, with ¥80 consumables intact and CD-ECO-02 unadopted).",
            "R1F-SCM-03 (REWORK — UPSTREAM MASTER ECO PENDING): 00_MASTER has not yet pushed its R1-F ECO commit (still at 67e28105); R1E-SCM-01 (OOS Murata GRM155R61A475MEAAD) & R1E-SCM-02 (invalid ERA-1A >10k MPNs including remaining 16x U5-05F resistors) await formal 00_MASTER BOM/schematic/PCB update & 04_ME height check (TLV9021 1.10mm max vs 1.05mm F.Cu; CL05A 0.65mm max vs 0.55mm BOM note).",
        ],
        "owner_approval_required": [
            "OWNER-DISPATCH-RFQ-01..05: Provide authorized outbound email/vendor channel & verified supplier contacts (or send sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md directly) to transition RFQ-01..05 from WAIT_SEND -> SENT -> QUOTED.",
            "OWNER-COST-CLOSURE-01: After 00_MASTER locks exact R1-F ECO MPNs and RFQ-01..05 replies arrive, decide final budget closure path (Option 1: domestic RFQ savings; Option 2: approve pending CD-ECO-02 -¥26.22; Option 3: explicit written audit ruling on whether U5-31's +¥80 buffer duplicates U5-39 ¥80). CD-ECO-03 remains REJECTED.",
            "OWNER-PROCUREMENT-LOCK: Formal PO placement, payment, and SNAP-1 fabrication remain strictly prohibited (fabrication_authorized=false, purchase_authorized=false) until all 38 gates & formal RFQs close.",
        ],
        "physical_blockers": [
            "RFQ-01..05: 0/5 sent, 0/5 formal written manufacturer/vendor quotes received (0.0% formal quote coverage; public catalog prices != formal RFQ).",
            "Battery Real DCIR & Transient SOA: Grepow GRP220535/550 weighed mass, DCIR vs SOC/temp & 3-10ms transient SOA curve remain BLOCKED/UNKNOWN; LP400718 DCIR & 3-10ms transient SOA curve remain BLOCKED/UNKNOWN.",
            "20/67 UNDER_REWORK power lines remain hard-locked pending R1-F/R5-R6/T02 hardware freeze & physical validation.",
        ],
        "evidence_paths": [
            "sourcing/SCM_R1F_COMPONENT_EVIDENCE.json",
            "sourcing/SCM_R1F_CASH_COST.json",
            "sourcing/SCM_R1F_RFQ_REGISTER.json",
            "sourcing/rfq_packages/IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/SCM_SIGNOFF.json",
            "sourcing/tools/scm02_r1f_recompute.py",
            "sourcing/tests/test_scm02_r1f_verify.py",
            "sourcing/SCM_MINIMAL_COST_CLOSURE_R1E.json",
            "sourcing/RFQ_READINESS_R1E.json",
            "sourcing/SCM_CASH_COST_R1E.json",
        ],
        "verdict": "CONDITIONAL",
    }

    # Strict schema & allowed status self-check
    assert signoff["verdict"] in ALLOWED_STATUSES
    for item in signoff["verified_items"]:
        assert item["status"] in ALLOWED_STATUSES

    if write_signoff:
        _write_json(SOURCING_DIR / "SCM_SIGNOFF.json", signoff)

    return {
        "m01": m01,
        "cash_r1f": cash_r1f,
        "rfq_r1f": rfq_r1f,
        "signoff": signoff,
    }


def main() -> int:
    out = run_r1f_all()
    c = out["cash_r1f"]
    p = c["m04_post_r1f_eco_cash_closure_matrix_cny"]["path_a_recommended_tlv9021_0402_0p1pct_cl05a"]
    print(
        f"IC01-R1-F-05 RECOMPUTE OK: pre_eco_lr=¥{c['m02_dec04_purchase_quantity_optimizations']['pre_eco_reference_after_lr_cny']:.2f} "
        f"(LR delta {c['m02_dec04_purchase_quantity_optimizations']['total_lr_cd_saving_cny']:+.2f}), "
        f"path_a_post_eco=¥{p['projected_qty1_cash_cny']:.2f} (+¥{p['m01_eco_net_delta_cny']:.2f}), "
        f"RFQs=5/5 WAIT_SEND, verdict={out['signoff']['verdict']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
