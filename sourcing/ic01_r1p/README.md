# IC01-R1-P-05｜ZYD-HALO-05-SCM（DEC-56 固定 R1-O O04 四组同版本 BOM、供应与预算复核）

- **窗口**：`05_SCM`（`ZYD-HALO-05-SCM`）
- **分支 / 父基线**：`agent/scm-02` @ `85abc5b284a4a8ebe3f4a2b43deb32b692f6d96a`
- **唯一授权写入目录**：`sourcing/ic01_r1p/`（本目录外零修改、正式 BOM 100% 只读）
- **审计日期**：`2026-12-09`｜**预算硬门禁**：**`FAIL`**｜**Option 1 MPN 门禁**：**`BLOCKED`**｜**总结论**：**`CONDITIONAL`**

## 固定输入核验
完整固定输入 Commit、Git Blob 与 SHA256 核验记录见 `FIXED_INPUT_INDEX.json`（7/7 `MATCH=True`）。

## 本目录交付清单
- `FIXED_INPUT_INDEX.json` — 全部固定输入 Commit / Git Blob / SHA256 校验索引
- `SCM_R1P_EXECUTIVE_REPORT.md` — PS1～PS3 独立核查执行报告
- `ROUTE_A_OPTION1_BOM_LEDGER.csv` — Route A Option 1 95 行同版本逐行 BOM（标明 `/MF` 无效阻塞）
- `ROUTE_A_OPTION2_BOM_LEDGER.csv` — Route A Option 2 95 行同版本逐行 BOM（有效 `4× MCP6566`）
- `ROUTE_B_OPTION1_BOM_LEDGER.csv` — Route B Option 1 95 行同版本逐行 BOM（标明 `/MF` 无效阻塞）
- `ROUTE_B_OPTION2_BOM_LEDGER.csv` — Route B Option 2 95 行同版本逐行 BOM（有效 `4× MCP6566`）
- `SCM_R1P_4GROUP_CASH_COST_LEDGER.json` — 四组完整现金账本（基线 / 兼容零换料优化 / 不可取消沉没 / 未实现 RFQ 仅参考 / QTY=5 独立分列）
- `SCM_R1P_PS2_PART_PACKAGE_PINOUT_AND_QUOTE_EVIDENCE.json` — PS2 精确 MPN、封装引脚、最大尺寸、低过驱/POR 保证与 `2026-12-09` 报价证据
- `SCM_R1P_PS3_RFQ_AND_COMPATIBILITY_MATRIX.json` — PS3 真实 RFQ 状态（`0/0/0`, `BLOCKED`）与兼容降本矩阵
- `GATE_AND_DEFECT_MATRIX.json` — 逐项门禁与继承/新增/关闭缺陷矩阵
- `IC01_R1P_RFQ_01_TO_05_DISPATCH_PACK.md` — 脱敏无私有 CAD 书面询价包
- `scm02_r1p_recompute.py` / `test_scm02_r1p_verify.py` — 确定性复算引擎与专项验证单测
- `VERIFICATION_LOG.json` — 真实命令、工具版本、退出码与原始输出
- `SIGNOFF.json` / `MANIFEST.json` / `SHA256SUMS.txt` — 统一 11 键签认与自排除完整性清单

## 离线独立复验命令（仓库或解压根目录运行）
```bash
python sourcing/ic01_r1p/scm02_r1p_recompute.py
python -m unittest discover -s sourcing/ic01_r1p -p test_scm02_r1p_verify.py -v
```
