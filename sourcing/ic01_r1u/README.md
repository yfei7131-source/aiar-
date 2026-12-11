# ZYD HALO｜IC01-R1-U-05（05 SCM）独立降本与供应链攻关交付目录

本目录为 `05 SCM` 窗口在 `IC01-R1-U-05` 轮次（执行 `DEC-97 / DEC-100 / DEC-101 / DEC-102` 及继承 `DEC-92`）的唯一授权增量写入目录。所有计算均严格只读固定历史输入（`6d603068` 原始 95 行 BOM、`09c3aa99` R1-T SCM、`839bebf4` 固定 `00` R1-T、`a62a1efb` 中央 R1-U 合同），零消费 `00` 动态 HEAD，零修改目录外文件。

## 文件清单

- `FIXED_INPUT_INDEX.json`：20 个固定输入 Git Commit/Blob/SHA256、2 份原厂 PDF 哈希及本地工具/外发权限预检。
- `U0_DEPENDENCY_COST_LEDGER.json`：`¥3,285.42` 权威基准、精确撤销 `LM66200 (-¥170.87)` 与耦合四层 `(-¥430.00)`、`¥2,380.73` 敏感性参考精确对账（明确非真实成本）、完整依赖/互斥/兑现状态表及严格会计分层（完整保留 `¥240` 耗材）。
- `U1_INDEPENDENT_COST_CANDIDATES.json` / `.csv`：完全独立于失败 `LM66200`、四层 PCB、未授权 PDM 与缺货 `SGM40561` 的真实可采购杠杆及 5 组场景（含乐观/基准/保守、Lab/AXI、距 `¥2,000`/`¥1,500` 缺口、`digikey.cn >= ¥300` 满额免邮门槛校验及 5 项实证反例 `CE-01..CE-05`）。
- `U1_PRIMARY_SUPPLY_EVIDENCE.json` & `evidence_pdfs/`：原厂 PDF 原件（`TI_BQ25170_SLUSDJ8A.pdf`、`TI_TPS3808_SBVS050.pdf`）逐页核对及 2026-12-10 真实供应与 `digikey.cn` 官方运费政策实证。
- `U2_RFQ_EVIDENCE.json` & `IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md`：`RFQ-01~05` 外发通道核查（`0/5` `BLOCKED / WAIT_SEND`）及更新至 6L 普通通孔口径的脱敏纯文本手动发送审核包。
- `GATE_AND_DEFECT_MATRIX.json` & `SIGNOFF.json`：门禁与缺陷矩阵及 11 键统一签认文件（总裁定 `CONDITIONAL`，`COST_GATE_V2.0 <= ¥2,000` 实诚裁定 `FAIL`）。
- `SCM_R1U_EXECUTIVE_REPORT.md`：本轮执行报告。
- `scm02_r1u_independent_cost_engine.py` & `test_scm02_r1u_verify.py` & `VERIFICATION_LOG.json`：独立复算引擎、自动化回归与反漂移测试脚本及真实运行日志。
- `MANIFEST.json` & `SHA256SUMS.txt`：目录级完整性清单与校验摘要。

## 本地一键复现与独立校验

```powershell
# 1. 在仓库根目录重跑独立成本引擎（严格只读固定输入）
python sourcing/ic01_r1u/scm02_r1u_independent_cost_engine.py

# 2. 运行全量独立验证测试（同时支持仓库内及解压后独立目录运行）
python -m unittest -v sourcing/ic01_r1u/test_scm02_r1u_verify.py
```
