# ZYD HALO｜IC01-R1-D-VERIFY-04 机械闭环及 D09-W01 实际减重交付总结

- **执行窗口**：`04-机械结构及装配-ME`
- **工作分支 / PR**：`agent/me-02`（PR #9，状态 `OPEN`，未合并 `main`）
- **机械签认结论**：**`CONDITIONAL_PASS`**（`0` 硬干涉、`ME-R1C-01..06` 及 `ECO-ME-THERMAL-01` 全部关闭、`D09-W01` 实装 CAD 净减重 `-2.222 g` SLA / `-3.339 g` 互斥 TR90；因 2 项非阻塞 P2 建议、待锁定供应商 STEP/实物称重 `RFQ-01/02/03/05` 及未测物理试验 `G13/G16/G17/G26/G29/G32/G33 NOT_RUN`，不宣称最终投产冻结 PASS）

---

## 1. 绑定固定输入基线与原文件哈希

| 基线锚点 | 绑定 Commit / 文件 | SHA-256 校验 |
|---|---|---|
| 中央管理基线（`IC01-R1-D`） | `5598c9f9df619263907b5635363e2d331b556205` | Git commit verified |
| MASTER 唯一硬件输入 | `3d4ce32749dae698642bde1d545bfbd4ad7fc2ce`（330 封装 = 324 实体 + 6 非实体） | 见下三板哈希 |
| `PCB1_Right_Main_r6r3_eco_staging.kicad_pcb` | 176 封装（171 实体 + 5 非实体） | `15062d13518508d0602f02630f463ad74dbcf2935682dc5fcc52d344538f8b60` |
| `PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb` | 138 封装（137 实体 + 1 非实体） | `80d1f8a5440f86caf36b4515626973bb65bb094065cbd4a939cd0ac459d03ece` |
| `PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb` | 16 封装（16 实体 + 0 非实体） | `6353f0922ba8000adfafa51beb469c63c50620b6f0264573c2703b8ee86ea2b6` |
| `D09_W01_OPTICAL_MASS_FREEZE.md` | `af25bfe334c0956e6bb05fea59387adff6a54eff` | `8de1e31c080026f7b8bf525e2d48696810fbcba8d315d17b859726642be5196c` |
| 本窗口起始基线 | `03612870b6f33c5854a4080fc176f814b948004c` | Git commit verified |

---

## 2. M01 受影响机械工程独立验收结果（FreeCAD 1.1.3 原生 B-Rep）

- **330 封装全量核实**：`324` 实体 3D 模型 + `6` 项真实非实体板级特征（`PCB1: H_MK1_ACOUSTIC, TP_BOOT0, TP_EN_RST, TP_U0TX, TP_U0RX`；`PCB2: H_MK2_ACOUSTIC`）。
- **零硬干涉验证**：
  - 器件 vs 结构/电池/FPC/扬声器/热膜：**`0 / 2,678` 干涉**（`0.0000 mm³`）
  - 同板器件 vs 器件：**`0 / 12,133` 干涉**（`0.0000 mm³`）
  - ME-02 整机定向静态装配：**`0 / 1,084` 干涉**；0°–90° 单臂折叠 `5/5 PASS`；88°/88° 双臂嵌套 `+0.226 mm PASS`；快拆 0–12 mm 拔插 `4/4 PASS`；**主公差链 `19/19` WC 全部 PASS**。
- **缺陷闭环**：`ME-R1C-01..06`、`ECO-ME-THERMAL-01`、`SCM-R1C-01`（`LGA7_DMM4026_B_I2S_IPC.kicad_mod` 360° 封闭 GND 声学密封环）、`CSD85301Q2` 底部双漏极散热焊盘及 `+16` 颗硬件快卸器件全部核实关闭/通过。
- **3 处板边警示独立复核 + 新增 P2 建议（均无干涉、非阻塞）**：
  - `PCB1:R_HYS_RB` 与 `R_GSREV_RB` 实为 `HALO_R6R2:PASSIVE_0201` 旋转 90° 后水平封装，实际板边裕量 **`0.450 mm` PASS**（00 脚本误按未旋转估算）。
  - 确认 0.30–0.35 mm 提示：`PCB3:J_TAIL_3 (0.310 mm)`、`PCB2:Q_SHED_L (0.330 mm)`。
  - **新增 P2 建议**：`ECO-ME-R1D-01`（`PCB2:Q_OFF_LR` 本体板边 `0.270 mm < 0.30 mm`，焊盘 `0.420 mm PASS`，建议北移 `0.08 mm`）；`ECO-ME-R1D-02`（`PCB1:C3` B.Cu `0.90 mm` 高度监控，距扬声器 `+0.150 mm` 无干涉，随 `RFQ-05` 跟踪）。

---

## 3. M02 D09-W01 实际 CAD 减重与 A1 三档光学预算（无重复扣减）

- **同版 `3d4ce327` 未减重基线**：`PACK-142` A0 净重 `39.445 g`（`+8% = 42.601 g`）；`PACK-149` A0 净重 `39.995 g`（`+8% = 43.195 g`）；A1 被替换件（演示镜片 + 光学仓盖）= `6.5614 g`。
- **实装 FreeCAD 1.1.3 CAD 减重项**：前镜框内部 4× 筋格掏空 + 光学仓顶盖掏空 + 鼻梁双槽 + 下镜圈收薄（`-17.94%` 体积，外观 100% 不变，SA01 干涉 `0/12`）+ `0.65 mm` 眉框后盖 + 气垫中空硅胶鼻托 + 6 颗 `Ti-6Al-4V` 微螺钉（主/副镜腿与四电池 100% 保持基线）：
  - **Track `W0-SLA`（零开模 SLA，实装 CAD）**：净减重 **`-2.222 g`**
    - `PACK-142` A0 = `37.223 g` 净 / `40.201 g (+8%)`
    - `PACK-142` A1（6 g / 7 g / 8 g 光学）：净重 **`36.662 / 37.662 / 38.662 g`**；`+8%` = **`39.595`（`<40 g` PASS!）/ `40.675` / `41.755 g`**（均远低于 `50 g` 门禁 `8.25–10.41 g`）
  - **Track `W1-TR90`（互斥 EVT 模塑 TR90 `1.01 g/cm³`，同 CAD 几何）**：净减重 **`-3.339 g`**
    - `PACK-142` A0 = `36.105 g` 净 / `38.994 g (+8%)`（`<40 g`!）
    - `PACK-142` A1（6 g / 7 g / 8 g 光学）：净重 **`35.544 / 36.544 / 37.544 g`**；`+8%` = **`38.388`（`<40 g` PASS!）/ `39.468`（`<40 g` PASS!）/ `40.548 g`**（距 `50 g` 裕量 `9.45–11.61 g`）
  - 若独立光学 6–8 g 预算不含光机安装支架/垫片/螺钉，需另计 `+0.15 ~ +0.25 g`（已单列登记）。

---

## 4. M03 刚度与热耦合回归 + 核心交付清单

- **结构刚度解析回归**：上眉框掏空槽中部保持 `74.6%` $I_{yy}$、加强筋 `100.0%`、鼻梁中央脊柱 `92.5%` $I_{yy}$ / `95.7%` $I_{zz}$、光学仓顶盖 `95.2%` $I_{yy}$、铰链根部 `100.0%`。
- **热耦合复核**：`TH_SKIN_R` 轴向距 `U1` **`4.850 mm`**，距 `Thermal_Skin_Liner_R` **`2.260 mm`**（距 `Inner_Cover_R` `2.600 mm`），FW-02 需在 G26 实测阶段标定 `1.5–3.5 °C` 基板-外壳温差偏移。
- **核心交付文件**：
  - 真实可编辑 CAD：`cad/ZYD_HALO_ME02_Master_Assembly.FCStd`、`cad/ZYD_HALO_ME02_Master_Assembly.step`、`cad/subassemblies/SA01..SA06.step`、`manufacturing/stl_a0_zero_tooling/*.stl`
  - **真实 CAD 渲染图**（直接源自 `.FCStd` B-Rep 实体，非 AI 概念图）：`drawings/CAD_VIEW_01_EXTERIOR_D09W01.png`、`drawings/CAD_VIEW_02_INTERNAL_STACKUP_330FP.png`、`drawings/CAD_VIEW_03_EXPLODED_ASSEMBLY.png`
  - 2D 工程图：`drawings/DWG_01..DWG_06.{png,svg,dxf}`
  - 签认/质量/热/接口证据：`ME_SIGNOFF.json`、`ME_ECO_CLOSURE.csv`、`PCB_CAD_COORDINATE_MATCH.csv`（330 行）、`WEIGHT_BUDGET.csv`、`VOLUME_UTILIZATION.csv`、`D09_W01_MASS_REDUCTION_REPORT.md`、`THERMAL_STACKUP_DELTA.md`、`ME_KEEP_OUT_AND_HEIGHT.json`、`ME_INTERFACE_v2.2.json`、`MECHANICAL_INTERFACE.json`、`reports/ME02_IC01_R1D_MASTER_3d4ce327_AUDIT.json`、`reports/SHA256SUMS.txt`
