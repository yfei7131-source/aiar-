# HALO-INT02-JOINT-10 Engineering Handoff

- **Task**: `HALO-INT02-JOINT-10` | `00 MASTER` single window | `DEC-261～269`
- **Branch**: `agent/master-r5-r6-r3` | **Parent `P`**: `346f5820bedd0898a1c6f5fecb73bf934fb37f1c` | **Central `Z`**: `83bff7bb17523ef295e87185f3effdb6f42cf27f`
- **Status**: `FAIL / REWORK_SCOPED` | `PENDING_CENTRAL` | `NOT FROZEN / NOT FOR FAB`
- **Standing Governance (Unchanged)**: `WBS 38/100`, formal `2/11 (18.18%)`, `0/7` root causes closed, `38 gates: 6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`, `SNAP-1 BLOCKED`, `route_authorized=NO` for all 234 nets, `RFQ WAIT_SEND (0/5)`.

## 1. Core Engineering Outcomes (T01–T06)

1. **T0 & JOINT-09 Readback (`ce10/T0.json`, `ce10/J09_READBACK.json`)**:
   - All 16 pinned commits/trees/Blobs verified byte-exact. Native tools verified: KiCad `10.0.8` (exact Central match), `ngspice-42`, FreeCAD `1.1.3` / OCC `7.9.3`, Python `3.11.5` / NumPy.
   - Read-only full-byte remote SHA-256 readback of both `JOINT-09` ZIPs succeeded: **`REMOTE_VERIFIED`**.

2. **T01 Power / Offload / Scheduling (`ce10/t01_services.csv`, `t01_offload_comparison.csv`, `t01_contradictions.csv`, `t01_timing.svg`)**:
   - Exact `ce9` `F` baseline reproduced (`78.56 mW` mid 4-slot bound; `A0:G01/G03/G10 = 68.24 mW (+10.32 mW)`; `G02/G08/G11 = -238.46 / -419.04 / -125.53 mW`).
   - Mature offload + Wi-Fi 6 TWT (`F_OFF` / `F_SCHED`, `nRF7002` + `OV2640` JPEG + verified `0.8 mW` `SiT8021` clock):
     - `A0:G01/G03/G10` improve to `66.38 mW (+12.18 mW)`, remaining `CONDITIONAL` (`G10` Classic HFP blocked, `G03` no display in A0, unmeasured bench profile).
     - `A0:G02` (1 fps snapshot) drops to `43.72 mW (+34.84 mW)` mean **only** under `150 ms` sensor duty-cycling, **but fails the `220 µF` burst buffer (`29,551 µF` required -> `PEAK_BUFFER_FAIL`)**.
     - `A0:G08` (`275.57 mW`) and binocular `AR` high-rate modes (`>271 mW`) remain physically contradicted even against the **`171 mW` full-charge ideal ceiling**.

3. **T02 TB6 Provenance & `ngspice-42` Candidate `F3` (`ce10/t02_hf.csv`, `t02_lf.csv`, `t02_probe_trace.csv`, `ce10/lab/*.xz`)**:
   - Standing TB6 per-branch bidirectional absolute peak `< 10.0 mA` unchanged (`DEC-264`); historical probe BW/sign provenance remains `UNKNOWN`.
   - Exact `ce9` counterexamples reproduced (`15.74011 / 10.00670 / 13.28292 mA`, `FAIL`).
   - **Candidate `F3`** (physical cell-terminal damped micro-inductor `47 µH || 1.8 kΩ`, `DCR = 2.0 Ω`, realistic `C_wnd = 2 pF` on both `pos` & `neg` leads) reduces all three counterexamples below `10.0 mA` in halved-step (`1.0 / 0.5 ns`, `dStep <= 0.00055 mA`) reduced-order SPICE: `F3_return = 8.28316 mA`, `F3_bothcaps = 8.88826 mA`, `F3_common = 9.96026 mA` (razor-thin `+0.03974 mA` margin!).
   - Retained failures/negative controls: `F3_choke_short = 10.90743 mA (FAIL)`, truncated run (`TRUNCATED_REJECT`), and LF `both / cold / veto / dual / G08` (`REJECT`).

4. **T03 Componentization of 44 `X` Blocks (`ce10/iso/Mobile10.kicad_sch`, `t03_44_blocks_map.csv`, `t03_fault_matrix.csv`)**:
   - All `44` original `X` IDs mapped in exact `Mobile09` order.
   - **`24/44` genuinely `DEVICE_CLOSED`** (`X40..43`, `X50..53`, `X60..71`, `X80..83`) with real vendor MPNs, packages, datasheet rev/page, decoupling/bias, and fail-safe states (`179` parts, `744` connected pins, KiCad `10.0.8` netlist exact match, `0` non-boundary ERC errors, `0` GPIO26–32 PSRAM conflicts, `0/128` single-fault unsafe permission states).
   - **`20/44` honestly `RETAINED_X`** (`X1..12` bidirectional guards, `X20..23` isolated harvesters, `X30..33` isolated chargers) due to unclosed silicon/isolation proof.

5. **T04 `erc25` + `parity159` Audit (`ce10/t04_erc25.csv`, `t04_parity159.csv`, `t04_ecn.csv`, `t04_delta_summary.json`)**:
   - Three baseline `.kicad_pcb` files verified byte-exact unchanged vs `P`. Live KiCad `10.0.8` matches Central baseline exactly: DRC `32/18/3`, Unconnected `441/311/60`, ERC `11/11/3 (25)`, Parity `88/56/15 (159)`.
   - All 4 KiCad `10.0.8` negative controls passed (`NC1` wrong pin, `NC2` lost driver, `NC3` cross-net short, `NC4` counterexample proving removing SCH `no_connect` worsens ERC `3 -> 9` with `0` parity gain).
   - **ERC**: `eliminated=0, retained=25, added=0, net=0` -> **`未改善 (NOT_IMPROVED)`**.
   - **Schematic parity**: `eliminated=0, retained=159, added=0, net=0` -> **`未改善 (NOT_IMPROVED)`**.
   - Zero cosmetic redraw credit; escalated to **`ARCHITECTURE_REVIEW`** with formal ECNs `ECN-T04-01..04`.

6. **T05 Dual-Mic DFM & 3D CAD (`ce10/t05_port_tolerance.csv`, `t05_cad_clearances.csv`, `ce10/iso/Mic10.pretty/`, `MicSection10.FCStd`)**:
   - Without tightening unverified vendor tolerances, `M0 (DMM-4026)`, `M1 (ICS-43434)`, `M2 (SPW0690 F.Cu + Z-boot)`, and `M3 (SPH0644 F.Cu top-port)` all fail either worst-case DFM, extreme `0.12 mm` solder `APG_R` margin (`0.000 mm`), or solid `APG` acoustic blockage.
   - **Candidate `M4`** (`Knowles SPH0644HM4H-1` top-port PDM on `B.Cu` ear-facing side, Right shifted to `Y=-45.5` clearing `REF_TAIL_FPC_10P_R`) passes BOTH PCB DFM (`0` PCB hole, `AR_125=0.990 / AR_100=1.238 >> 0.66`, `mask_web=+0.570 mm`) AND 3D CAD (`+1.74 mm` Right / `+1.59 mm` Left even at extreme `1.07 mm` stack, `0.000 mm³` collisions). Requires authorized PCB layout ECN (`B.Cu` passive shift) & ME/ID `Inner_Cover` port approval.

7. **T06 234-Net Admission & Governance (`ce10/t06_admission234.csv`, `t06_controls.json`, `acceptance.csv`, `efficiency_core11.json`)**:
   - All `234` nets (`A0 / B6 / C228`) remain `nominate=NO`, `route_authorized=NO`.
   - All `3/3` rejection controls (`CTRL_WRONG_UUID`, `CTRL_STALE_HASH`, `CTRL_COPPER_DELTA`) verified `REJECT`.

## 2. Minimal Owner Rulings Needed Before Next Round
1. **T04 Architecture Review**: Authorize a controlled PCB revision for `ECN-T04-01..03` (sync `74 EXPLICIT_NC`, `75 FIELD_RETAIN`, `10 MIC_HOLE_HOLD`) and approve a hierarchical multi-board power-boundary ERC policy (`ECN-T04-04`) without fake `PWR_FLAG`.
2. **T05 Acoustic Architecture**: Decide whether to approve `ECN-POS-01` (`M4`: `B.Cu` ear-facing top-port PDM `SPH0644HM4H-1` + `Inner_Cover` micro-port) vs modifying `APG_R`/shell.
3. **T01 / T02 Power Envelope**: Rule on the `G02/G08/G11` & AR-display energy contradiction under `4 × <10 mA` (minimum service policy, burst storage, or cell SOA re-qualification) and TB6 physical probe bandwidth/origin.

## 3. Reproduction
```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
& 'C:\Users\Admin（无密码）\AppData\Local\Programs\KiCad\10.0\bin\python.exe' ce10/verify10.py
```
