# A0 PCB2 Lineage & 124/187 Warnings Joint Sign-off Truth Table (01_QA)

- **Generated (UTC)**: `2026-12-04T13:29:54Z`
- **Sign-off Status**: `01_QA = SIGNED_VERIFIED` | `00_MASTER = PENDING_JOINT_SIGNOFF`
- **Governance**: `NOT FROZEN / NOT FOR FAB` | `D08 = UNAPPROVED` | `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`
- **R2 MASTER ZIP Anchor**: `3358738 bytes`, SHA256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df` (`anchor_match=True`)

## 1. Three-Board Raw Bytes & SHA-256 Lineage

| Board | Source | Bytes | SHA-256 | Canonical Netlist SHA-256 | Lineage Match |
|---|---|---:|---|---|---|
| PCB1_Right_Main | R2 delivered == R2 executed == EDA-02 locked | 334824 | `d43736d9ff2bad83aaf9f0cc6752a71034b24b0e34e8343166157f72e3761c4f` | `3e478a9e3cc01282dd0c26bb3d659804edc4d2c05ea83f463298d40889b76691` | **ALL 3 IDENTICAL** |
| PCB2_Left_Sub (**PCB2_A**) | R2 `executed_inputs` == `EDA-02/baseline_locked` | 287430 | `7bb422ea4486f95d49a723538a9045a94cf5467367320c78e1edecb0ff203aa8` | `2e8c1a4c2edbf227b59beeb851692638c77dda5752e30019c740ed7931506920` | **R2 Native DRC Base** |
| PCB2_Left_Sub (**PCB2_B**) | R2 `01_hardware_kicad` delivered | 289760 | `f2d4b2dc132d814e2948bb8ab33db4297ae7eeed941bc3109d52cd8fa75caf98` | `2e8c1a4c2edbf227b59beeb851692638c77dda5752e30019c740ed7931506920` | **DIVERGENT (Unvalidated in R2; wiped 3 nets)** |
| PCB3_Right_Tail_USBC | R2 delivered == R2 executed (not in EDA-02) | 41584 | `56a8e51d41bef5b1f64631be69e57af0aeb8bd9633d1b50d87c36e51f324402a` | `468d53c114b136df783300ff9cdfbaae96d41b0a76b6c1b83c529202090e8e6c` | **IDENTICAL** |

> Companion `.kicad_dru` and `.kicad_pro` differences between R2 MASTER (`1067B`/`1189B`) and `EDA-02/baseline_locked` (`1100B`/`1236B`) are **100% LF vs CRLF line endings** (`normalized_lf_identical = true` for all 5 files).

## 2. Uniform KiCad 9.0.9 (`pcbnew.ZONE_FILLER` + CLI DRC + `--schematic-parity`) & Isolated Read-Only KiCad 10.0.7 Cross-Check

| Board | Pre-Fill SHA (12) | Post-Fill SHA (12) | K9 Err/Short | K9 Warn | K9 Unconn | K9 Parity (`net_conflict`) | K10 Read-Only (Err/Warn/Unconn/Parity) | `008004` |
|---|---|---|---:|---:|---:|---:|---|---:|
| `PCB1` | `d43736d9ff2b` (334824B) | `c8bf8cd0c6ad` (400423B) | 0/0 | 61 | 116 | 199 | 0/61/116/238 (`ro=True`) | 0 |
| `PCB2_A_executed_inputs` | `7bb422ea4486` (287430B) | `1ad9e157fce2` (341188B) | 0/0 | 59 | 72 | 199 | 0/59/72/227 (`ro=True`) | 0 |
| `PCB2_B_delivered_01hw` | `f2d4b2dc132d` (289760B) | `533a69a3eabd` (339152B) | 0/0 | 57 | 65 | 199 | 0/57/65/227 (`ro=True`) | 0 |
| `PCB3` | `56a8e51d41be` (41584B) | `4f9b589b335f` (49820B) | 0/0 | 4 | 0 | 63 | 0/4/0/70 (`ro=True`) | 0 |

### Schematic Parity Finding (Hidden in R2 because R2 omitted `--schematic-parity`)
- Live KiCad 9.0.9 `--schematic-parity` exposes **199 (PCB1) / 199 (PCB2) / 63 (PCB3)** `net_conflict` violations (all driven by root-sheet local `/NET` prefix vs PCB `NET` and `<no net>` vs `unconnected-(...)`; KiCad 10.0.7 additionally flags `39/28/7` `footprint_symbol_field_mismatch`).
- QA-02 records these explicitly and **never** masks schematic parity as PASS or substitutes plain DRC.

## 3. Exact Forensic Proof of `124` vs `187` Warnings Divergence

| Setting | PCB1 Warn | PCB2_A Warn | PCB3 Warn | Total | Root Cause |
|---|---:|---:|---:|---:|---|
| R2 Uniform (`../footprints/` present) | 61 (59 mismatch + 2 dangling) | 59 (57 mismatch + 2 dangling) | 4 (3 mismatch + 1 dangling) | **124** (PCB1+2 = 120) | Library resolved; only mismatched footprints warned |
| EDA-02 `baseline_locked/` (NO `../footprints/`) | 99 (97 `lib_footprint_issues` + 2 dangling) | 88 (86 `lib_footprint_issues` + 2 dangling) | N/A | **187** (PCB1+2) | `fp-lib-table` copied WITHOUT sibling `../footprints/` -> all 183 footprints unresolved |

## 4. `PCB2_A` vs `PCB2_B` Forensic Diff & Base Selection Ruling

- **Segments/Vias/Length**: `PCB2_A` = `1076 segs / 113 vias / 686.948 mm` -> `PCB2_B` = `1057 segs / 116 vias / 718.705 mm`.
- **Critical Regression in `PCB2_B`**: `diff_pcb_pair(PCB2_A -> PCB2_B)` **FAILS (20 errors)** because `PCB2_B` **wiped 3 previously routed nets to 0 copper** (`G_DSG_LB` 9->0, `I2S_DOUT` 13->0, `SPK_L_N` 30->0) and reduced copper on 16 additional nets while lowering total unconnected `72 -> 65` (-7) and warnings `59 -> 57` (-2 `track_dangling`).
- **Base Locking Rule**: 00_MASTER must lock ONE true PCB2 base in `contracts/BASELINE_LOCK.json` (`PRE-SNAP`). Never select an old board merely to fit a patch, and never bypass SHA-256 verification. If 00 locks `PCB2_A` (`7bb422ea`), EDA-02's existing PCB2 patch SHA binds cleanly; if 00 locks `PCB2_B` (`f2d4b2dc`) or a repaired `PCB2_C`, 06 MUST regenerate a new isolated patch bound to that exact SHA and re-pass QA-02 admission.

## 5. Historical Candidate Improvement vs Current R3 Engineering Improvement

- **Historical Candidate Improvement (EDA-02 `984155ea` on R2 `PCB1` + `PCB2_A`)**: `188 -> 107` unconnected (`-81`, `-43.09%`), `0` DRC errors, `0` shorts, `+0` warnings under uniform R2 libraries. **Status**: Historical candidate replay only; NOT integrated into R3 and 06's existing `apply_halo_v2_patch.py` is **REJECTED** at Phase-A admission.
- **Current R3 Engineering Improvement**: `0` formal hardware changes committed yet (`WAIT_00_BASELINE_LOCK`, `WAIT_06_HARDENED_PATCH_TOOL`, `WAIT_00_SNAP_0`, `WAIT_00_SNAP_1`, `WAIT_00_FINAL_CANDIDATE`).

