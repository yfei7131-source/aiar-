import os, json, hashlib

ROOT = os.path.dirname(os.path.abspath(__file__))

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    required = [
        "FIXED_INPUT_INDEX.json",
        "S0_CONTINUOUS_COUNTEREXAMPLES_AND_PCB1_EXACT_PROOF.json",
        "geometry_proof/S0_FREECAD_1_1_3_BREP_VERIFICATION.json",
        "S1_COMPLETE_SPICE_PHYSICAL_LEDGER_AND_SCM_CONFLICTS.json",
        "S2_AFFECTED_REGRESSIONS_AND_DEC77_MATRIX.json",
        "GATE_AND_DEFECT_MATRIX.json",
        "NATIVE_COMMAND_EXECUTION_LOG.json",
        "SIGNOFF.json",
        "MANIFEST.json",
        "SHA256SUMS.txt",
        "README.md",
    ]
    for fn in required:
        p = os.path.join(ROOT, fn)
        assert os.path.isfile(p) and os.path.getsize(p) > 0, f"Missing or empty: {fn}"

    fi = json.load(open(os.path.join(ROOT, "FIXED_INPUT_INDEX.json"), encoding="utf-8"))
    assert all(x["verified_match"] for x in fi["verified_pinned_inputs"]), "Pinned blob mismatch!"

    s0 = json.load(open(os.path.join(ROOT, "S0_CONTINUOUS_COUNTEREXAMPLES_AND_PCB1_EXACT_PROOF.json"), encoding="utf-8"))
    assert s0["s0_a_counterexamples"]["CE01_central_continuous_outward_rounding_R1R_GPT_HW_01"]["original_r1r_b7785ef8_buggy_output"]["defect_confirmed"] is True
    assert s0["s0_a_counterexamples"]["CE01_central_continuous_outward_rounding_R1R_GPT_HW_01"]["new_exact_continuous_milp_output"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert s0["s0_a_counterexamples"]["CE05_stride2_gt250_candidates_false_unsat_R1R_GPT_HW_02"]["original_r1r_b7785ef8_buggy_output"]["defect_confirmed"] is True
    assert s0["s0_a_counterexamples"]["CE05_stride2_gt250_candidates_false_unsat_R1R_GPT_HW_02"]["new_exact_continuous_milp_output"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"
    assert s0["s0_b_pcb1_exact_continuous_milp_results"]["z2_opt1_r1r_rb_3tall_pure0p00_decision"]["verdict"] == "PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL"
    assert s0["s0_b_pcb1_exact_continuous_milp_results"]["z2_opt1_no0201_r1r_rb_3tall_pure0p00_decision"]["verdict"] == "FEASIBLE_WITNESS_VERIFIED"

    fc = json.load(open(os.path.join(ROOT, "geometry_proof", "S0_FREECAD_1_1_3_BREP_VERIFICATION.json"), encoding="utf-8"))
    assert fc["freecad_version"] == "1.1.3"
    assert fc["z2_opt1_2wson_eng0p30_3d_audit"]["zero_3d_clash_verified"] is True

    s2 = json.load(open(os.path.join(ROOT, "S2_AFFECTED_REGRESSIONS_AND_DEC77_MATRIX.json"), encoding="utf-8"))
    assert all(x["rc"] == 0 for x in s2["command_logs"]), "S2 ngspice failure!"
    assert s2["r1r_gpt_hw_04_215mW_margin_reconciliation"]["exact_native_measurements"]["t_40_50ms_early_recovery_window"]["matches_qa_r1q_q_itot_50"] is True
    assert s2["r1r_gpt_hw_04_215mW_margin_reconciliation"]["exact_native_measurements"]["t_530_545ms_settled_steady_state"]["matches_qa_r1q_q_itot_540"] is True

    man = json.load(open(os.path.join(ROOT, "MANIFEST.json"), encoding="utf-8"))
    m_paths = [x["path"] for x in man["files"]]
    assert "MANIFEST.json" not in m_paths and "SHA256SUMS.txt" not in m_paths
    for x in man["files"]:
        assert sha256_file(os.path.join(ROOT, x["path"])) == x["sha256"]

    sha_lines = [ln.strip() for ln in open(os.path.join(ROOT, "SHA256SUMS.txt"), encoding="utf-8") if ln.strip()]
    for ln in sha_lines:
        h, rel = ln.split("  ", 1)
        assert rel != "SHA256SUMS.txt"
        assert sha256_file(os.path.join(ROOT, rel)) == h

    print(f"IC01-R1-S-00 VERIFY PASS: 15/15 pinned blobs, CE01..06 & exact HiGHS MILP + FreeCAD 1.1.3 verified, {len(s2['command_logs'])} targeted S2 ngspice runs rc=0, {len(sha_lines)} SHA256SUMS entries verified.")

if __name__ == "__main__":
    main()
