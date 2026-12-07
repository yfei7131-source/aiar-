# ZYD HALO｜IC01-R1-L-04（04_ME）增量机械、热路径、质量及隔离占位签认摘要

- **执行窗口**：`ZYD-HALO-04-ME`｜**任务编号**：`IC01-R1-L-04`｜**日期**：`2026-12-08`
- **仓库与分支**：`https://github.com/yfei7131-source/aiar-`｜`agent/me-02`｜**起始 HEAD**：`62182daf8f9974387442a0b2f643472c5f30d0a0`｜**PR**：`#9`（`OPEN`，禁止合并）
- **写域边界**：仅新增 `engineering/me/ic01_r1l/`；正式 PCB、MASTER `ic01_r1k_closure` / `isolated_h00b_candidate`、`mechanical/`、`ic01_r1g/`、`ic01_r1i/` 均 **100% 只读未改动**。
- **综合裁定**：**`CONDITIONAL`**（`NOT FROZEN / NOT FOR FAB`｜`formal_routing_authorized=false`｜隔离占位研究，非已布线正式板，实物称重/温升/装配门禁均 `NOT_RUN`）。
- **继承治理基线**：`DEC-25～28`、`D01–D09/D09-W01`；38 项门禁 `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`；`AR 40%`、`A0 75%`、正式 `2/11 = 18.2%`、历史 `82/100`；`D08-B` 未批、`DEC-11` 未选、`SNAP-1 BLOCKED`、`FINAL` 未生成。

---

## 一、固定输入锁定（全部 SHA-256 核验通过）

| 输入项 | 固定提交 | SHA-256（前 16 位） |
|---|---|---|
| 中央 R1-L 任务规划 (`TASK_PLAN_AND_PROMPTS.md`) | `7210a79f` | `00564d69919091b8` |
| 中央 R1-K 联合验收 (`CENTRAL_REVIEW.md`) | `ce43c27e` | `5a60127ad6143299` |
| MASTER R1-K 影响报告 (`K03_REGRESSION_COST_AND_IMPACT_REPORT.json`) | `1db37ef3` | `765c6514e299e94f` |
| MASTER R1-K `K01` / `K02` / `SIGNOFF.json` | `1db37ef3` | `fb455e7d` / `db6cc421` / `b92a6731` |
| H00-B 隔离工程三板 (`PCB1=190 / PCB2=139 / PCB3=16`) | `cd301564` | `8a6e970a` / `3f322211` / `86c5c84f` |
| 历史 ME R1-I (`SIGNOFF` / `OPTION_C_CSV` / `MASS_CSV`) | `62182daf` | `fb8fdd07` / `33696af7` / `ca7df57e` |
| 固定历史主装配 CAD (`ZYD_HALO_ME02_Master_Assembly.FCStd`) | `b5f29ffe` | `38106ca022b848c7` |
| 光学质量冻结基线 (`D09_W01_OPTICAL_MASS_FREEZE.md`) | `af25bfe3` | `8de1e31c080026f7` |

原生工具核验：**FreeCAD `1.1.3`**（`/mnt/d/ZYD-Toolchain/freecad/bin/python -u -B`，退出码 **`0`**）。

---

## 二、T01｜新器件真实最大封装与数量对账

1. **封装总数勘误（vs MASTER `K03` 文本）**：
   - `K02-B` 在 `PCB1` 实际新增 **10 颗**（`+2` IC：`U39`/`U40`；`+2` `0402`：`R_VM1`/`R_VM2`；`+6` `0201`：`R_H12`, `C_H12`, `R_U40_1`, `R_U40_2`, `C_U40_CT`, `C_U39`），删除 H00-B `4` 颗 `0201`（`R_VREFG_RC`, `C_VREFG`, `R_VREFG_1`, `R_VREFG_2`），**`PCB1` 实际净增 `+6` 封装（`190 → 196`，三板 `345 → 351`）**（修正 MASTER `K03` 第 158 行遗漏 `+2× 0402` 而误写为 `net +2 passives +2 ICs` 的口径）。`K03-D` 相对 R1-I Option C 新增封装数为 `0`。
2. **原厂保证最大尺寸与工艺核验**：
   - **`U39 TI TPS3808G25DRVR`** (`WSON-6 DRV0006A`)：**`2.10 × 2.10 × 0.80 mm MAX`**，`0.65 mm` 间距，底部 GND EPAD (`~1.0×1.3 mm`)，IPC 焊盘 `2.20×2.20 mm`、Courtyard `2.50×2.50 mm`，普通通孔 4 层兼容（免 POFV/HDI）。
   - **`U40 TI TPS3897ADRYR`** (`USON-6 DRY0006A`)：**`1.50 × 1.05 × 0.60 mm MAX`**，`0.50 mm` 间距，无 EPAD，NSMD 焊盘 `1.65×1.20 mm`、Courtyard `1.90×1.45 mm`，普通通孔 4 层兼容。
   - **`4× TI TLV9021IDCKR`** (`SC70-5 DCK0005A`，`U15/U18/U31/U34`)：**`2.20 × 2.40 × 1.10 mm MAX`**（比 `MCP6566` `1.00 mm` **高 `+0.10 mm`**）。**重要边界登记 `R1L-ME-PIN-01`**：04_ME 仅签认机械封装外廓，**不假定也不签认 `TLV9021IDCKR` 与 `MCP6566T-E/LT` 引脚 100% 兼容**，电气引脚及排序核查明确移交 `01_QA`（`IC01-R1-L-01`）。
   - **`R_VM1/R_VM2` 与 `16× 0402`**：按多源保守最大包络 **`1.05 × 0.55 × 0.40 mm MAX`**（Yageo `RT0402` `0.35 mm MAX`）核算。
   - **`C_H12` (`Murata GRM033R60J105MEA2D`)**：**`0.65 × 0.35 × 0.35 mm MAX`**；**`4× C_INP_T` (`Murata GRM0335C1H221JA01D 220pF C0G`)**：`0.63 × 0.33 × 0.33 mm MAX`（同 `0201` 封装）；**`4× R_HYS` (`Yageo RC0201FR-0710ML 10M`)**：`0.63 × 0.33 × 0.28 mm MAX`（复用既有 SKU）。

---

## 三、T02｜FreeCAD 1.1.3 增量 3D 碰撞、最坏公差与饱和度结论

### 1. 否决 MASTER 未经 3D 验证的 `U39` 区域假设（原生 B-Rep 实测）
MASTER `K03` 假定 `U39` (`0.80 mm MAX`) 可放 `F.Cu (<=1.07mm APG_R)` 或 `B.Cu Z1 (<=0.90mm)`，FreeCAD 1.1.3 实测均**不通过**：
- **`F.Cu` 基线 `APG_R` 下方**：名义净距 `0.270 mm` → 线性 WC **`-0.055 mm` FAIL**（重演 `R1G-ME-TOL-01A` 软干涉）。
- **`B.Cu Z1` 前端**：距 `HINGE_FPC_DYN_R` 名义仅 **`0.090 mm`** → 线性 WC **`-0.230 mm` FAIL**（RSS `-0.083 mm` FAIL）。
- **`B.Cu Z3` 后端** (`x=31.0..38.0`)：与 `TAIL_FPC_10P_R` 直接发生 **`0.0105～0.0298 mm³` 3D 硬碰撞**，且距 `SPK_R` 仅 `0.250 mm`。

### 2. 隔离占位研究解（196-FP `PCB1` + 139-FP `PCB2`，零依赖未批 `B2`）
- **历史 13 颗 R1-I 迁移 `0201`**：**`13/13` 完整保留未触动**（`OverlapWithR1I_13 = []`）。
- **`U39` 选定研究位**：`PCB1 F.Cu (5.05, 6.00)`（位于 `APG_R` 前缘 `x=6.50` 之前 **`0.483 mm`** 且位于 `ANT1` 禁布区 `y=3.80` 之北，**无需依赖未批 `B2` 或新开 `APG` 切口**）→ 距刚性 `A0_Temple_R_Outer_Body` 名义 `0.400 mm`、线性 WC **`+0.110 mm` PASS**（RSS `+0.262 mm`）。同时诚实登记 **`R1L-ME-SAT-01` / `R1L-ME-ROUTE-01`**：因后段功率区 (`x=28..42 mm`) 已完全饱和，`U39` 距 `U19` `30.651 mm`、距 `U38` `36.035 mm`（跨越 `U1` 数字区），后续正式二次布局须经走线/噪声/SI 评审。
- **`U40` 选定研究位**：`PCB1 B.Cu (37.25, 6.67) rot=90`（`Z3 TAIL_FPC` 外侧，距 `U19` 仅 `1.787 mm`）→ 距 `TAIL_FPC_10P_R` `0.432 mm`（WC **`+0.192 mm` PASS**），距 `SPK_R` `0.450 mm`（WC **`+0.210 mm` PASS**）。
- **`4× TLV9021IDCKR` (`1.10 mm MAX` + `0.06 mm` WC 焊料)**：原位 `B.Cu Z2` 全部通过——`PCB1:U15/U18` 最差 `0.800 mm` 净距（WC **`+0.490 mm` PASS**，距 `Thermal_Skin_Liner_R` `1.710 mm`）；`PCB2:U31/U34` 最差 `0.950 mm` 净距（WC **`+0.640 mm` PASS**，距 `Thermal_Skin_Liner_L` `1.560 mm`）。
- **新增与局部迁移统计**：移动 **0 颗 IC / 连接器 / MOSFET / 二极管 / 晶振 / 传感器 / RF 匹配件**；仅局部重排 `12` 颗 `0201`（`C_X1/C_X2` 优先保留于 `F.Cu` 紧邻 `Y1` `2.36/3.22 mm`）+ `2` 颗裸铜测试焊盘 (`TP_U0RX/TX`)。
- **全量 3D B-Rep 碰撞结果（65 颗受影响/携带器件）**：
  - 器件 vs 结构件（Guaranteed MAX）：**`0 / 581`**；器件 vs 结构件（MAX + WC 焊料）：**`0 / 581`**。
  - 器件 vs 同面邻近器件：**`0 / 4,910`**；全部 8 条选定公差链线性 WC **`+0.110 ～ +0.640 mm` 全部 PASS**。
- **返修与制造提示（`R1L-ME-RWK-01`）**：全部满足 IPC-7351B（`minPadGap ≥ 0.150 mm`, `minCrtGap ≥ 0.000 mm`），但 `U39 (0.400 mm to C_X1)`、`U15 (0.265 mm)`、`U18 (0.345 mm)`、`U31 (0.375 mm)`、`U34 (0.300 mm)` 本体间距 `<0.50 mm`，实验热风返修需 Kapton 隔热，底部 EPAD `U39` 与 DSBGA `U38` 建议 AXI（成本归 `05_SCM`）。
- **严格保留的历史未关闭项（未提前关闭）**：
  - `R1I-ME-DSBGA-01`（`U38` 距 `PCB1` 后缘 `x=42.0` 仅 `0.545 mm`，禁邮票孔/V-cut 分板）
  - `R1I-ME-APG-01`（`APG_R` 3.0 mm 避让 Z 对位 WC `-0.080 mm`）与 `R1I-ME-APG-02`（`0.40 mm` 底部脆弱撕裂筋）
  - **`APG_R Variant B2` (`Y=-50.30 mm`) 保持未批准状态**（本轮方案不依赖 B2）。

---

## 四、T03｜局部热路径与绝缘评估

- **净功耗实际下降**：`K02-B + K03-D` 较 `H00-B + Option C` 稳态电流净降 **`-300.23 µA`（`-1.141 mW @ 3.8 V`）**（`4× TLV9021` 节省 `-328 µA`，`U39 2.4 µA + U40 5.5 µA + 分压净增 +19.87 µA` 仅增加 `+27.77 µA`）。
- **新增局部自发热可忽略**：`U39 <0.02 mW`（自温升 `<0.004 °C`）、`U40 <0.04 mW`（自温升 `<0.012 °C`）。`U39` 距 `TH_SKIN_R` `10.284 mm`、距 `U1` `5.562 mm`（位于 `APG_R` 导电石墨外 `0.483 mm`，与绝缘 PA12/TR90 外壳留有 `+0.110 mm` WC 空气绝缘层）；`U40` 距 `U1` `27.191 mm`、距 `TH_SKIN_R` `22.411 mm`，`APG_R` 对所有主热源 (`U1/U4/U7/U8/U10`) 覆盖 100% 保持不变。
- **诚实边界**：仅几何/解析评估，未执行 3D 瞬态热 FEM 与实物温升测试，**`G26`（≤41 °C）保持 `NOT_RUN / BLOCKED`**。

---

## 五、T04｜独立整机质量账本（`ME_R1L_MASS_LEDGER.csv`）

- **增量质量**：`K02-B + K03-D` 较 R1-I (`H00-B + OptC`) 净增 **`+0.0176 g`**（统一目录口径：`U39 +10.0 mg`, `U40 +3.0 mg`, `2× 0402 +4.0 mg`, 净 `+2× 0201 +0.6 mg`, `4× TLV9021 / 10M / 220pF = 0.0 mg`；原厂参考值 `+0.0145 g`）；相对 R1-G `79fe8d93` 累计净增 **`+0.0486 g`**（不含未批 `APG` 切口；含未批 B1b `-0.0026 g` 之 `+0.0460 g` 在 CSV 中严格分列，不重复叠加）。
- **核心配置（不含未批 APG 切口，W0-SLA / W1-TR90 互斥，`+8%` 裕量仅乘一次，A1 含机构件默认 `FIX_INCL`）**：

| 结构/电池方案 | A0 净重 (g) | A0 含 +8% (g) | A1-6g 含 +8% (g) | A1-7g 含 +8% (g) | A1-8g 含 +8% (g) | ≤50g / <40g（模型） |
|---|---:|---:|---:|---:|---:|---|
| `W1-TR90` + `PACK-142`（优先） | 36.1716 | **39.0653** | **38.4590** | **39.5390** | 40.6190 | ≤50g PASS；A0/A1-6g/7g `<40g` |
| `W0-SLA` + `PACK-142`（优先） | 37.2892 | 40.2723 | **39.6660** | 40.7460 | 41.8260 | ≤50g PASS；A1-6g `<40g` |
| `W1-TR90` + `PACK-149`（备选） | 36.7216 | **39.6593** | **39.0530** | 40.1330 | 41.2130 | ≤50g PASS；A0/A1-6g `<40g` |
| `W0-SLA` + `PACK-149`（备选） | 37.8392 | 40.8663 | 40.2600 | 41.3400 | 42.4200 | ≤50g PASS；均 `>40g (+8%)` |
| `BASE_A0` 未减重 + `PACK-142` | 39.5109 | 42.6718 | 42.0655 | 43.1455 | 44.2255 | ≤50g PASS；均 `>40g (+8%)` |

> **诚实边界**：以上均为 CAD/BOM 理论模型，**绝不冒充实物秤量**；`G13/G16` 实物称重、`G26` 温升、`G33` 跌落刚度、`G32` 铰链/FPC 疲劳、`G29/G17` 声学/QR 测试均保持 **`NOT_RUN / BLOCKED`**。

---

## 六、T05｜可复现增量 CAD / STEP 与交付清单

全部交付物仅位于 `engineering/me/ic01_r1l/`：
1. `HALO_R1L_Isolated_K02B_K03D_Study.FCStd`（`112,554 B`）与 `HALO_R1L_Isolated_K02B_K03D_Study.step`（`740,757 B`，FreeCAD `Part.read()` 回读核实 `83` 实体、`1136.395 mm³`）——明确标注 `ISOLATED_STUDY / NOT_FOR_FAB`。
2. `K02B_K03D_ISOLATED_PLACEMENT_STUDY.csv`（65 项逐件坐标、保证最大包络、焊盘/Courtyard/返修净距、3D 最近结构件距离）。
3. `ME_R1L_K02B_K03D_VERIFICATION.json`、`ME_R1L_MASS_LEDGER.csv`、`FREECAD_NATIVE_R1L.log`、`CAD_VIEW_R1L_K02B_K03D_VERIFICATION.png`、`run_me_ic01_r1l_verify.py`、`PREFLIGHT_CHECK.json`、`R1L_INPUT_LOCK.json`、`SIGNOFF.json`、`DELIVERY_SUMMARY.md`。

---

## 七、待审批事项（Owner / 中央决策）

1. **禁止正式 ECO / 布线 / 投板 / 冻结结构**（`formal_routing_authorized=false`）。
2. **PCB1 `U39` 路线决策**：接受前部 `F.Cu (5.05, 6.00)` 方案并纳入后续正式布线/SI 评审（`R1L-ME-ROUTE-01`），或在 EVT 批准结构/板框扩容以就近布置于后段功率区。
3. **`APG_R` 避让方案**：在 B1b（`0.40 mm` 撕裂筋 / `-0.080 mm` Z 对位风险）与建议的单件后截断 `Variant B2`（`Y=-50.30 mm`，当前未批）之间审批拍板。
4. **跨窗口会签**：须与 `01_QA`（`R1L-ME-PIN-01` `TLV9021` 引脚及电气独立验证）和 `05_SCM`（A0 现金 ≤3000 元硬门禁、RFQ 与 AXI/钢网成本）联合收口后方可进入正式二次布局。
