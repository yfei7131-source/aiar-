# ZYD HALO SCM-01｜供应链、真实采购证据与工程降本交付包

**分支**：`agent/scm-01`（候选 PR，**不合并 `main`**）  
**独立目录**：`sourcing/`（零修改正式 BOM、原理图、PCB 及机械工程文件）  
**查询与核算日期**：2026-12-04  
**治理状态**：`NOT FROZEN / NOT FOR FAB / NO UNAUTHORIZED RFQ OR PURCHASE / UNDER_REWORK POWER ITEMS HARD-LOCKED`

---

## 一、核心交付结论一览

| 评估维度 | 参考基线 (`S0`) | 审计后真实基线 (`S1`) | 立即可执行优化 · 精选SMT (`S2A`) | 立即可执行优化 · 双钢网自焊 (`S2B`) | 5组RFQ国内闭环路线图 (`S3`) | R5-R6冻结后模拟 (`S3B`, 锁定) | QTY=5 小批均摊 (`S5`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **单套现金支出 (CNY)** | ¥2,733.22 | **¥3,066.53 (超¥3000!)** | **¥2,645.70** | **¥2,488.00** | **¥2,101.00** | ¥2,011.77 | **¥1,089.48 / 套** |
| **较 `S1` 审计真实现金降本** | — | 基准 | **-¥420.83** | **-¥578.53** | **-¥965.53** | -¥1,054.76 | — |
| **vs ¥3,000 硬上限余量** | +¥266.78 | **-¥66.53 (违例)** | **+¥354.30 (通过)** | **+¥512.00 (通过)** | **+¥899.00 (通过)** | +¥988.23 | +¥1,910.52 |
| **vs ¥2,000 目标诚实差距** | +¥733.22 | +¥1,066.53 | **+¥645.70** | **+¥488.00** | **+¥101.00** | **+¥11.77** | **-¥910.52 (达标)** |
| **5 组 RFQ 是否动用未签报价降价** | 否 | 否 | **否 (全保 ¥834)** | **否 (全保 ¥834)** | 是 (待正式RFQ) | 是 (待RFQ+冻结) | 是 (待正式RFQ) |
| **15 项 `UNDER_REWORK` 电源件** | 原样 | 原样 (锁定) | **原样 (硬锁定)** | **原样 (硬锁定)** | **原样 (硬锁定)** | 仅模拟 (禁止采购) | 原样 (硬锁定) |
| **实际公开价 / 正式报价 / 估算占比** | 49.0% / 0% / 51.0% | 48.6% / 0% / 51.4% | 43.9% / **0%** / 56.1% | 40.3% / **0%** / 59.7% | 47.7% / **0%** / 52.3% | 47.4% / **0%** / 52.6% | 50.5% / **0%** / 49.5% |

> **关键发现摘要**：
> 1. **拦截 6 项隐性工程/供应地雷**：`ICS-43434/INMP441` 双双官方 **EOL**；`TI CSD85302L` **全网 0 库存**；`X322540MOB4SI` **BOM 封装错配（实为 3225 而非 PCB1 的 2016）**；`TCA6408ARSVR` / `2450AT18A100E` / `USB4105` **LCSC 缺货**；`BQ25170DSGR` **DigiKey 缺货至 2027 年中**（必须走 LCSC `C5208201`）；原基线漏计 13% 增值税、¥180 跨境运费及嘉立创经济型 ¥20/种扩展库换料费。
> 2. **5 组 RFQ 诚实闭环审计**：逐项补齐公开规格与国内市场价带，揭露 `RFQ-03` 单排 8-Pin 磁吸成品（11–24 mm）无法装入 6.4 mm 镜腿端面的硬冲突并给出免开模 `2×4 1.27 mm` 替代架构；0 项虚构正式报价，全部诚实维持 `BLOCKED_NO_FORMAL_QUOTE`。
> 3. **严格遵守边界**：所有替代料在 `SOURCING_CANDIDATES.csv` 中均标注未批准候选，15 项 `UNDER_REWORK` 电源件通过自动化工具硬锁定禁止进入最终采购清单。

---

## 二、目录结构与交付索引

| 文件路径 | 交付对象 / 用途 | 说明 |
|---|---|---|
| [`MASTER_BOM_CLASSIFIED.csv`](MASTER_BOM_CLASSIFIED.csv) | 全体 / 采购审计 | 60 行主 BOM 全量分类（26 `CONFIRMED` / 19 `CANDIDATE` / 15 `UNDER_REWORK`）、生命周期、实时公开价、库存与 PO 锁定标记 |
| [`SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv) | **跨窗口交付 → Agent 0** | 24 条候选替代与风险警示记录（含全部必填字段：原器件、替代料、型号、封装、数量、采购来源、价格、库存、查询日期、电气差异、机械差异、风险；零擅自批准） |
| [`AGENT4_MECHANICAL_MFG_COST_DATA.md`](AGENT4_MECHANICAL_MFG_COST_DATA.md) | **跨窗口交付 → Agent 4** | 免开模结构制造（MJF / SLS `3201PA-F` / JLC Black SLA / CNC）、公差/HDT/重量权衡及 `RFQ-03` 磁铁槽设计协同数据 |
| [`AGENT4_MECHANICAL_MFG_OPTIONS.csv`](AGENT4_MECHANICAL_MFG_OPTIONS.csv) | **跨窗口交付 → Agent 4** | 11 项结构制造与辅材方案结构化参数矩阵 |
| [`RFQ_5GROUPS_CLOSURE_AUDIT.md`](RFQ_5GROUPS_CLOSURE_AUDIT.md) | 管理层 / 采购评审 | 5 组历史 RFQ 逐项公开证据、价格带、几何核查及明确阻塞原因 |
| [`RFQ_5GROUPS_EVIDENCE.csv`](RFQ_5GROUPS_EVIDENCE.csv) | 自动化 / 评审索引 | 5 组 RFQ 结构化证据与风险台账 |
| [`QTY1_CASH_COST_MODEL.md`](QTY1_CASH_COST_MODEL.md) | 管理层 / 成本验收 | 完整 QTY=1 真实现金流模型、降本瀑布、价格口径分离及 ¥2,000 差距说明 |
| [`QTY1_CASH_BREAKDOWN.csv`](QTY1_CASH_BREAKDOWN.csv) | 财务 / 审计核对 | 引擎自动输出的 60 行全情景现金逐行明细表 |
| [`COST_REDUCTION_MEASURES.csv`](COST_REDUCTION_MEASURES.csv) | 工程降本追踪 | `CR-02`–`CR-10` 每项有效降本措施的可追溯金额、前提条件与门禁 |
| [`PCB_SMT_ASSEMBLY_COMPARISON.md`](PCB_SMT_ASSEMBLY_COMPARISON.md) | 硬件 / PCBA 工艺 | 嘉立创 6L 0.8mm 免费盘中孔、2L FPC、经济型/精选型/标准双面 SMT 与双钢网自主装配实盘对比 |
| [`tools/bom_cost_engine.py`](tools/bom_cost_engine.py) | **可复用自动化工具** | 零外部依赖 Python 引擎：自动核算 QTY=1/N 现金、强制拦截 `UNDER_REWORK` PO 导出、以及**增量 BOM 对比**（避免小改全量重询价） |
| [`tests/test_bom_cost_engine.py`](tests/test_bom_cost_engine.py) | 自动化回归测试 | 11 项 `unittest` 自动化测试（基线复算、三分类、PO 硬锁定、增量 Diff、税费运费与 Schema 校验） |
| [`data/`](data/) | 只读输入与价格库 | 原始只读 R6-R1/R5-R4 BOM 快照、`price_catalog_20261204.json`、`mfg_profiles.json` |
| [`reports/`](reports/) | 自动生成验证报告 | `cost_scenarios_summary.json`、`incremental_diff_r5r4_to_r6r1.md`、`procurement_export_check.json`、`test_execution_log.txt` |

---

## 三、可复用 BOM 成本与增量对比工具使用指南

无需安装任何第三方依赖（Python 3.9+ 标准库即可直接运行）：

```bash
# 1. 一键复算全部 8 个成本情景、采购锁定校验与 R5-R4 -> R6-R1 增量对比
python sourcing/tools/bom_cost_engine.py run-all

# 2. 任意小幅工程修改后的增量成本对比（未变料号直接命中缓存，仅标出需新询价项）
python sourcing/tools/bom_cost_engine.py diff \
  --old sourcing/data/baseline_r5r4_bom_readonly.csv \
  --new sourcing/data/baseline_r6r1_bom_readonly.csv \
  --out-md sourcing/reports/incremental_diff_r5r4_to_r6r1.md

# 3. 采购治理硬锁定检查（加 --strict 时若存在 UNDER_REWORK/CANDIDATE 强制返回非零报错）
python sourcing/tools/bom_cost_engine.py check-po
python sourcing/tools/bom_cost_engine.py check-po --strict

# 4. 运行全套自动化回归测试
python -m unittest discover -s sourcing/tests -v
```
