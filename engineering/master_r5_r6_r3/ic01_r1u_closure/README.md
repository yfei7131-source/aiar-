# ZYD HALO | IC01-R1-U-00 (`00 MASTER`)

- **Task**: First-Principles Power & Asynchronous Hot-Plug Backfeed Closure + Geometry Validation Hardening (`DEC-97/98/101/102`)
- **Governance**: `NOT FROZEN / NOT FOR FAB` | `SNAP-1 BLOCKED` | Formal PCB (`1db37ef3`), BOM, FW, and prior closures UNMODIFIED
- **Branch / Parent Commit**: `agent/master-r5-r6-r3` / `839bebf435e42b06f6e664fe346bc546d12fed26`
- **Central Contract**: `a62a1efb87ecaac268b343b932905942343bcc3b` (`Blob 5c0325fb04328f09198da222d6428ee64bcf0bd5`)

## Key Results
1. **U0 (`U0_HOTPLUG_ROOT_CAUSE.json`, 11/11 native `ngspice-42` runs `rc=0`)**:
   - Exact `0.000000 mA` reproduction of `t1_19` (`RR=-82.551682 mA`), `t1_20` (`RR=-83.856383 mA`), and `t1_21` (`LB=-35.674989 mA`).
   - 8 single-variable causal proofs establish **two distinct mechanisms** plus one mandatory design law:
     - `R1T-HW-P02C2-ACCLAMP-PRETRIP-01` (`t1_19/t1_20`): `+20 mV` forward trip (`R_FM_B=187k`) pre-trips during startup while legacy `R_cp_f=220k` leaves `Q_p_f` dead in DC (`V_EB=0.56 V < V_BE,on`). Naive DC coupling with `187k` causes forward chatter (`SV-3`).
     - `R1U-HW-POGO-RLC-RING-01` (`t1_21`): Clean DC clamp alone fails to fix `LB` (`-37.138 mA`, `SV-5`); `0.5 ns` KCL (`SV-7`) proves `Q_REV` is 100% OFF (`max V_SG=+0.00591 V`) while `-493 V/us` 50 ns Pogo snap excites passive `L_trace/C_oss` ~110 MHz RLC ringback. Reallocating `1.0 uF (+0.22 ohm)` per side from `132 uF` bus (`131+1=132 uF/side = 264.0 uF` exact total) crushes `LB` to `-0.483 mA` (`SV-6`).
2. **U1 (`U1_POWER_CANDIDATE_NECESSARY_GATES.json`, 35/35 native `ngspice-42` runs `rc=0`)**:
   - 2 additional external-FET ideal-diode controllers audited from primary PDFs (`TI LM74700-Q1 SNOSD17G` 3.9V POR fails 1S Li-Ion; `ADI LTC4412 4412fb` 22 us MAX fails TB6 at `-1720.2 mA`) -> 10/10 commercial ideal-diode ICs `FAIL_ELIMINATED_STOP_LAYOUT`.
   - 3 controlled viable DC-coupled candidates (`U1-C1` `TLV9022DSGR`, primary **`U1-C2` `TI TLV9024RUCR` `2.10x2.10x0.40 mm MAX` X2QFN-14**, and push-pull `U1-C3` `TI TLV9034RUCR` `0.40 mm`) using matched existing-BOM `R_FM_B=200k` (deletes `187k` SKU!), `R_cp_f=68k/R_ebp_f=150k/R_pu_f=220k/R_srv_g=2.2k`, and `131+1 uF` (`264.0 uF` exact) pass **4/4 parallel `400 mW`**, **60C WC zero chatter**, **`4.48 mV < 15 mV` WC DC rev block**, **`24/50 mV/us` TB6 `-1.39..-7.47 mA` up to `600 ns`**, **ALL hot-plugs & `RR=0V` short `-0.49..-2.05 mA`**, **`520 ms` `A100/B80` independent energy closure `0.0001%`**, and **`DET_L 215 mW`**, while retaining all historical failures and `BLOCKED`/`NOT_RUN` gates.
3. **U2 (`U2_GEOMETRY_AND_JOINT_MATRIX.json` + FreeCAD `1.1.3` / OCC `7.9.3`)**:
   - Reproduces and closes `R1T-GPT-HW-01` (non-numeric obstacle/scalar crash) and `R1T-GPT-HW-02` (duplicate entity refdes accepted) with structured `INVALID_INPUT` + `error_code`.
   - Retains Big-M, empty-items, and 9 historical probes; audits PCB1 spatial fit ONLY for electrically viable `U1` candidates (no LM66200 2-cap re-comparison).
   - `U1-C2` `TLV9024RUCR` (`0.40 mm MAX`) moves `U_CMP_R` out of `B.Cu Z2` into `B.Cu Z3` (`<=0.75 mm`), verified collision-free (`0.0 mm3`, `+0.05 mm` obs, `+0.35 mm` below `TAIL_FPC`) in native FreeCAD `1.1.3`!

## Standalone Verification
Run: `python run_all_ic01_r1u_verify.py`
