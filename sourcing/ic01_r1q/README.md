# ZYD HALO — IC01-R1-Q-05 (`05_SCM`) Incremental Deliverable Directory

- **Task**: `IC01-R1-Q-05` (`ZYD-HALO-05-SCM`, `DEC-59..66`)
- **Branch**: `agent/scm-02` (parent HEAD `58846bb53439c8dd1ff2e5da5ebc911df644abe1`)
- **Exclusive Write Scope**: `sourcing/ic01_r1q/` (zero files modified outside this directory)
- **Fixed Inputs**: Central `9fc56230c88d98f1362ff4b31528d1cef7e6cdcf`, Master R1-P `13c8d364d962dbe37cff7a5887899bc1a93ff032`, Prompt-QA `98622a5ba2def0882f2a435cea3d8b994c524ea1`, Prior R1-P SCM `58846bb53439c8dd1ff2e5da5ebc911df644abe1`

## Key Files
- `FIXED_INPUT_INDEX.json`: Complete fixed commit, Git Blob SHA-1, and SHA-256 index (`9/9` blobs verified `MATCH=True`).
- `scm02_r1q_recompute.py`: Deterministic 4-group (`Route A/B × Option 1/2`) 95-line BOM & A0 cash cost recomputation engine.
- `ROUTE_A_OPTION1_BOM_LEDGER.csv`, `ROUTE_A_OPTION2_BOM_LEDGER.csv`, `ROUTE_B_OPTION1_BOM_LEDGER.csv`, `ROUTE_B_OPTION2_BOM_LEDGER.csv`: Complete 95-line same-version BOM ledgers.
- `SCM_R1Q_4GROUP_CASH_COST_LEDGER.json`: Full Base / Opt / Sunk / Non-exec RFQ Ref / QTY=5 (Lab & AXI) 4-bucket ledgers and anti-double-counting proof (`-¥71.11` old R1-L levers 100% excluded).
- `SCM_R1Q_QS2_MPN_DATASHEET_AND_QUOTE_EVIDENCE.json`: Live `2026-12-09` manufacturer datasheet, exact MPN, pinout, low-OD/POR guarantee, and quote audit (including `R1Q-SCM-RES-0201-01`, `R1Q-SCM-PIN-BAS16-01`, and `R1Q-SCM-STOCK-3904LP-01`).
- `SCM_R1Q_QS3_RFQ_AND_COMPATIBILITY_MATRIX.json` & `IC01_R1Q_RFQ_01_TO_05_DISPATCH_PACK.md`: Honest `0/0/0` RFQ register (`BLOCKED / WAIT_SEND`), redacted inquiry pack (`0` private CAD), and cost-down compatibility matrix.
- `GATE_AND_DEFECT_MATRIX.json`, `SIGNOFF.json`, `SCM_R1Q_EXECUTIVE_REPORT.md`, `VERIFICATION_LOG.json`, `MANIFEST.json`, `SHA256SUMS.txt`.

## Reproducibility
```bash
python sourcing/ic01_r1q/scm02_r1q_recompute.py
python -m unittest sourcing/ic01_r1q/test_scm02_r1q_verify.py -v
```
