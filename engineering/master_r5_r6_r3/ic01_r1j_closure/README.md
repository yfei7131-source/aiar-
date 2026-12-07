# ZYD HALO | IC01-R1-J-00 MASTER Isolated Electrical Candidate

- **Window**: `ZYD-HALO-00-MASTER`
- **Status**: `NOT FROZEN / NOT FOR FAB`
- **Branch**: `agent/master-r5-r6-r3` (PR `#14` stays `OPEN`)
- **Starting HEAD**: `cd3015648d24e9dcad156cdf813907c7d0162c7d`
- **Write Scope**: Strictly isolated to `engineering/master_r5_r6_r3/ic01_r1j_closure/`. All existing `H00-A`, `H00-B`, formal PCBs, schematics, DRU, BOM, and `contracts/HARDWARE_INTERFACE.json` are 100% unmodified.

## Deliverables
- `PREFLIGHT_CHECK.json`: Pinned R1-I input commit index, SHA-256 hashes, tool versions, and read-only boundary checks.
- `T01_COUNTEREXAMPLE_REPRO_RESULTS.json`: Native `ngspice-42` faithful reproduction of QA `D1–D7` REF dynamic failures, Option C `MCP6566 V_OS = -10 mV` (`4.2 V / 3.2 V`) reverse conduction, and `10p` vs `100n` surrogate audit.
- `T02_REF_DYNAMIC_AND_CMRR_CLOSURE.json`: Native `ngspice-42` comparison of Candidate T02-A (rejected) vs Candidate T02-B (Dual-layer `100 ns` fixed-ref `U19 Ch2` + `U39 TI TPS3808G25DRVR`), clearing `D1–D7` + `H03` with `0.0000 ms` dangerous release and keeping `R1F-HW-CMRR-01` honestly `BLOCKED` pending `3.08 V` EVT bench characterization.
- `T03_OPTION_C_IDEAL_DIODE_CLOSURE.json`: Native `ngspice-42` comparison across `U15/U18/U31/U34` (`MCP6566`, shifted divider, `TI TLV9021IDCKR`, `TI TLV1821IDCKR`, `ST TS3121AICT`), selecting Candidate T03-B2 (`TI TLV9021IDCKR` + `20.0k / 205k / 187k` `0402 0.1%` + `3.0M`) with explicit Ohm's-law `TB6-ALL4` active-ON `-V_OS_wc` peak & `40 mA` `+V_OS_wc` `V_SD` boundary disclosure.
- `T04_REGRESSION_AND_IMPACT_REPORT.json`: Real T02-B (zero `10p` surrogates) affected regressions (`F03` 2-cell `DET_L`/`DET_R`, `5.738 µs` mechanical vs electrical latency decomposition, `1c 100 mW PASS / 120 mW FAIL`, strictly separated `M09` historical `2.330011 V` vs `H04` new model `0.361824 V`), candidate schematic/interface/BOM diffs, cross-window (`04_ME / 05_SCM / 02_FW`) impacts, and residual risks.
- `SIGNOFF.json`: Isolated electrical candidate signoff (non-self-signing; 38 formal gates untouched; `T02 OPEN`; `D08-B UNAPPROVED`; `SNAP-1 BLOCKED`).
- `power_validation/`: Self-contained portable SPICE libraries (`lib/`), netlists (`netlists/`), logs (`logs/`), native waveforms (`waveforms/`), and executable Python verification runners (`run_t01..t04*.py`).
