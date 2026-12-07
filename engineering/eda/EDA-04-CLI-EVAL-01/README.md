# ZYD HALO｜`EDA-04-CLI-EVAL-01` 嘉立创EDA专业版官方 CLI + Skill 隔离工程评估

- **执行窗口**：`ZYD-HALO-06-EDA`
- **隔离研究分支**：`agent/eda-cli-eval-r1`（基于固定 `v3.2.6` 起始 `HEAD = c51f9415c79f1afb8b3e1d0a0587782ad4c24cff`；原 `agent/eda-03` 保持 100% 未动）
- **评估对象**：嘉立创EDA专业版官方国内版 `lceda-pro 4.1.126.e878aa07` CLI + 官方 Skill (`easyeda/easyeda-cli-skill@becfd43a`) + 官方 MCP (`--mcp stdio`)
- **核心结论建议**：推荐 **方案 B**（保留 `KiCad 9.0.9 + HALO 自主 EDA 执行器` 作为正式主平台与安全/事务/独立 QA 控制面；将嘉立创 CLI 定位为受控辅助后端）。本窗口仅提交实证评估建议，**不单方面冻结或切换正式平台路线**，`NOT FROZEN / NOT FOR FAB`，`formal_routing_authorized=false`。

## 目录索引

- `01_env_and_tool_versions/` — 环境与工具版本清册、`lceda-pro` 二进制摘要、运行时与 MCP 探测日志、T01 报告
- `02_official_sources_and_skill/` — 官方来源索引与哈希、Apache-2.0 官方 Skill 固化副本、本机 `--help` / API 签名、逆向转换 API 核查
- `03_cli_scripts/` — 本轮全部可复现 Python / CLI 实测脚本（T02–T07）
- `04_minimal_test_projects/` — 仅含合成最小测试工程（Platform A KiCad 9 / Platform B JLCEDA `.eprj3` / T04 合成镜腿 `.eprj3` 与解包制造产物；零嵌套 ZIP、零夹带 HALO 正式板文件）
- `05_native_logs_and_results/` — T02 公开参考板与合成工程全链路原生执行日志、命令与退出码
- `06_halo_3board_compatibility/` — T03 HALO 正式三板 KiCad 9.0.9 原生基线、本地隐私静态审计、12 维兼容性差异及 FreeCAD 1.1.3 STEP 复核
- `07_kicad_vs_jlceda_ab/` — T05 KiCad 9.0.9 vs JLCEDA 4.1.126 同规格 A/B 对照基准数据与报告
- `08_routing_and_miniaturization/` — T04 合成 `30.0×7.5 mm` 四层 AR 镜腿 `01005/0201/0402/FPC`/差分/常规通孔与 `startAutoRouting` 实测
- `09_toolchain_and_adapter_arch/` — T06 多工具联合验证（`ngspice-42` + `FreeCAD 1.1.3`）、T07 8 场景安全故障注入、后端能力矩阵与未来适配器边界建议
- `10_defects_blockers_and_recommendation/` — 实证工程缺陷账本、继承治理阻塞与 A/B/C/D 平台建议报告
- `SIGNOFF.json` — 本窗口正式签署裁定与继承治理基线
- `SHA256SUMS.txt` — 本目录有效载荷 SHA-256 校验清单（明确自引用排除 `SHA256SUMS.txt`）
