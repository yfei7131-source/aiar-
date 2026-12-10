# ZYD HALO｜IC01-R1-W-05（05 SCM）交付目录说明

- **任务编号**：`INT-02 / IC01-R1-W-05`（`05 SCM`，授权：`DEC-116`、`DEC-117`、`DEC-92`、`COST_GATE_V2.0`、`HALO-DELIVERY-SHA256-V1.0`）
- **分支与授权写入目录**：`agent/scm-02` / `sourcing/ic01_r1w/`
- **固定中央合同 Commit**：`0e3c6e628da93e82109eae2054c9afbe6f922dbd`（Blob `bd8c428eaa2cb41e028ec50f9ee93523f45fb342`）
- **固定父 Commit**：`b84c55154d53ca21715f01152427df2c389ca3c2`
- **裁定状态**：`CONDITIONAL`（`COST_GATE_V2.0 <= ¥2,000` = **`FAIL`**；`<= ¥1,500` = **`FAIL / UNREACHED`**；RFQ-01～05 = **`BLOCKED / WAIT_SEND` (`0/5`)**；严禁采购/下单/付款/正式换料/POFV/4L/预算豁免/泄露私有 CAD）

## 核心文件索引

| 文件 | 说明 |
| :--- | :--- |
| `FIXED_INPUT_INDEX.json` | 25 项固定 Git/API 输入 + 4 份原厂 TI PDF 加密校验索引与 PQ07/10 预检环境记录 |
| `W0_RECONCILED_BOM_AND_SUPPLY.json` / `.csv` | C2(377)/C3(373) 同版实体对账、36 颗精密 0402 完整映射、强制 `C_U41_VDD`、`Q_U41`/`D_VDD_OR` 跨窗核对及 4 份 TI 原厂 PDF 逐字包络/热阻/UNKNOWN 清单 |
| `W1_CASH_COST_SCENARIOS.json` | C2/C3 8 组场景复核（保留 ¥150 全额预备金与 ¥240 耗材）、条件折扣与实付结账分账、`TLV9024RTER`/`R_LOC` 有界隔离对比及结构性缺口拆解 |
| `W2_RFQ_EVIDENCE.json` | `DEC-92 / DEC-116` RFQ-01～05 通道预检与严格计数（`0/5` 发送/回复/有效报价、`0` 私有 CAD 泄露） |
| `IC01_R1W_RFQ_01_TO_05_DISPATCH_PACK.md` | 经审核可供负责人手动派发的纯文本最小披露询价包（含 RFQ-04 `RUC0014B` 0.40 mm 工艺预询） |
| `GATE_AND_DEFECT_MATRIX.json` | 门禁与中央缺陷证据追踪矩阵（不越权宣称正式关闭） |
| `SIGNOFF.json` | 11 键统一签认清单（`verdict = "CONDITIONAL"`） |
| `SCM_R1W_EXECUTIVE_REPORT.md` | 执行核验总报告（严格分列模型/原厂保证/实体/估算/UNKNOWN） |
| `scm02_r1w_reconciled_engine.py` | 可独立复现的确定性 BOM/成本/RFQ 核验引擎（支持仓库内与解压 ZIP 独立运行） |
| `test_scm02_r1w_verify.py` | 全量交叉一致、算术守恒、原厂 PDF 哈希、LF 行尾及防越权断言测试集 |
| `VERIFICATION_LOG.json` | 原始命令、stdout/stderr 与退出码实测日志 |
| `MANIFEST.json` / `SHA256SUMS.txt` | 排除自身的目录级清单与 SHA-256 校验表 |
| `evidence_pdfs/` | 4 份原厂 TI PDF 原件（`SNOSDA3H`、`SBOS908A`、`SBVS050`、`SLUSDJ8A`） |

## 独立复现与测试命令

```powershell
python sourcing/ic01_r1w/scm02_r1w_reconciled_engine.py
python -m unittest -v sourcing/ic01_r1w/test_scm02_r1w_verify.py
```
