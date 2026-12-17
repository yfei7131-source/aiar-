# ZYD HALO | IC01-R1-V-00 (`00 MASTER`)

- **Task**: Targeted Residual Power Safety Closure, Causal Proof Hardening & Geometry Boundary Fix (`DEC-106`)
- **Governance**: `NOT FROZEN / NOT FOR FAB` | `SNAP-1 BLOCKED` | Formal PCB (`1db37ef3`), BOM, FW & prior R1-U closure UNMODIFIED
- **Branch / Fixed Parent**: `agent/master-r5-r6-r3` / `c556216f2f7717f63d7bc86a091b681c5fa02a6a`
- **Central Contract**: `92b378818bc4a723480d3fed331c60d6405ebfd7` (`Blob 7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1`)
- **Overall Verdict**: `REWORK_SCOPED_V2_AND_REPORT_CLOSED_REAL_P0_S0_DERATE_AND_POGO_BOUNCE_FAILURES_PROVED`

## Key Verified Engineering Outcomes

1. **`V0` — `B170`/`A190` Transient Safety & Derating Boundaries ([V0_DERATE_SAFETY_BOUNDARY.json](V0_DERATE_SAFETY_BOUNDARY.json), `66/66` native `ngspice-42` runs `rc=0`)**:
   - Exact verbatim reproduction of pinned `u1_f08` (`A190`: `v3_min = 3.05039 V @ 32.950 ms`, `+0.39 mV` above `3.05 V`) & `u1_f09` (`B170`: `v3_min = 2.98258 V @ 33.190 ms < 3.00 V`, `I_batt_pk34 = 76.1272 mA`), converged within `<= 0.025 mV` across `20 / 5 / 2 µs`.
   - Exact reconciliation of `75.7576 mA` (ideal shunt formula) vs `76.0154 mA` (closed-loop SPICE `I_shunt` including `R_fb=10M/47k` shift) vs `76.2045 mA` (battery-terminal `I_batt` including `0.1891 mA` CSA+err `I_Q`); real BOM `0..60 °C` worst-case low limit `72.5664 mA` (`-4.54%`) and high limit `79.5996 mA` (`+4.72%`).
   - **Legacy `S0 (4.0 ms)` FAILS**: `B170` fails ESP32-S3 `3.000 V` floor in BOTH Nominal (`2.98258 V` C2 / `2.98292 V` C3) and `WC60C+ESR130` (`2.92277 V`); even `B140`/`B150` fail `<3.00 V` in `WC60C+ESR130` (`2.95633 / 2.94693 V`), and **`A190` ALSO fails `<3.00 V` in `WC60C+ESR130` (`2.99690 V`)**!
   - **Candidate Fast FW Shed `S1 (2.0 ms = 0.5ms ISR + 1.5ms ramp)`**: With ZERO current-limit increase and exact `264.0 µF` bus, BOTH `C2` (primary open-drain `TLV9024RUCR`) and `C3` (secondary push-pull `TLV9034RUCR`) stay `> 3.050 V` with `>= 10.6%` shunt headroom across `B140..B170` (`3.05037..3.05064 V`) and `A160..A190` (`3.06231..3.06256 V`) even at `WC60C+ESR130`, verified over `520 ms` (`5 µs`) with independent energy residual `<= 0.0045 µJ` (`<= 0.00001%`). Physical ESP32-S3 ISR latency remains `NOT_RUN`; `D08-B` remains `UNFROZEN`.

2. **`V1` — Causal Diffs, Single-Variable Controls, Metallic Pogo Bounce & Report Consistency ([V1_CAUSAL_AND_REPORT_EVIDENCE.json](V1_CAUSAL_AND_REPORT_EVIDENCE.json), `22/22` native `ngspice-42` runs `rc=0`)**:
   - **Closes `R1U-GPT-HW-02`**: Programmatic diff of all 11 pinned R1-U `u0_*.cir` netlists reclassifies `SV-3/4B/5/6` as combined interventions + adds 14 true single-variable ablations bound to final `C2` (`200k/68k/150k/220k/2.2k/131+1uF`) completing a `2×2` double dissociation (`t1_19` vs `t1_21` × DC-clamp vs local Pogo cap) plus `C_loc` (`1.0 µF`) vs `R_loc` (`0.22 Ω`) isolation.
   - **Worst-Case `50 mV/us` `600 ns` `0/60 °C` TB6**: `C2` max `-7.4428 mA`, `C3` max `-7.5792 mA` (`< 10.0 mA` in SPICE; low-OD MAX `t_PD` remains `BLOCKED`).
   - **NEW P0 FAILURE DISCOVERED (`R1V-HW-POGO-BOUNCE-BREAK-BACKFEED-01`, linked to hot-plug P0 family)**: Under 4-cycle metallic Pogo contact bounce, Pogo **BREAK** mid-inrush (`t = 308 / 430 µs`) dumps `LR`'s `~500–800 mA` pre-current-limit inrush into isolated `C_loc_l = 1.0 µF` (`~500–800 mV/µs`), driving `LB` reverse backfeed **exceeding `TB6 < 10.0 mA` across `5/5` bounce cases** (`C2`: `-21.50 mA @ 80 ns`, `-59.44..-62.90 mA @ 600 ns`; `C3`: `-38.53 mA @ 600 ns`). Reported honestly without relaxing stimulus!
   - **Closes `R1U-GPT-HW-03`**: Re-verified archived `u1_f01/f02/f03` `.dat.gz` waveforms byte-for-byte, correcting stale `>3.28 V` summary to actual `3.20 V` low-SOC `520 ms` rails: `A100` `3.108040 V`, `B80 C2` `3.110562 V`, `B80 C3` `3.110620 V`, plus 3 bonus stale-prose reconciliations (`R1V-RECON-01..03`).

3. **`V2` — Extreme-Integer `OverflowError` Minimal Fix & Regression ([V2_GEOMETRY_INPUT_REGRESSION.json](V2_GEOMETRY_INPUT_REGRESSION.json), `31/31` PASS)**:
   - **Closes `R1U-GPT-HW-01`**: Reproduces uncaught `OverflowError` on `8/8` extreme-int fields in pinned R1-U (`Blob 571ed3dc`); minimal fix rejects `12/12` overflow / span-overflow / non-finite inputs as structured `INVALID_INPUT` (`is_infeasibility_proof=False`), while passing `9/9` retained invalid-input checks and `10/10` legal probes (including `1e9`/`1e12` legal ints & `C2 B.Cu Z3 3/3`).

## Standalone Verification
Run: `python run_all_ic01_r1v_verify.py`
