# ZYD HALO｜01_QA IC01 独立准入与工程核验报告

- **生成时间 (UTC)**：`2026-12-04T15:36:27Z`
- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01`｜**窗口**：`01_QA`（`agent/qa-02`）
- **中央管理基线**：`81b03afa7c0262f8b7ad2db6edc483978b0614c8`
- **权威机器决策文件**：`engineering/qa/QA_ADMISSION.json`
- **当前出口状态**：**`WAIT_INPUT`**（IC01-1 全部无依赖任务已完成；IC01-2/3 受阻于 06 v3 缺陷整改、00 SNAP-1 发布、03 SW-02 协议同步及 FINAL 锁定）
- **治理红线**：`NOT FROZEN / NOT FOR FAB` · `D08 未批准` · **38 项历史门禁保持原状（`6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`）**

## 1. 分项独立核验结论总表

| 核验对象 | 输入 Commit | 独立核验结论 | 关键事实与证据 |
|---|---|---|---|
| **A0 PCB2 谱系 & PRE-SNAP 共签** | `00: 79af0b68` | **PASS（正式共签）** | `PRE_SNAP` 三板字节/SHA-256 与 01 真值表 100% 一致（`PCB1 d43736d9`、`PCB2_A 7bb422ea`、`PCB3 56a8e51d`；`PCB2_B f2d4b2dc` 共同拒收）；`124 vs 187` 警告根因一致确认。 |
| **KiCad 9 参数锁定** | 本机 WSL2 / Win | **PASS（锁定）** | 实测 `kicad-cli 9.0.9 --help` 仅支持 `--schematic-parity / --all-track-errors / --severity-all`（**无 `--refill-zones`**）；铺铜强制走 `pcbnew.ZONE_FILLER` 隔离副本并记前后 SHA；KiCad 10.0.7 严格只读复核。 |
| **06 HALO EDA Executor v3.0.0** | `06: b7574026` | **CONDITIONAL（仅增补）/ FAIL（Phase-C 全量与拆线准入）** | 核心 12/12 项 PASS（`--pcb/--target`、`--dry-run`、有 manifest 时哈希锁、缺原理图显式 `BLOCKED rc=3`、错误/警告回滚）；**对抗故障注入 0/4，实证 5 项缺陷（3 BLOCKER + 1 HIGH + 1 MEDIUM）**：`V3-DEF-01A`（KiCad 9 SWIG `b_cand.Remove()` 100% 崩溃）、`V3-DEF-01B`（自签伪造白名单绕过锁铜）、`V3-DEF-02`（省去 `target_manifest` 在篡改 DRU+SCH 下实测 `rc=0 PASS`）、`V3-DEF-03`（无规范违规 ID/排除项/逐网未连接退化门禁）、`V3-DEF-04`（缺 Value/FPID/008004/禁布区/PCB_ARC/删铜区校验）。 |
| **历史补丁适用性（107 & 147）** | `06: b7574026` | **FAIL（不批准用于 SNAP-1 / SI-PI）** | 实测 EDA-02 迁移补丁（`188→107`）存在外层满铺与细线串电源地（PCB1 `GND 13.684mm / VSYS 4.472mm <0.16mm`；PCB2_A `GND 2.574mm / VSYS 2.931mm`）；EDA-03 隔离实验（`147`）平面合规但 `USB/XTAL` 仍 `FAIL_OPEN_BLOCKERS`，且均属旧 R2 拓扑，禁止混同 00 暂存 312 或 SNAP-1。 |
| **00 ECO 暂存（36 器件 & SPICE）** | `00: 79af0b68` | **CONDITIONAL（SNAP-1 前须整改 4 项）** | 原生 KiCad 9 复现 `0 err / 0 short / 0 parity / 171 warn / 312 unconn`，KiCad 10 只读一致（另报 136 字段一致性提示）；36 颗新增器件与 `MMDT3946V` 引脚映射、0 颗 `008004`、`PZ3` 默认 0 修复（`0.003639 mA` / 460 点）均验证通过；**暴露 4 项 SNAP-1 前阻断**：`M0-BLK-01`（`USB4110_MID` 16 焊盘 QFN 占位/`BQ27427` 非 DSBGA-9/`ESP32`&`MAX98357A` 缺中心 EPAD）、`M0-BLK-02`（`+45` 悬空走线/过孔与 `234` 项 ERC 警告）、`M0-BLK-03`（契约写 `BAT54S` vs BOM/PCB 用 `RB521CM-30T2R`）、`M0-BLK-04`（原 M09 `2.329903 V FAIL`）。 |
| **跨分支 IC01 接口一致性** | 7 窗口索引 | **FAIL（SW 滞后）+ WAIT_INPUT** | `00/04/05/06` 契约与哈希有效（`ME-02 v2.0`、`SCM-02` 33 候选 `008004=0`）；实测捕获 **`FW-02 v1.1.0 (92207723)` vs `SW-02 v1.0.0 (d1ba1449)` 版本与提交失配**。 |

## 2. 06 HALO v3 必须整改的 5 项实证缺陷（复测后方可解锁 Phase C）

- **`V3-DEF-01A` (BLOCKER) — Unhandled KiCad 9 SWIG TypeError crash on ANY whitelisted rip-up (`b_cand.Remove(item)` corrupts `GetTracks()`)**
  - 位置：`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py:687, 693, 697`
  - 实测证据：Live invocation on KiCad 9.0.9 crashed at line 697 (`b_cand.GetTracks()`) with `TypeError: 'SwigPyObject' object is not iterable` and empty stdout immediately after `b_cand.Remove(item)` at line 687. Proves positive whitelisted rip-up path was never executed end-to-end.
  - 整改要求：Replace `b_cand.Remove(item)` with KiCad 9-safe `b_cand.Delete(item)` (or `RemoveNative`) and add a live end-to-end positive whitelisted rip-up test in `test_patch_engine_v3_admission.py`.
- **`V3-DEF-01B` (BLOCKER) — Self-signed whitelist forgery bypasses locked-copper guard (no external 00-signed `--whitelist` verification)**
  - 位置：`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py:645-655, 845-847`
  - 实测证据：Untrusted patch JSON with forged `approval_id='FORGED_SELF_APPROVAL_999'` and EMPTY `authorized_tracks=[]` passed lines 645-655 without rejection and proceeded directly to line 687 `b_cand.Remove(item)` on locked legacy GND track {'net': 'GND', 'layer': 'B.Cu', 'width_mm': 0.092, 'x1': 26.0, 'y1': 5.45, 'x2': 26.1, 'y2': 5.55}.
  - 整改要求：Require an external `--whitelist` (00-signed manifest file) on `apply` whenever `removed_whitelisted_tracks/vias` is non-empty, verify its SHA-256 & `approval_id`, and check every removed track/via is explicitly listed in that external whitelist.
- **`V3-DEF-02` (BLOCKER) — Omitting `target_manifest` (or using `halo_eda_patch_v2` schema) silently bypasses SCH/PRO/DRU/lib/netlist hash verification**
  - 位置：`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py:521, 570-595`
  - 实测证据：Live exploit: patch declaring `schema='halo_eda_patch_v3'` without `target_manifest` returned `rc=0, status='PASS'` and committed output PCB to disk against BOTH relaxed `.kicad_dru` (`0.09mm -> 0.05mm`) AND tampered `.kicad_sch`.
  - 整改要求：Make `target_manifest` unconditionally mandatory on `apply` (reject missing/null/incomplete `target_manifest` with `MISSING_TARGET_MANIFEST`, rc=1), or require an external `--manifest` lock file for legacy v2 patches.
- **`V3-DEF-03` (HIGH) — DRC gates compare totals/per-type counts instead of normalized violation IDs, ignore exclusions, and miss per-net unconnected regression**
  - 位置：`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py:290-334, 856-875`
  - 实测证据：Code & gate audit confirmed has_exclusion_gate=False (severity=='exclusion' is never parsed in run_native_drc_with_parity), has_norm_error_id_gate=False (GATE2 compares errors_total only, allowing same-total error swaps), and GATE4 checks unconnected_total only (drc_after['unconnected_total'] > drc_before['unconnected_total']), allowing per-net unconnected regression to be masked by unrelated net closures; live rip-up probe on 'CSA_LR' also hit V3-DEF-01A SWIG Remove() crash.
  - 整改要求：Adopt QA-02 normalized violation fingerprint diff (`compare_drc_normalized`), parse & forbid any increase in DRC `exclusions`, and forbid per-net unconnected increase on any non-whitelisted net.
- **`V3-DEF-04` (MEDIUM) — Incomplete board invariant coverage (footprint value/FPID/008004, keepout rule-areas, PCB_ARC, legacy zone deletion)**
  - 位置：`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py:127-137, 416-463, 840-855`
  - 实测证据：{"checks_footprint_value_and_fpid": false, "checks_forbidden_008004": false, "checks_keepout_rule_area_mutation": false, "tracks_pcb_arc": false, "export_checks_deleted_zones": false}
  - 整改要求：Extend footprint_map with (value, FPID) + 008004 ban, snapshot/compare keepout rule-areas & copper zones (forbidding unwhitelisted zone deletion), and include PCB_ARC in copper multiset.

## 3. 待输入阻塞清单（`WAIT_INPUT`）

- **`WAIT_06_V3_SECURITY_FIX`**（责任窗口：`06_EDA`｜目标：`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py (v3.0.1 hardened)`）：Fix V3-DEF-01A (KiCad 9 SWIG b_cand.Remove() crash), V3-DEF-01B (external 00-signed --whitelist), V3-DEF-02 (mandatory target_manifest), V3-DEF-03 (normalized DRC/exclusion/per-net unconnected), V3-DEF-04 (Value/FPID/008004/keepout/PCB_ARC/zone-delete).
- **`WAIT_00_SNAP_1`**（责任窗口：`00_MASTER`｜目标：`SNAP-1 package + updated contracts/{BASELINE_LOCK,HARDWARE_INTERFACE}.json`）：IC01-2: Fix placeholder footprints (USB4110_MID, BQ27427 DSBGA-9, ESP32/MAX98357A EPAD), clean 45 dangling tracks/vias & 234 ERC warnings, align BAT54S vs RB521CM-30T2R, integrate 02/04/05 inputs & power safety, and formally publish SNAP-1.
- **`WAIT_03_SW_FW02_V110_SYNC`**（责任窗口：`03_SW`｜目标：`software/app/PROTOCOL_DEPENDENCY.json (v1.1.0 @ 92207723)`）：IC01-1: Upgrade SW-02 from FW-01 v1.0.0 (d1ba1449) to FW-02 v1.1.0 (92207723) and complete simulator E2E regression.
- **`WAIT_06_SNAP1_ROUTING_PATCH`**（责任窗口：`06_EDA`｜目标：`SNAP-1 bound formal routing patches + whitelist manifest`）：IC01-3: Route strictly on published SNAP-1 SHA after 01_QA full admission of hardened v3 engine.
- **`WAIT_00_FINAL_CANDIDATE`**（责任窗口：`00_MASTER`｜目标：`FINAL hardware candidate package (PCB1/2/3 + SCH + BOM + SPICE + CAD + Gerber/D356)`）：IC01-3 / Phase E: 01_QA performs final byte-level native KiCad 9/10, ngspice, FreeCAD, and cross-branch E2E acceptance.
