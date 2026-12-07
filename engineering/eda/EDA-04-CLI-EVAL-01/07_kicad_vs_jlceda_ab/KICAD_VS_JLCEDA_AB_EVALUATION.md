# T05 KiCad 9.0.9 CLI vs 嘉立创专业版 4.1.126 CLI 同规格 A/B 对照评估

## 1. 严格区分四类事实边界

1. **官方公开案例表现**：`prompt-badge-4layer.eprj3`（295 器件 4L）可在无头模式读取并导出 Gerber/BOM/CPL/Netlist/STEP，但非 HALO 设计且自身 `format validate` 存在 `7/5` 项报错。
2. **本机合成同规格 A/B 实测（`HALO_AB_BENCH_V1`）**：双平台在相同电路（6 器件、4 网络、2 层 `20.0×10.0 mm`、4 颗常规通孔）和相同验收门槛（`ERC=0, DRC=0, 未连接=0, 制造包落盘+重开读回`）下的实测数据见下表。
3. **HALO 正式三板兼容表现**：见 `06_halo_3board_compatibility/`，`PARTIAL_COMPATIBLE_NOT_LOSSLESS`（存在 5 项实证缺陷 + 无原生逆向导回 KiCad）。
4. **未经验证的预期项**：338 器件 6 层正式板全自动布线收敛性、大规模 Token 消耗对比、云端自动 BOM 核价与生产并发吞吐均标记为 **UNVERIFIED**，不作为平台切换依据。

## 2. 同规格 A/B 实测对比表（`HALO_AB_BENCH_V1`）

| 指标 | Platform A: KiCad 9.0.9 CLI + pcbnew | Platform B: JLCEDA Pro 4.1.126 CLI + Skill | 工程解读 |
| --- | --- | --- | --- |
| 端到端总耗时 | **`8.814 s`** | **`91.096 s`**（约 `10.3×` 慢） | KiCad 无进程桥接与 Electron 渲染器启动开销，批处理与 CI 速度占绝对优势 |
| CLI 调用次数 | `8` 次（全部 `rc=0`） | `19` 次（全部 `rc=0`，含双会话隔离与故障注入闭环） | JLCEDA 需显式会话生命周期管理与异步持久化等待 |
| 人工介入次数 | `0` | `0` | 两者均可全自动闭环 |
| 模型 Token 消耗 | `UNKNOWN`（无底层遥测，严禁编造） | `UNKNOWN`（无底层遥测，严禁编造） | 如实标记 `UNKNOWN` |
| 原理图 ERC / DRC | `0` 错（`12` 告警） | `0` 错（`schDrc: []`） | 均达标 |
| PCB 严格 DRC / 未连接 | **`0` 错 / `0` 未连接** | 故障注入检出 `5` 错 -> 修复后 **`0` 错 / `0` 未连接** | 均通过严格规则检查（零规则弱化） |
| 器件库与真实 3D 模型 | 需自建/绑定封装与 3D STEP（裸板 `1` solid，`11.8 KB`） | **原生直查 LCSC 实库（`C492401/C82942/C1525/C25744`），自动带出 30 solid 真实 3D 模型（`5.38 MB` STEP）** | 嘉立创在立创商城真实器件建库、BOM/CPL/3D 组装模型方面显著领先 |
| 制造导出完整度 | Gerber + Drill + BOM CSV + CPL CSV + Netlist + 裸板 STEP | Gerber ZIP + BOM XLSX + CPL XLSX + Netlist `.enet` + 含器件 STEP + **IPC-D-356A** | 嘉立创面向 JLCPCB SMT 生产资料导出更贴近一站式制板贴片 |
| FreeCAD 1.1.3 基板精度 | **`20.0000 × 10.0000 × 1.5100 mm`**（零缩边） | `19.9746 × 9.9746 × 1.6000 mm`（系统性缩边 `-0.0254 mm`） | KiCad 机械板框尺寸绝对精确 |
| 原生文件格式规范自检 | 原生 S-expression 文本，Git Diff 友好、无自检冲突 | `.epcb2` 即使新建保存仍报 `5` 项 `SCHEMA_REQUIRED` | KiCad 文件格式成熟度与版本审计友好度显著更高 |
| 本地电路仿真集成 | 原生无缝衔接 `ngspice-42`（`0.017 s` 完成 DC 校验：`5.000V / 3.300V / 1.650V`） | CLI 无内置 SPICE/SI/PI/热仿真引擎 | 仍必须保留 `ngspice-42` 与 `FreeCAD 1.1.3` |
