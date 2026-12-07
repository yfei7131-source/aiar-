# ZYD HALO｜EDA-03 A0 底座谱系、124/187 警告对账与 KiSkill 最小补充说明

> **所属窗口**：`06_EDA`（分支 `agent/eda-03`）｜**对应阶段**：Phase A0 / A 安全加固与底座对账｜**原始证据**：[`evidence/a0_pedigree_and_warning_truth_table.json`](evidence/a0_pedigree_and_warning_truth_table.json)（由 [`scripts/audit_a0_pedigree_and_warnings.py`](scripts/audit_a0_pedigree_and_warnings.py) 实测生成）。

---

## 1. R2 原始包与三板底座谱系真值表（供 00 主导签认 & 01 独立核验）

- **原始归档包校验**：`research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`
  - 字节数：`3,358,738 B` ✅
  - SHA-256：`9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df` ✅

| 板名与谱系分支 | 包内路径 | 字节数 / 时间戳 | SHA-256 | 走线段 / 通孔 / 铜长 | 原生 DRC（挂载 `../footprints` 库） | 原理图一致性 (`--schematic-parity`) |
| :--- | :--- | :---: | :--- | :---: | :--- | :--- |
| **PCB1**（两处字节一致） | `01_hardware_kicad/...` & `executed_inputs/...` | `334,824 B` | `d43736d9ff2bad83aaf9f0cc6752a71034b24b0e34e8343166157f72e3761c4f` | `1212` / `127` / `774.719 mm` | 错误 `0`｜短接 `0`｜警告 **`61`**｜未连 **`116`** | `199` 项既有 `net_conflict`（原理图 `/NET` 前缀与 PCB `NET` 命名格式差异） |
| **PCB2 候选 A**<br>(`executed_inputs` / EDA-02 底座) | `06_execution_evidence/.../executed_inputs/.../PCB2_Left_Sub_30mm_r6r2.kicad_pcb` | `287,430 B`<br>`17:16:22` | `7bb422ea4486f95d49a723538a9045a94cf5467367320c78e1edecb0ff203aa8` | `1076` / `113` / `686.948 mm` | 错误 `0`｜短接 `0`｜警告 **`59`**｜未连 **`72`** | `199` 项既有 `net_conflict`（焊盘网表与候选 B 完全一致） |
| **PCB2 候选 B**<br>(`01_hardware_kicad` 覆写交付件) | `01_hardware_kicad/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb` | `289,760 B`<br>`17:29:12` | `f2d4b2dc132d814e2948bb8ab33db4297ae7eeed941bc3109d52cd8fa75caf98` | `1115` / `118` / `710.896 mm` | 错误 `0`｜短接 `0`｜警告 **`57`**｜未连 **`65`** | `199` 项既有 `net_conflict`（DRC 后 `17:29:12` 被重布覆写，未重跑原生 DRC） |
| **PCB3**（两处字节一致） | `01_hardware_kicad/...` & `executed_inputs/...` | `41,584 B` | `56a8e51d41bef5b19b65884a1ef2778fa761c7e7c5a37e58d274e794c4814628` | `168` / `27` / `82.615 mm` | 错误 `0`｜短接 `0`｜警告 **`4`**｜未连 **`0`** | `63` 项既有 `net_conflict` |

### PCB2 候选 A vs 候选 B 工程实质差异（供 00 底座裁定）
1. 候选 B 相较候选 A **删减了 `22` 个既有网络的铜长**（其中直接将已布通网络 **`G_DSG_LB` `3.494→0 mm`、`I2S_DOUT` `5.394→0 mm`、`SPK_L_N` `26.485→0 mm` 清零**，触发 `QA-01` `DIFF_NET_COPPER_REDUCED` FAIL），同时新增了 `GND`（`9.553→47.003 mm`）与 `VSYS`（`1.020→56.105 mm`）长距离细信号线串联走线及 `GATE_REV_LR`、`DET_L_REM`、`WET_EN_L`。
2. **06_EDA 建议与双底座迁移就绪**：建议 `00` 与 `01` 在 `contracts/BASELINE_LOCK.json` 中裁定**候选 A（`7bb422ea...`）**为 R2 权威真值底座（存量信号铜零丢失，且不引入细线串联电源地）。若 `00` 最终裁定候选 B（`f2d4b2dc...`），`06_EDA` 已在隔离目录 `candidates_snap0_historical_migration/` 同步按候选 B 真实哈希（`f2d4b2dc...`）重建了全清单锁定的历史迁移补丁供 `01` 独立验收，**绝不绕过任何目标 SHA**。

---

## 2. R2 `124` 项警告与 EDA-02 `187` 项警告口径差异的精确复现证明

经原生 `kicad-cli 9.0.9 pcb drc --schematic-parity --severity-all --all-track-errors` 对照实测，两套数字**100% 源于板集合范围（3 板 vs 2 板）与 `${KIPRJMOD}/../footprints/` 封装库挂载状态差异**，所有电气铜皮类警告（`track_dangling`）在两套口径下完全一致：

| 统计口径 | PCB1 警告 | PCB2 (候选 A) 警告 | PCB3 警告 | 合计警告数 | 警告构成明细 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **口径 1：R2 原始工程树**<br>（挂载 `../footprints/HALO_R6R2.pretty` + `HALO_R6R1.pretty`，含 3 板） | **`61`** | **`59`** | **`4`** | **`124`**<br>*(若候选 B 则为 122)* | `PCB1`: `lib_footprint_mismatch=59` + `track_dangling=2`<br>`PCB2-A`: `lib_footprint_mismatch=57` + `track_dangling=2`<br>`PCB3`: `lib_footprint_mismatch=3` + `track_dangling=1` |
| **口径 2：EDA-02 扁平隔离目录**<br>（未拷贝上级 `../footprints/` 目录，仅测有飞线的 PCB1+PCB2） | **`99`** | **`88`** | *(`11`, 未计)* | **`187`**<br>*(含 PCB3 为 198)* | 因 `${KIPRJMOD}/../footprints/` 未挂载，KiCad 将全部器件（`PCB1=97`, `PCB2=86`）记为 `lib_footprint_issues`，加既有 `track_dangling`（`2 + 2 = 4`）恰为 `97+2 + 86+2 = 187`。 |

> **EDA-03 统一整改落地**：[`tools/halo_patch_engine_v3.py`](tools/halo_patch_engine_v3.py) 在隔离临时目录执行原子验证时，已强制同构挂载 `kicad_project/` + `../footprints/` + `../symbols/` 并校验其目录树 SHA-256 摘要，彻底统一至 **R2 原生库解析口径（`PCB1=61, PCB2-A=59, PCB3=4, 合计=124`）**，杜绝库路径漂移掩盖真实警告变化。

---

## 3. `AvatarSD/KiSkill` 缺项最小补充说明（按规约不重跑平台/工具选型）

- **核查对象**：`https://github.com/AvatarSD/KiSkill`｜Commit `b27ce9e0f7bee10ef6dd606baabcbaf0c3c1eecc`（`2026-10-18`）｜许可证 `MIT`（共 74 个文件，含 `skills/kicad-pcb`、`kicad-layout`、`kicad-schematic`、`kicad_lib/ipc_discovery.py`）。
- **四层架构定位与对 ZYD HALO 6L HDI 的适用边界**：
  1. **编排与文件读写层**：提供纯 Python S-expression 解析器与 Claude Code 子技能拆分（`kicad-project`/`schematic`/`pcb`/`fab`/`review`），在通用双层/四层从零建板流中结构清晰；
  2. **实时连接器层**：`ipc_discovery.py` 与 `test_live_pcb_ipc.py` 面向已打开 GUI 的 KiCad 10/11 实例做 IPC 交互，不针对 WSL2 KiCad 9.0.9 纯无头批处理环境；
  3. **几何布线求解器层**：无自研高密度 6 层连续几何求解核，自动布线委托外部 **Freerouting**（已在 EDA-02 必测基线中实板证实：KiCad Specctra DSN 导出丢失 `81.8%` `.kicad_dru` 规则，且 `Freerouting v2.6.0` 在 `PCB1`/`PCB2` 优化阶段超 `600s` 超时输出 `0 B` SES）。
- **结论**：补记 `AvatarSD/KiSkill` 的分域 Skill 组织与写前几何自检思想作为文档参考；其底层依赖 Freerouting 与 GUI IPC 的边界决定了它**不改变 EDA-02 已确立的“KiCad 9.0.9 + 自研 `HALO EDA Executor` 混合引擎”选型结论**，按规约不重跑选型基准。
