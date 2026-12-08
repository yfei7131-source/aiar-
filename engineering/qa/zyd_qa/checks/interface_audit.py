"""Cross-branch read-only interface & R3 handoff contract verifier (FW/SW/ME/SCM/EDA/00)."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..models import CheckResult, Finding, Severity, Status

PINNED_COMMITS_R3: Dict[str, str] = {
    "mgmt_anchor": "f5246ac7ec02c99c6141a1f518358347410feaa0",
    "r2_anchor": "366076e02ee057fcca0ee8e22cde7943366c8b95",
    "QA-01": "8b83bda3b247a9485adf967d321ba7979502cf3d",
    "FW-01": "d1ba1449fa435f36ee101dd908352f36471622d5",
    "SW-01": "d53a5c2cc24e29cb75b2716b903b74355d57b23a",
    "ME-01": "81c947e339586f6953c557fc6339ed7da70efa46",
    "SCM-01": "0bb61a0365580cce815f883fd13f7c383b189379",
    "EDA-01": "085ed46300eb4f197fb0f26c7879607150d8f3a3",
    "EDA-02": "984155eaf8b183c51fb12f6fd04b9b3caec924f0",
}

PINNED_COMMITS_IC01: Dict[str, str] = {
    "mgmt_anchor": "81b03afa7c0262f8b7ad2db6edc483978b0614c8",
    "00_MASTER": "79af0b682544151acf443e313ee51a359d41c285",
    "01_QA": "90aae2d8107ea057f9b8ed7c6ff5eb1cde1b7add",
    "02_FW": "9220772352e0f7f7c3b9caadd58e714fa74ac4a1",
    "03_SW": "25aa20bb151f396937a6b3b458f42ab0142330c1",
    "04_ME": "6b171f40ac95c26588f3ae3817e2c8edb859106a",
    "05_SCM": "b3b7db673194c0f3acb5855d1b7849763aeb7f9c",
    "06_EDA": "b7574026d975a7edf1d95a07ec4011dcab1c63a5",
}


def _git_show_bytes(repo_dir: Path, commit: str, rel_path: str) -> Optional[bytes]:
    r = subprocess.run(
        ["git", "-C", str(repo_dir), "show", f"{commit}:{rel_path}"],
        capture_output=True,
        timeout=15,
    )
    return r.stdout if r.returncode == 0 else None


def verify_cross_branch_interfaces(
    repo_dir: Path,
    commits: Optional[Dict[str, str]] = None,
    require_r3_handoffs: bool = True,
) -> Tuple[List[CheckResult], List[Dict[str, Any]]]:
    """Read-only verification of pinned cross-branch interface contracts + explicit WAIT list for pending R3 artifacts."""
    pins = dict(PINNED_COMMITS_R3)
    if commits:
        pins.update(commits)

    checks: List[CheckResult] = []
    waits: List[Dict[str, Any]] = []

    # 1. FW <-> SW Protocol Contract Binding (including verified_artifacts SHA-256 & source_commit check)
    fw_proto_b = _git_show_bytes(repo_dir, pins["FW-01"], "interfaces/device_protocol/DEVICE_PROTOCOL.json")
    fw_vec_b = _git_show_bytes(repo_dir, pins["FW-01"], "interfaces/device_protocol/test_vectors/protocol_vectors.json")
    sw_dep_b = _git_show_bytes(repo_dir, pins["SW-01"], "software/app/PROTOCOL_DEPENDENCY.json")

    fw_sw_findings: List[Finding] = []
    fw_sw_metrics: Dict[str, Any] = {}
    if not fw_proto_b or not fw_vec_b or not sw_dep_b:
        fw_sw_findings.append(
            Finding(
                code="INTERFACE_FW_SW_MISSING",
                severity=Severity.ERROR,
                category="cross_branch_interface",
                message="One or more FW/SW protocol contract files missing at pinned commits.",
            )
        )
    else:
        fw_proto = json.loads(fw_proto_b.decode("utf-8"))
        fw_vec = json.loads(fw_vec_b.decode("utf-8"))
        sw_dep = json.loads(sw_dep_b.decode("utf-8"))
        fw_ver = fw_proto.get("protocol_version") or fw_proto.get("version")
        sw_ver = sw_dep.get("protocol_version") or sw_dep.get("expected_protocol_version") or sw_dep.get("version")
        sw_src_commit = sw_dep.get("source_commit")
        fw_proto_sha = hashlib.sha256(fw_proto_b).hexdigest()
        fw_vec_sha = hashlib.sha256(fw_vec_b).hexdigest()
        sw_dep_sha = hashlib.sha256(sw_dep_b).hexdigest()

        artifact_checks: Dict[str, Dict[str, Any]] = {}
        for rel_art, meta_art in (sw_dep.get("verified_artifacts") or {}).items():
            raw_b = _git_show_bytes(repo_dir, pins["FW-01"], rel_art)
            act_sha = hashlib.sha256(raw_b).hexdigest() if raw_b is not None else None
            act_len = len(raw_b) if raw_b is not None else None
            exp_sha = meta_art.get("sha256")
            exp_len = meta_art.get("bytes")
            ok = (act_sha == exp_sha) and (exp_len is None or act_len == exp_len)
            artifact_checks[rel_art] = {
                "expected_sha256": exp_sha,
                "actual_sha256": act_sha,
                "expected_bytes": exp_len,
                "actual_bytes": act_len,
                "match": ok,
            }
            if not ok:
                fw_sw_findings.append(
                    Finding(
                        code="FW_SW_ARTIFACT_SHA_MISMATCH",
                        severity=Severity.ERROR,
                        category="cross_branch_interface",
                        message=f"SW-01 verified_artifact '{rel_art}' mismatch against FW-01 ({pins['FW-01'][:8]}): exp={exp_sha}, act={act_sha}.",
                    )
                )

        if sw_src_commit and sw_src_commit != pins["FW-01"]:
            fw_sw_findings.append(
                Finding(
                    code="FW_SW_COMMIT_MISMATCH",
                    severity=Severity.ERROR,
                    category="cross_branch_interface",
                    message=f"SW-01 PROTOCOL_DEPENDENCY source_commit={sw_src_commit} != pinned FW-01={pins['FW-01']}.",
                )
            )

        fw_sw_metrics = {
            "fw_commit": pins["FW-01"],
            "sw_commit": pins["SW-01"],
            "sw_declared_fw_commit": sw_src_commit,
            "fw_protocol_version": fw_ver,
            "sw_expected_version": sw_ver,
            "fw_protocol_sha256": fw_proto_sha,
            "fw_vectors_sha256": fw_vec_sha,
            "sw_dependency_sha256": sw_dep_sha,
            "verified_artifacts_checked": artifact_checks,
            "vector_count": len(fw_vec.get("vectors", fw_vec if isinstance(fw_vec, list) else [])),
        }
        if fw_ver and sw_ver and str(fw_ver) != str(sw_ver):
            fw_sw_findings.append(
                Finding(
                    code="FW_SW_PROTOCOL_VERSION_MISMATCH",
                    severity=Severity.ERROR,
                    category="cross_branch_interface",
                    message=f"FW protocol version '{fw_ver}' != SW expected version '{sw_ver}'.",
                )
            )

    checks.append(
        CheckResult(
            check_id="INTERFACE_FW_SW_PROTOCOL",
            name="Cross-Branch FW-01 <-> SW-01 Protocol Contract Verification",
            domain="cross_branch_interface",
            status=Status.PASS if not fw_sw_findings else Status.FAIL,
            proven_by="static_parser",
            summary=f"FW ({pins['FW-01'][:8]}) <-> SW ({pins['SW-01'][:8]}) protocol contract & {len(fw_sw_metrics.get('verified_artifacts_checked', {}))} artifact SHAs: {len(fw_sw_findings)} errors.",
            metrics=fw_sw_metrics,
            findings=fw_sw_findings,
        )
    )

    # 2. ME-01 Mechanical Interface Contract
    me_b = _git_show_bytes(repo_dir, pins["ME-01"], "mechanical/MECHANICAL_INTERFACE.json")
    me_findings: List[Finding] = []
    me_metrics: Dict[str, Any] = {"me_commit": pins["ME-01"]}
    if not me_b:
        me_findings.append(Finding(code="ME_INTERFACE_MISSING", severity=Severity.ERROR, category="cross_branch_interface", message="mechanical/MECHANICAL_INTERFACE.json missing at pinned ME-01 commit."))
    else:
        me_json = json.loads(me_b.decode("utf-8"))
        me_metrics["sha256"] = hashlib.sha256(me_b).hexdigest()
        me_metrics["size_bytes"] = len(me_b)
        me_metrics["schema_version"] = me_json.get("schema_version")
        me_metrics["top_keys"] = sorted(me_json.keys())[:20]
    checks.append(
        CheckResult(
            check_id="INTERFACE_ME_MECHANICAL",
            name="Cross-Branch ME-01 Mechanical Interface Verification",
            domain="cross_branch_interface",
            status=Status.PASS if not me_findings else Status.FAIL,
            proven_by="static_parser",
            summary=f"ME-01 ({pins['ME-01'][:8]}) MECHANICAL_INTERFACE.json valid JSON ({me_metrics.get('size_bytes', 0)} B).",
            metrics=me_metrics,
            findings=me_findings,
        )
    )

    # 3. SCM-01 Sourcing Candidates Contract (+ forbidden 008004 screening)
    scm_b = _git_show_bytes(repo_dir, pins["SCM-01"], "sourcing/SOURCING_CANDIDATES.csv")
    scm_findings: List[Finding] = []
    scm_metrics: Dict[str, Any] = {"scm_commit": pins["SCM-01"]}
    if not scm_b:
        scm_findings.append(Finding(code="SCM_INTERFACE_MISSING", severity=Severity.ERROR, category="cross_branch_interface", message="sourcing/SOURCING_CANDIDATES.csv missing at pinned SCM-01 commit."))
    else:
        rows = list(csv.DictReader(io.StringIO(scm_b.decode("utf-8-sig"))))
        scm_metrics["sha256"] = hashlib.sha256(scm_b).hexdigest()
        scm_metrics["row_count"] = len(rows)
        scm_metrics["columns"] = list(rows[0].keys()) if rows else []
        forbidden_008004 = [r for r in rows if "008004" in " ".join(str(v) for v in r.values())]
        scm_metrics["forbidden_008004_rows"] = len(forbidden_008004)
        if forbidden_008004:
            scm_findings.append(
                Finding(
                    code="SCM_FORBIDDEN_008004_CANDIDATE",
                    severity=Severity.ERROR,
                    category="passive_redline",
                    message=f"SCM-01 SOURCING_CANDIDATES.csv contains {len(forbidden_008004)} prohibited 008004 row(s).",
                )
            )
        if not rows:
            scm_findings.append(Finding(code="SCM_INTERFACE_EMPTY", severity=Severity.ERROR, category="cross_branch_interface", message="SOURCING_CANDIDATES.csv has 0 rows."))
    checks.append(
        CheckResult(
            check_id="INTERFACE_SCM_SOURCING",
            name="Cross-Branch SCM-01 Sourcing Candidates Verification",
            domain="cross_branch_interface",
            status=Status.PASS if not scm_findings else Status.FAIL,
            proven_by="static_parser",
            summary=f"SCM-01 ({pins['SCM-01'][:8]}) SOURCING_CANDIDATES.csv valid CSV ({scm_metrics.get('row_count', 0)} rows, 008004={scm_metrics.get('forbidden_008004_rows', 0)}).",
            metrics=scm_metrics,
            findings=scm_findings,
        )
    )

    # 4. EDA-01 / EDA-02 Contract Presence
    eda1_b = _git_show_bytes(repo_dir, pins["EDA-01"], "engineering/eda/EDA_EXECUTION_API.md")
    eda2_p1_b = _git_show_bytes(repo_dir, pins["EDA-02"], "engineering/eda/EDA-02/patches/PCB1_Right_Main_r6r2_halo_v2_incremental_patch.json")
    eda2_p2_b = _git_show_bytes(repo_dir, pins["EDA-02"], "engineering/eda/EDA-02/patches/PCB2_Left_Sub_30mm_r6r2_halo_v2_incremental_patch.json")
    eda_findings: List[Finding] = []
    eda_metrics: Dict[str, Any] = {
        "eda01_commit": pins["EDA-01"],
        "eda02_commit": pins["EDA-02"],
        "eda01_api_sha256": hashlib.sha256(eda1_b).hexdigest() if eda1_b else None,
        "eda02_pcb1_patch_sha256": hashlib.sha256(eda2_p1_b).hexdigest() if eda2_p1_b else None,
        "eda02_pcb2_patch_sha256": hashlib.sha256(eda2_p2_b).hexdigest() if eda2_p2_b else None,
    }
    if not eda1_b or not eda2_p1_b or not eda2_p2_b:
        eda_findings.append(Finding(code="EDA_CONTRACT_MISSING", severity=Severity.ERROR, category="cross_branch_interface", message="EDA-01 API doc or EDA-02 patch JSON missing at pinned commits."))
    checks.append(
        CheckResult(
            check_id="INTERFACE_EDA_CONTRACTS",
            name="Cross-Branch EDA-01 & EDA-02 Artifact Verification",
            domain="cross_branch_interface",
            status=Status.PASS if not eda_findings else Status.FAIL,
            proven_by="static_parser",
            summary=f"EDA-01 ({pins['EDA-01'][:8]}) & EDA-02 ({pins['EDA-02'][:8]}) contracts present and hashed.",
            metrics=eda_metrics,
            findings=eda_findings,
        )
    )

    # 5. Check R3 shared contracts written by 00 (contracts/BASELINE_LOCK.json, contracts/HARDWARE_INTERFACE.json)
    # and downstream R3 snapshots (PRE-SNAP, SNAP-0, SNAP-1, FINAL, 06 hardened patch tool, 06 SNAP-1 patch).
    bl_b = _git_show_bytes(repo_dir, pins["mgmt_anchor"], "contracts/BASELINE_LOCK.json")
    hw_b = _git_show_bytes(repo_dir, pins["mgmt_anchor"], "contracts/HARDWARE_INTERFACE.json")

    pending_artifacts = [
        ("WAIT_00_BASELINE_LOCK", "00_MASTER", "contracts/BASELINE_LOCK.json", bl_b is not None, "Phase A: 00 publishes PRE-SNAP baseline lock after A0 PCB2 truth table sign-off."),
        ("WAIT_00_HARDWARE_INTERFACE", "00_MASTER", "contracts/HARDWARE_INTERFACE.json", hw_b is not None, "Phase A/B: 00 publishes hardware interface draft & finalized pinout/net fields."),
        ("WAIT_06_HARDENED_PATCH_TOOL", "06_EDA", "engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py (R3 hardened)", False, "Phase A: 06 must fix missing base_pcb_sha256 enforcement, --pcb vs --target guide bug, atomic staging, and warning/unconnected/parity/whitelist gates."),
        ("WAIT_00_SNAP_0", "00_MASTER", "SNAP-0 package (post EDA-02 patch application on locked base)", False, "Phase A exit: 00 applies admitted EDA-02 patch on locked PRE-SNAP base and publishes SNAP-0 commit+SHA256."),
        ("WAIT_00_SNAP_1", "00_MASTER", "SNAP-1 package (post power/I2C/sampling/level/ME ECOs)", False, "Phase B exit: 00 completes ECOs, re-measures routing baseline, and locks SNAP-1."),
        ("WAIT_06_SNAP1_PATCH", "06_EDA", "SNAP-1 bound incremental routing patch + whitelist manifest", False, "Phase C/D: 06 solves exclusively on SNAP-1 + approved process/whitelist for 01 independent admission."),
        ("WAIT_00_FINAL_CANDIDATE", "00_MASTER", "FINAL hardware candidate package (PCB1/2/3 + SCH + BOM + SPICE + CAD)", False, "Phase E: 01 runs final native KiCad 9/10 + ngspice + FreeCAD + cross-branch E2E acceptance on FINAL bytes."),
    ]
    for wait_id, owner, artifact_path, present, reason in pending_artifacts:
        if not present:
            waits.append(
                {
                    "wait_id": wait_id,
                    "owner": owner,
                    "expected_artifact": artifact_path,
                    "status": Status.BLOCKED.value,
                    "reason": reason,
                }
            )

    if waits:
        checks.append(
            CheckResult(
                check_id="R3_HANDOFF_DEPENDENCY_GATE",
                name="R3 Downstream Handoff Dependency Gate (PRE-SNAP / SNAP-0 / SNAP-1 / FINAL)",
                domain="cross_branch_interface",
                mandatory=require_r3_handoffs,
                status=Status.BLOCKED,
                proven_by="static_parser",
                summary=f"R3 E2E acceptance blocked on {len(waits)} pending cross-window artifact(s): {[w['wait_id'] for w in waits]}.",
                metrics={"wait_ids": [w["wait_id"] for w in waits], "wait_count": len(waits)},
            )
        )

    return checks, waits


def verify_ic01_cross_branch_contracts(
    repo_dir: Path,
    commits: Optional[Dict[str, str]] = None,
    require_downstream_handoffs: bool = True,
) -> Tuple[List[CheckResult], List[Dict[str, Any]]]:
    """Read-only IC01 cross-branch verification across all 7 AGENT_INDEX.json commits (81b03afa)."""
    pins = dict(PINNED_COMMITS_IC01)
    if commits:
        pins.update(commits)

    checks: List[CheckResult] = []
    waits: List[Dict[str, Any]] = []

    # 1. 00_MASTER contracts/BASELINE_LOCK.json & contracts/HARDWARE_INTERFACE.json
    bl_b = _git_show_bytes(repo_dir, pins["00_MASTER"], "contracts/BASELINE_LOCK.json")
    hw_b = _git_show_bytes(repo_dir, pins["00_MASTER"], "contracts/HARDWARE_INTERFACE.json")
    bom_b = _git_show_bytes(repo_dir, pins["00_MASTER"], "engineering/master_r5_r6_r3/eco_staging_candidate/BOM_r6r3_master_integrated.csv")
    m0_findings: List[Finding] = []
    m0_metrics: Dict[str, Any] = {"master_commit": pins["00_MASTER"]}
    if not bl_b or not hw_b:
        m0_findings.append(
            Finding(
                code="MASTER_CONTRACTS_MISSING",
                severity=Severity.ERROR,
                category="cross_branch_interface",
                message="contracts/BASELINE_LOCK.json or contracts/HARDWARE_INTERFACE.json missing at 00_MASTER commit.",
            )
        )
    else:
        bl = json.loads(bl_b.decode("utf-8"))
        hw = json.loads(hw_b.decode("utf-8"))
        m0_metrics.update({
            "baseline_lock_sha256": hashlib.sha256(bl_b).hexdigest(),
            "hardware_interface_sha256": hashlib.sha256(hw_b).hexdigest(),
            "hardware_interface_schema": hw.get("schema_version"),
            "presnap_status": bl.get("snapshots", {}).get("PRE_SNAP", {}).get("status"),
            "snap0_status": bl.get("snapshots", {}).get("SNAP_0", {}).get("status"),
            "snap1_status": bl.get("snapshots", {}).get("SNAP_1", {}).get("status"),
            "final_status": bl.get("snapshots", {}).get("FINAL", {}).get("status"),
            "open_fields_count": len(hw.get("open_fields_requiring_resolution", [])),
        })
        # Check contract vs BOM diode naming mismatch (BAT54S in contract vs RB521CM-30T2R in BOM/PCB)
        bl_txt = bl_b.decode("utf-8", errors="replace") + hw_b.decode("utf-8", errors="replace")
        bom_txt = bom_b.decode("utf-8-sig", errors="replace") if bom_b else ""
        if "BAT54S" in bl_txt and bom_txt and "BAT54S" not in bom_txt and "RB521CM" in bom_txt:
            m0_findings.append(
                Finding(
                    code="CONTRACT_BOM_DIODE_NAMING_MISMATCH",
                    severity=Severity.WARNING,
                    category="cross_branch_interface",
                    message="contracts/{BASELINE_LOCK,HARDWARE_INTERFACE}.json reference 'BAT54S' (3-pin) while eco_staging BOM/PCB use 8x 'RB521CM-30T2R' (2-pin SOD-923).",
                )
            )
    m0_err = sum(1 for f in m0_findings if f.severity == Severity.ERROR)
    checks.append(
        CheckResult(
            check_id="IC01_00_MASTER_CONTRACTS",
            name="IC01 00_MASTER Shared Contracts Verification (BASELINE_LOCK & HARDWARE_INTERFACE)",
            domain="cross_branch_interface",
            status=Status.PASS if m0_err == 0 else Status.FAIL,
            proven_by="static_parser",
            summary=f"00_MASTER ({pins['00_MASTER'][:8]}): PRE_SNAP={m0_metrics.get('presnap_status')}, SNAP_1={m0_metrics.get('snap1_status')}, open_fields={m0_metrics.get('open_fields_count')}, errors={m0_err}, warnings={len(m0_findings) - m0_err}.",
            metrics=m0_metrics,
            findings=m0_findings,
        )
    )

    # 2. 02_FW (v1.1.0) <-> 03_SW (v1.0.0 lag check!)
    fw_proto_b = _git_show_bytes(repo_dir, pins["02_FW"], "interfaces/device_protocol/DEVICE_PROTOCOL.json")
    fw_vec_b = _git_show_bytes(repo_dir, pins["02_FW"], "interfaces/device_protocol/test_vectors/protocol_vectors.json")
    sw_dep_b = _git_show_bytes(repo_dir, pins["03_SW"], "software/app/PROTOCOL_DEPENDENCY.json")
    fwsw_findings: List[Finding] = []
    fwsw_metrics: Dict[str, Any] = {"fw_commit": pins["02_FW"], "sw_commit": pins["03_SW"]}
    if not fw_proto_b or not fw_vec_b or not sw_dep_b:
        fwsw_findings.append(Finding(code="IC01_FW_SW_MISSING", severity=Severity.ERROR, category="cross_branch_interface", message="Missing FW-02 or SW-02 protocol contract files."))
    else:
        fw_p = json.loads(fw_proto_b.decode("utf-8"))
        fw_v = json.loads(fw_vec_b.decode("utf-8"))
        sw_d = json.loads(sw_dep_b.decode("utf-8"))
        fw_ver = fw_p.get("version") or fw_p.get("protocol_version")
        sw_ver = sw_d.get("protocol_version") or sw_d.get("version")
        sw_src = sw_d.get("source_commit")
        fw_sha = hashlib.sha256(fw_proto_b).hexdigest()
        fw_vec_sha = hashlib.sha256(fw_vec_b).hexdigest()
        fwsw_metrics.update({
            "fw_protocol_version": fw_ver,
            "sw_expected_version": sw_ver,
            "sw_pinned_fw_commit": sw_src,
            "fw_protocol_sha256": fw_sha,
            "fw_vectors_sha256": fw_vec_sha,
            "fw_vector_count": len(fw_v.get("vectors", fw_v if isinstance(fw_v, list) else [])),
        })
        if str(fw_ver) != str(sw_ver):
            fwsw_findings.append(
                Finding(
                    code="FW_SW_PROTOCOL_VERSION_MISMATCH",
                    severity=Severity.ERROR,
                    category="cross_branch_interface",
                    message=f"FW-02 protocol is v{fw_ver} ({pins['02_FW'][:8]}), but SW-02 ({pins['03_SW'][:8]}) is still pinned to v{sw_ver} ({str(sw_src)[:8]}).",
                )
            )
        if sw_src and sw_src != pins["02_FW"]:
            fwsw_findings.append(
                Finding(
                    code="FW_SW_COMMIT_LAG",
                    severity=Severity.ERROR,
                    category="cross_branch_interface",
                    message=f"SW-02 PROTOCOL_DEPENDENCY.json source_commit={sw_src} lags FW-02={pins['02_FW']}.",
                )
            )
    checks.append(
        CheckResult(
            check_id="IC01_FW02_SW02_PROTOCOL",
            name="IC01 FW-02 (v1.1.0) <-> SW-02 Protocol Alignment Verification",
            domain="cross_branch_interface",
            status=Status.PASS if not fwsw_findings else Status.FAIL,
            proven_by="static_parser",
            summary=f"FW-02 v{fwsw_metrics.get('fw_protocol_version')} ({fwsw_metrics.get('fw_vector_count')} vectors) vs SW-02 v{fwsw_metrics.get('sw_expected_version')}: {len(fwsw_findings)} mismatch(es).",
            metrics=fwsw_metrics,
            findings=fwsw_findings,
        )
    )

    # 3. 04_ME MECHANICAL_INTERFACE.json v2.0
    me_b = _git_show_bytes(repo_dir, pins["04_ME"], "mechanical/MECHANICAL_INTERFACE.json")
    me_findings: List[Finding] = []
    me_metrics: Dict[str, Any] = {"me_commit": pins["04_ME"]}
    if not me_b:
        me_findings.append(Finding(code="ME02_INTERFACE_MISSING", severity=Severity.ERROR, category="cross_branch_interface", message="mechanical/MECHANICAL_INTERFACE.json missing at ME-02 commit."))
    else:
        me_j = json.loads(me_b.decode("utf-8"))
        me_metrics.update({
            "sha256": hashlib.sha256(me_b).hexdigest(),
            "size_bytes": len(me_b),
            "schema_version": me_j.get("schema_version"),
            "structure_version": me_j.get("structure_version"),
        })
    checks.append(
        CheckResult(
            check_id="IC01_ME02_MECHANICAL",
            name="IC01 ME-02 Mechanical Interface Verification",
            domain="cross_branch_interface",
            status=Status.PASS if not me_findings else Status.FAIL,
            proven_by="static_parser",
            summary=f"ME-02 ({pins['04_ME'][:8]}): {me_metrics.get('schema_version')} ({me_metrics.get('size_bytes', 0)} B).",
            metrics=me_metrics,
            findings=me_findings,
        )
    )

    # 4. 05_SCM SOURCING_CANDIDATES.csv & INCREMENTAL_BOM_R3_ECO.csv
    scm_b = _git_show_bytes(repo_dir, pins["05_SCM"], "sourcing/SOURCING_CANDIDATES.csv")
    scm_inc_b = _git_show_bytes(repo_dir, pins["05_SCM"], "sourcing/INCREMENTAL_BOM_R3_ECO.csv")
    scm_findings: List[Finding] = []
    scm_metrics: Dict[str, Any] = {"scm_commit": pins["05_SCM"]}
    if not scm_b or not scm_inc_b:
        scm_findings.append(Finding(code="SCM02_INTERFACE_MISSING", severity=Severity.ERROR, category="cross_branch_interface", message="SOURCING_CANDIDATES.csv or INCREMENTAL_BOM_R3_ECO.csv missing at SCM-02 commit."))
    else:
        srows = list(csv.DictReader(io.StringIO(scm_b.decode("utf-8-sig"))))
        irows = list(csv.DictReader(io.StringIO(scm_inc_b.decode("utf-8-sig"))))
        f008 = [r for r in srows if "008004" in " ".join(str(v) for v in r.values())]
        scm_metrics.update({
            "sourcing_candidates_sha256": hashlib.sha256(scm_b).hexdigest(),
            "sourcing_candidates_rows": len(srows),
            "incremental_bom_sha256": hashlib.sha256(scm_inc_b).hexdigest(),
            "incremental_bom_rows": len(irows),
            "forbidden_008004_rows": len(f008),
        })
        if f008:
            scm_findings.append(Finding(code="SCM02_FORBIDDEN_008004", severity=Severity.ERROR, category="passive_redline", message=f"SCM-02 contains {len(f008)} prohibited 008004 row(s)."))
    checks.append(
        CheckResult(
            check_id="IC01_SCM02_SOURCING",
            name="IC01 SCM-02 Sourcing & Incremental BOM Verification",
            domain="cross_branch_interface",
            status=Status.PASS if not scm_findings else Status.FAIL,
            proven_by="static_parser",
            summary=f"SCM-02 ({pins['05_SCM'][:8]}): {scm_metrics.get('sourcing_candidates_rows', 0)} candidates, {scm_metrics.get('incremental_bom_rows', 0)} ECO rows, 008004={scm_metrics.get('forbidden_008004_rows', 0)}.",
            metrics=scm_metrics,
            findings=scm_findings,
        )
    )

    # 5. 06_EDA HALO v3.0.0 artifact hashes
    v3_b = _git_show_bytes(repo_dir, pins["06_EDA"], "engineering/eda/EDA-03/tools/halo_patch_engine_v3.py")
    sipi_b = _git_show_bytes(repo_dir, pins["06_EDA"], "engineering/eda/EDA-03/tools/sipi_return_current_audit.py")
    wrap_b = _git_show_bytes(repo_dir, pins["06_EDA"], "engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py")
    eda_findings: List[Finding] = []
    eda_metrics: Dict[str, Any] = {
        "eda03_commit": pins["06_EDA"],
        "halo_patch_engine_v3_sha256": hashlib.sha256(v3_b).hexdigest() if v3_b else None,
        "sipi_audit_sha256": hashlib.sha256(sipi_b).hexdigest() if sipi_b else None,
        "apply_v2_wrapper_sha256": hashlib.sha256(wrap_b).hexdigest() if wrap_b else None,
    }
    if not v3_b or not sipi_b or not wrap_b:
        eda_findings.append(Finding(code="EDA03_TOOLS_MISSING", severity=Severity.ERROR, category="cross_branch_interface", message="EDA-03 v3 tool files missing at pinned commit."))
    checks.append(
        CheckResult(
            check_id="IC01_EDA03_TOOLS_PRESENCE",
            name="IC01 EDA-03 HALO v3.0.0 Tool Presence & Hashes",
            domain="cross_branch_interface",
            status=Status.PASS if not eda_findings else Status.FAIL,
            proven_by="static_parser",
            summary=f"EDA-03 ({pins['06_EDA'][:8]}): v3 patch engine, SI/PI auditor, and v2 CLI wrapper present & hashed.",
            metrics=eda_metrics,
            findings=eda_findings,
        )
    )

    # 6. Pending IC01-2 / IC01-3 downstream dependencies (WAIT_INPUT)
    pending_ic01 = [
        ("WAIT_06_V3_SECURITY_FIX", "06_EDA", "engineering/eda/EDA-03/tools/halo_patch_engine_v3.py (v3.0.1 hardened)", "Fix V3-DEF-01A (KiCad 9 SWIG b_cand.Remove() crash), V3-DEF-01B (external 00-signed --whitelist), V3-DEF-02 (mandatory target_manifest), V3-DEF-03 (normalized DRC/exclusion/per-net unconnected), V3-DEF-04 (Value/FPID/008004/keepout/PCB_ARC/zone-delete)."),
        ("WAIT_00_SNAP_1", "00_MASTER", "SNAP-1 package + updated contracts/{BASELINE_LOCK,HARDWARE_INTERFACE}.json", "IC01-2: Fix placeholder footprints (USB4110_MID, BQ27427 DSBGA-9, ESP32/MAX98357A EPAD), clean 45 dangling tracks/vias & 234 ERC warnings, align BAT54S vs RB521CM-30T2R, integrate 02/04/05 inputs & power safety, and formally publish SNAP-1."),
        ("WAIT_03_SW_FW02_V110_SYNC", "03_SW", "software/app/PROTOCOL_DEPENDENCY.json (v1.1.0 @ 92207723)", "IC01-1: Upgrade SW-02 from FW-01 v1.0.0 (d1ba1449) to FW-02 v1.1.0 (92207723) and complete simulator E2E regression."),
        ("WAIT_06_SNAP1_ROUTING_PATCH", "06_EDA", "SNAP-1 bound formal routing patches + whitelist manifest", "IC01-3: Route strictly on published SNAP-1 SHA after 01_QA full admission of hardened v3 engine."),
        ("WAIT_00_FINAL_CANDIDATE", "00_MASTER", "FINAL hardware candidate package (PCB1/2/3 + SCH + BOM + SPICE + CAD + Gerber/D356)", "IC01-3 / Phase E: 01_QA performs final byte-level native KiCad 9/10, ngspice, FreeCAD, and cross-branch E2E acceptance."),
    ]
    for wid, owner, path_s, reason in pending_ic01:
        waits.append({
            "wait_id": wid,
            "owner": owner,
            "expected_artifact": path_s,
            "status": Status.BLOCKED.value,
            "reason": reason,
        })

    checks.append(
        CheckResult(
            check_id="IC01_DOWNSTREAM_WAIT_GATE",
            name="IC01-2/3 Downstream Handoff Dependency Gate (WAIT_INPUT)",
            domain="cross_branch_interface",
            mandatory=require_downstream_handoffs,
            status=Status.BLOCKED,
            proven_by="static_parser",
            summary=f"IC01-2/3 blocked on {len(waits)} pending cross-window artifact(s): {[w['wait_id'] for w in waits]}.",
            metrics={"wait_ids": [w["wait_id"] for w in waits], "wait_count": len(waits)},
        )
    )

    return checks, waits
