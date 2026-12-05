# ZYD HALO｜供应链、BOM 签认、PCB 制造工艺评估与真实成本目录（`05_SCM`）

- **窗口与分支**：`05_SCM`｜`agent/scm-02`（PR `#8` 保持 **OPEN**，不合并 `main`）
- **中央管理 `main`**：`463ca538407612e8be88fa1afe76e46fcd3cb837`
- **唯一 `00_MASTER` 输入**：`ab28e60cec9fb773c69b2308f06a00530b010cae`（64 行统一 BOM，SHA-256 `8139cf34afe6986a4807a1d284c5150b51d0df44282fc8a48779b6a16aea6f1c`）
- **协同参考**：`04_ME @ 724d08e119ee53629cdeeb7f19beb5e30fc1fca6`｜`06_EDA @ 2f10094287a22597fafaa8f1b5ff03bcb714f80b`
- **出口状态**：**`CONDITIONAL / WAIT_INPUT`**（`IC01-R1-B-05` 独立任务完成；`SNAP-1` 终版回归与 `5/5` RFQ 正式报价保持 `WAIT_INPUT / OPEN`）
- **治理红线**：`NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / 0/5 FORMAL RFQs`｜`19/64` 项 `UNDER_REWORK` 硬锁定｜禁止默认整板 HDI｜不修改正式硬件或历史 38 项门禁

## IC01-R1-B-05 核心交付物索引

| 交付物 | 说明 |
|---|---|
| [`SCM_SIGNOFF.json`](SCM_SIGNOFF.json) | 机读签认单（基线哈希、已闭环项、4 项 P0 阻塞项、电池与 PCB 工艺签认、QTY=1 成本总表、治理红线） |
| [`BOM_RECONCILIATION.csv`](BOM_RECONCILIATION.csv) | 64 行 `R6-R2 → 284696a2 → ab28e60c` 逐项差异、MOQ、库存、封装与审定结论 |
| [`FOOTPRINT_VERIFIED.csv`](FOOTPRINT_VERIFIED.csv) | 37 类重点器件真实封装、推荐焊盘、限高、SMT 可行性与 `ab28e60c` 实测缺陷 |
| [`PCB_PROCESS_DECISION_MATRIX.csv`](PCB_PROCESS_DECISION_MATRIX.csv) | 525/267 项未连接法医拆解 + 6 级 PCB 工艺（普通通孔 / 局部付费 POFV / HDI）决策矩阵 |
| [`BATTERY_PACK_COMPARISON.csv`](BATTERY_PACK_COMPARISON.csv) | `PACK-142` vs `PACK-149` 尺寸、容量、能量、对称性、重量、成本与供应对比 |
| [`QTY1_CASH_COST.csv`](QTY1_CASH_COST.csv) | 锚定统一 `ab28e60c` 64 行 BOM 的 QTY=1 真实现金成本与情景分解（同步镜像 `QTY1_CASH_BREAKDOWN_R3.csv`） |
| [`RFQ_STATUS.json`](RFQ_STATUS.json) | 5 组定制件 RFQ 审计（全部诚实维持 `OPEN`，正式报价占比 `0.0%`） |
| [`SCM_TEST_RETEST.json`](SCM_TEST_RETEST.json) | 历史 R6-R2 ZIP 哈希恢复校验（`9390b670...`）与零改断言复跑/孤立解压包实测证据 |
| [`SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv) | 唯一维护的跨窗口替代料契约（44 项 `v2.3`，100% 兼容 SCM-01 26 列架构） |
| [`D09_INTEGRATION_CANDIDATES.csv`](D09_INTEGRATION_CANDIDATES.csv) | 16 项 D09 增量集成候选（SoC/SiP/PoP/HDI/微型 FPC/01005/高密度连接器） |
| [`IC01_R1B_SUPPLY_AND_PCB_PROCESS_EVIDENCE.md`](IC01_R1B_SUPPLY_AND_PCB_PROCESS_EVIDENCE.md) | 本轮供应、封装、电池与 PCB 工艺定向评估完整证据报告 |
| [`SHA256SUMS.txt`](SHA256SUMS.txt) | 全部受控文件三方一致 SHA-256 清单 |

## 一键可复现验证命令

```bash
python sourcing/tools/run_scm02_verification.py
python -m unittest discover -s sourcing/tests -v
```
