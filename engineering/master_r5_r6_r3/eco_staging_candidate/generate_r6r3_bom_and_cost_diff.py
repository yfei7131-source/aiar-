#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3 — Generate Synchronized R6-R3 Master BOM, Delta CSV, and Cost Summary.
Inherits R6-R2 BOM line-by-line, applies verified R6-R3 ECO deltas (MCP6566T-E/LT, MMDT3946V-TP, RB521CM-30T2R,
24x 0201 passives, Y1 OT201640MJBA4SL, and 6L standard through-hole default fab policy), and preserves SCM-01
cost-optimization traceability.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
R2_BOM = REPO_ROOT / "_r2_readonly_extract" / "04_bom_and_cost" / "BOM_r6r2_master_integrated.csv"
OUT_DIR = Path(__file__).resolve().parent


def main() -> int:
    rows = []
    with R2_BOM.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        for r in reader:
            rows.append(dict(r))

    r2_unit_tot = sum(float(r["unit_cost_cny"]) for r in rows)
    r2_moq_tot = sum(float(r["moq_cash_cny"]) for r in rows)
    r2_mass_tot = sum(float(r["mass_g"]) for r in rows)

    deltas = []
    new_rows = []
    for r in rows:
        rid = r["id"]
        if rid == "U5-05A":
            old_u, old_m = float(r["unit_cost_cny"]), float(r["moq_cash_cny"])
            r["mpn"] = "MCP6566T-E/LT"
            r["desc"] = "R6-R3 ECO-01 FIX (U15/U18/U31/U34): 4x 47ns Open-Drain UVLO-High-Z Comparators (SC70-5 drop-in, 1.6-5.5V, fixes -344.9mA push-pull UVLO hazard)"
            r["unit_cny"] = "4.70"
            r["moq"] = "5"
            r["unit_cost_cny"] = "18.80"
            r["moq_cash_cny"] = "23.50"
            r["quote_status"] = "VERIFIED_PUBLIC_DIST"
            r["source"] = "DigiKey Microchip MCP6566T-E/LT ~$0.65 (10+)"
            r["pcb_bom_sync_status"] = "R6R3_ECO_SYNC_VERIFIED"
            deltas.append({"eco_id": "ECO-01", "bom_id": rid, "change": "REPLACE", "old_mpn": "TLV3201AIDCKR", "new_mpn": "MCP6566T-E/LT", "qty_delta": 0, "unit_cny_delta": round(18.80 - old_u, 2), "moq_cny_delta": round(23.50 - old_m, 2), "mass_g_delta": 0.0})
        elif rid == "U5-20":
            old_u, old_m = float(r["unit_cost_cny"]), float(r["moq_cash_cny"])
            r["mpn"] = "OT201640MJBA4SL"
            r["desc"] = "R6-R3 ECO-05 FIX (Y1): 40MHz +/-10ppm True 2016 XTAL (fixes X322540MOB4SI 3225 footprint mismatch; SCM-01 verified)"
            r["unit_cny"] = "0.90"
            r["moq"] = "10"
            r["unit_cost_cny"] = "0.90"
            r["moq_cash_cny"] = "9.00"
            r["quote_status"] = "VERIFIED_PUBLIC_DIST"
            r["source"] = "SCM-01 LCSC/TXC OT201640MJBA4SL"
            r["pcb_bom_sync_status"] = "R6R3_ECO_SYNC_VERIFIED"
            deltas.append({"eco_id": "ECO-05", "bom_id": rid, "change": "REPLACE_FOOTPRINT_FIX", "old_mpn": "X322540MOB4SI", "new_mpn": "OT201640MJBA4SL", "qty_delta": 0, "unit_cny_delta": round(0.90 - old_u, 2), "moq_cny_delta": round(9.00 - old_m, 2), "mass_g_delta": 0.0})
        elif rid == "U5-29":
            r["mpn"] = "JLC-CN-6L-TH-STD-PANEL3"
            r["desc"] = "R6-R3 DEFAULT FAB POLICY: JLCPCB Domestic 6L 0.8mm Standard Through-Hole (0.20/0.40mm via, 0.09/0.09mm) 3-Board Panel (5 pcs; POFV requires central approval prior to SNAP-1)"
            r["pcb_bom_sync_status"] = "R6R3_POLICY_ALIGNED"
            deltas.append({"eco_id": "POLICY-6L-TH", "bom_id": rid, "change": "POLICY_ALIGN", "old_mpn": "JLC-CN-6L-POFV-ENIG-PANEL3", "new_mpn": "JLC-CN-6L-TH-STD-PANEL3", "qty_delta": 0, "unit_cny_delta": 0.0, "moq_cny_delta": 0.0, "mass_g_delta": 0.0})
        new_rows.append(r)

    additions = [
        {
            "id": "U5-05J", "cat": "Active_IC", "sub": "PCB1+PCB2", "mpn": "MMDT3946V-TP",
            "desc": "R6-R3 ECO-01 FIX (Q_OFF_RB/RR/LB/LR): 4x Complementary NPN/PNP Dual BJT (SOT-563 0.55mm, 40V/200mA, active one-shot ideal-diode gate turn-off; alt: Diodes MMDT3946-7-F SOT-363)",
            "qty_unit": "4", "moq": "10", "unit_cny": "0.51", "mass_g": "0.016",
            "quote_status": "VERIFIED_PUBLIC_DIST", "source": "DigiKey/Mouser MCC MMDT3946V-TP (~$0.07)",
            "unit_cost_cny": "2.04", "moq_cash_cny": "5.10", "pcb_bom_sync_status": "R6R3_ECO_SYNC_VERIFIED",
        },
        {
            "id": "U5-05K", "cat": "Active_IC", "sub": "PCB1+PCB2", "mpn": "RB521CM-30T2R",
            "desc": "R6-R3 ECO-01 FIX (D_PD/D_BEN_RB/RR/LB/LR): 8x 30V 100mA Super-Low-Vf Schottky Diodes (ROHM VMN2M/SOD-923 1.0x0.6x0.4mm, fits tight PCB2)",
            "qty_unit": "8", "moq": "20", "unit_cny": "0.58", "mass_g": "0.008",
            "quote_status": "VERIFIED_PUBLIC_DIST", "source": "DigiKey ROHM RB521CM-30T2R (~$0.08, thousands in stock)",
            "unit_cost_cny": "4.64", "moq_cash_cny": "11.60", "pcb_bom_sync_status": "R6R3_ECO_SYNC_VERIFIED",
        },
        {
            "id": "U5-05L", "cat": "Passive_RF", "sub": "PCB1+PCB2", "mpn": "RC0201 / GRM0335C1H101JA01D",
            "desc": "R6-R3 ECO-01 FIX (R_PU/C_BN/R_BEN/R_CP/R_EBP/R_PCOL x4): 24x 0201 Active Turn-Off Passives (4x 22k, 4x 100pF C0G, 4x 100k, 4x 1.0k, 4x 47k, 4x 330R)",
            "qty_unit": "24", "moq": "100", "unit_cny": "0.03", "mass_g": "0.008",
            "quote_status": "VERIFIED_PUBLIC_DIST", "source": "LCSC/DigiKey Yageo RC0201 + Murata GRM033 C0G",
            "unit_cost_cny": "0.72", "moq_cash_cny": "3.00", "pcb_bom_sync_status": "R6R3_ECO_SYNC_VERIFIED",
        },
    ]
    for a in additions:
        new_rows.append(a)
        deltas.append({
            "eco_id": "ECO-01", "bom_id": a["id"], "change": "ADD", "old_mpn": "NONE", "new_mpn": a["mpn"],
            "qty_delta": int(a["qty_unit"]), "unit_cny_delta": float(a["unit_cost_cny"]),
            "moq_cny_delta": float(a["moq_cash_cny"]), "mass_g_delta": float(a["mass_g"]),
        })

    # Zero-part ECOs explicitly recorded in BOM delta table
    for z_eco, note in [
        ("ECO-02", "Zero-new-part ESP32-S3 dual-I2C split (I2C0 PCB1 + I2C1 PCB2 U21) & PCB2 3V3 entry"),
        ("ECO-03", "Zero-new-part BMI270 U3.1 VDDIO moved 1V8 -> 3V3"),
        ("ECO-04", "Zero-new-part U11 MAX98357A pin 1 fixed I2S_DIN -> I2S_DOUT"),
        ("ECO-06", "Zero-new-part J_TAIL_1 relocated (36.20,3.90)->(29.50,3.90) clearing SPK_R & MK1"),
        ("ECO-07", "Zero-new-part PCB3 U35 TUSB320L GPIO standalone UFP mode"),
    ]:
        deltas.append({"eco_id": z_eco, "bom_id": "ZERO_PART", "change": "ZERO_NEW_PART", "old_mpn": "N/A", "new_mpn": note, "qty_delta": 0, "unit_cny_delta": 0.0, "moq_cny_delta": 0.0, "mass_g_delta": 0.0})

    with (OUT_DIR / "BOM_r6r3_master_integrated.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(new_rows)

    with (OUT_DIR / "BOM_delta_r6r2_to_r6r3.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["eco_id", "bom_id", "change", "old_mpn", "new_mpn", "qty_delta", "unit_cny_delta", "moq_cny_delta", "mass_g_delta"])
        w.writeheader()
        w.writerows(deltas)

    r3_unit_tot = sum(float(r["unit_cost_cny"]) for r in new_rows)
    r3_moq_tot = sum(float(r["moq_cash_cny"]) for r in new_rows)
    r3_mass_tot = sum(float(r["mass_g"]) for r in new_rows)

    summary = {
        "governance_status": "NOT FROZEN / NOT FOR FAB",
        "r6r2_baseline_totals": {
            "bom_lines": len(rows),
            "unit_cost_cny": round(r2_unit_tot, 2),
            "moq_cash_cny": round(r2_moq_tot, 2),
            "mass_g": round(r2_mass_tot, 3),
        },
        "r6r3_eco_staging_totals": {
            "bom_lines": len(new_rows),
            "unit_cost_cny": round(r3_unit_tot, 2),
            "moq_cash_cny": round(r3_moq_tot, 2),
            "mass_g": round(r3_mass_tot, 3),
        },
        "r6r2_to_r6r3_delta": {
            "new_bom_lines": len(new_rows) - len(rows),
            "added_board_components": 36,
            "unit_cost_delta_cny": round(r3_unit_tot - r2_unit_tot, 2),
            "moq_cash_delta_cny": round(r3_moq_tot - r2_moq_tot, 2),
            "mass_delta_g": round(r3_mass_tot - r2_mass_tot, 3),
        },
        "budget_and_mass_compliance": {
            "a0_qty1_cash_ceiling_cny": 3000.0,
            "a0_qty1_target_cny": 2000.0,
            "r6r3_moq_cash_under_3000_ceiling": (r3_moq_tot <= 3000.0),
            "scm01_cost_optimization_ref": "commit 0bb61a0365580cce815f883fd13f7c383b189379 (sourcing/SOURCING_CANDIDATES.csv & bom_cost_engine.py: verified ¥2,519.86 -> ¥2,174.16 roadmap; +¥29.90 R6-R3 power delta preserves full headroom below ¥3,000 ceiling)",
            "mass_ceiling_g": 50.0,
            "r6r3_mass_under_50g_ceiling": (r3_mass_tot <= 50.0),
        },
        "deltas": deltas,
    }
    (OUT_DIR / "BOM_COST_DELTA_SUMMARY.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"R6-R3 BOM Sync: R2 unit=¥{r2_unit_tot:.2f}/MOQ=¥{r2_moq_tot:.2f} -> R3 unit=¥{r3_unit_tot:.2f} (+¥{r3_unit_tot-r2_unit_tot:.2f}) / MOQ=¥{r3_moq_tot:.2f} (+¥{r3_moq_tot-r2_moq_tot:.2f}), mass={r3_mass_tot:.3f}g (+{r3_mass_tot-r2_mass_tot:.3f}g)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
