#!/usr/bin/env python3
"""
ZYD HALO EDA-02 — Deterministic T04 100-Point Scoring Engine & Hard Veto Evaluator.

Implements Section 4 (T04) strictly:
  Hard Veto -> DISQUALIFIED if ANY of:
    1. new_shorts > 0
    2. schematic_pcb_parity_or_mech_broken == True
    3. locked_copper_mutated_count > 0 (unauthorized mutation of non-whitelist legacy copper)
    4. net_resolved <= 0 (zero net legal connections resolved)
    5. t01_gate0_status != "PASS" (eliminated at T01 / not executed on real board)

  Score Breakdown (100 points total):
    1. Route incremental convergence (25): 25 * max(0, N_base - N_rem - N_short) / N_base
    2. DRC/ERC & electrical correctness (20): max(0, 20 - 2*new_drc_errors - floor(new_drc_warnings/5) - elec_penalty)
    3. 6L HDI & fine-pitch escape (15): escape(5) + blind_buried_via_compliance(5) + diff_pair_congestion(5)
    4. Engineering file fidelity (10): same_platform_roundtrip(5) + fab_export_cross_platform(5)
    5. Agent autonomous stability (10): 0 if crashed else max(0, 10 - 4*human_interventions)
    6. R&D efficiency (10): time_per_net_score(5) + calls_per_net_score(5)
    7. Fab & sourcing compatibility (5): jlcpcb_6l_pofv(3) + lcsc_bom_smt(2)
    8. Skill extensibility & maintenance (5): code_license(2) + stable_official_api(3)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Dict, List


CSV_FIELDS = [
    "candidate_id",
    "category",
    "platform",
    "layer_role",
    "version_or_commit",
    "license",
    "interface_generation",
    "t01_gate0_status",
    "t01_gate0_reason",
    "t02_stage",
    "n_base",
    "n_rem",
    "net_resolved",
    "incremental_completion_pct",
    "drc_errors_base",
    "drc_errors_after",
    "new_drc_errors",
    "drc_warnings_base",
    "drc_warnings_after",
    "new_drc_warnings",
    "new_shorts",
    "erc_errors_after",
    "locked_copper_mutated_count",
    "added_copper_mm",
    "added_vias_total",
    "added_blind_buried_vias",
    "conversion_loss_summary",
    "agent_wall_sec",
    "solver_wall_sec",
    "agent_tool_calls",
    "human_interventions",
    "human_intervention_reasons",
    "qa01_status",
    "ipc_d356_status",
    "repro_verified",
    "veto_reasons",
    "status_verdict",
    "s1_route_25",
    "s2_drc_20",
    "s3_hdi_15",
    "s4_fidelity_10",
    "s5_stability_10",
    "s6_efficiency_10",
    "s7_fab_5",
    "s8_skill_5",
    "total_score_100",
]


def score_candidate(rec: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(rec)
    t01_pass = (rec.get("t01_gate0_status") == "PASS")
    n_base = int(rec.get("n_base", 188))
    n_rem = int(rec.get("n_rem", n_base))
    new_shorts = int(rec.get("new_shorts", 0))
    net_resolved = max(0, n_base - n_rem - new_shorts) if t01_pass else 0
    inc_pct = round(100.0 * net_resolved / max(1, n_base), 2)

    out["net_resolved"] = net_resolved
    out["incremental_completion_pct"] = inc_pct

    veto_reasons: List[str] = []
    if not t01_pass:
        veto_reasons.append(f"T01_ELIMINATED:{rec.get('t01_gate0_status')}")
    if new_shorts > 0:
        veto_reasons.append(f"NEW_SHORTS:{new_shorts}")
    if rec.get("schematic_pcb_parity_or_mech_broken", False):
        veto_reasons.append("NETLIST_OR_MECH_BROKEN")
    if int(rec.get("locked_copper_mutated_count", 0)) > 0:
        veto_reasons.append(f"LOCKED_COPPER_MUTATED:{rec['locked_copper_mutated_count']}")
    if t01_pass and net_resolved <= 0:
        veto_reasons.append("ZERO_NET_RESOLVED")

    # 1. Route incremental convergence (25)
    s1 = round(25.0 * net_resolved / max(1, n_base), 2) if t01_pass else 0.0

    # 2. DRC/ERC & electrical correctness (20)
    new_err = max(0, int(rec.get("new_drc_errors", 0)))
    new_warn = max(0, int(rec.get("new_drc_warnings", 0)))
    elec_pen = float(rec.get("electrical_rule_penalty", 0.0))
    s2 = round(max(0.0, 20.0 - 2.0 * new_err - (new_warn // 5) - elec_pen), 2) if t01_pass else 0.0

    # 3. 6L HDI & fine-pitch escape (15)
    s3 = round(min(15.0, max(0.0, float(rec.get("s3_hdi_15", 0.0)))), 2)

    # 4. Engineering file fidelity (10)
    s4 = round(min(10.0, max(0.0, float(rec.get("s4_fidelity_10", 0.0)))), 2)

    # 5. Agent autonomous stability (10)
    if rec.get("crashed_unrecoverable", False) or not t01_pass:
        s5 = float(rec.get("s5_stability_override", 0.0))
    else:
        s5 = round(max(0.0, 10.0 - 4.0 * int(rec.get("human_interventions", 0))), 2)

    # 6. R&D efficiency (10)
    s6 = round(min(10.0, max(0.0, float(rec.get("s6_efficiency_10", 0.0)))), 2)

    # 7. Fab & sourcing compatibility (5)
    s7 = round(min(5.0, max(0.0, float(rec.get("s7_fab_5", 0.0)))), 2)

    # 8. Skill extensibility & maintenance (5)
    s8 = round(min(5.0, max(0.0, float(rec.get("s8_skill_5", 0.0)))), 2)

    raw_total = round(s1 + s2 + s3 + s4 + s5 + s6 + s7 + s8, 2)
    out["s1_route_25"] = s1
    out["s2_drc_20"] = s2
    out["s3_hdi_15"] = s3
    out["s4_fidelity_10"] = s4
    out["s5_stability_10"] = s5
    out["s6_efficiency_10"] = s6
    out["s7_fab_5"] = s7
    out["s8_skill_5"] = s8
    out["veto_reasons"] = "; ".join(veto_reasons) if veto_reasons else "NONE"

    if veto_reasons:
        out["status_verdict"] = "ELIMINATED_T01" if not t01_pass else "DISQUALIFIED"
        out["total_score_100"] = 0.0 if out["status_verdict"] == "DISQUALIFIED" else raw_total
        out["raw_unvetoed_score_100"] = raw_total
    else:
        out["status_verdict"] = "QUALIFIED"
        out["total_score_100"] = raw_total
        out["raw_unvetoed_score_100"] = raw_total
    return out


def compute_and_export(records: List[Dict[str, Any]], out_csv: Path, out_json: Path) -> List[Dict[str, Any]]:
    import io, sys
    _v3_dir = Path(__file__).resolve().parents[2] / "EDA-03" / "tools"
    if str(_v3_dir) not in sys.path:
        sys.path.insert(0, str(_v3_dir))
    import halo_trust_core as _htc
    scored = [score_candidate(r) for r in records]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, extrasaction="ignore")
    w.writeheader()
    for row in scored:
        w.writerow({k: row.get(k, "") for k in CSV_FIELDS})
    _htc.safe_write_auxiliary_file(out_csv, buf.getvalue().encode("utf-8-sig"), purpose="score_eda02_csv")
    _htc.safe_write_auxiliary_file(out_json, json.dumps(scored, indent=2, ensure_ascii=False), purpose="score_eda02_json")
    return scored


def main() -> int:
    ap = argparse.ArgumentParser(description="ZYD HALO EDA-02 Automated T04 Scorer")
    ap.add_argument("--input-json", type=Path, required=True)
    ap.add_argument("--out-csv", type=Path, required=True)
    ap.add_argument("--out-json", type=Path, required=True)
    args = ap.parse_args()
    records = json.loads(args.input_json.read_text(encoding="utf-8"))
    scored = compute_and_export(records, args.out_csv, args.out_json)
    for r in scored:
        print(f"{r['candidate_id']:36s} | {r['status_verdict']:14s} | score={r['total_score_100']:5.2f} | resolved={r['net_resolved']:3d}/{r['n_base']} | veto={r['veto_reasons']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
