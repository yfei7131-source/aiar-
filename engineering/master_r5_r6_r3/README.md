# ZYD HALO｜INT-02-CR01-R5-R6-R3 — Window `00_MASTER` (整机主工程 R3)

> **Governance**: `NOT FROZEN / NOT FOR FAB` · 禁止自动合并 `main` · 禁止修改独立光学仓库 · 禁止采购/投板/放行 `INT-03`  
> **Branch**: `agent/master-r5-r6-r3` (based on management anchor `f5246ac7ec02c99c6141a1f518358347410feaa0`)  
> **R2 Engineering Anchor**: `366076e02ee057fcca0ee8e22cde7943366c8b95` (`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`, `3,358,738 B`, SHA256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`)

## 目录导航

| 路径 | 阶段 / 用途 | 状态 |
|---|---|---|
| [`contracts/BASELINE_LOCK.json`](../../contracts/BASELINE_LOCK.json) | 共享基线锁定契约（唯一主写：`00_MASTER`） | `PUBLISHED` (`PRE-SNAP` locked; `SNAP-0/SNAP-1/FINAL` marked `NOT_GENERATED / WAIT_*`) |
| [`contracts/HARDWARE_INTERFACE.json`](../../contracts/HARDWARE_INTERFACE.json) | 共享硬件接口契约 `v1.0.0-draft-r6r3`（逐引脚/I2C0+I2C1/电压/热插拔/未决项） | `PUBLISHED` (pending `02/04/05` Phase A confirmation) |
| [`a0_truth_table/TRUTH_TABLE_A0.md`](a0_truth_table/TRUTH_TABLE_A0.md) & [`.json`](a0_truth_table/TRUTH_TABLE_A0.json) | Phase A0 三板字节谱系、PCB2-A/B 裁定、`124` vs `187` 警告归因、EDA-02 只读 Dry-Run | `SIGNED_BY_00 / WAIT_QA02_COUNTERSIGN` |
| [`pre_snap/`](pre_snap/) | 裁定只读 `PRE-SNAP` 权威基线（`PCB1 + PCB2-A + PCB3` + 原理图 + 完整封装库 + `SHA256SUMS.txt`） | `PUBLISHED_READONLY_NOT_FOR_FAB` |
| [`b_power_spice/`](b_power_spice/) | Phase B 电源整改：`MCP6566T-E/LT + MMDT3946V-TP` 14 网表原生 `ngspice 42` 实跑、10 角 `PZ3-opt` 严格复算、8 项步长减半收敛 | `FAIL_HISTORICAL_M09_PENDING_D08B / OPEN_EVT_BENCH` (`15/15` 通用 + `15/15` 扩展 + `8/8` 收敛) |
| [`eco_staging_candidate/`](eco_staging_candidate/) | Phase B 同步 ECO 暂存候选（原理图/PCB/BOM/CAD 全同步 + 原生 KiCad 9.0.9 + FreeCAD 1.1.3 实跑验证） | `STAGED_ON_PRESNAP` (`0` DRC err / `0` short / `0` parity / `0` ERC err / `0` B-Rep clash) |
| [`DELIVERY_REPORT_R6R3.md`](DELIVERY_REPORT_R6R3.md) | 本轮主工程 R3 完整交付报告、门禁建议与工具链证据汇总 | `PUBLISHED` |
| [`WAIT_INPUTS_AND_HANDOFF.md`](WAIT_INPUTS_AND_HANDOFF.md) | 致窗口 `01`–`06` 明确待输入清单与交接协议 | `PUBLISHED` |
| [`MANIFEST.json`](MANIFEST.json) & [`SHA256SUMS.txt`](SHA256SUMS.txt) | 全量交付文件清单与 SHA-256 校验和 | `VERIFIED` |
