# T01 环境盘点、前置核实与隔离策略报告

## 1. 基线与工作区前置检查

| 检查项 | 实测结果 | 结论 |
| --- | --- | --- |
| 隔离研究工作树 | `_halo_eda04_cli_worktree` 位于 `agent/eda-cli-eval-r1`，起始 `HEAD = c51f9415c79f1afb8b3e1d0a0587782ad4c24cff` | PASS |
| 原 `agent/eda-03` (`v3.2.6`) 保护 | `_halo_eda03_worktree` 全程未改动，保持 `c51f9415c79f1afb8b3e1d0a0587782ad4c24cff` 且洁净 | PASS |
| 正式 HALO 三板输入核实 | `50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0` 下 `eco_staging_candidate/` 共 `113/113` 文件与铜层清理锚 `bbb4ee3d46d0f6fe2199a4b716148a5e0646220f` 逐字节一致 | PASS |
| 正式板文件写保护 | 正式三板仅通过 `git show` 导出到只读隔离临时目录供 KiCad/JLCEDA 分析，测试结束后清理，仓库原件零改动 | PASS |
| 已有非官方工具/第三方 Skill 隔离 | 发现本机存在非官方 `easyeda.exe` 及 `~/.codex/skills/easyeda-agent`，全程未调用、未覆盖、未修改 | PASS |
| 用户已运行 JLCEDA GUI 会话保护 | 会话 `f1913c58-9dbe-4bed-856d-af7be314f4de` (`origin: "user"`) 全程保持 `alive`，仅关闭本任务创建的 `origin: "cli"` 无头会话 | PASS |

## 2. 工具链与版本清册

- **嘉立创EDA专业版（官方国内版 `lceda-pro`）**：`4.1.126.e878aa07`（满足 CLI 最低 `>= 4.1.70`、推荐 `>= 4.1.118` 要求），位于 `D:/lceda-pro/lceda-pro.exe`（已预装，零提权、零改全局配置）。
  - `lceda-pro.exe`：`222,989,936 B`，SHA-256 `6595d03d5a4416fd7390bb07269384df3151a276d9aa2f345e2babed9f0633f4`。
  - `resources/app/cli-node.js`：`2,467,835 B`，SHA-256 `fb415c964c55c0f7690922fc5c0df2a6846599af6c614f6a694fcb9b38985908`。
  - `lceda-pro doctor`：`ok: true, connected: true, versionMatch: true, resultChannel: true, endpoint: JLCEDAPro129ac119`。
  - 官方 MCP Server（`lceda-pro --mcp stdio`）：实测支持 MCP `2025-06-18`，暴露 3 个元工具：`lceda-pro.help`、`lceda-pro.discover`、`lceda-pro.call`。
- **KiCad 原生工具链（WSL2）**：`kicad-cli 9.0.9` + `pcbnew 9.0.9`。
- **电路仿真工具（WSL2）**：`ngspice-42`。
- **3D 机械几何校验（WSL2）**：`FreeCAD 1.1.3`（Revision `20260725`）。
- **Antigravity Skill 加载方式**：按指令不假定 `.claude` 目录自动加载，直接克隆官方仓库 `easyeda/easyeda-cli-skill@becfd43ab17d6456d0d42347324ac88e72c54651` 并将 `SKILL.md` 与探测脚本固化到本研究目录 `02_official_sources_and_skill/vendored_easyeda_cli_skill/` 中显式读取执行。

## 3. 关键运行时发现（文档与本机实测差异）

1. **Windows GUI 子系统标准输出捕获**：`lceda-pro.exe` 为 Windows GUI 子系统二进制，在 PowerShell 直接调用时若不接管道（`| Out-String`）或不由 Python `subprocess.run(..., capture_output=True)` 捕获，终端会显示空输出。
2. **`ONLINE` 全局模式 vs 本地 `.eprj3` 自动半离线会话**：初次运行 `lceda-pro mode query` 返回 `ONLINE`，直接 `open --headless true` 无工程路径会话时调用 `SYS_FileSystem.getProjectsPaths()` 抛出 `错误：非半、全离线客户端环境无法调用本接口！`；而通过 `open --path <本地.eprj3> --headless true` 打开任意本地工程后，该会话自动以半离线本地上下文运行（`isOnline=false, isHalfOffline=true, user={}`），无需篡改全局配置且零云端备份（`online-projects-backup/` 全程为空 `[]`）。
3. **异步就绪态时序**：`open --path` 返回后 `getReadyState()` 在 `notLoaded -> loading -> ready` 间需约 3–5 秒，且部分场景下 `getReadyState()==='ready'` 瞬间早于 `getAllPcbsInfo()` 填充，自动化脚本必须轮询文档列表非空。
