# ZYD HALO — IC01-R1-R-05 (`05_SCM`) Incremental Deliverable Directory

- **Task**: `IC01-R1-R-05` (`ZYD-HALO-05-SCM`, `DEC-67..76`)
- **Branch**: `agent/scm-02` (parent HEAD `6d60306845c8e6fa84b16c3ff779da9f82477dc3`)
- **Exclusive Write Scope**: `sourcing/ic01_r1r/` (zero files modified outside this directory)
- **Fixed Inputs**: Central `c0c1923bcfc02fe28463305780243b0fe7e6810a`, SCM R1-Q `6d60306845c8e6fa84b16c3ff779da9f82477dc3`, Master R1-P `13c8d364d962dbe37cff7a5887899bc1a93ff032`, ME R1-Q `b54a45ed21193ff29a3e6ce09d01eac3d0c71288` (`15/15` blobs verified `MATCH=True`)

## Key Files
- `FIXED_INPUT_INDEX.json`: Complete fixed commit, Git Blob SHA-1, SHA-256, and primary manufacturer PDF hash index.
- `scm02_r1r_delta_recompute.py`: Deterministic affected-delta-only BOM & lower-bound engine on top of fixed 380-row R1-Q BOM (`88` common + `7` varying = `116/380`).
- `SCM_R1R_S0_PRIMARY_DATASHEET_AND_COMPONENT_MATRIX.json`: Primary-PDF verified `BAS16LP-7` (`DS30505 Rev.14-2` Pin 1=K / Pin 2=A retraction), `178k/200k 0201 0.1%` thick-film vs thin-film matrix, and `U40/U41/MMBT3904LP/BAT54CT/TLV9002/TLV9022/MCP6566` max XYZ & guarantees.
- `SCM_R1R_S1_AFFECTED_DELTA_BOM.csv` & `SCM_R1R_S1_DELTA_COST_AND_LOWER_BOUND_LEDGER.json`: Affected delta rows, compatible cash lower bound (`¥3,206.42` Lab / `¥3,284.12` AXI), and structural breakdown of why `<= ¥3,000` remains `FAIL`.
- `SCM_R1R_RFQ_STATUS_AND_COMPATIBILITY.json` & `IC01_R1R_RFQ_01_TO_05_DISPATCH_PACK.md`: Honest `0/0/0` RFQ register (`BLOCKED / WAIT_SEND`, `0` private CAD).
- `GATE_AND_DEFECT_MATRIX.json`, `SIGNOFF.json`, `SCM_R1R_EXECUTIVE_REPORT.md`, `VERIFICATION_LOG.json`, `MANIFEST.json`, `SHA256SUMS.txt`.

## Reproducibility
```bash
python sourcing/ic01_r1r/scm02_r1r_delta_recompute.py
python -m unittest sourcing/ic01_r1r/test_scm02_r1r_verify.py -v
```
