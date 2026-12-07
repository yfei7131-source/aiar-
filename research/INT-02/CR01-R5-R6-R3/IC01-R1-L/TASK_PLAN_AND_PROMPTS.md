# IC01-R1-L｜DEC-25～28授权及四窗口执行计划
2026-12-08。DEC-25批准K02-B/K03-D隔离成果限定接收、01/04/05独立增量验证；DEC-26原EDA分支仅PROOF-01～04及受影响回归；DEC-27 KiCad主平台、嘉立创受控辅助候选，不准生产适配/迁移；DEC-28四窗口并行，00缺陷触发，历史门禁不变。未选事项待批。管理基线71c3b998516d843cb3bceeb116e030f96adc5a66。17分支14 OPEN PR、0 merged（上一轮已核实，当前HEAD复核一致）。OWNER_AUTHORIZED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED。

# ZYD-HALO-01-QA｜IC01-R1-L-01
唯一目标：固定K02-B/K03-D电气候选独立验证及R1K-HW-WINDOW-01闭环证据，不改生产设计。
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/qa-02；起始HEAD cd3b0286058216b677f15274216e540a536da3e2；PR https://github.com/yfei7131-source/aiar-/pull/11
中央验收 https://github.com/yfei7131-source/aiar-/blob/ce43c27e62f7ee73754ad1abda99a08a8fa528d6/research/INT-02/CR01-R5-R6-R3/IC01-R1-K/CENTRAL_REVIEW.md
固定MASTER输入 https://github.com/yfei7131-source/aiar-/tree/1db37ef340f7be0386f54af3e274f8d554732c5b/engineering/master_r5_r6_r3/ic01_r1k_closure；读取K01_STIMULUS_AND_DOUBLEFAULT_CLOSURE.json、K02_OPTION_C_TB6_UNDER_10MA_CLOSURE.json、K03_REGRESSION_COST_AND_IMPACT_REPORT.json及power_validation/原网表/模型；原QA激励 https://github.com/yfei7131-source/aiar-/blob/684702c7c579a6bedbdae02c00173506b032cdb8/engineering/qa/ic01_r1i/R1I_VERIFICATION_EVIDENCE.json。正式铜层锚bbb4ee3d46d0f6fe2199a4b716148a5e0646220f。仅新增engineering/qa/ic01_r1l/。
1. ngspice42独立复跑原D1–D7，核对原始激励/初态/负载/完整窗口（D3约500us跌落恢复，D5约400us先后故障）；9项双参考故障、POR和故障恢复，判据不放宽，危险释放不得出现。20/16us典型、50us压力模型不作最坏保证；Vfall>3.05V、Vrise≤3.10V、3.12V可靠释放、0–60°C；核对实际VS/VCM及CMRR/VOS、器件真实延迟和供电失效默认态；缺保证保留R1F-HW-CMRR-01 BLOCKED。
2. K03-D四支路TB6全原角（50/60dB、真实VOS/电源/公差/温度/寄生）绝对反向峰值<10mA，-15mV稳态阻断、H05、TB7、正向压降及Iq；验证TLV9021IDCKR引脚及220pF/10M候选实际参数，正向断言与采样精度，不用电荷替代峰值。对临界角做步长收敛，不修改被测模型获PASS。
3. R1K-HW-WINDOW-01：保留30–46.5ms原窗和47ms完整原波形结果，另在QA副本网表只延长时间窗、必要步长复核；覆盖左右断开、100/120/180mW，持续到明确稳态/失败（预先定义判定、时间上限及未收敛处理，禁止提前截断最低值）。2.80V为既有模型判据，不作D08-B批准；历史M09 2.330011V、H00B0.327858V、R1J0.361824V、R1K原窗0.361120V分别FAIL；新结果分列，T02 OPEN。5.73us模型与实物DET分开，<6us仅候选，实际电芯/SOA/物理时序BLOCKED。
4. 输出逐项独立签认、反例波形与复现脚本、接口/POR约20ms对FW影响清单，仅只读核查，不启动02。无法证明的项不得PASS；不等待06新版EDA，不重复已签认铜层及固件研究。
共同执行边界（每窗口独立继承）：DEC-25～28已批，K02-B/K03-D仅隔离成果接收；KiCad9.0.9正式主平台，嘉立创CLI仅受控辅助候选，研究分支071228ff03417901437f5703830dce18cb3e9e1c冻结；不启动Allegro或生产适配。独立worktree，git fetch核实固定HEAD/Blob、输入SHA256、洁净状态、原生工具版本及权限；漂移或缺失标BLOCKED/NOT_RUN，不覆盖/reset/强推/换基线。仅写自身指定范围、正常push并回读HEAD/Blob，不创建或合并PR、不改main。00/02/03不写，INFRA BLOCKED；四窗口各自固定输入、不等待彼此；新缺陷交中央触发00补证。继承D01–09/D09-W01及全部已批决策、38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、AR40%、A0 75%、正式2/11=18.2%、历史82/100。A0现金≤3000元目标2000；整机≤50g硬门禁/<40g优化，双目光学6–8g，结构/电池净减2–3g；PACK142优先149备选；01005最小常规无源，禁008004，普通通孔优先、POFV另批，禁止提前HDI。D08-B未批、DEC-11宿主未选、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB、formal_routing_authorized=false。禁止正式ECO/BOM/布局布线、采购付款/投板/生产部署、生产密钥/真实账本及未授权外部数据传输。仅自动交付增量ZIP及外部同名.zip.sha256，内部MANIFEST.json、SHA256SUMS.txt（明确自引用排除）、SIGNOFF.json（固定输入与实际HEAD/逐项裁定/阻塞/审批项）、真实最小源码及原生输出、命令/版本/退出码/输入hash；CRC、路径安全、摘要复算，不嵌套旧ZIP，不虚构结果。push失败仍交真实本地包，远端BLOCKED。不把模型当实物，不自签正式准入。
ZIP ZYD_HALO_IC01_R1_L_01_QA.zip。

# ZYD-HALO-04-ME｜IC01-R1-L-04
唯一目标：K02-B/K03-D新增/变更器件机械、热路径、质量及制造装配增量验证。
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/me-02；HEAD 62182daf8f9974387442a0b2f643472c5f30d0a0；PR https://github.com/yfei7131-source/aiar-/pull/9
中央验收 https://github.com/yfei7131-source/aiar-/blob/ce43c27e62f7ee73754ad1abda99a08a8fa528d6/research/INT-02/CR01-R5-R6-R3/IC01-R1-K/CENTRAL_REVIEW.md
固定MASTER https://github.com/yfei7131-source/aiar-/tree/1db37ef340f7be0386f54af3e274f8d554732c5b/engineering/master_r5_r6_r3/ic01_r1k_closure（K03_REGRESSION_COST_AND_IMPACT_REPORT.json内BOM/ME影响及K01/K02候选）；历史ME https://github.com/yfei7131-source/aiar-/blob/62182daf8f9974387442a0b2f643472c5f30d0a0/engineering/me/ic01_r1i/SIGNOFF.json；H00-B隔离工程固定cd3015648d24e9dcad156cdf813907c7d0162c7d 的 engineering/master_r5_r6_r3/ic01_r1h_closure/isolated_h00b_candidate。仅新增engineering/me/ic01_r1l/，正式/MASTER候选均只读，研究副本允许占位，不布线、不冻结。
1. 核实K02-B U39 TPS3808G25DRVR 2x2mm WSON、U40 TPS3897ADRYR 1.45x1mm USON、RC增删及K03-D四TLV9021 SC70-5、16x0402、4x10M/220pF等真实最大封装、焊盘/高度/公差（不假定同封装等同引脚或实际布局）。K版仅电气候选，基于固定H00-B/历史ME研究构造明确标记的隔离占位，不宣称已布局正式板。
2. FreeCAD1.1.3增量3D碰撞及最坏公差：新增U39/U40、邻近器件、板边、壳体、APG、FPC/Z区、焊接/返修空间；历史13个0201迁移可复用但核对新增影响。保留R1I-ME-DSBGA-01（U38距边0.545mm）、APG-01/02（Z -0.080mm、0.40mm连接区）及B2未批；只做影响明确的局部验证，不批准结构改版/PCB布局。输出坐标、最大包络、最坏净距、碰撞对、可复现CAD/STEP与未关闭项。
3. 依据新功耗/位置核查热源至NTC、APG热路径及绝缘；热边界缺失则仅模型/待测，实体温升不通过。复算PACK142/149、W0/W1各自A0及A1光学6/7/8g，沿用8%裕量一次，光学/减重同口径不重复叠加；列出净重与含裕量、≤50g及<40g状态，实物称重/装配/温升仍BLOCKED。
4. 输出最小BOM/包络/质量增量和待审批方案，保持历史原生结果，不等待01/05，不复跑全板无关碰撞或修改MASTER文件。
共同执行边界（每窗口独立继承）：DEC-25～28已批，K02-B/K03-D仅隔离成果接收；KiCad9.0.9正式主平台，嘉立创CLI仅受控辅助候选，研究分支071228ff03417901437f5703830dce18cb3e9e1c冻结；不启动Allegro或生产适配。独立worktree，git fetch核实固定HEAD/Blob、输入SHA256、洁净状态、原生工具版本及权限；漂移或缺失标BLOCKED/NOT_RUN，不覆盖/reset/强推/换基线。仅写自身指定范围、正常push并回读HEAD/Blob，不创建或合并PR、不改main。00/02/03不写，INFRA BLOCKED；四窗口各自固定输入、不等待彼此；新缺陷交中央触发00补证。继承D01–09/D09-W01及全部已批决策、38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、AR40%、A0 75%、正式2/11=18.2%、历史82/100。A0现金≤3000元目标2000；整机≤50g硬门禁/<40g优化，双目光学6–8g，结构/电池净减2–3g；PACK142优先149备选；01005最小常规无源，禁008004，普通通孔优先、POFV另批，禁止提前HDI。D08-B未批、DEC-11宿主未选、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB、formal_routing_authorized=false。禁止正式ECO/BOM/布局布线、采购付款/投板/生产部署、生产密钥/真实账本及未授权外部数据传输。仅自动交付增量ZIP及外部同名.zip.sha256，内部MANIFEST.json、SHA256SUMS.txt（明确自引用排除）、SIGNOFF.json（固定输入与实际HEAD/逐项裁定/阻塞/审批项）、真实最小源码及原生输出、命令/版本/退出码/输入hash；CRC、路径安全、摘要复算，不嵌套旧ZIP，不虚构结果。push失败仍交真实本地包，远端BLOCKED。不把模型当实物，不自签正式准入。
ZIP ZYD_HALO_IC01_R1_L_04_ME.zip。

# ZYD-HALO-05-SCM｜IC01-R1-L-05
唯一目标：固定K02-B/K03-D同版现金成本、供货及制造风险增量核算，形成实际可审计降本路径。
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/scm-02；HEAD 7f4cd81ac9ddc395cd09cd00ee5041b34a0646e9；PR https://github.com/yfei7131-source/aiar-/pull/8
中央验收 https://github.com/yfei7131-source/aiar-/blob/ce43c27e62f7ee73754ad1abda99a08a8fa528d6/research/INT-02/CR01-R5-R6-R3/IC01-R1-K/CENTRAL_REVIEW.md
固定MASTER https://github.com/yfei7131-source/aiar-/blob/1db37ef340f7be0386f54af3e274f8d554732c5b/engineering/master_r5_r6_r3/ic01_r1k_closure/K03_REGRESSION_COST_AND_IMPACT_REPORT.json
历史同版成本 https://github.com/yfei7131-source/aiar-/blob/7f4cd81ac9ddc395cd09cd00ee5041b34a0646e9/sourcing/SCM_R1I_VERSIONED_CASH_COST.json
历史签认 https://github.com/yfei7131-source/aiar-/blob/7f4cd81ac9ddc395cd09cd00ee5041b34a0646e9/sourcing/SCM_SIGNOFF.json
仅新增sourcing/ic01_r1l/及直接必要受影响SCM测试/计算文件（说明差分），正式BOM只读。
1. 从已核实H00-A3039.64、H00-B3086.21、H00-B+Option C3108.72/AXI3186.42独立构建K版逐行BOM。校验毛增194.52、净增140.47及MCP6566抵扣54.05是否真实可取消采购；已购/不可取消与未购分别计，不能虚减成本。3249.19/3326.89仅暂估，按真实MPN、用量、MOQ/备件、税运、240耗材（不扣80）、制造及组装重新计算Lab/AXI、QTY1/QTY5；不混用R1-J已淘汰205k/3M，不重复抵扣。
2. 核实U39/U40/TLV9021、51.1k、220pF C0G、10M及复用料实际原厂封装/引脚、可订量、价格时间戳与交期；区分网页库存与正式RFQ。评估WSON/USON/DSBGA钢网、焊盘、返修及AXI真实必要性；不假定普通通孔可制造即装配合格，保留24条返工锁及原物理风险，不擅自更换料。
3. 优先采购数量优化，提供≤3000元真实差额与2000目标差距；CD-ECO-02仅候选、03拒绝、2999.29未批，178元RFQ节省仅历史目标。按已有RFQ授权及已核实联系人/渠道发送RFQ01–05；缺渠道/权限则WAIT_SEND，仅准备询价清单，不新建外发渠道、不采购/付款、不泄露私有CAD或未经授权的数据。分别记录实际发出/回复/有效报价数及证据。
4. 仅增量成本测试及相关回归，输出逐行账本、真实制造/价格证据、降本分级及待审批清单；不等待04新布局，未定机械影响单列条件风险。
共同执行边界（每窗口独立继承）：DEC-25～28已批，K02-B/K03-D仅隔离成果接收；KiCad9.0.9正式主平台，嘉立创CLI仅受控辅助候选，研究分支071228ff03417901437f5703830dce18cb3e9e1c冻结；不启动Allegro或生产适配。独立worktree，git fetch核实固定HEAD/Blob、输入SHA256、洁净状态、原生工具版本及权限；漂移或缺失标BLOCKED/NOT_RUN，不覆盖/reset/强推/换基线。仅写自身指定范围、正常push并回读HEAD/Blob，不创建或合并PR、不改main。00/02/03不写，INFRA BLOCKED；四窗口各自固定输入、不等待彼此；新缺陷交中央触发00补证。继承D01–09/D09-W01及全部已批决策、38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、AR40%、A0 75%、正式2/11=18.2%、历史82/100。A0现金≤3000元目标2000；整机≤50g硬门禁/<40g优化，双目光学6–8g，结构/电池净减2–3g；PACK142优先149备选；01005最小常规无源，禁008004，普通通孔优先、POFV另批，禁止提前HDI。D08-B未批、DEC-11宿主未选、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB、formal_routing_authorized=false。禁止正式ECO/BOM/布局布线、采购付款/投板/生产部署、生产密钥/真实账本及未授权外部数据传输。仅自动交付增量ZIP及外部同名.zip.sha256，内部MANIFEST.json、SHA256SUMS.txt（明确自引用排除）、SIGNOFF.json（固定输入与实际HEAD/逐项裁定/阻塞/审批项）、真实最小源码及原生输出、命令/版本/退出码/输入hash；CRC、路径安全、摘要复算，不嵌套旧ZIP，不虚构结果。push失败仍交真实本地包，远端BLOCKED。不把模型当实物，不自签正式准入。
ZIP ZYD_HALO_IC01_R1_L_05_SCM.zip。

# ZYD-HALO-06-EDA｜IC01-R1-L-06
唯一目标：v3.2.7候选最小修复R1K-EDA-PROOF-01～04，不重构执行器、不开发嘉立创适配器。
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/eda-03；HEAD c51f9415c79f1afb8b3e1d0a0587782ad4c24cff；PR https://github.com/yfei7131-source/aiar-/pull/13
中央验收 https://github.com/yfei7131-source/aiar-/blob/ce43c27e62f7ee73754ad1abda99a08a8fa528d6/research/INT-02/CR01-R5-R6-R3/IC01-R1-K/CENTRAL_REVIEW.md
独立QA缺陷 https://github.com/yfei7131-source/aiar-/blob/cd3b0286058216b677f15274216e540a536da3e2/engineering/qa/ic01_r1k/R1K_DEFECT_AND_ADMISSION_MATRIX.json
原始反例 https://github.com/yfei7131-source/aiar-/blob/cd3b0286058216b677f15274216e540a536da3e2/engineering/qa/ic01_r1k/qa_r1k_eda_v326_independent_audit.py
固定核心 https://github.com/yfei7131-source/aiar-/blob/c51f9415c79f1afb8b3e1d0a0587782ad4c24cff/engineering/eda/EDA-03/tools/halo_trust_core.py
固定测试目录 https://github.com/yfei7131-source/aiar-/tree/c51f9415c79f1afb8b3e1d0a0587782ad4c24cff/engineering/eda/EDA-03/tests
只写engineering/eda/EDA-03/内直接受影响核心/入口/测试/版本/摘要/证据；正式硬件及嘉立创研究分支只读，不等待01。
1. PROOF-01：复现checkpoint/ledger Stage4 proof fsync EIO破坏0B；消除破坏性ftruncate(0)，采用可恢复的原子证明提交，保护上一个可信证明/待定记录。单纯temp+replace不足以证明目录持久化，明确所有阶段和重启恢复、失败后可见状态与可确认状态的区别；不得凭文件可读或标志自动信任。
2. PROOF-02：复现数据replace失败叠加cleanup fsync EIO；保留原有效证明或可恢复待定记录，不能吞异常、伪报干净失败。验证old/new hash、seq及链一致性，故障解除后仅在锁内实际持久化及验证后恢复；不自动重置或伪造历史。
3. PROOF-03：checkpoint恢复前核查ledger已确证持久化且pending_commits为空，遵循既有锁顺序；正确计算checkpoint_seal_required，账本领先检查点时明确SYNC_PENDING，禁止未经同步消费。保持真实调用入口一致。
4. PROOF-04：Windows隔离proof提交失败不得留下可被信任的DURABLY_COMMITTED；测试原生NTFS原子替换/同步能力及失败语义，不承诺POSIX等价；Windows生产继续BLOCKED。无原生环境则NOT_RUN，不能以Linux替代。
5. 保持原QA脚本及断言只读，旧版反例与新版本适配oracle分列；对proof temp写/文件fsync/replace/目录fsync、数据replace与cleanup叠加故障、故障持续/解除、重启/并发、旧/新状态、历史链、非法写入和消费做最小矩阵，含实际CLI入口及受影响v324/v325/v326回归。历史v325 5/6 rc1保留，版本感知新断言独立记录。禁止吞错、删除失败、测试绕过、以模拟断电冒充实断电。保留DEC09双信任根、代码/依赖摘要、凭证/目标绑定、锁铜、身份防重放；仅合成数据及测试密钥。Stage1待后续独立QA，Stage2–7 BLOCKED。版本标v3.2.7候选，非生产发布。
共同执行边界（每窗口独立继承）：DEC-25～28已批，K02-B/K03-D仅隔离成果接收；KiCad9.0.9正式主平台，嘉立创CLI仅受控辅助候选，研究分支071228ff03417901437f5703830dce18cb3e9e1c冻结；不启动Allegro或生产适配。独立worktree，git fetch核实固定HEAD/Blob、输入SHA256、洁净状态、原生工具版本及权限；漂移或缺失标BLOCKED/NOT_RUN，不覆盖/reset/强推/换基线。仅写自身指定范围、正常push并回读HEAD/Blob，不创建或合并PR、不改main。00/02/03不写，INFRA BLOCKED；四窗口各自固定输入、不等待彼此；新缺陷交中央触发00补证。继承D01–09/D09-W01及全部已批决策、38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、AR40%、A0 75%、正式2/11=18.2%、历史82/100。A0现金≤3000元目标2000；整机≤50g硬门禁/<40g优化，双目光学6–8g，结构/电池净减2–3g；PACK142优先149备选；01005最小常规无源，禁008004，普通通孔优先、POFV另批，禁止提前HDI。D08-B未批、DEC-11宿主未选、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB、formal_routing_authorized=false。禁止正式ECO/BOM/布局布线、采购付款/投板/生产部署、生产密钥/真实账本及未授权外部数据传输。仅自动交付增量ZIP及外部同名.zip.sha256，内部MANIFEST.json、SHA256SUMS.txt（明确自引用排除）、SIGNOFF.json（固定输入与实际HEAD/逐项裁定/阻塞/审批项）、真实最小源码及原生输出、命令/版本/退出码/输入hash；CRC、路径安全、摘要复算，不嵌套旧ZIP，不虚构结果。push失败仍交真实本地包，远端BLOCKED。不把模型当实物，不自签正式准入。
ZIP ZYD_HALO_IC01_R1_L_06_EDA.zip。

## PROMPT-QA V1.0
规范 https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md。原输入为决策非完整提示词，原始评分N/A。四窗口各文本95/100：A25(8/6/6/5) B15(5/5/5) C20(5/5/5/5) D20(5/5/5/5) E15(5/5/0/5)，19实际二级项（冻结标题20不改）。PQ01–06/08–09/11–15在文本和已核实版本范围PASS；PQ07/10 UNVERIFIED（真实器件保证、原生工具、本地权限）。V01–08无已识别文本否决；PREFLIGHT_REQUIRED非全面APPROVED。潜在P0正式候选混用/证明破坏/私有数据外发→只读固定输入、阶段化恢复、已有授权渠道；P1测量窗截断/机械候选当已布局/成本虚抵扣/QA测试漂移→独立长窗、隔离占位、可取消成本分账、原反例保留；P2重复全板研究/CLI评估→增量限定。联合文本95，不按平均分替代门禁，四窗口写域互斥且输入固定，无互相等待，00按中央缺陷触发、06新版另行独立QA。无须用户补充已知信息。