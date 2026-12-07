# ZYD HALO ME-02｜精细联合装配总结、待输入清单与 Gate 建议

- **执行窗口 / 分支**：`04_ME` / `agent/me-02`（独立成果目录 `mechanical/`；**未修改任何 PCB 或仓外文件**）
- **基线锚点**：`origin/main = f5246ac7ec02c99c6141a1f518358347410feaa0`；`R5-R6-R2 MASTER = 366076e02ee057fcca0ee8e22cde7943366c8b95`（ZIP SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`）
- **治理状态**：`CANDIDATE / NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / WAIT_SNAP-1 & WAIT_FINAL`
- **历史 38 项 Gate 总态（不擅自篡改）**：`6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`（D08 未批准；不发起 INT-03 / 不投板 / 不采购）

---

## 1. ME-02 分项验证总表（严格采用 `PASS / FAIL / BLOCKED / NOT_RUN`）

| 类别 | 检查项 | 实测结果与证据文件 | 结论 |
|---|---|---|---|
| **历史继承** | T03 247 项名义包络检查 | 未重复计算，原样继承 | `INHERITED_PASS_NOT_RERUN` |
| **Phase A（无依赖）** | R6-R2 未改 PCB1 `J_TAIL_1` vs `SPK_R_0712` | FreeCAD 1.1.3 实测实心干涉 **`5.9598 mm³`**（包络上限 `6.9966 mm³`），`ME02_PHASE_A_CAVITY_RELIEF_TRADE_STUDY.json` | **`FAIL`**（原态 R6-R2 确认失败） |
| **Phase A（无依赖）** | R6-R2 未改 PCB1 `J_TAIL_1` vs `MK1` 声学密封圈 | B.Cu `y=2.01..5.79` 与 MK1 `Ø2.20` 密封圈重叠 **`1.0492 mm³`**（距离 `0.00 mm`） | **`FAIL`**（板内冲突，壳体无法代解） |
| **Phase A（无依赖）** | R6-R2 未改 PCB3 `USB4110-GF-A` 沉板槽 | `PCB3 Edge.Cuts` 为实心矩形，缺 `9.10×4.65 mm` U 槽 | **`FAIL`**（需 `ECO-ME-02`） |
| **Phase A（机械先行）** | Option M1 纯 X 向减壁方案（原后腔） | 最小壁厚跌破 `0.80 mm` DFM 底线，`WC = -0.31 mm`，MK1 仍被遮挡 | **`FAIL`** |
| **Phase A（机械先行）** | Option M2 前移扬声器腔 + 后导声管（零 PCB 改动） | `J_TAIL_1` vs `SPK_R` 降至 **`0.0000 mm³`**（轴向 `+0.30 mm`），但残留 MK1 遮挡与 Q3/Q4 `WC = -0.15 mm`（RSS `+0.061 mm`） | **`BLOCKED`**（碰撞归零但仍需 Pre-SNAP-1 ECO 闭环 MK1 与 WC） |
| **Phase A（目标态 CAD）** | ME-02 静态 B-Rep 目标全检（`Z1..Z7`，含 R6-R2 `0201=0.33 mm`） | **860 对**新增/变化几何实测碰撞 = **`0`**（`ME02_INTERFERENCE_KINEMATICS_REPORT.json`） | **`PASS`**（CAD 目标态；待 `SNAP-1` 实板复核） |
| **Phase A（RF/运动学）** | `ANT1` RF 净距 | 距钛铰链 **`3.181 mm`**、APG 石墨 **`2.150 mm`**、铰链 FPC **`1.040 mm`** | **`PASS`** |
| **Phase A（运动学）** | 单臂 0/30/60/88/90° 折叠 + 88°/88° 双臂共折 | 全角度 **`0.0000 mm³`** 碰撞；90° 距 A1 光机预留 **`1.186 mm`**；双臂 88°/88° 净距 **`0.226 mm`**（同轴 `±5.0°` 倾角） | **`PASS`**（运动学几何；实体疲劳未验） |
| **Phase A（快拆/FPC）** | 8-Pin 快拆 0/2/5/12 mm 拔出轨迹 + IPC-2223 弯折应变 | 拔出碰撞 **`0.0000 mm³`**；动态铰链 `12 µm RA` 中性轴铜应变 **`0.279–0.324% ≤ 0.35%`**（`R = 1.85–2.15 mm ≥ 1.65 mm`） | **`PASS`**（几何与解析；实体插拔/10k 疲劳未验） |
| **Phase A（公差）** | 14 链 WC & RSS 公差栈 | 12/12 主方案链 WC+RSS 全过；历史 PA12 MJF（`TOL-01A`, `-0.20 mm`）与 M2 纯机械腔（`TOL-03B`, `-0.15 mm`）均定量证实 | **`PASS`**（主方案；其中 `TOL-05/06/07/09` 依赖 `RFQ-01/03/05` 回执） |
| **Phase A（质量与质心）** | A0 `MECH-05` 质量与质心（`PACK-149`） | A0 净重 **`40.091 g`**，+8% 裕量 **`43.298 g ≤ 50.0 g`**（余量 `6.702 g`），`CoG = (+0.80, -39.71, -4.67) mm`（鼻托 64.2% / 耳廓 35.8%）；**置信度：70.7% CAD B-Rep / 4.5% 规格书 / 24.8% 未称重 RFQ 暂估** | **`PASS`**（CAD 解析估算；实物称重 `NOT_RUN`） |
| **Phase A（A1 光学预留）** | A1 双目光学预留与投影质量 | 保留 `16.0×14.5×7.2 mm`（±2 mm 可调）双目槽 + `2× DF40C-20DP`；未验证 `11.30 g` 占位下 A1 投影 `44.83 g / 48.42 g (+8%)` | **`BLOCKED`**（独立光学仓参数未冻结，严禁锁定） |
| **Phase C（`SNAP-1`）** | `SNAP-1` 真实三板联合装配重算与全检 | 远端尚未发布 `SNAP-0`/`SNAP-1`/`BASELINE_LOCK.json`/`HARDWARE_INTERFACE.json` | **`BLOCKED` (`WAIT_SNAP-1`)** |
| **Phase D/E（`FINAL`）** | `FINAL` 最终装配签收与最终包打包 | 依赖 `00` 发布 `FINAL` 候选包及 `06_QA` 联合冻结 | **`BLOCKED` (`WAIT_FINAL`)** |
| **实物验证边界（红线）** | 结构强度、跌落冲击、10,000 次铰链/FPC 寿命、开放声学 SPL/漏音、35 ℃ 壳温、实物称重、佩戴舒适度 | 尚无实物样机测试数据 | **`NOT_RUN`**（严禁宣称通过！） |

---

## 2. 跨窗口明确待输入清单（`WAIT_SNAP-1` / `WAIT_FINAL`）

| 阻塞标签 | 责任窗口 | 缺失输入资产 / 决策 | `04_ME` 收到后动作 |
|---|---|---|---|
| **`WAIT_SNAP-1`** | **`00`** | 1) 发布 `contracts/BASELINE_LOCK.json` 与 `contracts/HARDWARE_INTERFACE.json`；<br>2) 批复并落地 [`PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json`](../PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json)（`ECO-ME-01A` 或 `01B`、`ECO-ME-02` 沉板槽、`ECO-ME-03` MK2、`ECO-ME-04` 定位缺口/NPTH/ANT1、`ECO-ME-05` 限高锁）；<br>3) 提交 `SNAP-1` 官方三板 `.kicad_pcb`。 | 运行 `sync_pcb_snapshot.py` + `build_halo_me02_assembly.py --snapshot ...` + `run_me02_verification_suite.py`，核销 5.960 mm³ 干涉与 USB-C 沉板槽，发布 Phase C 实测报告。 |
| **`WAIT_RFQ`** | **`05_SCM`** | `RFQ-01..05` 供应商正式 STEP 模型、实测称重与报价回执（`GRP220535/550` 含 PCM 长度、`LP400718`、`MECH-11` 8P Pogo 针高、`MECH-05` 壳体实价、`0712` 扬声器尺寸与 SPL）。 | 将 `24.8%`（`9.95 g`）`INTERIM_ENVELOPE_MODEL` 升级为 `REAL_COMPONENT_MODEL`，关闭 `TOL-05/06/07/09` 的供应商假设项。 |
| **`WAIT_OPTICAL`** | **独立光学项目** | A1 光机/波导尺寸、视场角、热功耗与真实质量（当前保持解锁 `TBD`）。 | 仅在独立光学仓正式冻结后调整 `SA01` 可调光学安装面。 |
| **`WAIT_FINAL`** | **`00` + `06_QA`** | 发布 `FINAL` 冻结前工程包与联合 QA 门禁评审指令。 | 执行最终 FreeCAD 1.1.3 签收复验并交付最终候选装配包。 |

---

## 3. 剩余风险与 Gate 建议

1. **P0 阻断风险（`SNAP-1` 前必解）**：R6-R2 未改 PCB1 存在 `5.960 mm³` 扬声器硬干涉及 `MK1` 声孔遮挡、PCB3 缺 `USB4110` 沉板槽 — **建议 `00` 直接采纳 `ECO-ME-01A + ECO-ME-02`**（一次性恢复 `+0.62 mm WC`、`+2.25 mm` MK1 净距与 USB-C 可装配性）。
2. **P1 质量置信度风险**：A0 总重中 **`24.8%`（9.95 g）** 来自尚未称重的 5 组 RFQ 模组，且 A1 投影（`48.42 g +8%`）高度敏感于独立光学仓未来质量（若光学模组超出 `11.3 g`，将逼近或突破 50 g 上限）。
3. **P1 左腿堆叠裕量风险**：`TOL-06`（`SPK_L 2.00 + BAT_L_BASE 2.62 + L_QR_FPC 0.15 = 4.77 mm` vs `5.15 mm`）WC 仅 `+0.03 mm`，需在 `RFQ-01/05` 回执后确认是否启用局域 `0.25 mm` 外壁电芯膨胀让位槽。
4. **Gate 建议**：
   - 保持 38 项历史 Gate 总态（`6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`）不变，**不提前关闭任何依赖实物样机或供应商报价的 Gate**（`G13/G14/G15/G16/G18/G19/G21/G26/G30/G32/G34`）；
   - 待 `00` 交付 `SNAP-1` 并通过 `04_ME` Phase C 复验后，可申请将几何/公差相关候选条目（`G19/G34` 几何子项）推进至 `CONDITIONAL_PENDING_RFQ04`；实物验证类 Gate 必须留待实物样机实测。
