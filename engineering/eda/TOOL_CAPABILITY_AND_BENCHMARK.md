# ZYD HALO EDA-01 — 工具能力实测与固定约束对照基准报告

- **任务编号**：`ZYD HALO EDA-01`（Agent 6，分支 `agent/eda-01`，成果目录 `engineering/eda/`）
- **输入基线**：`D:\ZYD-Toolchain\ZYD_HALO_INT-02-CR01-R5-R6-R1_MASTER_Package` 只读副本（未修改 R5-R6-R1 MASTER，未修改 Agent 0 正在执行的 R5-R6-R2）
- **治理状态**：`CANDIDATE_PR / NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`
- **日期**：2026-12-04

---

## 1. 结论摘要与主辅工具推荐

| 角色 | 推荐工具 | 版本与位置 | 核心依据 |
|---|---|---|---|
| **主执行工具（推荐）** | **KiCad 9.0.9 原生无头引擎**（WSL Ubuntu-24.04 `/usr/bin/python3` `pcbnew` + `/usr/bin/kicad-cli`）+ `halo_eda_exec.py` / `halo-eda-executor` Skill | `9.0.9` | 与 ZYD HALO R5-R6-R1/R6-R2 原生同源（零格式转换失真）；100% 无头可控（0 人工介入、0 GUI 弹窗）；支持 6 层 HDI 布局、逃线、POFV 过孔、`ZONE_FILLER` 原生铺铜、Specctra DSN/SES、原生 DRC/ERC 与 Gerber 导出；保存格式 `(version 20241229)` 双向兼容 KiCad 9.0.9 与 10.0.7。 |
| **辅助交叉复核（仅只读）** | **KiCad 10.0.7 Windows 原生 CLI**（`D:\AI-AR眼镜\codex-tools\kicad-10.0.7\bin`） | `10.0.7` | 可对 KiCad 9.0.9 输出执行独立交叉 DRC 复核（实测 `rc=0`，错误/未连接数与 9.0.9 逐项一致）。**严禁用于保存主工程**：实测 `SaveBoard()` 会强制升级头版本至 `(version 20260206)`，导致官方基线 KiCad 9.0.9 无法读取（`rc=3`）。 |
| **辅助参考（不作为主工程写入/转换基线）** | **嘉立创 EDA 专业版 (`LCEDA-Pro`) + `easyeda-agent`** | `v41.2.1` / `v1.17.0` & `v1.20.0` | **能力阻塞已实测记录**：daemon 可在 `127.0.0.1:60832` 启动，但 202 项实时动作（90 PCB + 45 原理图）全部要求 `needsWindow: true`（实测 `connector: fail`，无活动 GUI 窗口与 `.eext` 外部交互授权）；离线求解器 `easyeda pcb route solve` 仅支持 2 层单层零过孔（丢失 PCB1 386/1271 内层走线，无法路由 6 层 HDI `In1..In4`，无实板持久化铜连接与原生 DRC）；且不存在可确认保真的 KiCad 9 ↔ `.epro2` 双向转换路径，按规则**禁止转换作为正式基线**。 |

---

## 2. 工具真实操作能力实测矩阵

完整原始证据见 `engineering/eda/benchmarks/evidence/tool_capability_audit.json`。

| 能力维度 | KiCad 9.0.9 (WSL 原生) | KiCad 10.0.7 (Windows 原生) | 嘉立创 EDA Pro `v41.2.1` + `easyeda-agent v1.20.0` |
|---|---|---|---|
| API / CLI 无头控制 | **PASS**（`pcbnew 9.0.9` + `kicad-cli 9.0.9`） | **PASS**（`pcbnew 10.0.7` + `kicad-cli 10.0.7`） | **LIVE BLOCKED**（daemon OK，connector FAIL：`windows: []`；全部写动作 `needsWindow: true`） |
| 原理图编辑与原生 ERC | **PASS**（S-expr 编程编辑 + `kicad-cli sch erc` `rc=0`） | **PASS**（读取/ERC） | **BLOCKED**（无实时窗口）；离线仅校验 IR |
| 器件布局（移动/旋转/镜像） | **PASS**（事务回滚 + 机械/DRC 双门禁） | **READ-ONLY**（写入破坏 9.0.9 兼容） | **BLOCKED**（需活动窗口） |
| 6 层 HDI 走线与过孔 | **PASS**（`F.Cu`–`B.Cu` 全 6 层 + POFV 过孔） | **READ-ONLY** | **UNSUPPORTED / BLOCKED**（离线仅 2 层单层零过孔；在线阻塞） |
| 铜区铺铜（Copper Pour） | **PASS**（`ZONE` + `pcbnew.ZONE_FILLER` 原生重铺） | **READ-ONLY** | **BLOCKED**（`pcb.pour.create/rebuild` 均需窗口） |
| 工程保存与格式兼容 | **PASS**（保存 `(version 20241229)`；9.0.9 `rc=0` & 10.0.7 `rc=0`；后置恢复 `.kicad_pro/.kicad_dru` 逐字节一致） | **FAIL_COMPAT**（保存升级至 `(version 20260206)`，KiCad 9.0.9 加载失败 `rc=3`） | **BLOCKED**（需 `pcb.save` + 窗口回读）；仅原生 `.epro2` |
| 原生 DRC / Gerber 导出 | **PASS**（DRC JSON `rc=0`，11 份 Gerber `rc=0`） | **PASS**（跨版本只读复核 `rc=0`） | **BLOCKED**（无窗口无法运行原生 `pcb drc`） |
| KiCad ↔ 嘉立创转换保真 | **无需转换（原生零损耗）** | **无需转换** | **GATED OFF**：无 typed KiCad 导入/导出 action；官方 `@beta` `importProjectByProjectFile` 在桌面端实测返回 `undefined`（`project-import.md` issue #203）；无 `.kicad_pcb/.kicad_dru` 导出；`export-dsn` 明确丢弃 keepout 区域。 |

> **关键发现（工程避坑）**：
> 1. **KiCad 10.0.7 写入格式升级陷阱**：Windows 端 KiCad 10.0.7 保存的 `.kicad_pcb` 会把头版本升级到 `20260206`，导致正式验收基线 KiCad 9.0.9 直接报错退出（`rc=3`）。Agent 0 必须锁定 KiCad 9.0.9 执行所有写入。
> 2. **KiCad 9.0.9 `SaveBoard()` 副作用**：`pcbnew.SaveBoard()` 会自动把精简版 `.kicad_pro`（`1189 B`）扩写为完整版（`8427 B`）。本工具链已在每次 `SaveBoard()` 后自动按原始字节恢复 `.kicad_pro` 与 `.kicad_dru`，保证规则文件 SHA-256 100% 不变。
> 3. **R5-R6-R1 基线 `hole_clearance` 根因**：在 JLCPCB 6L Free-POFV 规则下（`via OD = 0.35 mm`、`drill = 0.20 mm`、`clearance = 0.09 mm`、`hole_clearance = 0.20 mm`），**过孔钻孔净距**（`0.10 + 0.20 = 0.300 mm` 中心到任意异网铜边，跨全部 6 层）严于普通铜净距（`0.175 + 0.09 = 0.265 mm`），且 `hole_to_hole >= 0.25 mm` 对同网过孔同样生效。此前脚本仅检查铜净距导致出现 10 项 `0.1900 mm < 0.2000 mm` 的 `hole_clearance` 报错。

---

## 3. 固定输入与固定约束对照基准设计

完整规范见 `engineering/eda/benchmarks/BENCHMARK_SPEC.json`，只读冻结输入位于 `engineering/eda/benchmarks/baseline_copy/`：

- **冻结输入文件**：`PCB1_Right_Main_r6r1.kicad_pcb`（SHA-256 `b29d6729...c6ce05c`，`42.0 × 7.8 mm`，6 层 `F.Cu`/`In1.Cu`–`In4.Cu`/`B.Cu`，97 器件、1271 走线、124 过孔、0 铜区，原生 DRC 10 错误 / 0 短路 / 150 警告 / 140 未连接）。
- **固定制造规则（逐字节锁定）**：`PCB1_Right_Main_r6r1.kicad_dru`（`3d74160b...9a6f4d4`）与 `PCB1_Right_Main_r6r1.kicad_pro`（`de66d590...0c29d7`）——禁止放宽任何线宽、净距、过孔、孔距或板边规则，禁止删除任何原有有效连接。
- **两个代表性固定区域**：
  1. **Region A — 高密度局部布线区（`X=[5.0, 17.5] mm, Y=[0.0, 7.8] mm`）**：覆盖 `U1`（`ESP32-S3FH4R2`，56 脚 0.40 mm 间距 QFN，F.Cu）与正下方双排 `0.30 mm` 间距 25 脚 FPC 连接器 `J_FPC_R1`/`J_FPC_R2`（B.Cu）、`U2`（0.30 mm `TCA6408`）、`U3`（`BMI270`）、`U13`/`U16` 及邻近 `ANT1` 禁布区的射频匹配器件（17 器件 / 168 焊盘，基线区内 **44 项未连接**，0 DRC 错误）。
  2. **Region B — 电源连接区（`X=[17.5, 31.5] mm, Y=[0.0, 7.8] mm`）**：覆盖 `U4`（`TPS62A01` Buck）、`L1`、`U5`（`LP5907` 1.8V LDO）、`U6`（0.30 mm WCSP 电量计）、`U7`/`U8`（双路 `BQ25170` 充电）、`U9`/`U10`（双路保护）、`Q1`–`Q4`/`Q_REV_RB` 功率管与检流比较环路（49 器件 / 160 焊盘，跨越 `X=30.0 mm` 机械叠高台阶及 Agent 4 `DN_PCB1_1` 定位槽禁布区；基线区内 **39 项未连接** 及 **6 项 `hole_clearance` 错误（3 个独立违例过孔）**）。

---

## 4. 固定输入对照实验量化结果（Before / After 真实差分）

完整原始指标见 `engineering/eda/benchmarks/evidence/benchmark_comparison_summary.json` 及各子目录 `qa_out/`。

| 评测维度 | R5-R6-R1 基线 | KiCad 9.0.9 + `halo_eda_exec` (Region A) | KiCad 9.0.9 + `halo_eda_exec` (Region B) | KiCad 9.0.9 补丁组合重放 (Region A+B) | `easyeda-agent v1.20.0` 离线求解对照（同输入） | LCEDA-Pro 在线连接器 |
|---|---:|---:|---:|---:|---:|---:|
| 区域内未连接项（前→后） | A: 44 / B: 39 / A+B: 94 | **44 → 12（-32，完成 72.7%）** | **39 → 28（-11，完成 28.2%）** | **94 → 48（-46，完成 48.9%）** | A: 仅 8/44 可测（36 跨层不支持）；B: 仅 18/39 可测，8 通过 / 10 `no-path` / 21 不支持 | BLOCKED（无窗口） |
| 整板未连接项（原生 KiCad 9.0.9 DRC） | 140 | **140 → 106（-34）** | **140 → 127（-13）** | **140 → 93（-47）** | 未写入实板（仍 140，**实板增量 0**） | BLOCKED |
| 原生 KiCad 9.0.9 DRC 错误数 | 10 | **10 → 10（+0 回归）** | **10 → 4（-6，区内错误清零）** | **10 → 4（-6）** | 未执行原生 DRC | BLOCKED |
| 原生 KiCad 9.0.9 短路数 | 0 | **0** | **0** | **0** | N/A | BLOCKED |
| KiCad 10.0.7 只读交叉复核 | — | — | — | **4 错误 / 0 短路 / 93 未连接（与 9.0.9 一致）** | N/A | N/A |
| 实际新增有效铜连接（Agent 1 测算） | 基线 1271 线 / 124 孔 / 0 铜区 | **+92 走线 / +18 过孔 / +1 填充 `In2.Cu` GND 铜区（+107.34 mm）** | **+51 走线 / +4 过孔 / +1 避槽 `In2.Cu` GND 铜区（+33.66 mm）** | **+143 走线 / +22 过孔 / +2 填充铜区（+141.05 mm）** | **0 实板持久化铜**（仅离线 JSON/SVG 预览，且丢失 386 条内层走线） | BLOCKED |
| 原有工程保留情况 | 100% | **1271/1271 走线、124/124 过孔、97/97 器件 100% 保留** | **1265/1271 原线 + 6 条微调重连线（0 删除连接），3 违例孔微移 0.02 mm** | **0 删除器件 / 0 丢失网络 / 0 删除有效连接** | 丢弃 386/1271 内层走线（30.4%） | BLOCKED |
| `.kicad_dru` & `.kicad_pro` 一致性 | 基准 SHA-256 | **逐字节一致（true / true）** | **逐字节一致（true / true）** | **逐字节一致（true / true）** | N/A | BLOCKED |
| Agent 1 独立质量门禁 (`zyd_qa diff`) | — | **PASS（0 违规，0 放宽）** | **PASS（0 违规，0 放宽）** | **PASS（0 违规，0 放宽）** | N/A | N/A |
| 执行耗时与步骤 | — | 1 条命令，70.61 s | 1 条命令，150.28 s | 2 条 `apply-patch`，**17.94 s** | 26 次单跳 CLI 调用，~19 s（仅单跳非联合） | 无法自动化 |
| 人工介入次数 | — | **0 次** | **0 次** | **0 次** | **需人工打开 GUI/授权才能落盘** | **需手工登录/导入 `.eext`/开权限/点弹窗** |

> **关于 Region B `hole_clearance` 修复的精准说明**：
> Region B 原有 6 项 KiCad DRC `hole_clearance` 报错（来自 3 个独立过孔 × 双向重复条目）：`OP_OUT_RB @(22.40, 3.80) → (22.38, 3.80)`、`CMP_INP_RB @(30.40, 0.60) → (30.42, 0.60)`、`CMP_INM_RR @(30.90, 7.00) → (30.92, 7.00)`。工具通过 `0.02 mm` 微步长 6 层全净距搜索将 3 个过孔各微移 `0.02 mm` 并同步平滑拉伸所连 6 条线段，直接将原生 DRC 错误从 **10 项降至 4 项**（剩余 4 项位于 Region B 之外的 `X=32.8 / 35.6`），且通过 Agent 1 `zyd_qa diff` 反作弊审计（`PASS`，`nets_lost_copper: []`）。

---

## 5. 结合 Agent 4 `MECHANICAL_INTERFACE.json` 的机械约束核验

本工具链已原生对接 Agent 4 交付的 `ZYD_HALO_MECHANICAL_INTERFACE_v1.0`（`ME-01-v1.0-CANDIDATE`）及 R5-R6-R1 CAD 约束，对基线、Region A、Region B 和 Combined A+B 执行全量机械核验（原始证据见 `engineering/eda/benchmarks/evidence/mech_*.json`）：

1. **器件高度与双面叠高**：
   - R5-R6-R1 口径：`PCB1_FRONT_30MM` 最大实测叠高 `2.60 mm <= 3.10 mm`（余量 `+0.50 mm`），`PCB1_REAR_12MM` 最大 `2.20 mm <= 2.40 mm`（余量 `+0.20 mm`），全部 **`PASS`（0 违规）**。
   - Agent 4 ME-01 口径：`PCB1_Z1_ANTENNA_FRONT`（`1.80 <= 2.45 mm`）、`PCB1_Z2_CORE_FRONT`（`2.60 <= 3.35 mm`）、`PCB1_Z3_SPEAKER_OVERLAP_REAR`（`2.20 <= 2.70 mm`），全部 **`PASS`**。
2. **PCB 边界与板边净距**：所有新增走线、过孔与铜区均满足 `>= 0.20 mm` 原生规则，且新增 `In2.Cu` 铜区主动内缩 `0.30 mm` 以同时满足 Agent 4 的 `0.25 mm` 板边建议。
3. **禁止布局/禁布区核验（跨 Agent 重要发现）**：
   - **`ANT1` 射频禁布区（`X=[0, 5.25], Y=[0, 4.10]`）**：Region A 新增 `In2.Cu` 铜区边界从 `X=5.35 mm` 起步，**0 侵入**。
   - **Agent 4 新增 `DN_PCB1_1` 顶边定位槽禁布区（`X=[18.65, 20.35], Y=[0, 0.70]`）**：
     - 本工具链在 Region B `In2.Cu` 铜区自动生成 8 顶点避让凹口多边形（`Y=0.75 mm` 绕过 `X=18.60..20.40 mm`），且路由器障碍表自动避开该槽区，**EDA-01 新增铜层对 `DN_PCB1_1` 侵入数为 `0`**。
     - **对 Agent 0 与 Agent 4 的跨窗口提示**：`mechanical_guard.py` 实测发现 **R5-R6-R1 原有基线**已有 **8 条既有走线/过孔**（`OP_OUT_RB`、`GND` 等位于 `X=18.65..20.00, Y=0.40..0.50`）落入 Agent 4 新提案的 `DN_PCB1_1` 定位槽区（基线 `8` 项 → Region A `8` 项 → Region B `8` 项 → Combined A+B `8` 项，增量 **`0`**）。建议 Agent 0 与 Agent 4 在 R5-R6-R2 协同确认是否调整 `DN_PCB1_1` 槽位（例如移至无铜区）或改线避让。

---

## 6. 回归测试与可复用交付清单

- **自动化回归测试**：`engineering/eda/tests/test_eda_toolkit.py`（6 项端到端测试覆盖 CLI 探测、机械越界自动回滚、Region A/B 规则与零删线不变量、选择性补丁 `dry-run` 与组合重放、原理图原生 ERC）。
- **跨窗口交付目录**：
  - `engineering/eda/EDA_EXECUTION_API.md` — Agent 0 完整调用规范
  - `engineering/eda/TOOL_CAPABILITY_AND_BENCHMARK.md` — 本能力与对照报告
  - `engineering/eda/skills/halo-eda-executor/` — 可直接复用的 Agent Skill（含 Windows→WSL 封装脚本）
  - `engineering/eda/tools/` — 完整可执行自动化源码（`halo_eda_exec.py`、`router_6l_hdi.py`、`mechanical_guard.py`、`qa_bridge.py`、`patch_engine.py`、`easyeda_offline_bench.py`、`run_eda01_benchmarks.py`）
  - `engineering/eda/patches/` — 3 份可由 Agent 0 选择性 `dry-run`/按网络过滤应用的 JSON 补丁（不直接合并测试 PCB）
  - `engineering/eda/benchmarks/` — 冻结基线副本、Region A/B/A+B 测试工程副本、EasyEDA 离线对照实测数据、原生 DRC/ERC 与 Agent 1 / Agent 4 验证原始证据
