#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-N-01 — Q03 Independent Native ngspice-42 Verification of Fixed R1-M Power (`933497ba`)
========================================================================================================
Runs strictly on isolated copies in /tmp/qa_r1n_spice/. Zero modification to MASTER directories.
Covers:
  A) Single-cell power (M01-A2 100mW, M01-B 80mW, 120/180mW preserved FAIL, true 500ms dwell = 530ms total)
  B) Joint model authenticity & M02-B2 ~10.2mW quiescent loss conflict (R1M-GPT-HW-01)
  C) Reverse-current protection (189k vs 192k consistency, 4-branch TB6 <10mA, low-OD t_PD, 50mV/us)
  D) Power supervisor (10us/100us/1ms/5ms slow droops + optics/audio activation, POR, V_POR)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Tuple

VERIFY_ROOT = Path("/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_n_verify")
MASTER_PV = VERIFY_ROOT / "master_r1m/engineering/master_r5_r6_r3/ic01_r1m_closure/power_validation"
WORK = Path("/tmp/qa_r1n_spice")
OUT_JSON = VERIFY_ROOT / "q03_power_ngspice_results.json"


def run_ngspice(cir_path: Path, timeout: int = 480) -> Tuple[int, str, float]:
    t0 = time.time()
    p = subprocess.run(
        ["ngspice", "-b", str(cir_path)],
        cwd=str(cir_path.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return p.returncode, p.stdout + "\n" + p.stderr, round(time.time() - t0, 2)


def parse_meas(log_text: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for line in log_text.splitlines():
        m = re.match(r"^\s*([A-Za-z0-9_]+)\s*=\s*([-+0-9.eE]+)\b", line)
        if m:
            try:
                out[m.group(1)] = float(m.group(2))
            except ValueError:
                pass
        else:
            m2 = re.match(r"^\s*([A-Za-z0-9_]+)\s*=\s*failed", line, re.IGNORECASE)
            if m2:
                out[m2.group(1)] = "FAILED"
    return out


def run_master_copy(net_name: str, strip_wrdata: bool = True) -> Dict[str, Any]:
    src = MASTER_PV / "netlists" / net_name
    txt = src.read_text(encoding="utf-8")
    if strip_wrdata:
        txt = re.sub(r"^wrdata .*$", "", txt, flags=re.MULTILINE)
    else:
        txt = re.sub(r"/mnt/d/[^\s]+/waveforms/([A-Za-z0-9_.\-]+)", lambda m: str(WORK / "waveforms" / m.group(1)), txt)
    dst = WORK / "netlists" / net_name
    dst.write_text(txt, encoding="utf-8")
    rc, log, el = run_ngspice(dst)
    (WORK / "logs" / net_name.replace(".cir", ".log")).write_text(log, encoding="utf-8")
    return {"netlist": net_name, "rc": rc, "elapsed_s": el, "meas": parse_meas(log)}


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "netlists").mkdir(parents=True)
    (WORK / "waveforms").mkdir(parents=True)
    (WORK / "logs").mkdir(parents=True)
    shutil.copytree(MASTER_PV / "lib", WORK / "lib")

    out: Dict[str, Any] = {
        "simulator": subprocess.check_output(["ngspice", "--version"], text=True).splitlines()[1].strip(),
        "master_exact_repro": {},
        "static_joint_and_param_audit": {},
        "qa_independent_probes": {},
    }

    # 1) Static joint-model & 189k/192k consistency audit across MASTER R1-M netlists
    m14_txt = (MASTER_PV / "netlists/m01_4_candidates_1v8_buck_500ms.cir").read_text(encoding="utf-8")
    m13_txt = (MASTER_PV / "netlists/m01_3_baseline_lp5907_500ms_sweep.cir").read_text(encoding="utf-8")
    m15_txt = (MASTER_PV / "netlists/m01_5_step_convergence_2us.cir").read_text(encoding="utf-8")
    r_vals_in_m02 = {}
    for f in sorted((MASTER_PV / "netlists").glob("m02_*.cir")):
        t = f.read_text(encoding="utf-8")
        has_189 = bool(re.search(r"189000|189k", t))
        has_192 = bool(re.search(r"192000|192k", t))
        if has_189 or has_192:
            r_vals_in_m02[f.name] = {"has_189k": has_189, "has_192k": has_192}
    out["static_joint_and_param_audit"] = {
        "m01_4_uses_old_HALO_BRANCH_NTS4101": ("HALO_BRANCH_NTS4101" in m14_txt),
        "m01_4_integrates_M02_B2": ("M02_B2" in m14_txt or "SERVO" in m14_txt),
        "m01_4_integrates_M03_supervisor": ("HALO_HW_FAST_SHED_M03" in m14_txt),
        "m01_4_uses_old_K02B_supervisor": ("HALO_HW_FAST_SHED_K02B" in m14_txt),
        "m01_4_total_window_ms": 500.0,
        "m01_4_disconnect_time_ms": 30.0,
        "m01_4_actual_single_cell_dwell_ms": 470.0,
        "m01_5_2us_step_total_window_ms": 100.0,
        "m01_5_2us_step_actual_single_cell_dwell_ms": 70.0,
        "m02_189k_vs_192k_split_across_netlists": r_vals_in_m02,
    }

    # 2) Exact native ngspice-42 reproduction of key MASTER R1-M netlists
    print("[1/3] Re-running key MASTER R1-M netlists in native ngspice-42...", flush=True)
    for fn in [
        "m01_3_baseline_lp5907_500ms_sweep.cir",
        "m01_4_candidates_1v8_buck_500ms.cir",
        "m01_5_step_convergence_2us.cir",
        "m02_tpd_sweep_all_candidates.cir",
        "m02_ramp_r50p0.cir",
        "m02_b_ss_h05_tb7_tb6_0C.cir",
        "m02_b_ss_h05_tb7_tb6_60C.cir",
        "m03_1_t01_repro_and_closure.cir",
        "m03_5_slow_droop_edge_audit.cir",
    ]:
        r = run_master_copy(fn)
        out["master_exact_repro"][fn] = r
        print(f"  {fn:45s} rc={r['rc']} el={r['elapsed_s']}s", flush=True)

    # 3) QA-N-HW01: Joint M02-B2 ~10.2mW quiescent loss + TRUE 500ms single-cell dwell (t_stop = 530ms!)
    # Extract exact a2_100 (M01-A2 100mW) from m01_4 and b_80 (M01-B 80mW) from m01_3, extend to 530ms (500ms dwell),
    # and add 10.2mW M02-B2 quiescent load on VBUS (also test 8.8mW @ 3.2V = 2.75mA * 3.2V)!
    print("[2/3] Running QA-N-HW01: Joint M01-A2/M01-B + M02-B2 10.2mW/8.8mW quiescent loss @ TRUE 500ms dwell (530ms)...", flush=True)
    def extract_scenario(txt: str, scen: str) -> str:
        lines = txt.splitlines()
        grab = []
        in_s = False
        for ln in lines:
            if ln.startswith(f"* Scenario {scen} ") or ln.startswith(f"* Scenario {scen}("):
                in_s = True
                grab.append(ln)
                continue
            if in_s:
                if ln.startswith("* Scenario ") or ln.startswith(".tran ") or ln.startswith(".control"):
                    break
                grab.append(ln)
        return "\n".join(grab)

    s_a2_100 = extract_scenario(m14_txt, "a2_100")
    s_b_80 = extract_scenario(m13_txt, "b_80")
    # Build 4 joint variants:
    #  1) a2_100_530 (standalone M01-A2 100mW, true 500ms dwell = 530ms)
    #  2) a2_100_j10p2 (M01-A2 100mW + 10.2mW M02-B2 quiescent load on VBUS, 530ms)
    #  3) a2_100_j8p8  (M01-A2 100mW + 2.75mA = 8.8mW @ 3.2V M02-B2 quiescent current on VBUS, 530ms)
    #  4) b_80_j10p2   (M01-B 80mW + 10.2mW M02-B2 quiescent load on VBUS, 530ms)
    joint_cir = WORK / "netlists/qa_r1n_joint_m01_m02iq_530ms.cir"
    s1 = s_a2_100.replace("0.5000", "0.5300")
    s2 = s_a2_100.replace("a2_100", "a2_100_j10").replace("0.5000", "0.5300") + "\nB_m02iq_j10 vbus_a2_100_j10 0 I={0.0102 / max(1.8, V(vbus_a2_100_j10))}"
    s3 = s_a2_100.replace("a2_100", "a2_100_j275").replace("0.5000", "0.5300") + "\nI_m02iq_j275 vbus_a2_100_j275 0 DC 0.00275"
    s4 = s_b_80.replace("b_80", "b_80_j10").replace("0.5000", "0.5300") + "\nB_m02iq_b80 vbus_b_80_j10 0 I={0.0102 / max(1.8, V(vbus_b_80_j10))}"

    joint_cir.write_text(f"""* QA IC01-R1-N Joint Model Conflict Probe: M01-A2/M01-B + M02-B2 Iq (TRUE 500ms single-cell dwell: 30..530ms)
.include ../lib/halo_ic01_r1m_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_M SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
{s1}
{s2}
{s3}
{s4}
.tran 20u 530m 29.5m 20u
.control
run
meas tran a2_100_530_vmin MIN v(v3v3_a2_100) from=30.0m to=530.0m
meas tran a2_100_530_vend FIND v(v3v3_a2_100) AT=530.0m
meas tran a2_100_j10_vmin MIN v(v3v3_a2_100_j10) from=30.0m to=530.0m
meas tran a2_100_j10_vend FIND v(v3v3_a2_100_j10) AT=530.0m
meas tran a2_100_j10_irb  FIND i(V_rb_a2_100_j10) AT=200.0m
meas tran a2_100_j275_vmin MIN v(v3v3_a2_100_j275) from=30.0m to=530.0m
meas tran a2_100_j275_vend FIND v(v3v3_a2_100_j275) AT=530.0m
meas tran b_80_j10_vmin MIN v(v3v3_b_80_j10) from=30.0m to=530.0m
meas tran b_80_j10_vend FIND v(v3v3_b_80_j10) AT=530.0m
quit
.endc
.end
""", encoding="utf-8")
    rc_j, log_j, el_j = run_ngspice(joint_cir, timeout=240)
    (WORK / "logs/qa_r1n_joint_m01_m02iq_530ms.log").write_text(log_j, encoding="utf-8")
    out["qa_independent_probes"]["QA_N_HW01_joint_m02_iq_530ms"] = {
        "rc": rc_j, "elapsed_s": el_j, "meas": parse_meas(log_j),
    }
    print("  QA-N-HW01 meas:", out["qa_independent_probes"]["QA_N_HW01_joint_m02_iq_530ms"]["meas"], flush=True)

    # 4) QA-N-HW03: M03 slow droop dangerous release + OPT_EN / SDMODE activation check!
    print("[3/3] Running QA-N-HW03: M03 slow-droop optics/audio activation audit...", flush=True)
    m35_txt = (MASTER_PV / "netlists/m03_5_slow_droop_edge_audit.cir").read_text(encoding="utf-8")
    extra_m35 = """
meas tran d2_10u_opt_max  MAX v(opt_10u)  from=9.9m to=19.5m
meas tran d2_100u_opt_max MAX v(opt_100u) from=9.9m to=19.5m
meas tran d2_100u_sdr_max MAX v(sdr_100u) from=9.9m to=19.5m
meas tran d2_100u_sdl_max MAX v(sdl_100u) from=9.9m to=19.5m
meas tran d2_1m_opt_max   MAX v(opt_1m)   from=9.9m to=19.5m
meas tran d2_1m_sdr_max   MAX v(sdr_1m)   from=9.9m to=19.5m
meas tran d2_5m_opt_max   MAX v(opt_5m)   from=9.9m to=19.5m
meas tran d2_5m_sdr_max   MAX v(sdr_5m)   from=9.9m to=19.5m
quit
"""
    cir_m35_ext = WORK / "netlists/qa_r1n_m03_slow_droop_loads.cir"
    cir_m35_ext.write_text(m35_txt.replace("quit", extra_m35), encoding="utf-8")
    rc_m35, log_m35, el_m35 = run_ngspice(cir_m35_ext)
    out["qa_independent_probes"]["QA_N_HW03_m03_slow_droop_load_activation"] = {
        "rc": rc_m35, "elapsed_s": el_m35, "meas": parse_meas(log_m35),
    }
    print("  QA-N-HW03 meas:", out["qa_independent_probes"]["QA_N_HW03_m03_slow_droop_load_activation"]["meas"], flush=True)

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Q03 DONE! SAVED:", OUT_JSON, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
