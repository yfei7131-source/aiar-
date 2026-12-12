# ZYD HALO | IC01-R1-W-00 (00 MASTER) — Pogo Bounce Root Cause, Power Safety & Complexity Closure

- **Governance**: `NOT FROZEN / NOT FOR FAB` — Isolated Research & Verification Increment Only (`DEC-113` / `DEC-117`)
- **Central Contract**: `0e3c6e628da93e82109eae2054c9afbe6f922dbd:research/INT-02/CR01-R5-R6-R3/IC01-R1-W/TASK_PLAN_AND_PROMPTS.md` (Blob `bd8c428eaa2cb41e028ec50f9ee93523f45fb342`)
- **Engineering Parent**: `e118f40b874073976aa384b2448e64057e8580e0` on branch `agent/master-r5-r6-r3` (PR `#14` stays OPEN)
- **Native Runs**: `15` (`W0`) + `49` (`W1`) = **`64` native `ngspice-42` simulations (`100% rc=0`, `0` aborted)** + **`W2` deterministic verifier & consistency regression (`PASS`)**

## Key Results Summary
1. **`W0` (`W0_BOUNCE_ROOT_CAUSE.json`)**: Reproduced R1-V Pogo bounce failures verbatim (`C2` `-21.50 mA @ 80 ns`, `-62.90 mA @ 600 ns 0 °C WC`, `C3` `-38.53 mA @ 600 ns 60 °C WC`) and double-dissociated two distinct root-cause mechanisms:
   - **Mechanism A (`308.019 us`)**: `R_loc = 0.22 ohm` ohmic step (`I_LR * 0.22 ohm ≈ +152 mV` in `<1 ns`) driving `-21.50 mA` `NTS4101P` `C_OSS` displacement current while `LB` `Q_REV` is already OFF -> collapses to **`-2.9956 mA`** by deleting `R_loc` to native `0.015 ohm` MLCC ESR!
   - **Mechanism B (`430.72 us`)**: Mid-inrush `LR` (`409.5 mA` during legacy `221 us` CL lag) ramping `1.0 uF` `C_loc` past `V_LB = 3.80 V` during `600 ns` `t_PD` while `LB` `Q_REV` conducts forward -> drives `-62.90 mA` channel backfeed!
2. **`W1` (`W1_POWER_SAFETY_AND_COMPLEXITY_MATRIX.json`)**:
   - **Screened OUT**: `W1-BASE-C2` (`-62.90 mA`, `0.40 mm` DFM FAIL), `W1-BASE-C3` (`-38.53 mA`, `0.40 mm` DFM FAIL), `W1-K1-FASTCL-RUC` (passes bounce `-1.9604 mA`, fails `0.40 mm` TH DFM & PCB1 space), `W1-K3-1STG-OD` & `W1-K4-1STG-PP` (delete Stage-1 servo -> FAIL `TB6 < 10.0 mA` at WC `+2.0 mV` `V_OS`: `-10.50/-10.41 mA` bounce & `-12.90 mA` DC reverse; mathematical window impossibility `7.46 mV > 6.58 mV` proven!), plus retained stopped direct ICs (`LM66200` + 7 peers + `LM74700-Q1` + `LTC4412`).
   - **Finite Feasible Set (Model-Scoped, Pending 04 ME / 05 SCM / Datasheet MAX / Physical EVM)**:
     - **`W1-K2-OD` (Priority, `363 FPs`, `0` `0.40 mm` ICs, `20` `0402`s)**: `TLV9022DSGR` + `TLV9002IDSGR` (`0.50 mm` WSON-8), shared `vout` divider (`-12 FPs`), `1% 0201` `R_sm`, deletes `2x R_loc 0.22 ohm`, reallocates `4.7 uF` effective `C_loc` inside exact `264.0 uF` bus (`127.3+4.7 uF/side`), value-only fast RC CL (`4.7k/470p`) -> 600 ns `0 °C` WC bounce **`-2.0332 mA`** (`-7.2651 mA` even at `2.2 uF` DC-bias + `10 nH`!), `0.00 mA` DC reverse, zero chatter `6.25..250 mA`, `520 ms` energy error `<0.001%`.
     - **`W1-K2-PP` (Secondary, `359 FPs`, `0` `0.40 mm` ICs, `20` `0402`s)**: Push-pull `TLV9032DSGR` (`-4x R_pu_f`, retains `SNOSDA3H` Sec 6.4.3 ESD diode caveat).
   - **Dual-Small Safety Without Unproven FW Latency**: Retained `B170/A190 S0 (4.0 ms)` FAILs (`2.80203 V` / `2.87400 V`); verified `S_HW_COORD` (`HW_SHED_N`-gated `3V3` aux peripheral load-switch, `0` fast-FW dependency!) keeps `B170` at **`3.07432 V`** and `A190` at **`3.08303 V`** under `WC_LOW_LIM_60C_ESR130` (`520 ms` energy residual `<0.5%`).
3. **`W2` (`W2_AFFECTED_REGRESSION.json`)**: `R1U-GPT-HW-01` (`12/12`), `R1U-GPT-HW-02` (`10/10`), and `R1U-GPT-HW-03` (`100%` log/waveform bound, `0` stale prose, all failures retained).

## Standalone Verification
```bash
python run_all_ic01_r1w_verify.py
```
