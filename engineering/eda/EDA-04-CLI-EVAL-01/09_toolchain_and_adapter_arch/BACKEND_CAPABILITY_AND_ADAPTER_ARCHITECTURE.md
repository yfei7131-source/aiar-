# T06/T07 多工具联合验证、安全故障注入与未来后端适配边界评估

> **边界声明**：本章节仅输出能力矩阵与未来最小适配层架构设计建议，**不开发生产适配器、不修改 `agent/eda-03` (`v3.2.6`)、不替代 `01_QA` 独立安全验收**。

## 1. T06 多工具联合验证结论

| 物理/工程域 | 实测工具 | 本轮实证结果 | 嘉立创 CLI 能否替代 |
| --- | --- | --- | --- |
| 电气原理图与模拟/直流仿真 | `ngspice-42` | `HALO_AB_BENCH_V1` DC 实跑 `0.017 s`：`VCC_5V=5.000000 V`、`V_3V3=3.299984 V`、`V_FB=1.649992 V` | **不能**（CLI 无 SPICE/SI/PI/热仿真引擎） |
| 3D 机械外形与干涉检查 | `FreeCAD 1.1.3` | 独立复核 9 份 STEP（T03 6 份 + T05 2 份 + T04 1 份），实测抓出 T03 板厚塌陷 (`0.73->0.09 mm`)、JLC 缩边 (`-0.0254 mm`) 及 T04 FPC 超宽 (`+1.0 mm`) | **不能**（CLI 无 3D 装配干涉求解器） |
| 主工程存储、版本审计、规则控制 | `KiCad 9.0.9 CLI + pcbnew` | `8.814 s` 完成端到端构建+DRC+导出，板框 `0.0000 mm` 误差，原生纯文本 Git 审计友好 | **不能无损替代**（T03 存在 5 项缺陷且无反向导出） |
| 立创器件库、3D 器件模型与 SMT 资料 | `JLCEDA Pro 4.1.126 CLI` | 真实 LCSC 查库、自动携带 3D 模型、一键输出 Gerber/BOM/CPL/IPC-D-356A/ODB++/IPC-2581C | **强互补优势（推荐作为辅助后端）** |

## 2. T07 八类安全与故障注入实测矩阵

| 场景 | 实测命令/动作 | 真实结果 | 关键安全结论 |
| --- | --- | --- | --- |
| `T07_01` 非法目标越界访问 | 对 `APP_PROJECT_DIR` 外路径分别调用 `readFileFromFileSystem`、`saveFileToFileSystem` 及 `open --path` | `readFileFromFileSystem -> null`（拦截）；**但 `saveFileToFileSystem -> true` 实际创建了越界文件 `unauth.txt`！** 且 `open --path` 直接打开了越界工程 (`ok: true`) | **高危安全不对称 (`CLI-SEC-01/02`)**：JLCEDA CLI 写路径与打开路径缺乏完整白名单拦截，必须由 HALO 自主执行器签名 `target_path_binding` 与写域门禁外层包覆 |
| `T07_02` 错误会话 / 错误工程 | 伪造 UUID 调用 `invoke`；不存在路径调用 `open --path` | 伪造会话返回 `SESSION_NOT_FOUND (rc=3)`；**但不存在路径 `open --path` 返回 `ok: true` 并拉起空会话** | 适配层必须在 `open` 前强校验目标文件存在性、哈希及会话绑定 |
| `T07_03` 保存/写入参数异常 | 非对象 `--args`；修改保留属性 `Unique ID` | 分别拒绝：`INVALID_ARGS (rc=1)`、`PARAM_INVALID`（保护 `Unique ID`） | 参数校验基本可用，但无法替代高层业务 Schema 校验 |
| `T07_04` 异步命令超时未完成 | `--timeout 150` 执行 1500 ms JS | 返回 `REQUEST_TIMEOUT (rc=3)`，明确标注 `executionState: UNKNOWN_OR_STILL_RUNNING` | **不取消已在渲染进程运行的 JS 变更 (`CLI-TX-01`)**！必须依赖 HALO 执行器 WAL 事务与防重放账本禁止盲目重试 |
| `T07_05` 异常退出 (`session abort`) | 添加 1 条未保存铜线（`2475 -> 2476`）后执行 `session abort` | 磁盘 `.epcb2` SHA-256 前后一致（`ab6fd08d...`），未保存画布改动被安全丢弃 | 强退不会破坏已落盘文件，但若涉及中间 `save()` 则仍需执行器事务快照回滚 |
| `T07_06` 异常退出后重开恢复 | 新无头会话重开被 `abort` 的工程 | `recoveredProject: prompt-badge-4layer`, `pcbsCount: 1`, `recoveredLines: 2475` | 磁盘基态可完整恢复 |
| `T07_07` 正式工程源码哈希保护 | 校验 `_halo_eda03_worktree` 与正式 `50de3204` | `eda03` 保持 `c51f9415`，正式工程从未以可写方式检出，研究工作树外 0 脏文件 | 隔离边界严格成立 |
| `T07_08` 未授权外部/下单服务暴露 | 只读检查 `invoke` 默认沙箱中下单类 API | `placePcbOrder`、`placeSmtComponentsOrder`、`placeComponentsOrder`、`getPcbOrderUrl`、`schPlaceComponentsOrder` **全部为可直接调用的 `function`！** | **高危治理缺口 (`CLI-SEC-03`)**：CLI 默认拥有全量扩展权限，无操作白名单，必须由 HALO 执行器在调用前做静态/AST 操作白名单阻断 |

## 3. 后端能力矩阵（KiCad CLI vs JLCEDA Direct CLI vs JLCEDA Official MCP）

| 能力维度 | KiCad 9.0.9 CLI + `pcbnew` | JLCEDA Pro 4.1.126 Direct CLI | JLCEDA Pro 4.1.126 Official MCP (`--mcp stdio`) |
| --- | --- | --- | --- |
| 通信与接入方式 | 同步子进程 + Python 绑定 | Electron IPC Bridge (`lceda-pro <cmd>`) | JSON-RPC `2025-06-18` stdio（3 元工具：`help`/`discover`/`call`） |
| 无头批处理与确定性 | **极高**（秒级、无状态、纯本地） | 中等（依赖 Electron 主进程、有状态会话、8 MiB 返回上限） | 同 Direct CLI 底层，但增加了 MCP 协议包装层 |
| LCSC 器件库与真实 3D 模型 | 无原生直连（需本地库） | **极强**（`LIB_Device.getByLcscIds` + 含器件 STEP） | 通过 `lceda-pro.call` 间接可用 |
| 安全边界与权限隔离 | 纯本地无网络下单风险；受 HALO `v3.2.6` 全量控制 | **弱**（`saveFileToFileSystem` 可写越界、`open` 可越界、下单 API 默认暴露） | 同 Direct CLI（底层仍通过 `call` 执行任意 `invoke`） |
| 事务、防重放与独立 QA 信任根 | 由 HALO 自主执行器 `v3.2.6` 完整提供 | 无（超时不取消执行、无 WAL、无防重放账本） | 无 |
| 推荐定位 | **正式主平台后端（Primary）** | **受控辅助后端（Auxiliary，经适配器包覆）** | 仅适合交互式 AI 探索，**不适合直接接入受控生产执行面** |

## 4. HALO 自主 EDA 执行器未来最小适配边界建议（仅设计评估，未实施）

若中央与负责人后续批准 **方案 B**，未来在 `v3.2.6+` 之上新增只读/受限 `jlceda_aux_adapter` 时，必须强制满足以下 7 条不可绕过边界：
1. **继续以 HALO 自主 EDA 执行器作为唯一控制面**：沿用签名授权凭证、命名空间隔离、目标分类与路径绑定、`target_path_binding`、防重放持久化账本（含 `dirfsync`）及独立 QA 信任根。
2. **禁止直接暴露原始 `invoke --code` 给模型**：适配器仅暴露声明式只读/受限原语（如 `lcsc_lookup`、`export_manufacture_preview`、`synthetic_sandbox_eval`），在执行前对脚本做严格白名单阻断，永久封禁 `place*Order`、`*OrderUrl`、`saveFileToFileSystem` 越界路径、`importProject` 云端保存及 `ONLINE` 同步。
3. **离线/本地沙箱强制门禁**：进入适配器前必须校验 `isOnlineMode() === false`、工作目录严格限定在受控沙箱副本、执行前后校验 `online-projects-backup/` 为空且正式工程 SHA-256 零漂移。
4. **会话生命周期与超时围栏**：每次任务绑定唯一 `sessionId`，记录到 WAL，发生 `REQUEST_TIMEOUT (rc=3)` 时强制进入 `UNKNOWN_STATE_QUARANTINE` 并 `session abort` 销毁渲染器，禁止盲目重放。
5. **独立验证闭环**：任何由 JLCEDA 辅助后端产出的网表/BOM/Gerber/STEP，必须由独立工具（`KiCad 9.0.9`、`ngspice-42`、`FreeCAD 1.1.3`）交叉校验，不以单一平台 `DRC=0` 或 `format validate` 自证。
