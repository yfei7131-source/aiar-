# ZYD HALO｜EDA-02 平台及 AI Skill 联合选型决策报告

> **任务基线**：仓库 `https://github.com/yfei7131-source/aiar-`｜`main = 366076e02ee057fcca0ee8e22cde7943366c8b95`｜`EDA-01 = 085ed46300eb4f197fb0f26c7879607150d8f3a3`｜`QA-01 = 8b83bda3b247a9485adf967d321ba7979502cf3d`｜独立分支 `agent/eda-02`｜唯一成果目录 `engineering/eda/EDA-02/`。
> **数据完整性声明**：本文全部数值均由同基线实板执行与自动化审计脚本生成，原始证据完整留存于 `evidence/`、`workspaces/` 与 `EDA_BENCHMARK.csv`，无任何插值或脑补；`research/INT-02/CR01-R5-R6-R2/` 全程零修改。

---

## 1. 核心结论速览（5 大工程问题直接回答）

| 核心问题 | 实测结论（无预设偏向） | 关键量化证据 |
| :--- | :--- | :--- |
| **Q1. 平台适配性**<br>(KiCad 9 vs 嘉立创 EDA 专业版) | **KiCad 9.0.9 显著更适配 ZYD HALO 六层 HDI 高密度智能眼镜研发**。嘉立创专业版导入拓扑准确且 Gerber/IPC-D-356A 导出顺畅，但导入丢失 100% `.kicad_dru` 规则、5/5 介质厚度及 100% 锁定属性，无头本地自动布线不可用且为单向专有格式。 | KiCad 9.0.9 原生 0 损耗、0 DRC 增量完成 `81/188`；JLCEDA Pro 4.1.97 导入后产生 `3,431` 项原生 DRC 错误（`1,903 + 1,528`），原生自动布线 `0/56` 净增（`DISQUALIFIED`）。 |
| **Q2. 开源 AI Skill 战力**<br>(真实六层 HDI 存量 PCB) | **无任何现有开源 AI Skill 可直接胜任六层 HDI 存量残局**。KiCad 侧 `Novin3dp v2` 原版在 KiCad 9.0.9 上因 SWIG 接口代际不兼容直接崩溃；打入最小兼容垫片后仅完成 `16/188` 且引入 `23` 项 `hole_clearance` DRC 错误。`1999AZZAR/pcb-skill`、`easyeda-agent v1.24.0`、`easyeda-api-skill` 均在 T01 Gate-0 淘汰。 | `Novin3dp v2` 原版 `0.00` 分（`DISQUALIFIED`），KiCad-9 垫片版 `31.30/100`；`1999AZZAR`、`easyeda-agent v1.24.0`、`easyeda-api-skill` 全部止步 T01 Gate-0。 |
| **Q3. 残局收敛能力**<br>(当前 188 项未连接) | **`HALO EDA Executor v2 (Hybrid)`（自研 6L 连续几何 A* + 实心铺铜缝合 + 事务化按网络提交 `FastRoute v0.1.16` + 悬空铜清理）综合最强**。在严格零存量铜篡改前提下净解决 **`81/188 (43.09%)`**，且保持 **`0` 新增 DRC 错误、`0` 新增警告、`0` 短接**。 | `HALO v2 Hybrid`: **`79.88/100`**（`PCB1 116→63`, `PCB2 72→44`, `QA-01=PASS`, `FAB=PASS`, KiCad 10 `--refill-zones` 100% 一致）；裸 `FastRoute v0.1.16` 虽解 `66/188` 但产生 `216` 项 DRC 错误（`46.02/100`）；裸 `Freerouting v2.6.0` 优化器超 600s 死等输出 `0 B` SES（`DISQUALIFIED`）。 |
| **Q4. 自研演进路线**<br>(`HALO EDA Executor`) | **坚持以自研 `HALO EDA Executor` 为主干，不为升级而升级，仅合入 4 项经实测证明高 ROI 的最小必要改进**（见第 7.3 节），不整套替换为任何开源 Skill。 | 仅凭 4 项定向改进，自研引擎净收敛数从 `54/188 (28.72%)` 跃升至 **`81/188 (43.09%)`**（`+50.0%` 相对提升），总分从 `70.97` 升至 **`79.88`**，全程 0 DRC 错误、0 人工介入。 |
| **Q5. 正式工具定型**<br>(双轨平台与组合路线) | **短期攻坚轨（当前 `R5-R6-R2`）**：100% 留在 KiCad 9.0.9，立即向 Agent 0 交付 2 份干净 JSON 增量补丁（先落地 `-81/188`），剩余 `107` 项由 Agent 0 审批局部白名单重布或确认六层盘中孔/盲埋孔工艺后闭环。<br>**下代架构轨（后续整板迭代）**：**继续坚持 KiCad 9/10 原生为主研发平台 + `HALO EDA Executor v2` + `QA-01`**；嘉立创 EDA 专业版（`lceda-pro CLI`）仅作为**单向 BOM/立创商城选型与 DFM/SMT 贴片辅助工具**，不迁移为主设计平台。 | KiCad 原生文本可 Git 审计、`kicad-cli` 确定性无头验证、无单向锁死风险；JLCEDA Pro 在补齐无损规则/叠层导入、离线无头本地求解器及开放双向格式前不具备替代条件。 |

---

## 2. 前置门禁、基线锁定与 PCB2 权威仲裁

正式执行 T01 前已完成全部 5 项前置核验，原始基线固化于 [`baseline_locked/`](baseline_locked/SHA256SUMS.txt)（共 17 个文件，一键复现脚本每次运行强制逐文件核验 SHA-256）：

1. **PCB2 差异前置仲裁**（完整 6 行书面裁决见 [`baseline_locked/PCB2_ARBITRATION.md`](baseline_locked/PCB2_ARBITRATION.md)）：
   - **候选 A**（`executed_inputs/.../PCB2_Left_Sub_30mm_r6r2.kicad_pcb`，`287,430 B`，SHA-256 `7bb422ea4486f95d49a723538a9045a94cf5467367320c78e1edecb0ff203aa8`）为历史原生 DRC 及 `RESULTS_SHA256SUMS.txt` 真实输入，存量铜 100% 完整，精确匹配 `N_base = 72`。
   - **候选 B**（`01_hardware_kicad/.../PCB2_Left_Sub_30mm_r6r2.kicad_pcb`，`289,760 B`，SHA-256 `f2d4b2dc...`）在 DRC 结束后被覆写且未经复核；经 `QA-01` `diff_pcb_pair(A→B)` 实测触发 **FAIL（`20` 项 `DIFF_NET_COPPER_REDUCED` 错误）**，直接清空 `G_DSG_LB`（`9→0`）、`I2S_DOUT`（`13→0`）、`SPK_L_N`（`30→0`）并删减 17 条既有走线。
   - **裁决**：锁定**候选 A** 与 **PCB1**（两目录字节一致，`334,824 B`，SHA-256 `d43736d9ff2bad83aaf9f0cc6752a71034b24b0e34e8343166157f72e3761c4f`）作为唯一实验起点。
2. **锁定基线实测快照**（[`baseline_locked/BASELINE_SNAPSHOT.json`](baseline_locked/BASELINE_SNAPSHOT.json)）：
   - **PCB1（右腿主板）**：`97` 器件、`1,212` 走线段、`127` 通孔（全为 `0.35/0.20 mm` `F.Cu↔B.Cu`）、`0` 铺铜区、`774.719 mm` 存量铜、`116` 未连接（33 个网络，其中 `GND=53, VSYS=19`）、`0` DRC 错误、`99` DRC 警告、`0` ERC 错误。
   - **PCB2（左腿副板）**：`86` 器件、`1,076` 走线段、`113` 通孔（全为 `0.35/0.20 mm` `F.Cu↔B.Cu`）、`0` 铺铜区、`686.948 mm` 存量铜、`72` 未连接（18 个网络，其中 `GND=37, VSYS=15`）、`0` DRC 错误、`88` DRC 警告、`0` ERC 错误。
   - **合计基线**：**$N_{\text{base}} = 188$**（`PCB3 = 0`），`0` DRC 错误、`0` ERC 错误、`0` 短接、`187` 存量警告；`.kicad_pro` 中 `allow_blind_buried_vias` 与 `allow_microvias` 均未开启，全部 `240` 颗存量过孔均为 `0.35/0.20 mm` 通孔，`.kicad_dru` 强制 `min_hole_clearance = 0.20 mm`、`hole_to_hole = 0.25 mm`、`edge_clearance = 0.20 mm`。
3. **宿主与跨子系统环境预检**：
   - WSL2 Linux：`KiCad 9.0.9`（`kicad-cli` + SWIG `pcbnew`）、Python 3.12、`gcc`（编译 `Novin3dp` C 核 `libncr.so`）、隔离虚拟环境 `/home/zyd/.venvs/eda02_novin/`（不污染系统）。
   - Windows 宿主：`KiCad 10.0.7`（仅用于 T03 只读 `--refill-zones` 跨版本交叉复核，不作开发基准）、`JLCEDA Pro 4.1.97.04b092ac`（`lceda-pro` 官方 CLI）。宿主无 Node.js 18+、无 Java 25（`Freerouting v2.6.0` 使用官方 GraalVM 原生可执行包 `freerouting-cli-2.6.0-linux-x64` 消除 JDK 依赖）。

---

## 3. 四层解耦审计与 T01（Gate-0 存量六层残局准入）

### 3.1 接口代际与四层解耦核查（遵循第 3 节铁律）

| 候选 ID | EDA 平台 | AI Skill / 编排层 | 通信接口与代际 | 几何布线求解器 | 许可证 | T01 Gate-0 结论 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `HALO_EDA_Executor_v2_Hybrid` | KiCad 9.0.9 | 自研 Skill + 混合事务编排 | `kicad-cli 9.0.9` + SWIG `pcbnew`（废弃代际）+ FastRoute CLI | 自研 6L 连续几何 A* + 实心铺铜缝合 + 事务化 `FastRoute v0.1.16` | 项目内部 / MIT 兼容 | **PASS**（修复 PCB1 硬编码禁布区后全通过） |
| `HALO_EDA_Executor_085ed463` | KiCad 9.0.9 | 自研 EDA-01 Skill | `kicad-cli 9.0.9` + SWIG `pcbnew`（废弃代际） | 自研 6L HDI A* + 铺铜缝合 | 项目内部 | **PASS**（显式 `keepouts=[]` 通过；暴露 `keepouts=None` 默认硬编码 PCB1 `ANT1_RF_KEEPOUT` 缺陷） |
| `FastRoute_v0_1_16_bare` | KiCad 9.0.9 | 无（裸引擎对照） | Specctra DSN/SES CLI + `pcbnew` | `parisxmas/fastroute v0.1.16`（Rust） | GPL-3.0 | **PASS**（`1.09s`，0 DRC，5 盲埋孔保留） |
| `Freerouting_v2_6_0_bare` | KiCad 9.0.9 | 无（必测裸引擎） | Specctra DSN/SES GraalVM 原生 CLI | `freerouting v2.6.0` | GPL-3.0 | **PASS**（`3.54s`，0 DRC，4 类盲埋孔焊盘栈保留） |
| `Novin3dp_claude_KiCad_v2` | KiCad 9.0.9 | `Novin3dp` v2 (`2174c18b`) | **废弃 SWIG `pcbnew`（仅适配 KiCad 10 重载）** + C `ctypes` | `astar1.py` / `libncr.so`（PathFinder C 核）+ `plane_via.py` | MIT | **PASS**（`astar1.py` `1.56s` 过 Gate-0；但整板 `ncroute.py` 在 KiCad 9.0.9 崩溃，见下） |
| `easyeda_cli_skill_JLCEDA_4_1_97` | JLCEDA Pro 4.1.97 | `easyeda/easyeda-cli-skill` (`0b00b83a`) | **官方 `lceda-pro` 无头 CLI**（`open --headless`, `invoke`, MCP 友好） | JLCEDA 原生 `startAutoRouting` / `autoRouting` | MIT / 闭源客户端 | **PASS**（无头导入 6L + 跨层布线 `ratlines 1→0` + 导出 Gerber/IPC-D-356A；但规则与锁丢失） |
| `1999AZZAR_pcb_skill` | KiCad 9.0.9 | `1999AZZAR/pcb-skill` (`aa581337`) | 废弃 SWIG `pcbnew` + `kicad-cli` | FreeRouting JAR 薄封装 | MIT | **FAIL（T01 淘汰）** |
| `zhoushoujianwork_easyeda_agent_v1_24_0` | JLCEDA Pro | `easyeda-agent v1.24.0` | 自建 Go Daemon（`60832-60841`）+ 手工安装 `.eext` | 离线 2 层 Go 求解器（0 过孔）+ 客户端自动布线封装 | MIT（beautify Apache-2.0） | **FAIL（T01 淘汰）** |
| `zhoushoujianwork_easyeda_agent_v1_20_0` | JLCEDA Pro | `easyeda-agent v1.20.0` | 同上（落后 `v1.24.0` 187 个提交） | 同上 | MIT | **STATIC_ONLY（按第 3.2 节不装机）** |
| `easyeda_api_skill` | JLCEDA Pro | `easyeda/easyeda-api-skill` (`19bdc16c`) | Node.js 18+ WS 桥（`49620-49629`）+ 手工 `run-api-gateway.eext` | 无内置求解器（已被官方 `lceda-pro` CLI 取代） | MIT（无根 LICENSE） | **FAIL（T01 淘汰）** |

> **KiCad 接口代际专项结论（对应第 3.1 节）**：本次审计的所有 KiCad 路线候选（含自研 `HALO EDA Executor`、`Novin3dp v2`、`1999AZZAR/pcb-skill`）**均未接入 KiCad 9 官方推荐的 IPC API（`kipy`）**，仍依赖 `kicad-cli` + 已标记废弃的 SWIG `pcbnew`。`Novin3dp v2` 在真实 KiCad 9.0.9 实测中因调用 KiCad 10 专属 SWIG 重载 `CONNECTIVITY_DATA.GetConnectedItems(it)`（KiCad 9.0.9 缺少 `std::vector<KICAD_T>` Python 绑定）直接抛出 `TypeError` 崩溃，实证了 SWIG 绑定的跨版本脆弱性。

### 3.2 T01 Gate-0 淘汰详情与静态对照证据

最小六层存量测试板位于 [`workspaces/gate0_test/gate0_6l_legacy.kicad_pcb`](workspaces/gate0_test/gate0_6l_legacy.kicad_pcb)（6 铜层 `F.Cu–B.Cu`、5 颗锁定盲埋孔覆盖 `F.Cu–In1.Cu` / `In1.Cu–In4.Cu` / `In4.Cu–B.Cu`、7 条锁定存量走线、1 条跨层飞线 `I2C_SCL`，初始 0 DRC 错误）：

- **`1999AZZAR/pcb-skill`（T01 FAIL，证据 [`t01_gate0_kicad_and_solvers.json`](evidence/t01_gate0_kicad_and_solvers.json)）**：① `route_kicad.py export --config` 触发源码级崩溃（`AttributeError: module 'dsn_rewrite' has no attribute 'rewrite_dsn'`）；② `kicad_ctl.py` 缺少未声明依赖 `sexpdata`；③ `ses_import.py` 未翻转 Specctra Y 轴且硬编码 4 层表及 `0.6/0.3 mm` 通孔，导入 Gate-0 后产生 **`15` 项 DRC 错误、`2` 项未连接**，且 `SKILL.md` 明确限定 2/4 层手工焊接板（不支持 QFN/DFN）。
- **`zhoushoujianwork/easyeda-agent v1.24.0`（T01 FAIL，证据 [`t01_gate0_easyeda_family.json`](evidence/t01_gate0_easyeda_family.json)）**：① 离线 Go 求解器 `pcb route solve` 帮助文档明确限制为 `TOP/BOTTOM single-layer, zero new vias`（不支持 6 层跨层）；② 在线控制通道 `easyeda health` 返回 `rc=1`（`60832–60841` 不可达），且其 `SKILL.md` 禁止 Agent 在用户未手动打开编辑器窗口并安装 `.eext` 插件前自行拉起客户端，无法满足自主无头执行。但其工程契约设计（`--doc` 写前钉死、`save→reload→readback` 写后复核、`pcb route-diagnose`）具有借鉴价值。
- **`zhoushoujianwork/easyeda-agent v1.20.0`（STATIC_ONLY，证据 [`t01_releases_and_easyeda_diff.json`](evidence/t01_releases_and_easyeda_diff.json)）**：严格按第 3.2 节仅作 Git Tag 静态对比。`v1.20.0 → v1.24.0` 共推进 **`187` 个提交**，新增 `pcb layout simulate/ripup`（整组器件移动与拆线规划）、`pcb fanout`、`pcb route-diagnose`、离线 2 层 `pcb route solve/check`、`sch zone-arrange` 及 `--doc` 防切页竞态机制，但底层仍未突破 6 层跨层求解与手工 `.eext` 依赖。
- **`easyeda/easyeda-api-skill`（T01 FAIL，证据 [`t01_gate0_easyeda_family.json`](evidence/t01_gate0_easyeda_family.json)）**：宿主缺少 Node.js 18+（`FileNotFoundError`）且要求手工在运行中的 GUI 加载 `run-api-gateway.eext`（端口 `49620–49629`），无内置求解器，功能上已被嘉立创官方 `lceda-pro` CLI（`v4.1.70+`）全面取代。

---

## 4. 跨平台等效性与 Specctra DSN 协议规则损耗定量审计

### 4.1 KiCad → 嘉立创 EDA 专业版 4.1.97 导入等效性（证据 [`t02_lceda_pro_pcb1_pcb2.json`](evidence/t02_lceda_pro_pcb1_pcb2.json)、[`t02_lceda_autoroute_diag3.json`](evidence/t02_lceda_autoroute_diag3.json)）

通过 `easyeda/easyeda-cli-skill` 调用本地 `lceda-pro open --headless true` + `invoke` 完成真实 `PCB1`、`PCB2` 无头导入、锁铜、DRC、自动布线与光绘/IPC-D-356A 导出：

| 核查项 | PCB1（KiCad 基线 → JLCEDA 导入） | PCB2（KiCad 基线 → JLCEDA 导入） | 结论 |
| :--- | :---: | :---: | :--- |
| 器件 / 焊盘数 | `97 / 421` → `97 / 421` | `86 / 297` → `86 / 297` | **100% 拓扑保留** |
| 走线段 / 通孔 / 飞线数 | `1,212 / 127 / 116` → `1,212 / 127 / 116` | `1,076 / 113 / 72` → `1,076 / 113 / 72` | **100% 网表与图形保留** |
| 6 层激活铜层与盲埋孔层对（Gate-0） | 6 铜层全部激活；Gate-0 3 组盲埋孔保留 | 6 铜层全部激活 | 铜层拓扑保留 |
| **介质厚度 / 总板厚** | **`5/5` 介质层厚度归 `0`，总厚退化为 `3.545 mil`** | **`5/5` 介质层厚度归 `0`，总厚退化为 `3.545 mil`** | **严重损耗（阻抗栈失效）** |
| **存量锁定标记（`locked`）** | **`0` 条锁定（100% 丢失，需 API 补锁）** | **`0` 条锁定（100% 丢失，需 API 补锁）** | **100% 丢失** |
| **`.kicad_dru` 制造规则与 DRC** | **规则未导入 → `1,903` 项原生 DRC 错误**<br>(`Track Error 1213, Safe Spacing 410, No Connection 152, Via Size 127, Netlist 1`) | **规则未导入 → `1,528` 项原生 DRC 错误**<br>(`Track Error 1082, Safe Spacing 240, Via Size 113, No Connection 92, Netlist 1`) | **100% 规则失配（合计 `3,431` 错）** |
| **无头原生自动布线** | `startAutoRouting` 报错：`自动布线作业启动失败` | `startAutoRouting` 报错 + `autoRouting` 返回 **`success: false, 0/56 nets, duration: 0`** | **无头自动布线不可用（`0/188`）** |
| **Gerber & IPC-D-356A 导出** | `127,642 B` Gerber + `61,082 B` `.356a` | `112,219 B` Gerber + `48,452 B` `.356a` | **无头制造导出 PASS** |
| **逆向回写 `.kicad_pcb`** | 不支持（仅专有 `.eprj2` / `.epro2`） | 不支持 | **单向不可逆** |

### 4.2 KiCad → Specctra DSN 协议规则截断定量审计（证据 [`t02_bare_fastroute_v0116.json`](evidence/t02_bare_fastroute_v0116.json)）

对 `PCB1`（`90,242 B` DSN）与 `PCB2`（`72,696 B` DSN）逐条审计 `.kicad_dru` / `.kicad_pro` 11 项核心规则保留率：
- **仅保留 2/11（`18.2%`）**：默认 `clearance 0.09 mm`、`via 0.35/0.20 mm` 焊盘栈（且存量 `(locked)` 图形 100% 正确导出为 `(type fix)`）。
- **丢失 9/11（`81.8%`）**：`hole_clearance 0.20 mm`、`hole_to_hole 0.25 mm`、`edge_clearance 0.20 mm`、`track_width min 0.09 mm`、`RF_clearance 0.12 mm`、`PWR_BUS width 0.18 mm / clearance 0.15 mm`、`diff_pair gap/width`、`copper_zones`。
- **实测工程后果**：裸 `FastRoute v0.1.16` 虽在 `243.45s` 内布通 `66/188` 项，但因 DSN 丢失 `hole_clearance 0.20 mm`，直接引入 **`216` 项原生 DRC 错误（其中 `200` 项为 `hole_clearance`、`8` 项 `clearance`、`8` 项 `track_width`）**。实测还发现：若强行在 DSN 中把全局 `via_wire` 抬高至 `128 µm`，会导致 FastRoute 对存量固定过孔误报 `pre-existing, unfixable, fixed_route` 锁死；正确架构是将 FastRoute 置于**按网络级全有或全无原生 DRC 事务回滚**之后，由原生连续几何 A* 接管精细收尾（即 `HALO v2 Hybrid` 方案）。

---

## 5. T02 同基线实板对照实验与 T03 三级交叉复核

### 5.1 阶段 B：整板 188 项残局收敛总表（统一约束：`locked_copper_mutated_count = 0`）

| 候选方案 | PCB1 未连<br>(`116→`) | PCB2 未连<br>(`72→`) | 合计净解<br>(`N_base=188`) | 增量布通率 | 新增 DRC 错<br>（含复灌） | 新增警告 / 短接 | 存量篡改数 | 新增铜长 (mm) / 过孔 | 总耗时 (s)<br>(Agent + Solver) | `QA-01` / 制造终审 / KiCad 10 复核 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`HALO_EDA_Executor_v2_Hybrid`** | **`63` (`+53`)** | **`44` (`+28`)** | **`81 / 188`** | **`43.09%`** | **`0`** | **`0 / 0`** | **`0`** | `+175.724` / `+40` | `658.75`<br>(`398.50 + 260.25`) | **PASS / PASS / 100% 一致** |
| `HALO_EDA_Executor_085ed463` | `79` (`+37`) | `55` (`+17`) | `54 / 188` | `28.72%` | `0` | `0 / 0` | `0` | `+157.829` / `+39` | `370.43`<br>(`370.43 + 0.00`) | **PASS / PASS / 100% 一致** |
| `FastRoute_v0_1_16_bare` | `84` (`+32`) | `38` (`+34`) | `66 / 188` | `35.11%` | **`216`**<br>(`97+119`) | `+3 / 0` | `0` | `+384.978` / `+31` | `251.45`<br>(`8.00 + 243.45`) | PASS (无删铜) / PASS / 100% 一致 |
| `Novin3dp_claude_KiCad_v2_k9shim` | `104` (`+12`) | `68` (`+4`) | `16 / 188` | `8.51%` | **`23`**<br>(`18+5`) | `0 / 0` | `0` | `+168.765` / `+17` | `219.30`<br>(`15.00 + 204.30`) | PASS (无删铜) / PASS / 100% 一致 |
| `Novin3dp_claude_KiCad_v2_stock_k9` | `116` (`0`) | `72` (`0`) | `0 / 188` | `0.00%` | `0`（崩溃） | `0 / 0` | `0` | `0` / `0` | `6.97`（崩溃） | N/A（`TypeError: GetConnectedItems`） |
| `Freerouting_v2_6_0_bare` | `116` (`0`) | `72` (`0`) | `0 / 188` | `0.00%` | `0`（超时） | `0 / 0` | `0` | `0` / `0` | `1206.24`<br>(`6.00 + 1200.24`) | N/A（优化器超 600s/板，`0 B` SES） |
| `easyeda_cli_skill_JLCEDA_4_1_97` | `116` (`0`) | `72` (`0`) | `0 / 188` | `0.00%` | **`3,431`**<br>(`1903+1528`) | `0 / 0` | `0` | `0` / `0` | `197.00`<br>(`197.00 + 0.00`) | IPC-D-356A PASS；自动布线 `0/56` |

> **关键负向实验证据留存**：
> 1. **`Freerouting v2.6.0`（[`t02_bare_freerouting_v260.json`](evidence/t02_bare_freerouting_v260.json)）**：`-mp 40` 在 `660s` 超时；`-mp 8` 在 `420s` 超时；即使降至 `-mp 2 -mt 4`，两板分别在 `209.11s`（剩 `74` 未通）和 `78.80s`（剩 `42` 未通）完成布线阶段后，均在 **Optimization Stage** 卡死超 `600s` 且因 CLI 缺少 `--max-time`、无关闭优化器参数、无增量 `.ses` 落盘，最终输出 **`0 B` SES**。
> 2. **`Novin3dp v2`（[`t02_novin3dp_v2.json`](evidence/t02_novin3dp_v2.json)、[`t02_novin3dp_v2_k9shim.json`](evidence/t02_novin3dp_v2_k9shim.json)）**：原版在 KiCad 9.0.9 直接崩溃；加入 1 函数几何并查集垫片并调小 `plane_via_dru.py` 至 `0.35/0.20 mm` 后可跑通，但因 `slack.Field` 未建模 `0.20 mm` 钻孔 `hole_clearance` 导致 `23` 项钻孔间距错误，且 `plane_via.py` 固定 `0.5 mm` 板边留白在 `7.4–7.8 mm` 超窄眼镜腿板上导致电源过孔严重饥饿（仅解决 `5/131` 电源飞线）。

### 5.2 阶段 A：6 类局部高难专项量化对比（证据 [`t02_phase_a_6scenarios.json`](evidence/t02_phase_a_6scenarios.json)）

| 专项场景（PCB1 + PCB2 合并基线） | `HALO v2 Hybrid`<br>(`0` DRC 错) | `HALO EDA-01`<br>(`0` DRC 错) | 裸 `FastRoute v0.1.16`<br>(`216` DRC 错) | `Novin3dp v2` 垫片<br>(`23` DRC 错) |
| :--- | :---: | :---: | :---: | :---: |
| **S1. 电源专项剩余网络**（`131` 项） | **`72/131 (55.0%)`** | `47/131 (35.9%)` | `56/131 (42.7%)` | `5/131 (3.8%)` |
| **S2. 细间距器件逃线**（`≤0.55 mm`，`64` 项） | **`31/64 (48.4%)`** | `22/64 (34.4%)` | `25/64 (39.1%)` | `8/64 (12.5%)` |
| **S3. 六层跨层布线**（`104` 项） | **`35/104 (33.7%)`** | `17/104 (16.3%)` | `19/104 (18.3%)` | `5/104 (4.8%)` |
| **S4. 高速差分与射频**（`6` 项：`USB/XTAL/RF`） | **`2/6 (33.3%)`** | `2/6 (33.3%)` | `2/6 (33.3%)` | `2/6 (33.3%)` |
| **S5. 局部极度拥塞区**（`98` 项） | **`51/98 (52.0%)`** | `20/98 (20.4%)` | `33/98 (33.7%)` | `4/98 (4.1%)` |
| **S6. 非平面信号子集**（`64` 项） | `10/64 (15.6%)` | `7/64 (10.9%)` | `12/64 (18.8%)`（含错） | `11/64 (17.2%)`（含错） |

- **S4 射频与差分细节**：`HALO v2 Hybrid` 完整合法布通 `RF_50OHM`（`12.551 mm`, `0` 未连）与 `RF_ANT`（`5.319 mm`, `0` 未连），`RF` 连通率 `100%`；而 `USB_DP`/`USB_DM`（`2` 项）与 `XTAL_P`/`XTAL_N`（`2` 项，现有存量线长差 `0.174 mm`）在全部 4 个候选下均剩 `4` 项未通——根因是焊盘周边通道被严格锁定的既有走线与 `0.35/0.20 mm` 通孔墙完全封堵。

### 5.3 T03 三级交叉复核与防作弊审计结果

1. **强制重灌铺铜与双版本 DRC 零误差一致**：所有 KiCad 候选在 WSL KiCad 9.0.9 强制执行 `ZONE_FILLER` 复灌后运行 `kicad-cli pcb drc --schematic-parity`，并额外使用宿主 Windows **KiCad 10.0.7 原生 `--refill-zones`** 对全部 10 块板进行只读交叉复核（[`t03_kicad10_refill_crosscheck.json`](evidence/t03_kicad10_refill_crosscheck.json)），**10/10 块板的错误数、短接数、警告数、未连接数与错误分类实现 100% 整数级精确一致**。
2. **项目级 `QA-01` 差分复核**：`HALO v2 Hybrid`、`HALO EDA-01`、`FastRoute bare`、`Novin3dp k9shim` 均通过 `QA-01` 防删铜/防规则降级检查（`0` 器件移动、`0` 规则放宽、`0` 既有走线篡改）。
3. **平台中立物理终审（Gerber + 钻孔 + IPC-D-356）**：KiCad 4 组有效候选（每板 `11` 层 Gerber + `1` 钻孔 + IPC-D-356 焊盘按 `(ref, pin, xy)` 对账 `0` 失配）与 JLCEDA Pro（导出 Gerber + `.356a`）全部完成物理层落地，无任何隐性开短路。

---

## 6. T04 百分制量化总榜与一票否决（Hard Veto）

完全由确定性脚本 [`scripts/score_eda02.py`](scripts/score_eda02.py) 与 [`scripts/build_t04_benchmark.py`](scripts/build_t04_benchmark.py) 生成，精确对应 [`EDA_BENCHMARK.csv`](EDA_BENCHMARK.csv)：

| 排名 | 候选 ID | 状态 | S1 布通<br>(25) | S2 DRC<br>(20) | S3 HDI<br>(15) | S4 保真<br>(10) | S5 稳定<br>(10) | S6 效率<br>(10) | S7 制造<br>(5) | S8 扩展<br>(5) | **总分<br>(100)** | 一票否决 / 淘汰原因 |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1** | **`HALO_EDA_Executor_v2_Hybrid`** | **QUALIFIED** | **10.77** | **20.00** | **13.34** | **10.00** | **10.00** | **7.27** | **4.50** | **4.00** | **79.88** | `NONE`（`81/188`, `0` DRC 错） |
| **2** | `HALO_EDA_Executor_085ed463` | QUALIFIED | 7.18 | 20.00 | 10.22 | 9.50 | 10.00 | 6.07 | 4.50 | 3.50 | **70.97** | `NONE`（`54/188`, `0` DRC 错） |
| **3** | `FastRoute_v0_1_16_bare` | QUALIFIED | 8.78 | 0.00 | 3.12 | 7.50 | 10.00 | 9.12 | 4.00 | 3.50 | **46.02** | `NONE`（`66/188`, **`+216` DRC 错**） |
| **4** | `Novin3dp_claude_KiCad_v2_k9shim` | QUALIFIED | 2.13 | 0.00 | 4.73 | 9.00 | 6.00 | 1.94 | 4.00 | 3.50 | **31.30** | `NONE`（`16/188`, `+23` DRC 错, 1 次人工介入） |
| — | `Novin3dp_claude_KiCad_v2_stock_k9` | **DISQUALIFIED** | 0.00 | 20.00 | 2.00 | 5.00 | 0.00 | 0.00 | 4.00 | 2.50 | **0.00** *(raw 33.50)* | `ZERO_NET_RESOLVED`（KiCad 9 SWIG 崩溃） |
| — | `Freerouting_v2_6_0_bare` | **DISQUALIFIED** | 0.00 | 20.00 | 2.00 | 6.00 | 0.00 | 0.00 | 3.50 | 3.00 | **0.00** *(raw 34.50)* | `ZERO_NET_RESOLVED`（600s 优化器超时，`0 B` SES） |
| — | `easyeda_cli_skill_JLCEDA_4_1_97` | **DISQUALIFIED** | 0.00 | 0.00 | 3.00 | 5.50 | 6.00 | 0.00 | 5.00 | 4.50 | **0.00** *(raw 24.00)* | `ZERO_NET_RESOLVED`（`3,431` 导入 DRC 错 + 布线 `0/56`） |
| — | `zhoushoujianwork_easyeda_agent_v1_24_0` | ELIMINATED_T01 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 4.50 | 3.50 | 8.00 | `T01_ELIMINATED:FAIL`（离线限 2L 0 过孔；需人工 `.eext`） |
| — | `easyeda_api_skill` | ELIMINATED_T01 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 4.50 | 2.50 | 7.00 | `T01_ELIMINATED:FAIL`（缺 Node 18+；手工 `.eext`；已被 CLI 取代） |
| — | `1999AZZAR_pcb_skill` | ELIMINATED_T01 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 3.50 | 2.00 | 5.50 | `T01_ELIMINATED:FAIL`（源码报错 + 未翻 Y 轴 + 4L 硬编码） |
| — | `zhoushoujianwork_easyeda_agent_v1_20_0_static` | ELIMINATED_T01 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | `T01_ELIMINATED:STATIC_ONLY`（按第 3.2 节仅静态对比） |

---

## 7. T05 最终选型、双轨平台路线与自研演进决策

### 7.1 正式工具链协同分工与数据流

- **主 EDA 平台**：**KiCad 9.0.9**（后续整板迭代平滑演进至 KiCad 10 LTS + 官方 IPC API）。
- **主 AI Skill 与执行引擎**：**`HALO EDA Executor v2`**（原生 6L 连续几何 A* + 动态板级禁布区 + 6 层实心铺铜缝合 + `halo_eda_patch_v2` 事务补丁引擎）。
- **辅助布线求解器**：**`FastRoute v0.1.16`（GPL-3.0 独立 CLI 进程调用，不静态链接）**——仅作为**事务化候选生成器**挂载于 `HALO EDA Executor v2` 内，逐网络执行“原生 DRC 复灌校验 → 零违规提交 / 违规整网回滚”，彻底隔离 Specctra DSN 的 81.8% 规则截断缺陷。
- **独立质量门禁**：**`QA-01`** + **`kicad-cli pcb drc`**（强制复灌）+ **Gerber / IPC-D-356** 物理终审。
- **辅助制造/采购工具（单向）**：**嘉立创 EDA 专业版（`lceda-pro CLI`）** 仅用于打板前单向 BOM/LCSC 料号匹配、嘉立创 6L HDI 盘中孔 DFM 预检与 SMT 坐标对接，不回写主工程。

### 7.2 双轨平台路线决策

#### 轨道一：短期攻坚轨（当前 `R5-R6-R2` 剩余 188 项未连接收敛）
1. **阶段 1（零风险即刻落地 `-81/188`，已完成可复现验证）**：
   - Agent 0 可直接选择性应用本轮交付的 2 份干净 JSON 增量补丁（见 [`patches/HALO_EDA_EXECUTOR_V2_UPGRADE_GUIDE.md`](patches/HALO_EDA_EXECUTOR_V2_UPGRADE_GUIDE.md)）：
     - `PCB1`：[`PCB1_Right_Main_r6r2_halo_v2_incremental_patch.json`](patches/PCB1_Right_Main_r6r2_halo_v2_incremental_patch.json)（`+217` 走线、`+23` 过孔、`+6` 实心铺铜，`116 → 63`，`0` DRC 错、`0` 新增警告、`0` 存量篡改）。
     - `PCB2`：[`PCB2_Left_Sub_30mm_r6r2_halo_v2_incremental_patch.json`](patches/PCB2_Left_Sub_30mm_r6r2_halo_v2_incremental_patch.json)（`+79` 走线、`+17` 过孔、`+6` 实心铺铜，`72 → 44`，`0` DRC 错、`0` 新增警告、`0` 存量篡改）。
2. **阶段 2（攻克最终 `107` 项：`PCB1=63, PCB2=44` 的真实工程解锁条件）**：
   - 本轮同基线测试已清晰定位剩余 `107` 项的物理瓶颈：**并非求解器能力不足，而是存量几何硬约束封堵**——在“0 存量线可动 + 仅允许 `0.35/0.20 mm` 通孔（禁盲埋孔）”条件下，全部 4 套工具均在 `U1/U2/U6/J_FPC` 细间距区和 `USB_DP/DM`、`XTAL_P/N` 周围撞墙。
   - **建议 Agent 0 在主工程决策解锁以下两项（或择一）后调用 `HALO v2` 迭代收敛至 0**：
     1. **授权局部白名单重布（Rip-up Whitelist）**：允许 `HALO v2` 对阻挡 `USB/XTAL/I2C/I2S` 逃线的局部存量走线/过孔做小范围退让重布（仍受 `QA-01` 连通性与 DRC 门禁约束）；
     2. **确认并启用嘉立创 6L HDI 盲埋孔 / 盘中孔工艺**：在 `.kicad_pro` 正式开启 `allow_blind_buried_vias` / `allow_microvias`（如 `F.Cu–In1.Cu`、`In4.Cu–B.Cu` 盘中孔），释放内层过孔占位，预计可彻底打破 `7.4–7.8 mm` 窄板逃线瓶颈。

#### 轨道二：下代架构轨（后续智能眼镜整板改版）
- **明确结论：下一代整板研发继续坚持 KiCad（9 → 10 LTS）原生路线，不迁移至嘉立创 EDA 专业版为主设计平台**。
- **决策依据**：
  1. **开放文本与 Git 协作不可替代**：KiCad S-expression 文本天然支持细粒度 Git Diff、JSON 增量补丁、`QA-01` 自动化防退化审计与 CI 回归；嘉立创 `.eprj2`/`.epro2` 为单向专有打包格式，无法逆向回写且难以在多 Agent 并行研发中做精细铜层代码审阅。
  2. **高密度 6L HDI 规则保真与无头求解决定上限**：实测嘉立创导入丢失 `5/5` 介质厚（无法做真实阻抗控制）、丢失 `100%` `.kicad_dru` 规则、无头自动布线不可用；而 KiCad 生态可无缝接入自研连续几何求解器与 `FastRoute` 事务引擎。
  3. **未来重评估触发条件**：仅当嘉立创 EDA 专业版官方同时满足以下 3 项硬指标时，才值得启动二次迁移评估：① KiCad 导入 100% 保真介质叠层、盲埋孔、锁属性与全部间距规则；② `lceda-pro --headless` 开放稳定可用的离线 6L HDI 本地自动布线引擎；③ 提供开放、可 Git 文本审计的工程交换格式。

### 7.3 自研 `HALO EDA Executor` 演进决策（不为升级而升级）

**结论：保留 `HALO EDA Executor` 主干架构，不替换为任何开源 Skill，仅合入 4 项最小必要升级**（详见 [`patches/HALO_EDA_EXECUTOR_V2_UPGRADE_GUIDE.md`](patches/HALO_EDA_EXECUTOR_V2_UPGRADE_GUIDE.md)）：
1. **修复硬编码禁布区 Bug**：将 `router_6l_hdi.py` 默认硬编码的 PCB1 `ANT1_RF_KEEPOUT` 改为板级动态配置（彻底消除误挖 PCB2 `In4.Cu` 地平面的缺陷）。
2. **6 层实心铺铜缝合 + `halo_eda_patch_v2` 补丁模式**：采用 `ZONE_CONNECTION_FULL` 消除 `19` 项 `starved_thermal` DRC 错误，并在补丁引擎中持久化 `pad_connection` 与 `island_removal` 字段，修复 EDA-01 `patch_engine.py` 回放回滚 Bug。
3. **按网络级事务化 `FastRoute v0.1.16` 适配器 + 悬空新增铜清理**：保留原生 6L 连续几何 A* 作为精修核心，叠加事务化 FastRoute 吞吐能力，并自动剔除新增悬空短桩保持 `0` 新增警告。
4. **演进预留（吸取开源教训与契约精华）**：① 规划将 SWIG `pcbnew` 写层逐步迁移至 **KiCad 9/10 官方 IPC API（`kipy`）+ `kicad-cli`**，杜绝类似 `Novin3dp` 跨大版本崩溃风险；② 借鉴 `easyeda-agent` 的 **`save → reload → readback` 写后复核** 与 **`ordered-path-proof`** 审计契约，增强多 Agent 并发写入安全性。

---

## 8. 一键复现与治理红线核验

在 WSL2 环境下执行以下单条命令即可完整复现基线 SHA-256 校验、`PCB1`/`PCB2` 增量补丁回放（含强制铺铜复灌 + DRC + `QA-01` + Gerber/IPC-D-356）、阶段 A 六类专项统计与 T04 自动打分（**零修改主工程**）：

```bash
python3 engineering/eda/EDA-02/scripts/repro_eda02.py
```

- **Windows KiCad 10.0.7 只读 `--refill-zones` 跨版本复核**：`python engineering\eda\EDA-02\scripts\kicad10_crosscheck.py`
- **四不治理红线核验**：不合并 `main` ✅｜`research/INT-02/CR01-R5-R6-R2/` `git status` 零修改 ✅｜未擅自切换正式 EDA 平台 ✅｜不采购、不投板、不冻结 ✅。
