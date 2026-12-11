# ZYD HALO｜IC01-R1-T-05（05_SCM）交付目录说明

- **任务**：`IC01-R1-T-05`（`DEC-86～94` / `DEC-91`, `DEC-92`）
- **分支与授权范围**：`agent/scm-02`（父基线 `9be92e9e6da035831b23cbe5ead2eef338909bcc`，唯一写入目录 `sourcing/ic01_r1t/`）
- **硬成本门禁（`COST_GATE_V2.0`）**：A0 单套真实现金 `≤ ¥2,000`（`≤ ¥1,500` 优化目标）
- **综合裁定**：`CONDITIONAL`（当前可执行单套现金 ¥3,285.42 Lab **`FAIL`** ≤ ¥2,000 硬门禁；T0 两项中央审查缺陷 `R1S-GPT-SCM-01` / `R1S-GPT-SCM-02` 全部闭环；T1 5 份理想二极管原厂 PDF 原件核验均存在 TB6 `< 10 mA` P0 保证缺口；T2 RFQ-01～05 维持 `BLOCKED / WAIT_SEND` 0/5）

## 目录清单
- `FIXED_INPUT_INDEX.json`：21 项固定输入 Git Commit/Blob/SHA-256 及 5 份原厂 PDF 原件索引与预检结果
- `T0_COST_RECONCILIATION.json`：95 行原始账本（¥3,105.42 + ¥180.00 = ¥3,285.42）逐项对账、会计分层、¥81/¥10 缺陷闭环、9 组情景、互斥规则及全局不可达表述正式撤回
- `T1_PRIMARY_DATASHEET_EVIDENCE.json`：5 款集成理想二极管原厂 PDF 原件逐页规格（含 `LM66200DRLR` `SLVSG04` 与 `2.20×1.70×0.60 mm MAX` 纠偏）及实时库存核查
- `T1_CANDIDATE_COST_COMPATIBILITY.json` / `.csv`：系统级候选成本兼容矩阵、`>60` 封装减少逐行核验（基于固定 `00 R1-S` `9a842f7a`）、前置条件分列及敏感性分析
- `T2_RFQ_EVIDENCE.json` & `IC01_R1T_RFQ_01_TO_05_DISPATCH_PACK.md`：RFQ-01～05 真实通道核验（0/5）与零私有 CAD 手工外发包
- `evidence_pdfs/`：5 份原厂 PDF 原件（`TI_LM66200_SLVSG04.pdf`、`TI_TPS2116_SLVSFG1A.pdf`、`TI_LM66100_SLVSEZ8A.pdf`、`TI_TPS2121_SLVSEA3F.pdf`、`ADI_MAX40200_REV4.pdf`）
- `GATE_AND_DEFECT_MATRIX.json`、`SIGNOFF.json`、`SCM_R1T_EXECUTIVE_REPORT.md`
- `scm02_r1t_recompute.py` & `test_scm02_r1t_verify.py` & `VERIFICATION_LOG.json`
- `MANIFEST.json`（不含自身与 `SHA256SUMS.txt`）& `SHA256SUMS.txt`（覆盖除自身外全部文件）

## 本地复算与验证命令
```bash
python sourcing/ic01_r1t/scm02_r1t_recompute.py
python -m unittest -v sourcing/ic01_r1t/test_scm02_r1t_verify.py
```
