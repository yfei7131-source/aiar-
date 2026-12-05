# ZYD HALO SCM-02（`IC01-R1-05 SCM`）｜统一 BOM、真实封装、制造约束、单套成本与 D09 集成候选闭环

- **执行窗口**：`05_SCM`（任务 `IC01-R1-05 SCM`）
- **独立分支与 PR**：`agent/scm-02`｜PR #8 OPEN（**不自动合并 `main`**）
- **基线锚点**：中央管理 `main` @ `72420069cd2ab8ac27e9b2ac2e45d0053932aa71`｜初始 `00_MASTER` @ `284696a2eaba8f5ec571d78a3637cde177cfd4d5`（BOM SHA `e2588ed3...`）｜`04_ME` @ `1fc5cd71`｜输入 HEAD `c06ee9d2`
- **当前出口状态**：**`CONDITIONAL / WAIT_INPUT`**（`IC01-R1-05` 全部定向核查与交付物 `PASS`；`SNAP-1` 终态回归与 `5/5` 外部正式报价维持 `WAIT_INPUT` / `OPEN`）

---

## `IC01-R1-05 SCM` 必交交付物索引

| 交付物 | 说明 |
|---|---|
| [`BOM_RECONCILIATION.csv`](BOM_RECONCILIATION.csv) | `00_MASTER @ 284696a2` 63 行统一 BOM（含新增 36 颗器件）逐行差异、实盘价差与 P0/P1 审计结论 |
| [`FOOTPRINT_VERIFIED.csv`](FOOTPRINT_VERIFIED.csv) | 34 项重点器件真实封装、尺寸、高度、推荐焊盘与 SMT 约束（USB-C、双管 MOS、PMIC、36 颗新件、电池、连接器，交付 `00_MASTER` & `04_ME`） |
| [`SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv) | 唯一维护采购候选契约（**`SCM-02-IC01-R1-v2.2`**，43 条，100% 向后兼容 SCM-01） |
| [`QTY1_CASH_COST.csv`](QTY1_CASH_COST.csv) | 基于同一 `284696a2` 63 行 BOM 的单套真实现金逐行明细（含 MOQ/PCB/FPC/SMT/钢网/税费/运费/夹具/备用金，同步镜像 [`QTY1_CASH_BREAKDOWN_R3.csv`](QTY1_CASH_BREAKDOWN_R3.csv)） |
| [`RFQ_STATUS.json`](RFQ_STATUS.json) | 5 组 RFQ 机读闭环台账（**`5/5 OPEN`**，`0.0%` 正式报价，零编造报价，未联系供应商） |
| [`D09_INTEGRATION_CANDIDATES.csv`](D09_INTEGRATION_CANDIDATES.csv) | D09 增量集成候选清单（16 项，覆盖 **SoC、SiP、PoP、HDI、微型 FPC、01005、高密度连接器** 及 `<40 g` 热/结构轻量化） |
| [`IC01_R1_SUPPLY_EVIDENCE_AND_MFG_CONSTRAINTS.md`](IC01_R1_SUPPLY_EVIDENCE_AND_MFG_CONSTRAINTS.md) | 供应证据、真实封装与制造约束总报告（含致 `00_MASTER` 与 `04_ME` 的 P0/P1 收口清单） |
| [`QTY1_CASH_COST_MODEL_R3.md`](QTY1_CASH_COST_MODEL_R3.md) | 全情景成本对比（`S1=¥3,639.66`、`S2B=¥2,951.27` PACK-142 / `¥3,026.27` PACK-149、`S2C=¥2,793.57`、`S3=¥2,615.57`、`HDI=¥7,351.27`、`QTY=5=¥1,438.10/套`） |
| [`SCM02_HANDOFF_AND_GATES_R3.md`](SCM02_HANDOFF_AND_GATES_R3.md) & [`SHA256SUMS.txt`](SHA256SUMS.txt) | 跨窗口交接、`WAIT_INPUT` 清单、38 项门禁声明与全量文件 SHA-256 校验清单 |

---

## 一键复现验证

```bash
python sourcing/tools/run_scm02_verification.py
```
