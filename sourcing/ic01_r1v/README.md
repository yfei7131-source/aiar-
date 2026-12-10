# ZYD HALO｜IC01-R1-V-05（05 SCM）同版降本及真实采购证据交付目录

本目录为 `05 SCM` 窗口在 `IC01-R1-V-05` 轮次（执行 `DEC-108` 及公共合同）的唯一授权写入目录。所有计算严格消费固定历史提交（中央 R1-V `92b37881`、固定 `00 R1-U` `c556216f`、固定 `04 ME` `b54a45ed`、原始 95 行 BOM `6d603068`、父基线 `893949cc`），零消费 `00/04` 动态 R1-V HEAD，零修改目录外文件。

## 文件清单

- `FIXED_INPUT_INDEX.json`：23 项固定输入（18 项本地 Git 核验 + 5 项固定 `00 R1-U` GitHub Git Blob 核验）、3 份原厂 PDF 哈希及工具/权限预检。
- `V0_SAME_VERSION_BOM_LEDGER.json` / `.csv`：关闭 `R1U-GPT-SCM-01`（原始 95 行 `base`/`opt`/DigiKey/运费/历史估算/未执行结账严格分列），以及 `C2`（`376/377` 封装）与 `C3`（`372/373` 封装）Route B 同版逐项实体及采购映射。
- `V1_CASH_COST_AND_DEPENDENCY_MATRIX.json`：`C2/C3` 同版乐观/基准/保守单套现金场景（双口径：保留 `¥180` 运费 vs 条件公开 `digikey.cn >= ¥300` DDP，全额保留 `¥240` 耗材与 `¥150` 预备金）、`CE-V1..V3` 反例及严格隔离的历史 R1-U `S1–S4` 参考。
- `V1_PRIMARY_SUPPLY_EVIDENCE.json` & `evidence_pdfs/`：原厂 PDF 原件（`TI_TLV9024_TLV9034_SNOSDA3H.pdf`、`TI_BQ25170_SLUSDJ8A.pdf`、`TI_TPS3808_SBVS050.pdf`）逐页核验及 2026-12-11 真实供应与渠道政策实证。
- `V2_RFQ_EVIDENCE.json` & `IC01_R1V_RFQ_01_TO_05_DISPATCH_PACK.md`：`RFQ-01~05` 外发通道核查（`0/5` `BLOCKED / WAIT_SEND`）及更新至 `C2/C3` 口径的脱敏手动发送包。
- `GATE_AND_DEFECT_MATRIX.json`、`SIGNOFF.json`、`SCM_R1V_EXECUTIVE_REPORT.md`：门禁与缺陷矩阵、11 键统一签认与执行报告。
- `scm02_r1v_same_version_engine.py`、`test_scm02_r1v_verify.py`、`VERIFICATION_LOG.json`、`MANIFEST.json`、`SHA256SUMS.txt`：独立复算源码、验证测试、真实运行日志与完整性清单。

## 本地复现与独立校验

```powershell
python sourcing/ic01_r1v/scm02_r1v_same_version_engine.py
python -m unittest -v sourcing/ic01_r1v/test_scm02_r1v_verify.py
```
