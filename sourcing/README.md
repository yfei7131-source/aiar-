# ZYD HALO｜供应链、R1-D 真实 BOM 闭环、成本复算与 D09-W01 减重供应目录（`05_SCM`）

- **窗口与分支**：`05_SCM`｜`agent/scm-02`（PR `#8` 保持 **OPEN**，不合并 `main`，不 `force push`）
- **中央基线**：`5598c9f9df619263907b5635363e2d331b556205`
- **唯一 `00_MASTER` 固定只读输入**：`3d4ce32749dae698642bde1d545bfbd4ad7fc2ce`（66 行 BOM，SHA-256 `83a6df7b5c07da50d6608ffe2e79c755fde1230cb07902af05b8334a088a5784`，330 颗封装）
- **`D09-W01` 冻结基线**：`af25bfe334c0956e6bb05fea59387adff6a54eff`（双目光学 6–8 g，结构/电池净减 2–3 g）
- **出口状态**：**`CONDITIONAL / WAIT_INPUT`**（`NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / 0/5 FORMAL RFQs`｜`20/66` 项 `UNDER_REWORK` 硬锁定｜严禁提前引入 HDI｜严禁 `008004`）

## IC01-R1-D-VERIFY-05 核心交付物索引

| 交付物 | 说明 |
|---|---|
| [`SCM_SIGNOFF.json`](SCM_SIGNOFF.json) | 机读签认单（M01/M02/M03 结论、330↔66 映射、3 孔/1 盘中孔、四口径现金修正、D09-W01 摘要与治理声明） |
| [`IC01_R1D_INCREMENTAL_BOM_AND_FP_MAPPING.csv`](IC01_R1D_INCREMENTAL_BOM_AND_FP_MAPPING.csv) | M01 增量 BOM 变化项核查（快切/4.7uF/CSD85301Q2/DMM-4026/DMG2301L/REF3312/3 孔 1 盘中孔）与 330↔66 映射 |
| [`tools/scm02_r1d_recompute.py`](tools/scm02_r1d_recompute.py) | M02 独立可复现成本复算源码（四口径分离 + 漏项与耗材实操修正） |
| [`IC01_R1D_QTY1_CASH_RECOMPUTATION.csv`](IC01_R1D_QTY1_CASH_RECOMPUTATION.csv) | M02 全情景与 66 行采购现金四口径明细（含 `¥2,960.60` 连续性核验与 `¥3,052.05` 实操修正） |
| [`DATASHEET_AND_QUOTE_EVIDENCE_INDEX.csv`](DATASHEET_AND_QUOTE_EVIDENCE_INDEX.csv) | 22 项原厂数据手册、公开报价、价格日期、币种、制造条件与 RFQ 证据矩阵 |
| [`PCB_PROCESS_DECISION_MATRIX.csv`](PCB_PROCESS_DECISION_MATRIX.csv) | 3 颗历史 `0.35/0.20 mm` 过孔与 1 颗 `0201` 盘中孔、`212× 0201`、普通通孔 vs 局部 POFV vs HDI 决策矩阵 |
| [`D09_W01_WEIGHT_REDUCTION_SUPPLY.csv`](D09_W01_WEIGHT_REDUCTION_SUPPLY.csv) | M03 结构材料、紧固件与 4 电池减重供应数据（独立报价，未计入 MASTER BOM，缺厂证项标 `UNKNOWN / BLOCKED`） |
| [`BATTERY_PACK_COMPARISON.csv`](BATTERY_PACK_COMPARISON.csv) | `PACK-142` 优先 vs `PACK-149` 备选与四电芯 ESR/SOA 证据状态对比 |
| [`RFQ_STATUS.json`](RFQ_STATUS.json) | 5 组定制件 RFQ 继承清单（全部保持 `OPEN`，正式报价 `0.0%`） |
| [`IC01_R1D_SCM_VERIFICATION_REPORT.md`](IC01_R1D_SCM_VERIFICATION_REPORT.md) | `IC01-R1-D-VERIFY-05` 完整审签、成本修正与减重供应报告 |
| [`SHA256SUMS.txt`](SHA256SUMS.txt) | 全部受控文件三方一致 SHA-256 清单 |

## 一键可复现验证命令

```bash
python sourcing/tools/run_scm02_verification.py
python -m unittest discover -s sourcing/tests -v
```
