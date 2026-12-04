# ZYD HALO SCM-02（R5-R6-R3 + IC01）｜36 颗新增器件审计、真实封装、六层通孔工艺与真实含税现金闭环

- **执行窗口**：`05_SCM`（任务 `INT-02-CR01-R5-R6-R3-IC01`）
- **独立分支**：`agent/scm-02`（PR #8 OPEN，**不自动合并 `main`**）
- **独立目录与唯一契约**：`sourcing/`；唯一写入 [`sourcing/SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv)（**`SCM-02-IC01-v2.1`**，40 条）
- **中央管理基线**：`main` @ `81b03afa7c0262f8b7ad2db6edc483978b0614c8`｜审计锚点：`00_MASTER` @ `79af0b68`、`04_ME` @ `6b171f40`、`02_FW` @ `92207723`、`06_EDA` @ `b7574026`
- **治理状态**：`IC01-1: PASS / IC01-3: WAIT_INPUT (SNAP-1) / NOT FROZEN / NOT FOR FAB / NO UNAUTHORIZED PO / 5_RFQS_OPEN (0.0%) / 18 UNDER_REWORK LOCKED`

---

## IC01 核心交付摘要

1. **新增 36 颗器件、真实封装焊盘与跨窗口一致性审计**（[`IC01_36PARTS_AND_FOOTPRINT_AUDIT.md`](IC01_36PARTS_AND_FOOTPRINT_AUDIT.md) + [`data/ic01_r6r3_36parts_audit.json`](data/ic01_r6r3_36parts_audit.json)）：
   - **P0 硬件 DOA 拦截（透明自纠）**：实证 `ECO-05` `OT201640MJBA4SL`（`LCSC C669085`）为 **有源 CMOS 振荡器 (XO)** 而非无源晶振，焊入 `ESP32-S3 Y1` 100% 无法启动！已撤回旧 `CAND-06` 并提供实盘真无源 2016 晶振 `CAND-34`（`7D040000E01`, `LCSC C648970`）与 `CAND-35`（`Epson FA-128 40.0000MF10Z-K3`）。
   - **P0 预算与规则冲突拦截**：暴露 `00_MASTER` `U5-29` 仍按失效 `¥150` 计价（名义 `¥2,766.62` 低估真实现金 **`+¥851.34`**），且 `00_MASTER` 与 `06_EDA` 的 `.kicad_dru`（`3d74160b...`）仍锁定 `0.35/0.20 mm` POFV 规则而非 `BASELINE_LOCK.json` 规定的 `0.20/0.40 mm` 标准通孔！
   - **P1 真实封装与布局核查**：逐字节审计 5 份 `.kicad_mod` 发现 4 份占位焊盘缺陷（`XTAL_2016` 面积缩小 86% + Z 字脚序、`SC70-5` 引线悬空 `+0.15 mm/侧`、`SOT-563` 焊盘略短、`SOD-923` 内距紧），以及 **10 颗新增 0201 位于 `y=0.41 mm` 违反 `ME-02` `0.35 mm` 导轨禁布区**。
   - **P1 跨窗口规格收口**：提供真在产 `-20 V` `SOT-323 (0.90 mm)` 替代料 `CAND-36`（`onsemi NTS4101PT1G`）同时纠正 `00_MASTER` 与 `04_ME` 误引 `-8 V NTS2101PT1G`；暴露 `PACK-142` (`00_MASTER`) vs `PACK-149` (`04_ME`, `+¥75.00` MOQ) 分歧与 `U5-05J` 错误备选 `SOT-363 (1.10 mm)`。
2. **63 行 R6-R3 ECO Staging 增量 BOM 与 QTY=1 真实含税现金模型**（[`QTY1_CASH_COST_MODEL_R3.md`](QTY1_CASH_COST_MODEL_R3.md) + [`QTY1_CASH_BREAKDOWN_R3.csv`](QTY1_CASH_BREAKDOWN_R3.csv) + [`INCREMENTAL_BOM_R3_ECO.csv`](INCREMENTAL_BOM_R3_ECO.csv) + [`reports/incremental_diff_r6r2_to_r6r3_ic01.md`](reports/incremental_diff_r6r2_to_r6r3_ic01.md)）：
   - 真实付费 6L 通孔未优化基线 `IC01-S1 = ¥3,617.96`（PACK-142，超 `¥3,000` 红线 `-¥617.96`）。
   - 推荐可执行路线 `IC01-S2B`（付费 `2×6L+1×4L` + 精选核心 SMT + LCSC 替料 + 无源晶振 `CAND-34` + `ME-02` `MECH-05/11`，**18 项 `UNDER_REWORK` 电源件硬锁**）= **`¥2,902.53`**（PACK-142，`+¥97.47` 余量）/ **`¥2,977.53`**（PACK-149，`+¥22.47` 余量）；双钢网自焊 `IC01-S2C` = **`¥2,744.83`**（`+¥255.17` 余量）。
   - Post-RFQ 假设 `IC01-S3 = ¥2,566.83`（距 `¥2,000` 仍差 `+¥566.83`）；P90 上界 `IC01-S4 = ¥5,154.24`；1 阶盲埋孔 HDI `IC01-HDI = ¥7,302.53`（硬违例）；QTY=5 小批均摊 `IC01-S5 = ¥1,420.63/套`（明确区分非 QTY=1）。
   - **全部情景 `SUPPLIER_QUOTE = 0.0%`**（5/5 RFQ 维持 `OPEN / BLOCKED_NO_FORMAL_QUOTE`）。
3. **28 项换行符差异根治**：新增 [`sourcing/.gitattributes`](.gitattributes) 并统一自研文本为 LF，自动化单测强制核验 `SHA256SUMS.txt` 与磁盘 100% 字节一致。

---

## 一键复现验证

```bash
python sourcing/tools/run_scm02_verification.py
```

- 工艺矩阵与 R6-R2 实板过孔审计：[`PCB_PROCESS_AND_HDI_COST_EVALUATION_R3.md`](PCB_PROCESS_AND_HDI_COST_EVALUATION_R3.md)
- 五组 RFQ 台账：[`RFQ_5GROUPS_CLOSURE_AUDIT_R3.md`](RFQ_5GROUPS_CLOSURE_AUDIT_R3.md)
- 交接、依赖 Commit、`WAIT_INPUT` 清单与门禁建议：[`SCM02_HANDOFF_AND_GATES_R3.md`](SCM02_HANDOFF_AND_GATES_R3.md)
- 字节完整性哈希清单：[`SHA256SUMS.txt`](SHA256SUMS.txt)
