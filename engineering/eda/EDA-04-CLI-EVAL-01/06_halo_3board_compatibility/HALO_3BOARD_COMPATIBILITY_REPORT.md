# T03 HALO 正式三板 KiCad 9.0.9 -> 嘉立创EDA 4.1.126 本地隔离导入兼容性报告

> **裁定结论：`PARTIAL_COMPATIBLE_NOT_LOSSLESS`（未通过无损工程迁移准入；禁止直接将 HALO 正式三板主工程切换至嘉立创EDA）。**

## 1. 本地隐私隔离前置证明

- 静态审计 `D:/lceda-pro/resources/app/assets/chameleon/4.1.86.fc46583f/js/{chameleon-worker.js,convert-node-server.js}`：零外部上传 URL，转换在本地内置 Chameleon 引擎完成。
- 导入会话全部以本地 `.eprj3` 启动（`isOnline=false, isHalfOffline=true, user={}`），参数禁用 `associateFootprint=false, associate3DModel=false`。
- 三板导入完成后核查 `Documents/LCEDA-Pro/online-projects-backup/`：**为空 `[]`**；所有临时副本已在 `finally` 销毁；正式仓库原件 `50de3204` / `bbb4ee3d` **零修改**。

## 2. 三板原生 KiCad 9.0.9 基线 vs 嘉立创导入逐项对照

| 维度 | PCB1 Right Main (6L) | PCB2 Left Sub (6L) | PCB3 Right Tail (4L) | 三板汇总 | 结论 |
| --- | --- | --- | --- | --- | --- |
| PCB 器件位号映射 | `183 / 183` (0 缺失) | `139 / 139` (0 缺失) | `16 / 16` (0 缺失) | **`338 / 338`** | PASS |
| 原理图元件数量 | `182` vs PCB `183` (-1) | `138` vs PCB `139` (-1) | `16` vs PCB `16` | **`336` vs `338`** | **FAIL (`T03-DIFF-03`)** |
| 焊盘与关键细间距封装 | `627 / 627` (QFN56/DSBGA9/LGA14/FH35C/DF40C 全等) | `429 / 429` | `85 / 85` | **`1,141 / 1,141`** | PASS |
| 多引脚电气网络集合 | `127 / 127` 精确一致 | `90 / 90` 精确一致 | `17 / 17` 精确一致 | **`234 / 234` (0 错配)** | PASS |
| 器件坐标误差（Y 轴镜像校正后） | `0.0000 mm` (0 旋转/层错) | `0.0000 mm` | `0.0000 mm` | **`0.0000 mm`** | PASS |
| 铜走线 / 过孔 / 有效铜层数 | `45 / 45` 线、`0` 孔、`6L` | `40 / 40` 线、`0` 孔、`6L` | `1 / 1` 线、`0` 孔、`4L` | **`86 / 86` 线、`0` 孔** | PASS |
| FreeCAD 1.1.3 3D STEP 尺寸 (X×Y×Z mm) | KiCad `42.0×7.8×0.73` -> JLC `41.9747×7.7746×0.09` | KiCad `30.0×7.4×0.73` -> JLC `29.9747×7.3746×0.09` | KiCad `17.0×7.4×0.73` -> JLC `16.9746×7.3746×0.09` | **Z 厚全塌陷 `-0.64 mm`；XY 缩 `-0.0254 mm`** | **FAIL (`T03-DIFF-01`)** |
| 自定义 `.kicad_dru` 规则与 DRC | `ruleConfigName=""`；`Track Error: 45`、`Netlist Error: 1`、`No Connection: 574` | `ruleConfigName=""`；`Track Error: 40`、`Netlist Error: 1`、`No Connection: 406` | `ruleConfigName=""`；`Track Error: 1`、`Other Spacing: 4`、`Netlist Error: 1`、`No Connection: 77` | **`86/86` 走线全报错；未连接 `1,057` vs KiCad `815`** | **FAIL (`T03-DIFF-02/05`)** |
| `lceda-pro format validate` | `.epcb2`: `2,169` 错；`.esch2`: `607` 错 | `.epcb2`: `1,629` 错；`.esch2`: `432` 错 | `.epcb2`: `256` 错；`.esch2`: `121` 错 | **全部报 `SCHEMA_REQUIRED`** | **FAIL (`T03-DIFF-04`)** |
| 保存 -> 关闭 -> 新会话重开一致 | `183 / 45 / 0` 一致 | `139 / 40 / 0` 一致 | `16 / 1 / 0` 一致 | `3/3` 一致 | PASS |

## 3. 五项实证不兼容缺陷与逆向转换核查

1. **`T03-DIFF-01` [HIGH] 层叠厚度塌陷与板框缩边**：KiCad 9.0.9 的内层介质厚度在 Chameleon 导入时被置 `0`（仅余外层铜厚+阻焊共 `3.545 mil = 0.09 mm`），导致 3 块板的总板厚全部从 `0.73 mm` 塌陷至 `0.09 mm`（FreeCAD 1.1.3 独立实测复核），直接破坏阻抗控制、结构装配与机械包络基准；且 XY 板框系统性缩小 `0.0254 mm`（1 mil）。
2. **`T03-DIFF-02` [HIGH] `.kicad_dru` 自定义规则丢失**：导入后未载入 HALO 自定义设计规则，回退至默认 `copperThickness1oz`，将全部 `86/86` 条合法细线报为 `Track Error`，且 PCB3 额外触发 `4` 项 `Other Spacing`。
3. **`T03-DIFF-03` [HIGH] 原理图-PCB 一致性偏移**：PCB1 (`182` vs `183`) 与 PCB2 (`138` vs `139`) 导入后原理图元件数各少 1，且 3 板均触发 `Netlist Error: 1`。
4. **`T03-DIFF-04` [MEDIUM] 生成文件自校验失败**：导入生成的 6 份 `.epcb2/.esch2` 均不通过嘉立创自身 `format validate`（缺少 `META.description` 等 `SCHEMA_REQUIRED`）。
5. **`T03-DIFF-05` [HIGH] 未连接统计口径分歧**：嘉立创报 `No Connection` 合计 `1,057`（`574+406+77`），与 KiCad 9.0.9 原生 `815`（`442+313+60`）差异达 `+242`。
6. **逆向转换（JLCEDA -> KiCad）实证核查**：通过 `lceda-pro doc api --search kicad`（返回 `total: 0`）及完整检视 `PCB_ManufactureData`、`SCH_ManufactureData`、`SYS_FormatConversion` 确认，嘉立创专业版 4.1.126 CLI **不提供任何原生反向导出 KiCad 工程的 API**（仅有 Altium Designer / ODB++ / IPC-2581C / DSN 等间接或制造输出）。单向迁移将造成事实上的平台锁定，无法无损回退至 KiCad 9.0.9。
