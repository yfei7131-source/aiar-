# INT-02-CR01-R5-R5 — 定向根因整改与A0/A1分阶段架构收口

管理输入基线：59a3e90286c019381332dc8252f01f8fbc059af8
状态：任务已下发，原始工程与本地验证ZIP已完整同步（归档提交 854c8172a21b8f292c28165534a6939033a8c072）；未验收、未冻结、NOT FOR FAB。

原始输入：research/INT-02/CR01-R5-R4/ZYD_HALO_INT-02-CR01-R5-R4_Core_Closure_Package.zip 和 research/INT-02/CR01-R5-R4/r5r4_run_nvdenrgi_RESULTS.zip。取得实际ZIP并按R5-R4两个归档索引校验SHA-256后才可执行。禁止仅依据管理记录重建工程。

- T01 P0：修复PCB1五条0201封装焊盘重叠、PCB2两条VSYS/GND铜箔冲突及PCB3两条I2C_SCL/GND铜箔冲突；依据实际器件推荐封装与候选制造能力；消除9条短接且不新增短接、不破坏有效连接；验证HDI规则正负向控制。不要求259条未连接项全部清零。
- T02 P0：继承R5-R4 SPICE及固定回归工况。定位TB6峰值254.70mA与电荷1.043μC（原目标100mA及0.2μC）；TB1重复热插拔支路约696mA及约220mA反向电流；TB3过载恢复、输出最低0.551V；TB5低SOC各关键电源轨裕量。模型和阈值可追溯，禁止通过修改激励或测量窗口制造通过。
- T03 P0：A0无显示样机先行，A1双目透明全彩AR并行研究；提出兼容验收基线与接口边界。继承D01—D07、U4优先/U1备选、G01—G12最终功能、整机≤50g、四电池、双侧镜腿快拆、USB-C、眉框FPC供电、后头围接口、自主光学路线。A0保留合理光学空间、电气和软件扩展。不得隐藏A1未解决问题。
- T04 P0：继承38门禁（6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED），评估14项拟冻结前剩余门禁及阶段错配，提出INT-02/INT-03/A0/A1/后续可靠性归属及退出条件；门禁调整须负责人批准。
- T05 P1：核实关键电芯和保护器件、扬声器、FPC/HDI、结构与散热材料规格及5组RFQ。A0单套实际现金≤3000元，目标≤2000元；不得虚构报价。

仅运行新增或受影响工程。继承R5-R4 CAD 243组名义几何检测，无变更不复跑。WSL2 Ubuntu24.04/Python3.12.3/ngspice42/KiCad9.0.9/FreeCAD1.1.3（/mnt/d/ZYD-Toolchain/freecad）。本地一键增量验证保存实际输入、哈希、退出码、完整原始日志、DRC、波形；单项失败继续。

交付 ZYD_HALO_INT-02-CR01-R5-R5_Targeted_Closure_Package.zip，含增量工程、HDI规则、SPICE、A0/A1接口与阶段验收提案、38门禁、真实供应证据/BOM差异、验证脚本、STATE.md及MANIFEST.json。Gemini执行、GPT独立审核、Codex暂停。禁止全量重复研究及擅自冻结、进入INT-03。
