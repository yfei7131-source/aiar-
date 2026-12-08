# ZYD HALO｜IC01-R1-O-02｜Route B 80 mW 最低功能功耗专项研究目录

- **任务编号**：`IC01-R1-O-02`（DEC-49）
- **执行窗口**：`ZYD-HALO-02-FW`（分支 `agent/fw-02`）
- **写域约束**：本目录为本轮唯一授权写入目录；固定生产源码（`0ca5e6a9`）、配置文件、编译镜像、硬件契约与协议 `v1.1.0` 全部只读零修改。

## 文件索引

- `ROUTE_B_80MW_FEASIBILITY_REPORT.md`：OF1/OF2/OF3 完整工程研究报告及 Route A vs Route B 决策依据
- `OF1_POWER_BUDGET_LEDGER.json`：两平面功耗账本与 12 项子系统分轨静态/运行/峰值/休眠台账
- `OF2_PEAK_DROOP_AND_ACCOUNTING_CALC.json`：独立脚本复算的 12 项瞬态峰值与 `264 uF` 母线跌落结果
- `OF3_MODE_AND_INTERFACE_PROPOSAL.json`：80 mW 状态/功能矩阵、拟议受控休眠模式（未冻结）、固定固件缺口与 35 ms 历史提案非冻结声明
- `route_b_80mw_power_audit.py`：零依赖独立复现与校验脚本（`python firmware/docs/ic01_r1o/route_b_80mw_power_audit.py`）
- `r1o_audit_run.log`：脚本实测运行日志与退出码
- `SIGNOFF.json`：统一结构化签认（逐项状态、证据分层、剩余阻塞与待审批项）
- `MANIFEST.json`：目录清单（显式自排除 `MANIFEST.json` 与 `SHA256SUMS.txt`）
- `SHA256SUMS.txt`：覆盖除 `SHA256SUMS.txt` 外全部文件（含 `MANIFEST.json`）的 SHA-256 校验表
