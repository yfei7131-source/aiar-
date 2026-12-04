# ZYD HALO｜`00_MASTER` 整机主工程目录（R5-R6-R3 / IC01）

- **分支**：`agent/master-r5-r6-r3`（候选 PR `#14` OPEN，**不合并 `main`**）
- **中央管理基线**：`81b03afa7c0262f8b7ad2db6edc483978b0614c8`
- **治理状态**：`NOT FROZEN / NOT FOR FAB`｜`SNAP-1 = BLOCKED (WAIT_INPUT)`｜38 项门禁维持原状态（`6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`）

## 目录索引

| 路径 | 内容说明 |
|---|---|
| [`DELIVERY_REPORT_IC01.md`](DELIVERY_REPORT_IC01.md) | **IC01 最新总交付报告**（工程变更、原生验证、成本双口径对账、剩余缺陷与 `WAIT_INPUT` 清单） |
| [`DELIVERY_REPORT_R6R3.md`](DELIVERY_REPORT_R6R3.md) | R3 首批交付报告（历史完整归档保留） |
| [`WAIT_INPUTS_AND_HANDOFF.md`](WAIT_INPUTS_AND_HANDOFF.md) | 跨窗口 `WAIT_INPUT` 精确阻断项与交接接口契约 |
| [`../../contracts/BASELINE_LOCK.json`](../../contracts/BASELINE_LOCK.json) | `v1.1.0-ic01` 全局基线锁、工具版本、完整 SHA-256 绑定与 `SNAP-1` 解锁门禁 |
| [`../../contracts/HARDWARE_INTERFACE.json`](../../contracts/HARDWARE_INTERFACE.json) | `v1.1.0-ic01-rc` 整机跨窗口硬件接口契约 |
| [`ic01_convergence/`](ic01_convergence/) | IC01 跨窗口取证审计（36 颗新件真实 IPC 封装/焊盘、91/267 焊盘内过孔、`ngspice 42` 原始 M09 / `Q_REV` / 比较器 / SOA 审计、36 件精确坐标表） |
| [`a0_truth_table/`](a0_truth_table/) | Phase A0 原生 KiCad 9.0.9 取证真值表与 `EDA-02` 干跑审计 |
| [`pre_snap/`](pre_snap/) | 只读 `PRE-SNAP` 基线镜像（三板逐字节与 R2 Git blob 一致，未改动） |
| [`b_power_spice/`](b_power_spice/) | Phase B 14 份原生 `ngspice 42` 电源拓扑整改网表、波形与严格检验 |
| [`eco_staging_candidate/`](eco_staging_candidate/) | IC01 升级版 Pre-SNAP-1 同步硬件候选（真实 IPC-7351 封装库 `HALO_R6R3_REAL.pretty`、`PCB3` USB-C 沉板槽、`MK2` 迁移、基准缺口、原生 KiCad 9.0.9 `0` 错/`0` 悬空/`0` parity + FreeCAD 1.1.3 `0` 碰撞；**非 `SNAP-1`**） |
| [`MANIFEST.json`](MANIFEST.json) & [`SHA256SUMS.txt`](SHA256SUMS.txt) | 全量交付文件清单与 SHA-256 校验表 |
