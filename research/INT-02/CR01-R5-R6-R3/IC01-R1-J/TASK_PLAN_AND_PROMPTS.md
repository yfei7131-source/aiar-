# IC01-R1-J｜DEC-17–20授权与双窗口任务规划
2026-12-07。负责人明确批准DEC-17 H00-B/Option C电气整改且不放宽判据；DEC-18 EDA P0持久化最小整改且保留v3.2.5；DEC-19 00/06并行、01/04/05依赖触发；DEC-20 现有约束不变且不批准正式ECO/布线/制造。未选事项待批。状态 OWNER_AUTHORIZED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED。
管理基线 b76e18901726b56c70f8ae4d44d7ab9055409461；16分支14 OPEN PR，0 merged。02/03暂停，INFRA BLOCKED。下列为完整独立提示词，不需要复制共同前言。

# ZYD-HALO-00-MASTER｜IC01-R1-J-00
唯一目标：按DEC-17/19/20修复H00-B REF动态失效及U5-05F Option C反向导通，仅形成可供独立验收的隔离电气候选。
仓库：https://github.com/yfei7131-source/aiar-
分支：agent/master-r5-r6-r3；固定HEAD cd3015648d24e9dcad156cdf813907c7d0162c7d；PR https://github.com/yfei7131-source/aiar-/pull/14
中央验收：https://github.com/yfei7131-source/aiar-/blob/9d2950d1b6a9cbdb71040a27468d6c07a55cabb2/research/INT-02/CR01-R5-R6-R3/IC01-R1-I/CENTRAL_REVIEW.md
QA反例：https://github.com/yfei7131-source/aiar-/blob/684702c7c579a6bedbdae02c00173506b032cdb8/engineering/qa/ic01_r1i/R1I_VERIFICATION_EVIDENCE.json
QA缺陷矩阵：https://github.com/yfei7131-source/aiar-/blob/684702c7c579a6bedbdae02c00173506b032cdb8/engineering/qa/ic01_r1i/R1I_DEFECT_MATRIX.json
H00-B固定输入：在自身固定HEAD读取engineering/master_r5_r6_r3/ic01_r1h_closure/下H00B_POWER_TOLERANCE_LEDGER_AND_RESULTS.json、H00B_U505F_DIVIDER_CLOSURE_STUDY.json、H00B_HARDWARE_ECO_AND_INTERFACE_DIFF.json及对应原始网表；H00-A清理锚bbb4ee3d46d0f6fe2199a4b716148a5e0646220f。机械04固定62182daf8f9974387442a0b2f643472c5f30d0a0、供应05固定7f4cd81ac9ddc395cd09cd00ee5041b34a0646e9，仅读取实际受影响资料，不等待新交付。
写域：仅新增engineering/master_r5_r6_r3/ic01_r1j_closure/（隔离候选、网表、分析与证据）。既有H00-A/H00-B、正式PCB/原理图/规则/BOM/契约只读；禁止修改任何正式铜层及Option C实际PCB布局，不重复已签认12对象清理，不抹除XTAL_P历史事实。
1. ngspice42复现固定QA D1–D7及Option C实际失败角，保留原模型、初态、输入、负载及判据。禁止靠修改反例、理想化器件或放宽门槛获得通过。核查10p/100n模型差异并分别记录；禁止重复全量研究。
2. REF故障：对慢RC释放和随3V3漂移的门限做最小电路级整改。可比较非对称快放电与独立快速参考监控，但先用原厂真实保证、失效默认态、传播延迟及可用供电证明候选成立，不强制选未验证器件。覆盖RC已充电后REF骤失、短跌落/恢复、2.15V部分跌落、3V3/VSYS非同步、3V3过冲、重复上电残余电荷及故障期间再棕断；D1–D7不得出现危险释放或原反例误触发。正常情况下保持Vfall>3.05V、Vrise≤3.10V、3.12V可靠释放、0–60°C保证条件；实际VS/VCM下VOS/CMRR、温漂、REF负载/寿命/焊接误差联合最坏角。50/60dB压力不冒充原厂3.08V保证；不能证明的实际保证标BLOCKED，保留R1F-HW-CMRR-01。
3. Option C：U15/U18/U31/U34四支路，针对±10mV最大VOS（含-10mV）、4.2/3.2V及继承全电压/温度范围，联合分压容差、迟滞、漏电、输入共模、掉电、MOSFET及动态反向工况。保持-15mV反向稳态阻断，快速反向峰值绝对值<10mA（继承H00-B H05判据）；核对电流符号/测量窗口，分别报告静态泄漏、阈值、瞬态和4支路Iq；不接受-25~-35mV降级门槛或1%直接替代。比较有保证的低VOS比较器/分压比或其他最小电气候选；未满足全边界即REWORK，不强制选型或声称PCB PASS。
4. 仅受影响回归：保留5.738us历史结果，分列机械DET坡度与电气响应，<6us仅候选判据；100mW候选通过、120mW失败保留并用同口径检查受影响项；历史M09 2.330011V与H04 0.327858V分列FAIL，T02 OPEN、D08-B未批；实物时序、SOA及实际CMRR仍BLOCKED。候选报告明确电源/硬件接口、BOM差分（MPN/数量/最大封装/功耗/成本来源）、ME/SCM/FW受影响项及审批边界；未知项明确标记，不启动其他窗口。
执行前置：在各自独立工作树执行git fetch，只读核实分支本地/远端HEAD、固定输入Commit、文件SHA256、洁净状态、原生工具版本/权限及既有授权交付目录。通过对应前置项才执行；漂移、缺失或权限不足标BLOCKED/NOT_RUN，不reset、不覆盖、不强推、不自行换基线。其他不依赖缺项的授权工作继续。仅正常push自身候选分支并回读HEAD与关键Blob；不创建/合并PR、不改main。 
继承D01–D09/D09-W01、DEC-01–20及38项门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED。AR40%、A0 75%、正式2/11=18.2%、历史82/100；SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。A0现金≤3000元（目标2000），整机≤50g（<40g优化），双目光学6–8g，结构/电池净减2–3g；01005最小常规无源封装、008004禁止，普通通孔优先，POFV另批。CD-ECO-02候选、03拒绝，D08-B未批、DEC-11宿主未选。禁止正式ECO、正式BOM/铜层/布线、采购付款、投板、生产部署、生产密钥及账本操作。 
交付：自动在既有授权交付目录生成指定ZIP及外部同名.zip.sha256；仅收录增量真实源码、必要最小fixture、固定输入索引及SHA256、原生输出、工具版本/命令/退出码、SIGNOFF.json（逐项结果、剩余阻塞、审批项、实际远端HEAD），MANIFEST.json、SHA256SUMS.txt（说明自引用排除）。打包后执行CRC、清单/摘要复算及路径安全检查；禁止历史ZIP嵌套、虚构证据或把模型当实物。push失败仍打包并标远端同步BLOCKED；不自签独立QA或正式门禁通过。
ZIP：ZYD_HALO_IC01_R1_J_00_MASTER.zip。

# ZYD-HALO-06-EDA｜IC01-R1-J-06
唯一目标：按DEC-18/19/20最小修复R1I-EDA-DIRFSYNC-01，保留v3.2.5有效成果，形成v3.2.6候选（非正式发布）。
仓库：https://github.com/yfei7131-source/aiar-
分支：agent/eda-03；固定HEAD 2ea4779aef389d5b846d38280ea2cd12793d311e；PR https://github.com/yfei7131-source/aiar-/pull/13
中央反例：https://github.com/yfei7131-source/aiar-/blob/9d2950d1b6a9cbdb71040a27468d6c07a55cabb2/research/INT-02/CR01-R5-R6-R3/IC01-R1-I/CENTRAL_REVIEW.md
固定核心：https://github.com/yfei7131-source/aiar-/blob/2ea4779aef389d5b846d38280ea2cd12793d311e/engineering/eda/EDA-03/tools/halo_trust_core.py
固定测试：https://github.com/yfei7131-source/aiar-/blob/2ea4779aef389d5b846d38280ea2cd12793d311e/engineering/eda/EDA-03/tests/test_v325_checkpoint_continuity_matrix.py
写域：engineering/eda/EDA-03/内直接受影响核心、入口、测试、证据、版本/摘要；其他直接必要入口须先说明调用依赖并限engineering/eda/，否则只报告待批。正式硬件、契约、INFRA只读。不等待00。
1. 先复现中央反例：隔离有效v4临时账本及外部检查点，封存seq2，合法推进seq3/4；仅对目录fd的fsync注入EIO，普通文件fsync成功，确认replace后错误及持久化不确定、故障持续下同序幂等重试误返回成功。区分SEC-I03原文件fsync故障与本缺陷，不修改既有断言使其通过。
2. 核查_atomic_write_bytes_no_follow、append_external_checkpoint_record、load_and_verify_external_checkpoint、recover_replay_ledger_crash_state及直接消费/事务调用入口。区分replace前失败、replace后目录fsync失败与已确证提交状态；持久化未获证明时禁止成功返回、消费或继续写入。允许在锁内重新核验有效内容/历史并实际完成所需持久化后恢复；不把可读文件、同序内容一致或重启当持久化证明。保持ledger.lock→checkpoint.lock顺序、单次一致性快照、原子操作、路径保护、可信历史与已消费身份；禁止吞错、清空、回滚伪造、自动信任不确定记录。若底层平台不能提供所需持久化语义则BLOCKED，不以弱化同步替代。
3. 新增故障矩阵：文件fsync、replace、目录fsync分别失败；持续故障重试、故障解除后的验证恢复、相同序号幂等及新序合法追加、不同历史/前缀断裂拒绝、崩溃前后重启与并发锁竞争、真实调用入口禁止消费/目标写入。每项记录原始错误码、前后摘要、seq、消费状态、目标字节差分及退出码；对replace后失败允许文件可见变化，但不允许不确定成功、重复消费或非法写入。区分模拟崩溃与真实断电。只复跑受影响v3.2.5/v3.2.4回归，保留窗口35/35历史报告，不宣称本轮自动通过。
4. 核对DEC-09双信任根、两类QA凭证、代码及依赖摘要、身份绑定、历史链连续性、签名及隔离范围不降级；同步实际受影响版本/摘要与候选证据。只用隔离临时账本、合成凭证和测试密钥；真实宿主、生产账本/密钥、迁移/安装均禁止。Linux/WSL2、Windows NTFS及KiCad9.0.9真实工具可用才跑相应矩阵；缺失标NOT_RUN/BLOCKED。Stage1须后续独立QA，Stage2–7及生产域BLOCKED，formal_routing_authorized=false。
执行前置：在各自独立工作树执行git fetch，只读核实分支本地/远端HEAD、固定输入Commit、文件SHA256、洁净状态、原生工具版本/权限及既有授权交付目录。通过对应前置项才执行；漂移、缺失或权限不足标BLOCKED/NOT_RUN，不reset、不覆盖、不强推、不自行换基线。其他不依赖缺项的授权工作继续。仅正常push自身候选分支并回读HEAD与关键Blob；不创建/合并PR、不改main。 
继承D01–D09/D09-W01、DEC-01–20及38项门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED。AR40%、A0 75%、正式2/11=18.2%、历史82/100；SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。A0现金≤3000元（目标2000），整机≤50g（<40g优化），双目光学6–8g，结构/电池净减2–3g；01005最小常规无源封装、008004禁止，普通通孔优先，POFV另批。CD-ECO-02候选、03拒绝，D08-B未批、DEC-11宿主未选。禁止正式ECO、正式BOM/铜层/布线、采购付款、投板、生产部署、生产密钥及账本操作。 
交付：自动在既有授权交付目录生成指定ZIP及外部同名.zip.sha256；仅收录增量真实源码、必要最小fixture、固定输入索引及SHA256、原生输出、工具版本/命令/退出码、SIGNOFF.json（逐项结果、剩余阻塞、审批项、实际远端HEAD），MANIFEST.json、SHA256SUMS.txt（说明自引用排除）。打包后执行CRC、清单/摘要复算及路径安全检查；禁止历史ZIP嵌套、虚构证据或把模型当实物。push失败仍打包并标远端同步BLOCKED；不自签独立QA或正式门禁通过。
ZIP：ZYD_HALO_IC01_R1_J_06_EDA.zip。

## PROMPT-QA V1.0审查
冻结规范：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
原输入为负责人决策，不是完整待评提示词，原始评分N/A。两窗口文本预审各95/100：A 25(8/6/6/5)，B15(5/5/5)，C20(5/5/5/5)，D20(5/5/5/5)，E15(5/5/0/5)；19实际二级指标，冻结规范标题20项笔误保留。E技术可执行性5分暂扣：实际器件保证/模型、原生工具与本地权限未核实。PQ01–06、08–09、11–15文本及已核实远端范围PASS；PQ07、PQ10 UNVERIFIED。V01–08未发现已知文本否决，前置未核实不得认定全面通过；PREFLIGHT_REQUIRED，非正式APPROVED。实际对应前置通过后按负责人授权执行，否则BLOCKED/NOT_RUN。潜在缺陷：P0正式ECO/布局及真实账本写入风险→限定隔离写域；P0将压力当原厂保证、可读当持久化→独立证据与保守拒绝；P1故障注入遗漏后置同步→分阶段矩阵；P1跨窗口等待/版本漂移→固定HEAD且无互相等待；P2重复回归/历史ZIP→增量与必要fixture。文本已整改，无已识别未解决P0/P1文本缺陷；工程缺陷仍OPEN。联合：各自独立目标、无共同写路径、依赖已冻结、无循环、不启动无价值窗口、中央固定候选后独立QA及受影响ME/SCM（必要FW另批）；联合文本95/100，不用平均分替代独立门禁。无须用户重复提供信息。
