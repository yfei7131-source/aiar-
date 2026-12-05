# ZYD HALO｜供应链、66 行 BOM 增量签认、PCB 工艺与真实成本目录（`05_SCM`）

- **窗口与分支**：`05_SCM`｜`agent/scm-02`（PR `#8` 保持 **OPEN**，不合并 `main`，不 `force push`）
- **中央管理 `main`**：`c07bf949cba802f962a12e9d8d50810e81f4612f`
- **唯一 `00_MASTER` 固定只读输入**：`8e0a2cee97a2b8948fa9090ac93d2801814a4d3d`（66 行统一 BOM，SHA-256 `668c76393a0b6d8e41cc6ef3df6a306aaea4c930028c5ef3ce3ded43e5d0053d`，314 颗封装）
- **协同基线**：`01_QA @ 4bd8abcd`｜`02_FW @ 77ff4994`｜`03_SW @ 6b7d4934`｜`04_ME @ b00fd780`｜`06_EDA @ 31a86f31`
- **出口状态**：**`CONDITIONAL / WAIT_INPUT`**（`IC01-R1-C-VERIFY-05` 独立审签完成；`DMM-4026` 闭合声学环与 `CSD85301Q2` 裸露漏极焊盘核查、Owner 17 孔白名单及 `5/5` RFQ 正式报价保持 `WAIT_INPUT / OPEN`）
- **治理红线**：`NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / 0/5 FORMAL RFQs`｜`20/66` 项 `UNDER_REWORK` 硬锁定｜严禁提前引入 HDI｜严禁 `008004`（实测 `0` 颗）｜不修改正式硬件或历史 38 项门禁

## IC01-R1-C-VERIFY-05 核心交付物索引

| 交付物 | 说明 |
|---|---|
| [`SCM_SIGNOFF.json`](SCM_SIGNOFF.json) | 机读签认单（66 行 BOM 哈希、已闭环 7 项、待收口 5 项、17 孔/11 盘中孔/0 HDI/0 008004 审计、历史 vs R1C 现金对账、治理声明） |
| [`BOM_RECONCILIATION.csv`](BOM_RECONCILIATION.csv) | 66 行 `R6-R2 → ab28e60c → 8e0a2cee` 逐项差异、MOQ、库存、封装与审定结论 |
| [`DATASHEET_AND_QUOTE_EVIDENCE_INDEX.csv`](DATASHEET_AND_QUOTE_EVIDENCE_INDEX.csv) | 原厂数据手册 URL、封装一致性、渠道库存、实盘报价与价格口径分层证据索引 |
| [`FOOTPRINT_VERIFIED.csv`](FOOTPRINT_VERIFIED.csv) | 40 类重点器件真实封装、推荐焊盘、限高、SMT 可行性与 `8e0a2cee` 实测核验 |
| [`PCB_PROCESS_DECISION_MATRIX.csv`](PCB_PROCESS_DECISION_MATRIX.csv) | `PCB1 6L / PCB2 6L / PCB3 4L`、17 颗不合规过孔与 11 颗盘中孔法医拆解、`01005/0201/008004` 贴装控制与工艺决策矩阵 |
| [`BATTERY_PACK_COMPARISON.csv`](BATTERY_PACK_COMPARISON.csv) | `PACK-142` vs `PACK-149` 尺寸、容量、低 SOC 功率、重量、对称性与 `R1C` 真实现金对比 |
| [`QTY1_CASH_COST.csv`](QTY1_CASH_COST.csv) | 锚定统一 `8e0a2cee` 66 行 BOM 的 QTY=1 真实现金成本与情景分解（同步镜像 `QTY1_CASH_BREAKDOWN_R3.csv`） |
| [`RFQ_STATUS.json`](RFQ_STATUS.json) | 5 组定制件 RFQ 审计（全部诚实维持 `OPEN`，正式报价占比 `0.0%`） |
| [`COST_DOWN_ECO_RECOMMENDATIONS.csv`](COST_DOWN_ECO_RECOMMENDATIONS.csv) | 高影响、不牺牲安全与功能的可执行降本 ECO 清单（不重复全量选型） |
| [`SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv) | 唯一维护的跨窗口替代料契约（47 项 `v2.4`，正式撤回上进音 `CAND-01`，100% 兼容 SCM-01 26 列架构） |
| [`D09_INTEGRATION_CANDIDATES.csv`](D09_INTEGRATION_CANDIDATES.csv) | 16 项 D09 增量集成候选（SoC/SiP/PoP/HDI/微型 FPC/01005/高密度连接器） |
| [`IC01_R1C_SCM_VERIFICATION_REPORT.md`](IC01_R1C_SCM_VERIFICATION_REPORT.md) | `IC01-R1-C-VERIFY-05` 完整签认与财务对账报告 |
| [`SHA256SUMS.txt`](SHA256SUMS.txt) | 全部受控文件三方一致 SHA-256 清单 |

## 一键可复现验证命令

```bash
python sourcing/tools/run_scm02_verification.py
python -m unittest discover -s sourcing/tests -v
```
