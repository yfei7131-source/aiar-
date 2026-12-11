# ZYD HALO｜IC01-R1-X-05（05 SCM）K2 同版交付目录说明

- **任务编号**：`INT-02 / IC01-R1-X-05`（`05 SCM`，授权：`DEC-123`、`DEC-125`、`DEC-92`、`COST_GATE_V2.0`、`HALO-DELIVERY-SHA256-V1.0`）
- **分支与授权目录**：`agent/scm-02` / `sourcing/ic01_r1x/`
- **固定中央 Commit**：`b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11`（合同 Blob `7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf`）
- **固定工程父 Commit**：`3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab`
- **固定 `00 R1-W` 基准**：`f622db77cc5403b9196087eaa0163da0236c3ec5`（`W1 part_d` Blob `d71e1fa41d81e6ecc16fe65106b57e0aaedaf626`）
- **本窗口裁定**：`CONDITIONAL`（`COST_GATE_V2.0 <= ¥2,000` = **`FAIL`**；`<= ¥1,500` = **`FAIL / UNREACHED`**；RFQ-01～05 = **`BLOCKED / WAIT_SEND` (`0/5`)**）

## 文件清单

| 文件 | 用途 |
| :--- | :--- |
| `FIXED_INPUT_INDEX.json` | 25 项固定 Git/API 输入 + 5 份原厂 TI PDF 加密校验索引与 PQ07/10 预检环境 |
| `X0_K2_BOM_AND_SUPPLY_LEDGER.json` / `.csv` | K2-OD-BASE (363) / K2-PP-BASE (359) 四类计数分列、精确 MPN/供应、`20/22` 精密 0402、`C_LOC` MLCC DC-bias 与独立 HW-COORD 账本 |
| `X1_K2_CASH_COST_SCENARIOS.json` | K2 同版成本场景（保留 ¥150 预备金与 ¥240 耗材）、DigiKey `>= ¥300` 免运重平衡数学证明与 `00` 估算纠偏 |
| `X2_RFQ_EVIDENCE.json` | `DEC-92 / DEC-123` RFQ-01～05 通道预检与严格计数（`0/5` 发送/回复/报价、`0` 私有 CAD 泄露） |
| `IC01_R1X_RFQ_01_TO_05_DISPATCH_PACK.md` | 负责人手动派发纯文本最小披露询价包（K2 电芯 SOA + `0.50 mm` WSON-8 普通通孔预询） |
| `GATE_AND_DEFECT_MATRIX.json` | 门禁与阻塞项矩阵 |
| `SIGNOFF.json` | 11 键统一签认（`verdict = "CONDITIONAL"`） |
| `SCM_R1X_EXECUTIVE_REPORT.md` | 执行核验报告（模型/原厂保证/实体/估算/UNKNOWN 严格分列） |
| `scm02_r1x_k2_engine.py` | 可独立复现的确定性核验引擎（支持仓库内与解压 ZIP 独立运行） |
| `test_scm02_r1x_verify.py` | 交叉一致、算术守恒、免运重平衡、5 份 PDF 哈希、LF 行尾及防越权测试集 |
| `VERIFICATION_LOG.json` | 原始命令、stdout/stderr 与退出码日志 |
| `MANIFEST.json` / `SHA256SUMS.txt` | 排除自引用的清单与 SHA-256 校验文件 |
| `evidence_pdfs/` | 5 份 TI 原厂 PDF 原件（含新增 `TI_TLV9002_SBOS833.pdf`） |

## 独立复现与测试命令

```powershell
python sourcing/ic01_r1x/scm02_r1x_k2_engine.py
python -m unittest -v sourcing/ic01_r1x/test_scm02_r1x_verify.py
```
