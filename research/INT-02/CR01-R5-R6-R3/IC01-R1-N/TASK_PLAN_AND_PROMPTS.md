# IC01-R1-N 双窗口任务计划及PROMPT-QA V1.0文本预审
负责人DEC-37～43已批准。固定00/01/06及ME/SCM HEAD已回读。01使用固定R1-M输入，不等待R1-N新候选；02/04/05仅依赖触发，03暂停，06固定只读，INFRA BLOCKED。任务编号由中央延续R1-N。
五维20项逐项文本评分（00与01同口径）：A 8/8,6/6,6/6,4/5=24/25（部分判据需从历史固定输入核实）；B 5/5,5/5,5/5=15/15；C 5/5,5/5,5/5,5/5=20/20；D 5/5,5/5,5/5,4/5=19/20（最终交付版本及摘要须实际执行后产生）；E 5/5,5/5,2/5,5/5=17/20（原生工具/模型/厂家保证待前置核查）。各95/100；联合95/100文本预审（同一扣分边界，非平均抵消），无已知一票否决项；PQ01–06、08–09、11–15文本范围满足，PQ07/10 UNVERIFIED。固定链接依据已回读提交与历史固定文件；实际本地权限、工具、阈值前置条件待核查，PREFLIGHT_REQUIRED，不标全面APPROVED。无虚构优化前分数：本轮直接按上一轮实际缺陷重构，未形成独立未优化草案；预审非实际工程验收。联合：目录不重叠；独立目标；固定版本；无循环等待；01不替00设计；R1-N新候选以后独立验收；缺失输入对应BLOCKED。

---
# IC01-R1-N-00｜ZYD-HALO-00-MASTER
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/master-r5-r6-r3；起始HEAD 933497ba0889f18acfa2218e6972ef8284c436fc；只写 engineering/master_r5_r6_r3/ic01_r1n_closure/。
固定输入：
https://github.com/yfei7131-source/aiar-/tree/933497ba0889f18acfa2218e6972ef8284c436fc/engineering/master_r5_r6_r3/ic01_r1m_closure
https://github.com/yfei7131-source/aiar-/blob/933497ba0889f18acfa2218e6972ef8284c436fc/engineering/master_r5_r6_r3/ic01_r1m_closure/SIGNOFF.json （Blob 736c9242ff56e65234acb905bd5a36d94fa8a824）
https://github.com/yfei7131-source/aiar-/tree/470596aae272e0e285464fc4db987b8e3be90009/engineering/qa/ic01_r1m
https://github.com/yfei7131-source/aiar-/tree/d2cd80bd231419ca82fb305e58c864b41020b3cf/engineering/qa/ic01_r1l
https://github.com/yfei7131-source/aiar-/blob/3a33999549dc636de5f0bb83446d18856c6ac020/engineering/me/ic01_r1l/SIGNOFF.json
https://github.com/yfei7131-source/aiar-/blob/91e7002316ba14df88d6ef40b8f2a89a1e5cabc6/sourcing/ic01_r1l/SIGNOFF.json
继承中央批准记录（DEC-37～43及历史门禁）：https://github.com/yfei7131-source/aiar-/blob/96ea4386b3ee3670b67f29818c8a83058bce0ac7/research/INT-02/CR01-R5-R6-R3/IC01-R1-M/CENTRAL_REVIEW.md
冻结PROMPT-QA V1.0：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
先 git fetch origin --prune；核对固定Commit/关键Blob、分支HEAD、独立工作树、实际工具版本和读写权限；输入漂移、关键缺失或工具不可用时对应BLOCKED，不自动rebase、覆盖或降级判据。只读其他分支，不改main；仅在授权目录写入并推送本窗口分支，禁止合并PR。继承D01～09/D09-W01及DEC-01～43，38门禁6/29/1/1/1，D08-B未批、T02 OPEN、M09 FAIL、CMRR/实体DET/SOA BLOCKED、DEC-11未选、SNAP-1 BLOCKED、FINAL未生成。四电池及产品接口不变，整机≤50g/<40g优化、光学6～8g、A0现金≤3000元目标2000元，01005下限/禁008004、普通通孔优先/POFV另批/不提前HDI、KiCad9.0.9主平台、嘉立创仅辅助候选、Allegro未授权。禁止正式ECO/布线、扩板、正式BOM/结构冻结、采购付款、制造、生产部署、生产密钥/真实账本、INT-03及门禁豁免。仿真≠实体，窗口自测≠中央独立验收。
仅交付新增源码/网表/测试、必要固定输入及哈希、原始日志/波形、实际命令/退出码、逐项缺陷矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、远端HEAD/Blob核验记录。MANIFEST及内部摘要明确覆盖范围、排除自引用；完成ZIP后计算外部同名.zip.sha256，不放入自身。沿用本地交付目录，不虚构路径。无法推送则本地交付并标明，失败和NOT_RUN/BLOCKED不得删除。
唯一目标：在隔离联合模型内验证80mW与100mW两条路线，解决R1M-GPT-HW-01～05及相关R1L六项缺陷；不重复基础研究，不等待01。
N01 联合供电：M01-A2(TPS62A01) 100mW与M01-B(LP5907) 80mW分别接入实际候选四支路防倒灌及M03监控，不用历史支路代替新模块。M02-B2仅作比较基线。计入四支路静态/动态损耗、监控、转换及储能，建立输入=负载+损耗+储能变化的统一功率/能量账本。保持原38.1mA限流与264uF母线电容，不以理想效率、增容、提高限流或减少原负载掩盖失败。以相同原刺激复现必要基准；单电池实际驻留至少500ms且延长至可证明稳态或失效，记录切换时刻、稳态窗口、完整波形、时间步收敛（细步覆盖关键全驻留验证），分列80/100/120/180mW及历史M09。80mW最低功能需求只提案，不修改FW或冻结D08-B。
N02 低静耗防倒灌：在原M02-B2对照下做最小拓扑/器件优化。保持40/100/250mA、10uF/47uF、阶跃、四支路TB6峰值绝对反向电流<10mA、原温度/容差及低过驱延迟150/250/400/600ns、50mV/us压力；保留40/80ns等已研究边界。统一189k/192k或新候选的同一参数版本完成静态、动态、反向、功耗验证；禁止用不同版本PASS拼接。典型延迟不当保证上限；若无真实器件保证或需台架验证，标明BLOCKED。输出四支路完整静耗与N01联合功率影响。
N03 慢跌落及POR：复现10us/100us/1ms/5ms参考跌落危险释放，保留原D1～D7、DF1～DF9、3.8V全容差、CMRR、USB/调试异步反灌及VPOR边界；按既有安全阈值验证保护不误释放，不自授脉宽豁免。U39/U40 min/typ/max、延迟及电容容差必须有厂家版本/页码及适用条件；无保证值则BLOCKED，不以±30%猜测代替。35ms固件解锁仅接口提案，不写02。
N04 联合候选裁定：对同一版本重复必要受影响回归，比较电气、静耗、空间、热、重量、采购及增量成本，引用固定04/05结果，不启动全量机械/供应研究、不虚构报价。输出引脚/接口/封装及BOM变化表供后续触发02/04/05；无合格候选则明确失败与阻塞，不选择最终路线。
交付 ZYD_HALO_IC01_R1_N_00_MASTER.zip + 同名.zip.sha256。SIGNOFF逐项列R1M-GPT-HW-01～05、原六缺陷、门禁及两路线同版结果。

---
# IC01-R1-N-01｜ZYD-HALO-01-QA
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/qa-02；起始HEAD 470596aae272e0e285464fc4db987b8e3be90009；只写 engineering/qa/ic01_r1n/。不修改00/06候选及历史测试。
固定输入：
https://github.com/yfei7131-source/aiar-/tree/470596aae272e0e285464fc4db987b8e3be90009/engineering/qa/ic01_r1m
https://github.com/yfei7131-source/aiar-/blob/470596aae272e0e285464fc4db987b8e3be90009/engineering/qa/ic01_r1m/SIGNOFF.json （Blob c44c881ed353fe29c5bd22db02583262980b0a09）
https://github.com/yfei7131-source/aiar-/tree/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03
https://github.com/yfei7131-source/aiar-/blob/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03/SIGNOFF.json （Blob 1a3aed3c74c74a0af0d2c6c454a4946035298ca1）
https://github.com/yfei7131-source/aiar-/tree/c51f9415c79f1afb8b3e1d0a0587782ad4c24cff/engineering/eda/EDA-03
https://github.com/yfei7131-source/aiar-/tree/933497ba0889f18acfa2218e6972ef8284c436fc/engineering/master_r5_r6_r3/ic01_r1m_closure
https://github.com/yfei7131-source/aiar-/tree/d2cd80bd231419ca82fb305e58c864b41020b3cf/engineering/qa/ic01_r1l
继承中央批准记录（DEC-37～43及历史门禁）：https://github.com/yfei7131-source/aiar-/blob/96ea4386b3ee3670b67f29818c8a83058bce0ac7/research/INT-02/CR01-R5-R6-R3/IC01-R1-M/CENTRAL_REVIEW.md
冻结PROMPT-QA V1.0：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
先 git fetch origin --prune；核对固定Commit/关键Blob、分支HEAD、独立工作树、实际工具版本和读写权限；输入漂移、关键缺失或工具不可用时对应BLOCKED，不自动rebase、覆盖或降级判据。只读其他分支，不改main；仅在授权目录写入并推送本窗口分支，禁止合并PR。继承D01～09/D09-W01及DEC-01～43，38门禁6/29/1/1/1，D08-B未批、T02 OPEN、M09 FAIL、CMRR/实体DET/SOA BLOCKED、DEC-11未选、SNAP-1 BLOCKED、FINAL未生成。四电池及产品接口不变，整机≤50g/<40g优化、光学6～8g、A0现金≤3000元目标2000元，01005下限/禁008004、普通通孔优先/POFV另批/不提前HDI、KiCad9.0.9主平台、嘉立创仅辅助候选、Allegro未授权。禁止正式ECO/布线、扩板、正式BOM/结构冻结、采购付款、制造、生产部署、生产密钥/真实账本、INT-03及门禁豁免。仿真≠实体，窗口自测≠中央独立验收。
仅交付新增源码/网表/测试、必要固定输入及哈希、原始日志/波形、实际命令/退出码、逐项缺陷矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、远端HEAD/Blob核验记录。MANIFEST及内部摘要明确覆盖范围、排除自引用；完成ZIP后计算外部同名.zip.sha256，不放入自身。沿用本地交付目录，不虚构路径。无法推送则本地交付并标明，失败和NOT_RUN/BLOCKED不得删除。
唯一目标：补齐中央剩余Stage1准入证据与固定R1-M电源独立增量验证，分别裁定；不等待00新候选、不提前验收R1-N、不修改被测源码、不自行激活Stage1。
Q01 EDA可复验补证：核对固定v3.2.7 SIGNOFF的10模块哈希、bundle、工具链指纹及原始36/38与QA副本38/38语义差异。制作自包含离线最小验证包（固定运行时代码只读副本、必要依赖版本/哈希、测试夹具、独立入口、运行说明、原始结果），明确平台限制、实际退出码、所需KiCad9.0.9。只针对中央未复跑的关键PROOF-01～04故障路径、七CLI拒绝消费及恢复状态做增量核查/可执行证据，不重做已验收全量研究；任何不确定状态不得被信任或写目标。不得以mock冒充原生Windows或KiCad。POSIX/WSL2与Windows NTFS分列，真实物理断电NOT_RUN，Windows生产及Stage2～7 BLOCKED。
Q02 EDGE-01/02：独立复现旧文件无证明的replace失败、待恢复状态与返回标志矛盾，及有/无pending分支字段差异；检查上层七CLI及恢复消费者能否正确拒绝、提示、恢复，核实是否存在错误消费/永久阻塞。按证据定级，不修06，不以低等级预设结论。提供最小反例及修补建议；若阻塞Stage1则明确REWORK/BLOCKED。仅提出固定v3.2.7隔离POSIX/WSL2 Stage1准入建议，附中央可执行命令；禁止自授激活。
Q03 固定R1-M电源独立增量：核验00 SIGNOFF/实际网表/波形/模型及关键Blob，原生ngspice复验关键反例和受影响工况：A2 100mW、B 80mW实际单电池驻留与细步覆盖，38.1mA/264uF未变、M01功率账本及M02约10.2mW静耗是否缺失；独立检查189k/192k版本一致性、TB6<10mA、延迟/50mV/us压力、M03 10us～5ms慢跌落与POR厂家保证边界。保留历史120/180mW/M09失败及原门禁。不得把未联合模型视为已通过，不为00设计新电路。必要的原生环境不可用则对应NOT_RUN/BLOCKED。
Q04 输出EDA准入矩阵及电源独立矩阵（分列窗口证据、实际独立测试、中央待复验、物理阻塞），列R1M-GPT-HW-01～05和EDGE-01/02、受影响旧缺陷；交付00后续联合候选需要的独立验收清单，不接收动态HEAD。无关键证据不得建议通过。
交付 ZYD_HALO_IC01_R1_N_01_QA.zip + 同名.zip.sha256；离线验证包内置可追溯固定输入，非生产密钥/真实账本，任何平台缺失如实标记。
