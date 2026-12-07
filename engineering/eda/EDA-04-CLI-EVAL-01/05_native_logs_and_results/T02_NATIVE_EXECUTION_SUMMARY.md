# T02 嘉立创专业版官方 CLI 全链路真实执行总结

## 1. 公开 4 层参考工程无头实测（`prompt-badge-4layer.eprj3`）

- 来源：`easyeda/using-easyeda-cli-to-design-pcb-with-ai@84560a02`（295 颗器件，4 层板）。
- 实测结果：`open --headless true` (`rc=0`) -> `isFolder: true`、`295` 器件、`PCB_Drc.checkDetailed` 可用；一次性导出 Gerber (`513,058 B`)、BOM (`9,007 B`)、CPL (`27,302 B`)、Netlist (`741,590 B`)、3D STEP (`24,886,621 B`) -> `session close --destroy true` (`rc=0`)。
- 关键发现：官方仓库自带工程在运行自身 `lceda-pro format validate` 时亦报 `SCHEMA_REQUIRED`（`.esch2` `7` 错、`.epcb2` `5` 错）。

## 2. 从零构建最小本地工程全链路（`HALO_AB_BENCH_V1`）

| 阶段 | 执行内容 | 实测结果 |
| --- | --- | --- |
| T02A 工程与会话隔离 | 创建 2 个本地 `.eprj3` 工程，同时打开 2 个独立无头会话 | `distinct_session_ids: true`、`distinct_project_uuids: true`，主/陪会话互不干扰并按 `--destroy true` 清理 |
| T02B 原理图 Source API | 真实 LCSC 查库（`C492401`/`C82942`/`C1525`/`C25744`）、放置 6 器件、`SCH_SourcePin.getGeometry` 精确读引脚坐标、连线+网标、`waitForPersistReady` + `waitForAllDocsConsistent` | `sch_ok: true`、`SCH_Drc = []`（0 错）、网表长度 `17,897 B` |
| T02C/D PCB 建板、布线与 DRC 闭环 | `importChanges(schUuid, true)`、`20.0×10.0 mm` 板框、6 器件精确布局旋转、顶/底双层正交布线 + 4 颗常规通孔（`0.305/0.61 mm`）；**先故意留 `V_FB` 飞线并注入违规铜线 -> DRC 检出 `5` 项违例 -> 修复后复检** | `drc_before_fix: 5` -> **`drc_after_fix: 0` (`state: passed`)**、`ratlines: 0` |
| T02E 制造文件导出 | 落盘并哈希校验 6 类制造产物 | Gerber ZIP `20,334 B`、BOM `7,070 B`、CPL `7,420 B`、Netlist `13,409 B`、STEP `5,385,165 B`、IPC-D-356A `2,504 B` |
| T02F 保存、校验与关闭重开 | `pcb_Document.save()` -> `waitForPersistReady` -> `format validate` -> `session close --destroy true` -> 新会话重开读回 | 重开读回 `compsCount=6`、`linesCount=24`、`viasCount=4`、`drcTotal=0`、`ratlinesTotal=0`（100% 一致）；注：`PCB1.epcb2` 自身 `format validate` 仍报 `5` 项 `SCHEMA_REQUIRED` |

- 全链路耗时：**`91.096 s`**，CLI 调用次数：**`19`**，人工介入：**`0`**。
