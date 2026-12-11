# ZYD HALO — IC01-R1-S-05 (`05_SCM`) First-Principles System Cost-Down Research

- **Task**: `IC01-R1-S-05` (`ZYD-HALO-05-SCM`, `DEC-77..85`, `COST_GATE_V2.0`)
- **New Frozen Cost Gate**: A0 Single-Set Real Cash `<= ¥2,000` Hard Gate; `<= ¥1,500` Optimization Target
- **Branch**: `agent/scm-02` (parent HEAD `906dbbae7da332ec5570cd3961b73044ac44f510`)
- **Exclusive Write Scope**: `sourcing/ic01_r1s/` (zero files modified outside this directory)
- **Fixed Inputs**: Central `b519e93d2c0675047263241965c16aa751276254` (`TASK_PLAN_AND_PROMPTS.md` Blob `72d2f665`, `COST_GATE_V2.0.md` Blob `bda91732`), SCM R1-R `906dbbae`, Master R1-R `c7750726` (`15/15` blobs verified `MATCH=True`, `10` primary PDFs hashed)

## Key Files
- `FIXED_INPUT_INDEX.json`: Complete 15-blob fixed index + 10 hashed primary manufacturer PDFs.
- `scm02_r1s_system_costdown_model.py`: Deterministic first-principles system cost-down model directly anchored to fixed `ROUTE_A_OPTION1_BOM_LEDGER.csv` (`¥3,285.42`).
- `SCM_R1S_S0_PARETO_AND_00_05_CONFLICT_RECONCILIATION.json`: Exact Pareto breakdown + reconciliation of all 4 fixed `00_MASTER R1-R` vs `05_SCM` conflicts.
- `SCM_R1S_S1_SYSTEM_CANDIDATES_AND_IMPACT_MATRIX.json`: All 12 structured levers across 6 pillars with real MPNs, primary datasheets, electrical/ME/thermal/FW/safety impacts, and verification methods.
- `SCM_R1S_S2_COMPATIBILITY_AND_SCENARIOS.json` & `SCM_R1S_S2_AFFECTED_DELTA_LEDGER.csv`: Mutually-exclusive Tier 0 / Tier 1 / Tier 2a / Tier 2b projections (Lab & AXI, conservative/base/optimistic bounds, zero double-counting of `¥71.11` & `¥79.00`).
- `SCM_R1S_RFQ_REGISTER.json` & `IC01_R1S_RFQ_01_TO_05_DISPATCH_PACK.md`: Honest `0/5` RFQ register (`BLOCKED / WAIT_SEND`, `0` private CAD).
- `GATE_AND_DEFECT_MATRIX.json`, `SIGNOFF.json`, `SCM_R1S_EXECUTIVE_REPORT.md`, `VERIFICATION_LOG.json`, `MANIFEST.json`, `SHA256SUMS.txt`.

## Reproducibility
```bash
python sourcing/ic01_r1s/scm02_r1s_system_costdown_model.py
python -m unittest sourcing/ic01_r1s/test_scm02_r1s_verify.py -v
```
