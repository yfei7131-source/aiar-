# ZYD HALO｜HALO-SAFETY-ICD-01 (`IC01-CONV-04`｜`DEC-179～184`)

- **Role / Branch**: `00-MASTER` (`agent/master-r5-r6-r3`)
- **Fixed Engineering Parent**: `d25f68e908f91cd8f4fb0341f8173818b3308e68` (Tree `52b009d891ec61361869aa373c344b096f89dd7a`)
- **Fixed Central Contract**: `55e66a4253df7245d55d566307645763c348bf6b` (`SAFETY_ICD_01_CONTRACT_AND_PROMPT_QA.md`, Blob `0c12dd69c5bbf983bac61202de6d4f30058c0f82`)
- **Fixed 05 SCM Read-Only**: `6413ffaf2c5bbd38785ba6894979b796e631a1f4`
- **External Read-Only Reference**: `pyl312/pcb-knowledge-agent@520aa88857800a600cb3229bfc8223d1f6255095` (MIT License; static review ONLY — zero scripts executed, zero HALO data uploaded)

## Deliverables
- `SAFETY_CONTRACT_DRAFT.json` — Separated `SC-01..SC-04` safety contract draft (`DRAFT_WAIT_APPROVAL`; standing `TB6 < 10 mA` & `16/16` Z1 FAIL unchanged).
- `VENDOR_EVIDENCE.json` — Primary-source battery/charger/protector/NTC evidence audit (`LP400718`, `GRP220535`, `GRP220550`, `BQ25170 SLUSDJ8A §7.3.1.1 <50 mA RC` gap, `BQ29700/29703+CSD85301Q2` coordination) + minimal `RFQ-01/02/03` delta drafts (`NOT_SENT`).
- `SYSTEM_ICD.json` — Bilateral Pogo 4-hop audit (live KiCad `1x8 0.70 mm` flex pad vs `RFQ-03 2x4 1.27 mm`), 4-slot charging, brow FPC / camera / privacy interlock, and rank-2 2-side observability proof.
- `EDA_KNOWLEDGE_REVIEW.json` — Static `PCB-K Agent` review (30 unreviewed rules, anti-Top-K mandatory-safety loading, 5 JLCPCB CLI distinctions, real-artifact A/B protocol, `NOT_RUN`).
- `candidate_validators.py` & `scripts/test_safety_icd_01_candidates.py` — Independent research candidate validators & `18/18` positive/negative tests for `CONV03-GPT-01/02/03` and synthetic anti-Top-K guard.
- `run_all_safety_icd_01_verify.py` — Unpack-safe verifier implementing `CONV03-GPT-01`:
  - Read-only archive check (zero writes): `python run_all_safety_icd_01_verify.py --mode readonly`
  - Output-isolated live revalidation (writes strictly outside archive): `python run_all_safety_icd_01_verify.py --mode revalidate --out-dir <external_dir>`
- `SOURCE_INDEX.json`, `NEXT_ACTIONS.json`, `COMMANDS_AND_EVIDENCE.json`, `VALIDATION_RESULTS.json`, `SIGNOFF.json`, `MANIFEST.json`, `SHA256SUMS.txt`.

## Standing Governance Unchanged
`WBS 38/100` | `Formal 2/11 (18.18%)` | `38 Gates 6/29/1/1/1` | `TB6 < 10 mA` unchanged | `M09 FAIL` / `T02 OPEN` / `D08-B unfrozen` | `OD367/PP363` sole active candidates | `S0..S5 PLAN_ONLY` | `SNAP-1 BLOCKED` | `NOT FROZEN / NOT FOR FAB`.
