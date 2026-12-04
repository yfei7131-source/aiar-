# ZYD HALO｜INT-02-CR01-R5-R6-R3 Phase A0 签认真值表 (`TRUTH_TABLE_A0`)

> **Governance**: `NOT FROZEN / NOT FOR FAB`  
> **Author**: Window `00_MASTER` (2026-12-04) | **Countersign Required**: Window `01` (`QA-02`, Status: `WAIT_QA02_COUNTERSIGN`)  
> **Native Toolchain**: WSL2 Ubuntu 24.04 · `kicad-cli 9.0.9` · `pcbnew 9.0.9` (`ZONE_FILLER`)  
> **Management Anchor**: `f5246ac7ec02c99c6141a1f518358347410feaa0` | **R2 Anchor**: `366076e02ee057fcca0ee8e22cde7943366c8b95`  
> **R2 Package**: `research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip` (`3,358,738 B`, SHA256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`)

## 1. 三板原始字节、铺铜前后哈希与真值裁定

| 候选板 | 来源路径 | 原始大小 (B) | 原始 SHA-256 (Pre-Fill) | `ZONE_FILLER` 副本大小 (B) | Post-Fill SHA-256 | FP / Track / Via / Zone | 含库原生 DRC (`err/short/warn/unconn`) | `--schematic-parity` (`net_conflict`) | ERC (`err/warn`) | 裁定结论 |
|---|---|---:|---|---:|---|---|---|---|---|---|
| **PCB1** | `executed_inputs` = `01_hardware_kicad` = `EDA-02` | 334824 | `d43736d9ff2bad83...` | 400423 | `a1a7224d0a8dc721...` | 97 / 1212 / 127 / 0 | `0 / 0 / 61 / 116` | `199` | `0 / 104` | **ADMITTED (`PRE-SNAP`)** |
| **PCB2-A** | `executed_inputs` = `EDA-02 baseline_locked` | **287430** | `7bb422ea4486f95d...` | 341188 | `8808fbb905919da8...` | 86 / 1076 / 113 / 0 | `0 / 0 / 59 / 72` | `199` | `0 / 93` | **ADMITTED (唯一权威 `PRE-SNAP`)** |
| **PCB2-B** | `01_hardware_kicad` (DRC后28s覆盖) | 289760 | `f2d4b2dc132d814e...` | 339152 | `81cda64de0e490ef...` | 86 / 1057 / 116 / 0 | `0 / 0 / 57 / 65` | `199` | `0 / 93` | **REJECTED (洗铜退化)** |
| **PCB3** | `executed_inputs` = `01_hardware_kicad` | 41584 | `56a8e51d41bef5b1...` | 49820 | `701130a373d36f2c...` | 7 / 168 / 27 / 0 | `0 / 0 / 4 / 0` | `63` | `0 / 16` | **ADMITTED (`PRE-SNAP`)** |

完整 64 位 SHA-256 见 [`TRUTH_TABLE_A0.json`](TRUTH_TABLE_A0.json) 与 [`pre_snap/SHA256SUMS.txt`](../pre_snap/SHA256SUMS.txt)。

### 1.1 为何裁定 `PCB2-A (287,430 B)` 而拒绝 `PCB2-B (289,760 B)`（绝非为套 EDA-02 补丁）

尽管 `PCB2-B` 表面未连接项从 `72` 降至 `65`（差 `-7`），按网络逐网比对原生铜皮发现 `PCB2-B` 严重违反**既有铜皮保全原则（Anti-Gaming Copper Preservation）**：
- **3 个已布通网络被整网清零（归 0 线段）**：`G_DSG_LB` (`9 -> 0`), `I2S_DOUT` (`13 -> 0`), `SPK_L_N` (`30 -> 0`)。
- **另有 22 个已布通网络线段被大幅删减**：包括 `3V3` (`42 -> 14`), `V5_POGO_L` (`32 -> 8`), `HP_B2_LB` (`27 -> 8`), `HP_B1_LB` (`21 -> 6`), `CMP_INM_LB` (`42 -> 21`), `CSA_IN_LB` (`73 -> 56`) 等。
- **时间线与审计链断裂**：`PCB2-B` 在 R2 原生 DRC 执行 28 秒后覆盖输出目录，与 R2 `RESULTS_SHA256SUMS.txt` 不符；`PCB2-A` 既是 R2 实际通过原生 DRC 验证的输入字节，也无洗铜退化，因此从工程完整性和可追溯性裁定 `PCB2-A` 为唯一权威 `PRE-SNAP` 底座。

## 2. `124` 警告 vs `187` 警告逐类/逐位置/库路径/几何差异解释

**结论：124 与 187 之间存在 0 项真实几何或电气修复！63 项差值 100% 来自封装库路径是否就位 + 统计板数范围（3板 vs 2板）。**

| 统计口径 | 库路径 `../footprints/` | PCB1 警告 | PCB2-A 警告 | PCB3 警告 | 合计 | 类型明细 |
|---|---|---:|---:|---:|---:|---|
| **R2 原生口径 (含库 3板)** | **存在** (`HALO_R6R2.pretty` + `HALO_R6R1.pretty`) | `61` (`59 mismatch + 2 dangling`) | `59` (`57 mismatch + 2 dangling`) | `4` (`3 mismatch + 1 dangling`) | **124** | `119 lib_footprint_mismatch` + `5 track_dangling` |
| **EDA-02 口径 (缺库 2板)** | **缺失** (`baseline_locked/` 旁未放 `../footprints/`) | `99` (`97 issues + 2 dangling`) | `88` (`86 issues + 2 dangling`) | 未纳入 | **187** | `183 lib_footprint_issues` + `4 track_dangling` |

### 2.1 全部 5 处真实几何告警（两种口径 100% 一致）

1. `PCB1` · `GATE_RB` on `F.Cu`, length `0.0500 mm` (`warning:track_dangling`)
2. `PCB1` · `3V3` on `F.Cu`, length `0.0115 mm` (`warning:track_dangling`)
3. `PCB2-A` · `HP_B2_LR` on `B.Cu`, length `0.3500 mm` (`warning:track_dangling`)
4. `PCB2-A` · `CMP_INP_LB` on `In2.Cu`, length `0.0500 mm` (`warning:track_dangling`)
5. `PCB3` · `GND` on `F.Cu`, length `0.0154 mm` (`warning:track_dangling`)

## 3. 原生 `--schematic-parity` 与 ERC 核验发现

- 原生 `kicad-cli pcb drc --schematic-parity` 在三板分别报 `199 / 199 / 63` 条 `warning:net_conflict`。
- **根因**：R2 顶层原理图使用局部 `(label "NET")`，KiCad 9 网表解析为带根路径前缀的 `/NET`，而 PCB 中网络名为无斜杠 `NET`。在 Phase B ECO 暂存候选中升级为 `(global_label ...)` 后将原生复测验证。
- ERC：`PCB1 = 0 err / 104 warn`, `PCB2-A = 0 err / 93 warn`, `PCB3 = 0 err / 16 warn`（全为 `lib_symbol_issues`）。

## 4. `PRE-SNAP` 原生逐网未连接基线（严禁硬套 `107`）

- **PCB1 合计 `116` 未连接项（分布于 `33` 个网络）**：Top nets = `GND` (53), `VSYS` (19), `I2C_SDA` (4), `I2C_SCL` (3), `I2S_BCLK` (3), `I2S_LRCLK` (3), `DET_L_REM` (2), `DET_R_REM` (2), `ERR_INP_RR` (2), `VBUS_5V` (2)
- **PCB2-A 合计 `72` 未连接项（分布于 `18` 个网络）**：Top nets = `GND` (37), `VSYS` (15), `VBUS_5V` (3), `DET_L_REM` (2), `GATE_REV_LR` (2), `BAT_LB_N` (1), `BAT_LR_N` (1), `G_CHG_LR` (1), `G_DSG_LR` (1), `I2C_SCL` (1)
- **PCB3 合计 `0` 未连接项**。
- **三板 `PRE-SNAP` 真实总计 = `188`**（非历史旧口径 `107`）。

## 5. EDA-02 补丁只读兼容性 Dry-Run 与 `SNAP-0` 门禁状态

- **EDA-02 固定输入**: commit `984155eaf8b183c51fb12f6fd04b9b3caec924f0` (`PCB1` patch SHA `d963e6e1...`, `PCB2` patch SHA `3ffbdd02...`)。
- **底座 SHA 核对**: `PCB1` (`d43736d9...`) 与 `PCB2-A` (`7bb422ea...`) 与 EDA-02 声明的 `base_pcb_sha256` **100% 字节匹配**。
- **隔离沙箱含库 Dry-Run 预览（未晋升、已销毁临时文件）**：`PCB1` `116 -> 63`（`0 err, 0 short, 61 warn`, 0 旧铜删减）；`PCB2-A` `72 -> 44`（`0 err, 0 short, 59 warn`, 0 旧铜删减）。
- **安全加固提示（交 06 & 01）**：实测 `apply_halo_v2_patch.py` 内部 `apply_patch_v2()` 未强制校核 `base_pcb_sha256 == sha256(target_pcb)`，建议 06 在 R3 工具链加固中增加强断言。
- **`SNAP-0` 正式状态**：**`NOT_GENERATED / WAIT_QA02_EDA02_PATCH_ADMISSION`**。由于固定 `QA-01` (`8b83bda3`, 08:19Z) 早于 `EDA-02` (`984155ea`, 12:06Z)，窗口 `00_MASTER` 严守跨窗口顺序，绝不绕过 `01` 独立准入擅自晋升 `SNAP-0`。

## 6. 签认栏

| 窗口 | 角色 | 状态 | 备注 |
|---|---|---|---|
| `00_MASTER` | 主工程发起与原生取证 | **SIGNED** (2026-12-04) | 已完成原生 KiCad 9.0.9 `ZONE_FILLER` + DRC + `--schematic-parity` + ERC + 铜皮差异取证 |
| `01_QA_02` | 独立复核与 EDA-02 补丁准入 | **WAIT_QA02_COUNTERSIGN** | 请独立核验本表并输出 EDA-02 补丁 R3 准入记录以解锁 `SNAP-0` |
