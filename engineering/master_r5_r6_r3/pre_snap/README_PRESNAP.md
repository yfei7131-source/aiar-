# ZYD HALO｜`PRE-SNAP` Read-Only Adjudicated Baseline (`NOT FOR FAB`)

> **Governance**: `NOT FROZEN / NOT FOR FAB`  
> **Owner**: Window `00_MASTER` (2026-12-04)  
> **Source Anchor**: R2 Engineering Anchor `366076e02ee057fcca0ee8e22cde7943366c8b95` (`executed_inputs` inside `ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`, SHA256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`)  
> **Full Forensic Proof**: [`../a0_truth_table/TRUTH_TABLE_A0.md`](../a0_truth_table/TRUTH_TABLE_A0.md) & [`../a0_truth_table/TRUTH_TABLE_A0.json`](../a0_truth_table/TRUTH_TABLE_A0.json)

## Contents (Read-Only Adjudicated Baseline)

- `kicad_project/PCB1_Right_Main_r6r2.kicad_pcb` (`334,824 B`, SHA256 `d43736d9ff2bad83aaf9f0cc6752a71034b24b0e34e8343166157f72e3761c4f`) — `97` FPs, `1212` tracks, `127` vias; native KiCad 9.0.9 DRC (with `../footprints/`) = `0 err / 0 short / 61 warn / 116 unconn`.
- `kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb` (`287,430 B`, SHA256 `7bb422ea4486f95d49a723538a9045a94cf5467367320c78e1edecb0ff203aa8`) — **Authoritative `PCB2-A`** (`executed_inputs`, `86` FPs, `1076` tracks, `113` vias; `0 err / 0 short / 59 warn / 72 unconn`). Rejected `PCB2-B` (`289,760 B`) because it wiped 3 routed nets to 0 tracks (`G_DSG_LB`, `I2S_DOUT`, `SPK_L_N`) and degraded 17 more nets.
- `kicad_project/PCB3_Right_Tail_USBC_r6r2.kicad_pcb` (`41,584 B`, SHA256 `56a8e51d41bef5b1f64631be69e57af0aeb8bd9633d1b50d87c36e51f324402a`) — `7` FPs, `168` tracks, `27` vias; `0 err / 0 short / 4 warn / 0 unconn`.
- Matching `.kicad_sch`, `.kicad_pro`, `.kicad_dru`, `fp-lib-table`, and complete `footprints/` (`HALO_R6R2.pretty` + `HALO_R6R1.pretty`).
- Full checksum manifest: [`SHA256SUMS.txt`](SHA256SUMS.txt).

## Snapshot Progression Status

- **`PRE-SNAP`**: Published here (read-only, **NOT FOR FAB**).
- **`SNAP-0`**: `NOT_GENERATED / WAIT_QA02_EDA02_PATCH_ADMISSION` (EDA-02 patches `d963e6e1...` & `3ffbdd02...` base-SHA verified 100%, awaiting Window `01` R3 admission).
- **`ECO Staging Candidate`**: [`../eco_staging_candidate/`](../eco_staging_candidate/) — full Phase B ECOs staged & natively verified on a copy of `PRE-SNAP`, ready to replay onto `SNAP-0` to mint `SNAP-1`.
- **`SNAP-1`**: `NOT_GENERATED / WAIT_SNAP0_AND_PHASE_A_HANDOFFS_01_02_04_05`.
- **`FINAL`**: `NOT_GENERATED / WAIT_EDA03_SNAP1_PATCH_AND_QA02_ADMISSION`.
