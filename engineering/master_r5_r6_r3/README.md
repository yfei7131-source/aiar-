# ZYD HALO｜`00_MASTER` 整机主工程目录（R5-R6-R3 / IC01-R1）

- **分支**：`agent/master-r5-r6-r3`（候选 PR `#14` OPEN，**绝不自动合并 `main`**）
- **中央管理基线**：`72420069cd2ab8ac27e9b2ac2e45d0053932aa71`
- **治理状态**：`NOT FROZEN / NOT FOR FAB`｜**`SNAP-1 = BLOCKED (WAIT_INPUT)`**｜38 项门禁维持原状态（`6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`）

## 目录索引

| 路径 | 内容说明 |
|---|---|
| [`DELIVERY_REPORT_IC01_R1.md`](DELIVERY_REPORT_IC01_R1.md) | **IC01-R1 最新定向整改总交付报告**（10 项跨窗整改、原生 KiCad 9 / `ngspice 42` / FreeCAD 1.1.3 实证、385/525 未连接分类、D09 差距与 `SNAP-1` 阻塞） |
| [`DELIVERY_REPORT_IC01.md`](DELIVERY_REPORT_IC01.md) | IC01 首轮交付报告（历史完整保留） |
| [`DELIVERY_REPORT_R6R3.md`](DELIVERY_REPORT_R6R3.md) | R3 首批交付报告（历史完整保留） |
| [`WAIT_INPUTS_AND_HANDOFF.md`](WAIT_INPUTS_AND_HANDOFF.md) | 跨窗口 `WAIT_INPUT` 精确阻断项与 IC01-R1 交接契约 |
| [`../../contracts/HARDWARE_INTERFACE.json`](../../contracts/HARDWARE_INTERFACE.json) | `v1.2.0-ic01-r1` 整机跨窗口硬件接口契约（已闭环 `F1..F5`、4 芯 `ADC1`、2 路皮肤 NTC、`U2` 位图、`ESP32-S3` GPIO 更新、无 `BAT54S` 与有源 XO） |
| [`../../contracts/BASELINE_LOCK.json`](../../contracts/BASELINE_LOCK.json) | `v1.2.0-ic01-r1` 全局基线锁与中间候选 SHA-256 绑定（**`SNAP_1 = BLOCKED / NOT_PUBLISHED`**） |
| [`ic01_r1_convergence/`](ic01_r1_convergence/) | **IC01-R1 核心交付目录**：`MASTER_ECO_DELTA.json`、`SNAP1_READINESS.json`、`D09_GAP_REGISTER.csv`、`UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json/.csv`、`IC01_R1_PARTS_PLACEMENT_AND_BOM.csv`、`power_topology_audit/` (`ngspice 42` 原始 M09 / 4 路并联 / `NTS4101PT1G` / `F1-F3` 湿检) |
| [`ic01_convergence/`](ic01_convergence/) | IC01 首轮取证审计（历史归档完整保留） |
| [`a0_truth_table/`](a0_truth_table/) | Phase A0 原生 KiCad 9.0.9 取证真值表与 `EDA-02` 干跑审计 |
| [`pre_snap/`](pre_snap/) | 只读 `PRE-SNAP` 基线镜像（三板逐字节与 R2 Git blob 一致，未改动） |
| [`b_power_spice/`](b_power_spice/) | Phase B 14 份原生 `ngspice 42` 电源拓扑整改网表、波形与严格检验 |
| [`eco_staging_candidate/`](eco_staging_candidate/) | IC01-R1 同步 Pre-SNAP-1 硬件候选（12 份真 IPC-7351 封装 `HALO_R6R3_REAL.pretty`、`symbols/HALO_IC01.kicad_sym`、`sym-lib-table`、3 份原生 `.net` 网表、按板 `.kicad_dru`、64 行同步 BOM、原生 KiCad 9 `0/0/0` DRC 错/短路/悬空/一致性/ERC 错 + FreeCAD 1.1.3 `0.0000 mm³`；**非 `SNAP-1`**） |
| [`MANIFEST.json`](MANIFEST.json) & [`SHA256SUMS.txt`](SHA256SUMS.txt) | 全量交付文件清单与 SHA-256 校验表 |
