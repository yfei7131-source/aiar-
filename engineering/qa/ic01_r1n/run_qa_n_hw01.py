#!/usr/bin/env python3
from __future__ import annotations
import json, pathlib, re, subprocess, time

WORK = pathlib.Path("/tmp/qa_r1n_spice")
OUT_JSON = pathlib.Path("/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_n_verify/q03_power_ngspice_results.json")

m14 = (WORK / "netlists/m01_4_candidates_1v8_buck_500ms.cir").read_text(encoding="utf-8")
m13 = (WORK / "netlists/m01_3_baseline_lp5907_500ms_sweep.cir").read_text(encoding="utf-8")

def ex(txt: str, tag: str) -> str:
    out, on = [], False
    for ln in txt.splitlines():
        if ln.startswith(f"* Scenario {tag} "):
            on = True
            out.append(ln)
            continue
        if on:
            if ln.startswith("* Scenario ") or ln.startswith(".tran ") or ln.startswith(".control"):
                break
            out.append(ln)
    return "\n".join(out)

s_a2 = ex(m14, "a2_100").replace("0.5000", "0.5300")
s_b80 = ex(m13, "b80").replace("0.5000", "0.5300")
s2 = s_a2.replace("a2_100", "a2_100_j10") + "\nB_m02iq_j10 vbus_a2_100_j10 0 I={0.0102 / max(1.8, V(vbus_a2_100_j10))}"
s3 = s_a2.replace("a2_100", "a2_100_j275") + "\nI_m02iq_j275 vbus_a2_100_j275 0 DC 0.00275"
s4 = s_b80.replace("b80", "b80_j10") + "\nB_m02iq_b80 vbus_b80_j10 0 I={0.0102 / max(1.8, V(vbus_b80_j10))}"

cir = WORK / "netlists/qa_r1n_joint_m01_m02iq_530ms.cir"
cir.write_text(f"""* QA-N-HW01 Joint M01+M02-B2 Iq True 500ms Dwell (30..530ms)
.include ../lib/halo_ic01_r1m_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_M1 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
.model SW_EX_M0 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
{s_a2}
{s2}
{s3}
{s_b80}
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
meas tran b80_530_vmin MIN v(v3v3_b80) from=30.0m to=530.0m
meas tran b80_530_vend FIND v(v3v3_b80) AT=530.0m
meas tran b80_j10_vmin MIN v(v3v3_b80_j10) from=30.0m to=530.0m
meas tran b80_j10_vend FIND v(v3v3_b80_j10) AT=530.0m
quit
.endc
.end
""", encoding="utf-8")

t0 = time.time()
r = subprocess.run(["ngspice", "-b", cir.name], cwd=cir.parent, capture_output=True, text=True, timeout=300)
log = r.stdout + "\n" + r.stderr
(WORK / "logs/qa_r1n_joint_m01_m02iq_530ms.log").write_text(log, encoding="utf-8")
meas = {m.group(1): float(m.group(2)) for m in re.finditer(r"^([a-zA-Z0-9_]+)\s*=\s*([+-]?[0-9]+\.?[0-9]*(?:[eE][+-]?[0-9]+)?)", log, re.M)}
res = {"rc": r.returncode, "elapsed_s": round(time.time() - t0, 2), "meas": meas}
print("QA-N-HW01 RESULT:", json.dumps(res, indent=2), flush=True)
d = json.loads(OUT_JSON.read_text(encoding="utf-8"))
d["qa_independent_probes"]["QA_N_HW01_joint_m02_iq_530ms"] = res
OUT_JSON.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("UPDATED:", OUT_JSON, flush=True)
