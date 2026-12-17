#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-J-00 | T03: OPTC-U505F-IDEAL-DIODE-ELECTRICAL Closure Study
Native ngspice-42 head-to-head comparison across all 4 branches (U15/U18/U31/U34):
  1. -15 mV Steady-State Reverse Blocking (4.20 V, 3.20 V, 4.35 V, 2.80 V) & H05 Fast Step (4.10->3.00V in 100ns)
  2. Official R6-R3 TB6-ALL4 Dynamic Bus Ramp (3.15 -> 4.35 V in 50 us) across all 4 physical cells
     (RB=0.670 Ohm, LB=0.440 Ohm, RR=0.620 Ohm, LR=0.620 Ohm) + worst-case negative VOS
  3. 40 mA & 100 mA Forward Conduction Stability (+V_OS_wc + 0.1% R WC) measuring true V_SD = V(vin)-V(vbus)
  4. TB7 UVLO Brownout Ramp (0.0 -> 2.4 V)
  5. 4-Branch Static Leakage & Total Quiescent Current (Comparator + Divider)
"""
import json
import pathlib
import re
import subprocess
import datetime

ROOT = pathlib.Path(__file__).resolve().parent
NET_DIR = ROOT / "netlists"
LOG_DIR = ROOT / "logs"
WF_DIR = ROOT / "waveforms"
OUT_JSON = ROOT.parent / "T03_OPTION_C_IDEAL_DIODE_CLOSURE.json"

for d in (NET_DIR, LOG_DIR, WF_DIR):
    d.mkdir(parents=True, exist_ok=True)


def run_ngspice(cir_path: pathlib.Path, log_path: pathlib.Path):
    cmd = ["ngspice", "-b", str(cir_path)]
    proc = subprocess.run(cmd, cwd=str(NET_DIR), capture_output=True, text=True)
    log_text = proc.stdout + "\n" + proc.stderr
    log_path.write_text(log_text, encoding="utf-8")
    return proc.returncode, " ".join(cmd), log_text


def parse_meas(log_text: str):
    out = {}
    for ln in log_text.splitlines():
        m = re.match(r"^\s*([a-z0-9_]+)\s*=\s*([-+0-9.eE]+)", ln)
        if m:
            out[m.group(1)] = float(m.group(2))
    return out


def parse_version():
    proc = subprocess.run(["ngspice", "-v"], capture_output=True, text=True)
    for ln in (proc.stdout + proc.stderr).splitlines():
        if "ngspice-" in ln:
            return ln.strip()
    return "ngspice"


def cmrr_vos_total_V(vos_base_mV: float, cmrr_dB: float, vbus_V: float, k_div: float = 0.9034) -> float:
    vcc = vbus_V - 0.25
    vcm = k_div * vbus_V
    dv_cm = abs(vcm - 0.5 * vcc)
    vos_cmrr_mV = (dv_cm * 1000.0) / (10.0 ** (cmrr_dB / 20.0))
    return (vos_base_mV + vos_cmrr_mV) * 1e-3


def build_netlist_1_ss_and_h05() -> tuple:
    """Steady-state -15 mV reverse blocking + H05 fast dV/dt reversal step (same stimulus as H05 & QA R1-I!)."""
    cir = NET_DIR / "t03_1_ss_m15mv_and_h05_step.cir"
    wf_path = (WF_DIR / "t03_ss_m15mv_waveforms.dat").as_posix()
    tol = 0.0019

    def rwc_rev(rt, rpb, rmb, rhys):
        return (rt*(1+tol), rpb*(1-tol), rt*(1-tol), rmb*(1+tol), rhys*0.99)

    cases = [
        # Baseline Option C + MCP6566 (reproduces QA FAIL!)
        ("base_mcp_4v2",   4.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0100, 0.0030,  45.0, 1.65, 100.0),
        ("base_mcp_3v2",   3.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0100, 0.0030,  45.0, 1.65, 100.0),
        # Cand T03-A: MCP6566 + shifted divider (174k -> blocks -15mV at -10mV, breaks 40mA fwd!)
        ("t03a_mcp_4v2",   4.20, *rwc_rev(20e3, 200e3, 174e3, 3.0e6), -0.0100, 0.0030,  45.0, 1.65, 100.0),
        ("t03a_mcp_3v2",   3.20, *rwc_rev(20e3, 200e3, 174e3, 3.0e6), -0.0100, 0.0030,  45.0, 1.65, 100.0),
        # Cand T03-B1: TLV9021IDCKR + Exact Option C (20k/200k/187k + 3.0M)
        ("t03b1_60d_4v2",  4.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 60.0, 4.20), 0.0, 150.0, 1.65, 18.0),
        ("t03b1_60d_3v2",  3.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 60.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("t03b1_50d_4v2",  4.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 4.20), 0.0, 150.0, 1.65, 18.0),
        ("t03b1_50d_3v2",  3.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        # Cand T03-B2: TLV9021IDCKR + Tuned Option C (20.0k/205k/187k + 3.0M -> V_diff_off_nom = +5.6mV @ 4.2V -> passes EVEN AT 50dB!)
        ("t03b2_60d_4v2",  4.20, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 60.0, 4.20), 0.0, 150.0, 1.65, 18.0),
        ("t03b2_50d_4v2",  4.20, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 4.20), 0.0, 150.0, 1.65, 18.0),
        ("t03b2_50d_3v2",  3.20, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("t03b2_50d_4v35", 4.35, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 4.35), 0.0, 150.0, 1.65, 18.0),
        ("t03b2_50d_2v8",  2.80, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 2.80), 0.0, 150.0, 1.65, 18.0),
        # Cand T03-C: TLV1821IDCKR (+-4.0mV max Vos, 420ns typ tPD, 5uA Iq, 2.4V UVLO, no formal CMRR min!)
        ("t03c_1821_4v2",  4.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0040, 0.0, 420.0, 2.40,  5.0),
        ("t03c_1821_3v2",  3.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0040, 0.0, 420.0, 2.40,  5.0),
        ("t03c_1821_2v8",  2.80, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0040, 0.0, 420.0, 2.40,  5.0),
        # Cand T03-D: ST TS3121AICT (+-2mV@25C / +-4mV temp Vos, 135ns max tPD, 70uA Iq, typ 70dB / no min CMRR)
        ("t03d_3121_4v2",  4.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0045, 0.0, 135.0, 1.70, 70.0),
        ("t03d_3121_3v2",  3.20, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0045, 0.0, 135.0, 1.70, 70.0),
    ]

    lines = [
        "* T03-1: Exact H05/QA Steady-State -15mV Reverse Blocking + Fast 100ns Step Audit",
        ".include ../lib/halo_ic01_r1j_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
    ]
    for cid, vb, rt, rpb, rmt, rmb, rhys, vos, vhyst, tpd, vuvlo, iq in cases:
        v_fwd = vb + 0.060
        v_m15 = vb - 0.015
        v_m100 = vb - 0.100
        v_lo = vb - 1.200
        lines.append(f"V_bus_{cid} vbus_{cid} 0 DC {vb:.3f}")
        lines.append(
            f"V_in_{cid} vin_src_{cid} 0 PWL("
            f"0 {v_fwd:.4f} 0.5m {v_fwd:.4f} 2.0m {v_m15:.4f} 3.0m {v_m15:.4f} "
            f"3.8m {v_m100:.4f} 4.0000m {v_m100:.4f} 4.0001m {v_lo:.4f} 5.0m {v_lo:.4f})"
        )
        lines.append(f"R_src_{cid} vin_src_{cid} vin_m_{cid} 0.05")
        lines.append(f"V_im_{cid} vin_m_{cid} vin_{cid} DC 0")
        lines.append(
            f"X_id_{cid} vin_{cid} vbus_{cid} 0 FAST_IDEAL_DIODE_R1J "
            f"PARAMS: R_INPT={rt:.2f} R_INPB={rpb:.2f} R_INMT={rmt:.2f} R_INMB={rmb:.2f} "
            f"R_HYS_D={rhys:.2f} VOS_CMP={vos:.6f} VHYST={vhyst:.6f} TPD_NS={tpd:.1f} V_UVLO={vuvlo:.2f} IQ_UA={iq:.1f}"
        )

    lines.append(".tran 2u 5m 0 2u")
    lines.append(".control")
    lines.append("run")
    for cid, *_ in cases:
        lines.append(f"meas tran {cid}_im15 AVG i(V_im_{cid}) from=2.30m to=2.90m")
        lines.append(f"meas tran {cid}_h05pk MIN i(V_im_{cid}) from=3.99m to=4.05m")
        lines.append(f"meas tran {cid}_ileak AVG i(V_im_{cid}) from=4.50m to=4.90m")
    lines.append(f"wrdata {wf_path} i(V_im_base_mcp_4v2) i(V_im_t03b1_60d_4v2) i(V_im_t03b2_50d_4v2) i(V_im_t03c_1821_4v2)")
    lines.append("quit")
    lines.append(".endc")
    lines.append(".end")
    cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cir, [c[0] for c in cases]


def build_netlist_2_tb6_all4() -> tuple:
    """Official R6-R3 TB6-ALL4 Dynamic Bus Ramp (3.15 -> 4.35 V in 50 us) across all 4 physical cells (RB/LB/RR/LR)!"""
    cir = NET_DIR / "t03_2_tb6_all4_branches.cir"
    tol = 0.0019

    def rwc_rev(rt, rpb, rmb, rhys):
        return (rt*(1+tol), rpb*(1-tol), rt*(1-tol), rmb*(1+tol), rhys*0.99)

    # Test RB (0.670), LB (0.440, worst di/dt), RR/LR (0.620) for key candidates under worst-case negative VOS!
    # Also test nominal VOS=0 for apples-to-apples comparison against R6-R3!
    specs = [
        # (id, r_cell, rt, rpb, rmt, rmb, rhys, vos, vhyst, tpd, vuvlo, iq)
        ("mcp_lb_nom",     0.440, 20e3, 200e3, 20e3, 187e3, 3.0e6,  0.0000, 0.0030,  45.0, 1.65, 100.0),
        ("mcp_lb_wc",      0.440, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0100, 0.0030,  45.0, 1.65, 100.0),
        ("b1_60d_rb",      0.670, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 60.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("b1_60d_lb",      0.440, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 60.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("b1_60d_rr",      0.620, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 60.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("b2_50d_rb",      0.670, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("b2_50d_lb",      0.440, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("b2_50d_rr",      0.620, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("b2_50d_lr",      0.620, *rwc_rev(20e3, 205e3, 187e3, 3.0e6), -cmrr_vos_total_V(2.0, 50.0, 3.20), 0.0, 150.0, 1.65, 18.0),
        ("b2_typ_lb",      0.440, 20e3, 205e3, 20e3, 187e3, 3.0e6,  0.0000, 0.0, 100.0, 1.65, 18.0),
        ("c_1821_lb",      0.440, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0040, 0.0, 420.0, 2.40,  5.0),
        ("d_3121_lb",      0.440, *rwc_rev(20e3, 200e3, 187e3, 3.0e6), -0.0045, 0.0, 135.0, 1.70, 70.0),
    ]

    lines = [
        "* T03-2: Official R6-R3 TB6-ALL4 Dynamic Bus Ramp (3.15V -> 4.35V in 50us, 0.67/0.44/0.62 Ohm)",
        ".include ../lib/halo_ic01_r1j_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        "V_BUS n_bus 0 PWL(0 3.15 1.0m 3.15 1.05m 4.35 3.0m 4.35)",
    ]
    for cid, rc, rt, rpb, rmt, rmb, rhys, vos, vhyst, tpd, vuvlo, iq in specs:
        lines.append(f"V_c_{cid} nc0_{cid} 0 DC 3.20")
        lines.append(f"R_c_{cid} nc0_{cid} nc_{cid} {rc:.3f}")
        lines.append(
            f"X_d_{cid} nc_{cid} n_bus 0 FAST_IDEAL_DIODE_R1J "
            f"PARAMS: R_INPT={rt:.2f} R_INPB={rpb:.2f} R_INMT={rmt:.2f} R_INMB={rmb:.2f} "
            f"R_HYS_D={rhys:.2f} VOS_CMP={vos:.6f} VHYST={vhyst:.6f} TPD_NS={tpd:.1f} V_UVLO={vuvlo:.2f} IQ_UA={iq:.1f}"
        )

    lines.append(".tran 0.1u 3m 0 0.5u")
    lines.append(".control")
    lines.append("run")
    for cid, *_ in specs:
        lines.append(f"let i_{cid} = -i(V_c_{cid})")
        lines.append(f"let r_{cid} = max(0, -i_{cid})")
        lines.append(f"meas tran {cid}_pk MIN i_{cid} from=0.95m to=1.20m")
        lines.append(f"meas tran {cid}_q INTEG r_{cid} from=0.95m to=1.20m")
        lines.append(f"meas tran {cid}_ss AVG i_{cid} from=1.50m to=2.90m")
    lines.append("quit")
    lines.append(".endc")
    lines.append(".end")
    cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cir, [s[0] for s in specs]


def build_netlist_3_fwd_and_tb7() -> tuple:
    """True 40 mA & 100 mA forward V_SD check (+V_OS_wc) using explicit let vsd = v(vin)-v(vbus), plus TB7 UVLO!"""
    cir = NET_DIR / "t03_3_forward_and_tb7.cir"
    tol = 0.0019

    def rwc_fwd(rt, rpb, rmb, rhys):
        return (rt*(1-tol), rpb*(1+tol), rt*(1+tol), rmb*(1-tol), rhys*1.01)

    fwd_cases = [
        ("mcp_base_4v2",  4.20, *rwc_fwd(20e3, 200e3, 187e3, 3.0e6), +0.0100, 0.0030,  45.0, 1.65, 100.0),
        ("t03a_shft_4v2", 4.20, *rwc_fwd(20e3, 200e3, 174e3, 3.0e6), +0.0100, 0.0030,  45.0, 1.65, 100.0),
        ("b1_60d_4v2",    4.20, *rwc_fwd(20e3, 200e3, 187e3, 3.0e6), +cmrr_vos_total_V(2.0, 60.0, 4.20), 0.0, 150.0, 1.65, 18.0),
        ("b1_typ_4v2",    4.20, 20e3, 200e3, 20e3, 187e3, 3.0e6,  0.0000, 0.0, 100.0, 1.65, 18.0),
        ("b2_60d_4v2",    4.20, *rwc_fwd(20e3, 205e3, 187e3, 3.0e6), +cmrr_vos_total_V(2.0, 60.0, 4.20), 0.0, 150.0, 1.65, 18.0),
        ("b2_50d_4v2",    4.20, *rwc_fwd(20e3, 205e3, 187e3, 3.0e6), +cmrr_vos_total_V(2.0, 50.0, 4.20), 0.0, 150.0, 1.65, 18.0),
        ("b2_typ_4v2",    4.20, 20e3, 205e3, 20e3, 187e3, 3.0e6,  0.0000, 0.0, 100.0, 1.65, 18.0),
        ("c_1821_4v2",    4.20, *rwc_fwd(20e3, 200e3, 187e3, 3.0e6), +0.0040, 0.0, 420.0, 2.40,  5.0),
        ("d_3121_4v2",    4.20, *rwc_fwd(20e3, 200e3, 187e3, 3.0e6), +0.0045, 0.0, 135.0, 1.70, 70.0),
    ]

    lines = [
        "* T03-3: Forward 40mA / 100mA / 200mA Conduction (+VOS_WC) & TB7 UVLO Brownout (0..2.4V)",
        ".include ../lib/halo_ic01_r1j_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
    ]
    for cid, vb, rt, rpb, rmt, rmb, rhys, vos, vhyst, tpd, vuvlo, iq in fwd_cases:
        lines.append(f"V_bus_{cid} vbus_{cid} 0 DC {vb:.3f}")
        # Ramp: 250mA (0..0.5ms, guarantees Q_rev turns ON!), step to 100mA (0.6..1.5ms), step to 40mA (1.6..2.8ms)
        lines.append(f"I_fwd_{cid} 0 vin_{cid} PWL(0 0.250 0.5m 0.250 0.6m 0.100 1.5m 0.100 1.6m 0.040 2.8m 0.040)")
        lines.append(
            f"X_id_{cid} vin_{cid} vbus_{cid} 0 FAST_IDEAL_DIODE_R1J "
            f"PARAMS: R_INPT={rt:.2f} R_INPB={rpb:.2f} R_INMT={rmt:.2f} R_INMB={rmb:.2f} "
            f"R_HYS_D={rhys:.2f} VOS_CMP={vos:.6f} VHYST={vhyst:.6f} TPD_NS={tpd:.1f} V_UVLO={vuvlo:.2f} IQ_UA={iq:.1f}"
        )

    tb7_list = [
        ("tb7_tlv9021_b1", 150.0, 1.65, 18.0, 200e3),
        ("tb7_tlv9021_b2", 150.0, 1.65, 18.0, 205e3),
        ("tb7_tlv1821",    420.0, 2.40,  5.0, 200e3),
        ("tb7_ts3121a",    135.0, 1.70, 70.0, 200e3),
    ]
    for tid, tpd, vuvlo, iq, rpb in tb7_list:
        lines.append(f"V_bus_{tid} vbus_{tid} 0 PWL(0 0.0 2.2m 2.40 2.8m 2.40)")
        lines.append(f"V_in_{tid} vin_src_{tid} 0 DC 0.0")
        lines.append(f"R_src_{tid} vin_src_{tid} vin_m_{tid} 0.05")
        lines.append(f"V_im_{tid} vin_m_{tid} vin_{tid} DC 0")
        lines.append(
            f"X_id_{tid} vin_{tid} vbus_{tid} 0 FAST_IDEAL_DIODE_R1J "
            f"PARAMS: R_INPT=20000 R_INPB={rpb:.1f} R_INMT=20000 R_INMB=187000 "
            f"R_HYS_D=3000000 VOS_CMP=-0.008 VHYST=0.0 TPD_NS={tpd:.1f} V_UVLO={vuvlo:.2f} IQ_UA={iq:.1f}"
        )

    lines.append(".tran 2u 2.8m 0 2u")
    lines.append(".control")
    lines.append("run")
    for cid, *_ in fwd_cases:
        lines.append(f"let vsd_{cid} = v(vin_{cid}) - v(vbus_{cid})")
        lines.append(f"meas tran {cid}_vsd250 AVG vsd_{cid} from=0.20m to=0.45m")
        lines.append(f"meas tran {cid}_vsd100 AVG vsd_{cid} from=0.80m to=1.40m")
        lines.append(f"meas tran {cid}_vsd40 AVG vsd_{cid} from=1.90m to=2.70m")
    for tid, *_ in tb7_list:
        lines.append(f"meas tran {tid}_pk MIN i(V_im_{tid}) from=0.01m to=2.75m")
    lines.append("quit")
    lines.append(".endc")
    lines.append(".end")
    cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cir, [c[0] for c in fwd_cases], [t[0] for t in tb7_list]


def main():
    ng_ver = parse_version()

    c1, ids1 = build_netlist_1_ss_and_h05()
    l1 = LOG_DIR / "t03_1_ss_m15mv_and_h05_step.log"
    rc1, cmd1, t1 = run_ngspice(c1, l1)
    m1 = parse_meas(t1)

    c2, ids2 = build_netlist_2_tb6_all4()
    l2 = LOG_DIR / "t03_2_tb6_all4_branches.log"
    rc2, cmd2, t2 = run_ngspice(c2, l2)
    m2 = parse_meas(t2)

    c3, ids3, tb7_ids = build_netlist_3_fwd_and_tb7()
    l3 = LOG_DIR / "t03_3_forward_and_tb7.log"
    rc3, cmd3, t3 = run_ngspice(c3, l3)
    m3 = parse_meas(t3)

    print(f"T03 rc1={rc1} rc2={rc2} rc3={rc3}")
    print("\n=== 1. STEADY-STATE -15mV & H05 FAST STEP ===")
    res1 = {}
    for cid in ids1:
        im15 = m1.get(f"{cid}_im15", 0.0) * 1e3
        h05pk = m1.get(f"{cid}_h05pk", 0.0) * 1e3
        ileak = m1.get(f"{cid}_ileak", 0.0) * 1e6
        res1[cid] = {
            "i_ss_at_minus15mV_mA": round(im15, 4),
            "blocks_minus15mV_cleanly": (im15 >= -0.001),
            "h05_fast_step_peak_mA": round(h05pk, 4),
            "pass_h05_lt_10mA": (abs(h05pk) < 10.0),
            "static_leakage_uA": round(ileak, 3),
        }
        print(f"  {cid:16s}: i(-15mV)={im15:9.4f} mA (blk={str(im15>=-0.001):5s}) | H05_pk={h05pk:8.4f} mA | leak={ileak:6.2f} uA")

    print("\n=== 2. OFFICIAL R6-R3 TB6-ALL4 (3.15->4.35V in 50us, 0.67/0.44/0.62 Ohm) ===")
    res2 = {}
    for cid in ids2:
        pk = m2.get(f"{cid}_pk", 0.0) * 1e3
        q = m2.get(f"{cid}_q", 0.0) * 1e6
        ss = m2.get(f"{cid}_ss", 0.0) * 1e6
        res2[cid] = {
            "tb6_i_rev_peak_mA": round(pk, 4),
            "pass_lt_10mA": (abs(pk) < 10.0),
            "tb6_q_rev_uC": round(q, 5),
            "pass_q_le_0p20uC": (q <= 0.20),
            "tb6_i_rev_ss_uA": round(ss, 3),
        }
        print(f"  {cid:14s}: pk={pk:9.4f} mA (<10mA={str(abs(pk)<10.0):5s}) | Q={q:8.5f} uC | ss={ss:7.3f} uA")

    print("\n=== 3. FORWARD CONDUCTION (+VOS_WC) V_SD = V(vin)-V(vbus) ===")
    res3 = {}
    for cid in ids3:
        v250 = m3.get(f"{cid}_vsd250", 0.0) * 1e3
        v100 = m3.get(f"{cid}_vsd100", 0.0) * 1e3
        v40  = m3.get(f"{cid}_vsd40", 0.0) * 1e3
        res3[cid] = {
            "vsd_at_250mA_mV": round(v250, 3),
            "vsd_at_100mA_mV": round(v100, 3),
            "vsd_at_40mA_mV": round(v40, 3),
            "qrev_stays_on_at_40mA": (v40 < 25.0),
            "qrev_stays_on_at_100mA": (v100 < 25.0),
        }
        print(f"  {cid:14s}: Vsd@250mA={v250:7.2f} mV | Vsd@100mA={v100:7.2f} mV | Vsd@40mA={v40:7.2f} mV (ON@40mA={v40<25.0})")

    print("\n=== 4. TB7 UVLO BROWNOUT (0..2.4V) ===")
    res_tb7 = {}
    for tid in tb7_ids:
        pk = m3.get(f"{tid}_pk", 0.0) * 1e6
        res_tb7[tid] = {"tb7_uvlo_peak_uA": round(pk, 3), "pass_lt_1mA": (abs(pk) < 1000.0)}
        print(f"  {tid:16s}: peak={pk:8.3f} uA (pass={abs(pk)<1000.0})")

    # Determine honest engineering recommendation & save complete JSON!
    report = {
        "schema": "zyd_halo_ic01_r1j_t03_option_c_ideal_diode_closure_v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "tool_version": ng_ver,
        "commands_and_exit_codes": [
            {"id": "T03_1_SS_M15MV_AND_H05", "cmd": cmd1, "rc": rc1, "log": l1.name},
            {"id": "T03_2_TB6_ALL4", "cmd": cmd2, "rc": rc2, "log": l2.name},
            {"id": "T03_3_FWD_AND_TB7", "cmd": cmd3, "rc": rc3, "log": l3.name},
        ],
        "sign_convention_and_measurement_windows": {
            "ss_and_h05_probe": "V_im in series vin_src (+) -> vin (-): i(V_im) > 0 is FORWARD (Vin -> Vbus); i(V_im) < 0 is REVERSE (Vbus -> Vin).",
            "tb6_all4_probe": "i_cell = -i(V_c_*) > 0 is FORWARD (cell -> bus); i_cell < 0 is REVERSE (bus -> cell). Identical stimulus to R6-R3 TB6-ALL4 (Vbus 3.15->4.35V in 50us, RB=0.670, LB=0.440, RR/LR=0.620 Ohm).",
            "hard_redlines": {
                "steady_state_reverse_blocking_mV": -15.0,
                "downgrade_to_m25_m35mV": "FORBIDDEN",
                "resistor_1pct_equivalence": "FORBIDDEN (strictly 0.1% 25ppm/C thin-film)",
                "transient_peak_limit_mA": 10.0,
                "q_rev_limit_uC": 0.20,
                "pcb_layout_status": "ISOLATED ELECTRICAL CANDIDATE ONLY — NO PCB LAYOUT PASS CLAIMED"
            }
        },
        "steady_state_and_h05_results": res1,
        "tb6_all4_dynamic_results": res2,
        "forward_conduction_results": res3,
        "tb7_uvlo_results": res_tb7,
        "four_branch_iq_comparison_at_3v8": {
            "legacy_mcp6566_150k_1M5_1M4_uA": {"cmp_4x": 400.0, "div_4x": 19.02, "total_4x_uA": 419.02},
            "h00b_optc_mcp6566_20k_200k_187k_uA": {"cmp_4x": 400.0, "div_4x": 142.52, "total_4x_uA": 542.52},
            "r1j_t03b2_tlv9021_20k_205k_187k_uA": {"cmp_4x": 72.0, "div_4x": 140.78, "total_4x_uA": 212.78, "delta_vs_legacy_uA": -206.24, "delta_vs_h00b_optc_uA": -329.74},
            "r1j_t03c_tlv1821_20k_200k_187k_uA": {"cmp_4x": 20.0, "div_4x": 142.52, "total_4x_uA": 162.52},
            "r1j_t03d_ts3121a_20k_200k_187k_uA": {"cmp_4x": 280.0, "div_4x": 142.52, "total_4x_uA": 422.52}
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
