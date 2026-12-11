# IC01-R1-O-05｜ZYD-HALO-05-SCM（DEC-48 固定 Route A/B 同版本成本与供应研究）

- **窗口**：`05_SCM`（`ZYD-HALO-05-SCM`）
- **分支 / 起始基线**：`agent/scm-02` @ `91e7002316ba14df88d6ef40b8f2a89a1e5cabc6`
- **唯一授权写入目录**：`sourcing/ic01_r1o/`（本目录外零修改、零正式 BOM 变更）
- **审计日期**：`2026-12-09`｜**总结论**：`CONDITIONAL`

## 固定输入索引与哈希校验（全部已核实 `MATCH=True`）

| 输入文件 | 固定 Commit | Git Blob SHA-1 | SHA256 |
|---|---|---|---|
| `research/INT-02/CR01-R5-R6-R3/IC01-R1-O/TASK_PLAN_AND_PROMPTS.md` | `d249bea402883d39382dcda83d8e1a98a6cddf2e` | `e60d9baf01460d9b75a299506ad094b64b219aaa` | `735932ff2c85941e837ded2170d19c5ed2bce55c6c4a0549e740777b167d121f` |
| `research/INT-02/CR01-R5-R6-R3/IC01-R1-N/CENTRAL_REVIEW.md` | `26654c3e9e6d29b81b1ca26763f9022ecdbdc8a9` | `71d33c49d749fb276d48ed973115a4491e841b3f` | `e8a7bfe8064d8172bced1c862e90582e131ed2b40a391bfe286ae69c943b4c25` |
| `engineering/master_r5_r6_r3/ic01_r1n_closure/SIGNOFF.json` | `4fae4ff93d30f750f60f489edc867d873f464d8c` | `0e515d200f8d564e4f88502b865de7e1b6419b6a` | `558fddf5530dca92dac849bf13ea9adb9e182b8c12186582d4d4edc9e7f23ad0` |
| `engineering/master_r5_r6_r3/ic01_r1n_closure/N04_INTEGRATED_EVALUATION_AND_DELTA_TABLE.json` | `4fae4ff93d30f750f60f489edc867d873f464d8c` | `97509d209dce9dd293a01cbcb41545bfd4d24b56` | `f2c7ad043e4c54485ff2d2509d7507cb3ac5f25f9d79a561461ec9b1e743e2ea` |
| `sourcing/ic01_r1l/SIGNOFF.json` | `91e7002316ba14df88d6ef40b8f2a89a1e5cabc6` | `c86c3081531d89f7bdbbf215df04103901a36591` | `4fd988c636c605b97bf722222a251e35e7c47bffb7eb70efb67bbaa62ac3f4ef` |
| `sourcing/data/baseline_bom_r1f_32aa4c89_readonly.csv` | `91e7002316ba14df88d6ef40b8f2a89a1e5cabc6` | 只读基线 | `d2123419594908f53322e69ee1e93220b75679a53184fc3b2e20c4eac32d0aaa` |

## 本目录交付文件说明
- `SCM_R1O_EXECUTIVE_REPORT.md` — OS1～OS3 核心结论与审计摘要
- `ROUTE_A_LINE_BY_LINE_BOM_LEDGER.csv` — 固定 Route A 89 行同版本逐行 BOM 账本
- `ROUTE_B_LINE_BY_LINE_BOM_LEDGER.csv` — 固定 Route B 89 行同版本逐行 BOM 账本
- `SCM_R1O_ROUTE_AB_CASH_COST_LEDGER.json` — Route A/B × MCP6566/NCS2252 × Lab/AXI × 基线/零换料优化/不可取消/QTY5 完整现金账本
- `SCM_R1O_OS2_DATASHEET_AND_QUOTE_EVIDENCE.json` — OS2 厂家资料版本/页码/保证上限与 `2026-12-09` 实时分销报价证据
- `SCM_R1O_RFQ_AND_COST_DOWN_MATRIX.json` — OS3 真实 RFQ 状态（`0/0/0`, `BLOCKED/WAIT_SEND`）与兼容降本矩阵
- `SCM_R1O_PART_DIFF_AND_DEFECT_MATRIX.json` — Route A/B 器件差异及继承/新增缺陷全矩阵
- `IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md` — 脱敏无私有 CAD 书面询价包
- `scm02_r1o_recompute.py` / `test_scm02_r1o_verify.py` — 确定性复算引擎与专项验证单测
- `VERIFICATION_LOG.json` — 真实命令、环境版本、退出码与原始输出记录
- `SIGNOFF.json` / `MANIFEST.json` / `SHA256SUMS.txt` — 统一 11 键签认与自排除完整性清单

## 本地独立复验命令（仓库或解压根目录运行）
```bash
python sourcing/ic01_r1o/scm02_r1o_recompute.py
python -m unittest discover -s sourcing/ic01_r1o -p test_scm02_r1o_verify.py -v
```
