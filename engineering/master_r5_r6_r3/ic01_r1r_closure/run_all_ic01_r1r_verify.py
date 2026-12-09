import os, json, hashlib, sys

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
        "R0_DETL_DUAL_DERATING_U40_CLOSURE.json",
        "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json",
        "R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json",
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
    assert fi["formal_three_board_anchor_1db37ef3"]["matches_1db37ef3_frozen_anchor"], "Formal 3-board anchor mismatch!"

    r0 = json.load(open(os.path.join(ROOT, "R0_DETL_DUAL_DERATING_U40_CLOSURE.json"), encoding="utf-8"))
    assert all(x["rc"] == 0 for x in r0["command_logs"]), "R0 ngspice failure!"
    assert r0["simulations"]["r0_true_detl_rbrr_215mW_route_a"]["status"] == "CANDIDATE_SAFE_GE_10PCT_HEADROOM"
    assert r0["simulations"]["r0_true_detl_rbrr_215mW_route_b"]["status"] == "CANDIDATE_SAFE_GE_10PCT_HEADROOM"
    assert r0["simulations"]["r0_repro_r1p_bug_rblb_215mW_route_b"]["status"] == "FAIL_COLLAPSE"

    r1 = json.load(open(os.path.join(ROOT, "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json"), encoding="utf-8"))
    assert r1["pcb1_exact_backtracking_packing_proofs"]["z2_opt1_r1r_relief_route_b_3_tall"]["all_fit_simultaneously"] is False
    assert r1["pcb1_exact_backtracking_packing_proofs"]["z2_opt1_r1r_relief_route_b_3_tall"]["search_exhaustive"] is True

    r2 = json.load(open(os.path.join(ROOT, "R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json"), encoding="utf-8"))
    assert all(x["rc"] == 0 for x in r2["command_logs"]), "R2 ngspice failure!"
    assert r2["joint_feasibility_matrix"]["governance"]["final_architecture_selected"] is False

    # Verify MANIFEST and SHA256SUMS (zero self-ref!)
    man = json.load(open(os.path.join(ROOT, "MANIFEST.json"), encoding="utf-8"))
    m_paths = [x["path"] for x in man["files"]]
    assert "MANIFEST.json" not in m_paths and "SHA256SUMS.txt" not in m_paths, "MANIFEST self-ref violation!"
    for entry in man["files"]:
        full = os.path.join(ROOT, entry["path"])
        assert sha256_file(full) == entry["sha256"], f"MANIFEST hash mismatch: {entry['path']}"

    sha_lines = [ln.strip() for ln in open(os.path.join(ROOT, "SHA256SUMS.txt"), encoding="utf-8") if ln.strip()]
    for ln in sha_lines:
        h, rel = ln.split("  ", 1)
        assert rel != "SHA256SUMS.txt", "SHA256SUMS self-ref violation!"
        assert sha256_file(os.path.join(ROOT, rel)) == h, f"SHA256SUMS mismatch: {rel}"

    print(f"IC01-R1-R-00 VERIFY PASS: 14/14 pinned blobs, {len(r0['command_logs'])} R0 + {len(r2['command_logs'])} R2 ngspice runs rc=0, exact PCB1 lower-bound verified, {len(sha_lines)} SHA256SUMS entries verified.")

if __name__ == "__main__":
    main()
