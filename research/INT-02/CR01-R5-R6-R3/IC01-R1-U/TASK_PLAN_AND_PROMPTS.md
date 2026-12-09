# IC01-R1-U｜三窗口固定执行合同
DEC-95～102负责人明确批准。OWNER_AUTHORIZED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED；提示词待手动提交0/3。本合同与R1-T CENTRAL_REVIEW及STATE同一中央提交。只执行本角色章节及公共规则。
## 公共合同
仓库 https://github.com/yfei7131-source/aiar- 。启动入口给出固定管理Commit及本合同Blob；先git rev-parse <commit>:<path>核对，阅读同一提交research/INT-02/CR01-R5-R6-R3/IC01-R1-T/CENTRAL_REVIEW.md与STATE最新段，历史全保留。固定R1-T合同 https://github.com/yfei7131-source/aiar-/blob/9e4df9cac8dbc7ca5c6e6c6641818dcfdbd963a4/research/INT-02/CR01-R5-R6-R3/IC01-R1-T/TASK_PLAN_AND_PROMPTS.md Blob 35d47514a222576348c02b7921b30262812776b3。冻结 https://github.com/yfei7131-source/aiar-/blob/b519e93d2c0675047263241965c16aa751276254/research/PRODUCT/COST_GATE_V2.0.md Blob bda91732430b008ec65e8c088b14aa2df4f63731；https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md Blob dd034304425696daa5f3883c36d4a04ef03fffae；https://github.com/yfei7131-source/aiar-/blob/c0c1923bcfc02fe28463305780243b0fe7e6810a/research/PERF-100X/PERF_CONTRACT_V1.0.md Blob 7692d648cc436ff67f90ef0993b7b416f5bc59a4。
预检本地/远端HEAD、输入Blob/摘要、隔离工作区、原生工具及权限、既有资源；缺关键条件对应BLOCKED/NOT_RUN，保留有效增量。禁止动态main替代固定输入、消费本轮其他窗口动态HEAD、循环等待、跨窗口写入、自动rebase/reset/clean/force push、覆盖负责人工作区。无新增窗口/人员/计算资源/预算/额外依赖预算，不挤占其他项目。不重复完整历史研究，仅原缺陷及受影响回归。实测/模型/估算/UNKNOWN分列。
四电池、双快拆、USB-C、眉框FPC、左右独立充电、后头围接口、双靠耳麦、隐藏摄像头、A0无显示、最终双目全彩AR；01005下限禁008004，普通通孔优先，POFV另审，禁提前HDI，0.8mm板；整机≤50g/优化<40g、光学6～8g、结构/电池净减2～3g、8%裕量一次；2000/1500成本。原38门禁、TB6逐支路反向峰值绝对值<10mA、真实最坏条件、原厂保证、实体SOA/DET/CMRR、M09 FAIL/T02 OPEN、D08-B/35ms未冻。禁止正式ECO、换料、布线、扩板、APG切口、加粗镜腿、正式BOM/结构冻结、采购付款、预算豁免、制造部署、生产密钥/真实账本操作、PR合并、Stage1激活、INT-03、PERF实施。
## 固定输入（相对路径从各固定树起，核验指定Blob）
00 https://github.com/yfei7131-source/aiar-/tree/839bebf435e42b06f6e664fe346bc546d12fed26/engineering/master_r5_r6_r3/ic01_r1t_closure
- SIGNOFF.json e6f4de7a77fea0bd0274dc2a3b00b7d579e271d8
- T0_GEOMETRY_REGRESSION.json 7456b8d0623d8a6489876b7711fad005997ddeae
- scripts/run_t0_geometry_regression.py 35aee87a94016634c6714b65066081b9e521b672
- T1_INTEGRATED_POWER_NECESSARY_GATES.json 1805e140ed9ce5d018c4d0be00eb7664a7713dd4
- scripts/run_t1_integrated_power_gates.py 5b958a4a8518e5f1337d933660495b49ae7dc12c
- power_validation/netlists/t1_19_p02c2_fullbranch_hotplug_smooth1us_80ns.cir 30c14867774a7cc412a3c34903b5cb741965f381
- power_validation/netlists/t1_20_p02c2_fullbranch_hotplug_smooth1us_600ns.cir 179d993570d033c1ecc7aae6271e334e746ee149
- power_validation/netlists/t1_21_p02c2_fullbranch_hotplug_fast50ns_80ns.cir 0a90c0b1751631ad0ca6e5d52e3831d51bd27497
- T2_CANDIDATE_JOINT_MATRIX.json 126a960bb3ccc4d5d9ab49158feb6105e8bbe9d1
- 固定原R1-S及ME输入索引沿用R1-T合同；只读实际适用文件。
01 https://github.com/yfei7131-source/aiar-/tree/eab549f7714fdb48b4d8506eb9b90271b37acc8a/engineering/qa/ic01_r1t
- SIGNOFF.json b47c699043e58fc52b991add1c2fcff8207f6e98
- offline_v327_verify_kit/verify_v327_offline.py d65ae30ef85b1dbffefa375fdeba5010ca35eb5d
- offline_v327_verify_kit/test_offline_kit_contract.py cd96ce028168689394fd19924e20ef6f5d6dd72f
- offline_v327_verify_kit/FROZEN_7CLI_CONTRACT.json 0b8a98580c17cb885f47c154d0d6bb1fbe1807cd，独立权威SHA256 aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c
- T0_BEFORE_AFTER_COUNTEREXAMPLES.json 26b97829666a2f8ebac3d00c57331c531ecf2a52
- T1_TRUST_AND_REPLAY_CONTRACT.json f80d8e2fd514cfd87d39e39010ace545caaefd78
- T2_NATIVE_REGRESSION_EVIDENCE.json cf85373451b2152c8750ed7d6c9b15d6cdc31520
- 06 https://github.com/yfei7131-source/aiar-/tree/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03 固定v3.2.7，SIGNOFF 1a3aed3c74c74a0af0d2c6c454a4946035298ca1。
05 https://github.com/yfei7131-source/aiar-/tree/09c3aa9911a7308f98677d917fed7b2d1aeb9b5a/sourcing/ic01_r1t
- SIGNOFF.json d887bcf26e254472bf76206dd806a15c653bc161
- T0_COST_RECONCILIATION.json 5b5813e9d164a7778a74c6784642361565bc5dae
- T1_CANDIDATE_COST_COMPATIBILITY.json ee7b9dde5350593dd66ebc98f91977610667990f
- T1_CANDIDATE_COST_COMPATIBILITY.csv 0324d5a0826cfc8379980bb532c5fd5ae79b3dd3
- T1_PRIMARY_DATASHEET_EVIDENCE.json f07d6946cf0dcb179a0210804d93cff329ad24d2
- T2_RFQ_EVIDENCE.json d7f7874484da2cff39e2e7747967c38ecab44aa7
- IC01_R1T_RFQ_01_TO_05_DISPATCH_PACK.md 14e7e261176170f90a0aa1472c8d5f41ec5a4f84
- 固定原始95行账本 https://github.com/yfei7131-source/aiar-/blob/6d60306845c8e6fa84b16c3ff779da9f82477dc3/sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv Blob 74cdf2f912d0ab4e6cdad7c74d24d1d5e23d6b02；历史总账同R1-T合同。00/05只消费对方R1-T固定文件，禁止等待对方U动态结果。
## 00 MASTER / IC01-R1-U-00（DEC-97/98）
分支 agent/master-r5-r6-r3，父839bebf435e42b06f6e664fe346bc546d12fed26，唯一写入 engineering/master_r5_r6_r3/ic01_r1u_closure/。唯一核心目标：在保留四电池功能及安全前提下定位异步反灌根因并建立受控可行候选。
U0：原三热插拔网表t1_19/20/21原生ngspice42最小复现，记录实际事件、四支路极值及测量窗口，核对82.551682/83.856383/35.674989mA历史；诊断钳位预触发假设，用单变量对照（AC耦合状态、前置压差、插拔时序等适用因素）及真实波形证明或否定因果；区分反向峰值与正向供电；保持有限母线/FPC/Pogo/DCIR、不对称故障、完整独立保护，禁止靠删保护或失真模型获得PASS。
U1：从功能/约束矩阵研究最少必要电路，优先DC耦合快速控制、分立最小整改及具备依据的其他功能等效混合/集成拓扑；不继续2×LM66200直接替换布局。先拓扑及厂家最坏保证、逐支路TB6严格<10mA，再验证适用24/50mV/us斜坡、三历史热插拔、异步/不对称/故障、最坏PVT及延迟、保护/静耗/供电。保留A100/B80、正确215mW拆除、双小电池215mW失败、190/170mW及无DET负裕量、能量完整性等受影响回归；原厂最大保证缺失BLOCKED，实体EVM/SOA未运行NOT_RUN；必要条件失败停止该候选布局，不将模型当实体或全部架构不可行。
U2：复现非数值障碍坐标异常、重复实体位号错误；严格输入类型/有限性/唯一性及可审计结构化拒绝，不将非法输入当不可行。保留原Big-M/空集合及适用九项历史探针；只跑受影响回归，合法可行见证独立检查。仅对电气必要条件成立的候选建立同版实体增删/复用、最大XYZ、正装配间隙、热/重量/成本矩阵；不再为失败LM66200比较两电容，若有效候选涉及再核。不得正式PCB布局。交付U0_HOTPLUG_ROOT_CAUSE.json、U1_POWER_CANDIDATE_NECESSARY_GATES.json、U2_GEOMETRY_AND_JOINT_MATRIX.json及真实源码、反例、网表、波形/日志。
## 01 QA / IC01-R1-U-01（DEC-99）
分支 agent/qa-02，父eab549f7714fdb48b4d8506eb9b90271b37acc8a，唯一写入 engineering/qa/ic01_r1u/。唯一目标：修复隔离新运行签认的权威唯一性及强制语义缺口，保持06十模块/Bundle不变。
U0：固定v5.0用语义有效隔离测试夹具复现同签名nonce/事务账本A第一次PASS、同A重放FAIL、改B再PASS；删除原状态默认参数重放；默认verify_on_disk=False得到fresh_execution_attested=True且semantic_verified=False，对照True失败。保存原始命令、输入、输出；仅隔离合成测试，不碰真实账本或生产密钥。
U1：可信执行器独立拥有权威ID、唯一固定状态及生命周期，不允许调用者换路径、换根、任意重建或删除后重新初始化取得签认；绑定权威、nonce、事务、CLI、路径、观察和语义；显式授权隔离初始化与合法新运行，重启验证连续性，缺/损坏/替换/回滚/异常失败关闭。先完整磁盘语义验证后原子消费，任何新运行PASS必有semantic_verified=True及可信新鲜性；历史归档允许重复读但不能签认新运行。若无法证明独立权威与防回滚边界则BLOCKED，不声称本地哈希链单独能抵抗任意宿主篡改。沿用现有依赖不重构06。
U2：上述具体反例全部正确拒绝，合法新运行、合法归档及独立事务正控制；同状态并发、不同路径、删除/重启/异常/回滚、错类型/缺字段/错绑定/非法账本覆盖；继承原五+四+三具体反例、固定七CLI唯一/权限/failure_code/退出码/零产出/PCB及账本摘要、受影响PROOF01～04、EDGE五时点；原始36/38与隔离38/38分列；WSL2/KiCad9.0.9与Windows NTFS原生实测分列，缺环境PARTIAL/BLOCKED/NOT_RUN；PASS0 FAIL1 PARTIAL2 BLOCKED3。Stage1不激活。交付U0_BEFORE_AFTER_COUNTEREXAMPLES.json、U1_AUTHORITY_AND_FRESH_SEMANTICS.json、U2_NATIVE_REGRESSION_EVIDENCE.json及实际可运行离线包、原始反例。
## 05 SCM / IC01-R1-U-05（DEC-100）
分支 agent/scm-02，父09c3aa9911a7308f98677d917fed7b2d1aeb9b5a，唯一写入 sourcing/ic01_r1u/。唯一目标：建立独立于失败集成路线的真实可采购降本候选及依赖账本。
U0：保留原3285.42及原账本、81/10元纠偏不重复研究；撤销LM66200 170.87与关联四层430的兑现预期，2380.73只为敏感性参考，不是新真实成本；逐项标注条件、互斥/耦合、已兑现/估算/UNKNOWN，原Tier2保留历史。原79与71.11不得重复抵扣，240耗材完整保留，现金单套含实际MOQ/税运/贴装/验证/返工，库存/余料/摊销/Lab/AXI分列。
U1：优先核实不依赖失败架构的6层拼板条件候选、同MPN国内采购/运费、四电池MOQ、结构/FPC及其他现有候选；实际规格/原厂PDF页码、最大包络、库存/交期/订单数量、价格及技术兼容证据；SGM40561缺货及BQ25170回退、TPS3808 WSON真实渠道仅必要核实，保留低过驱/精密器件门禁。6层拼板不等于批准板改/POFV，四层/PDM仍未授权；不消费00动态U。输出乐观/基准/保守及2000/1500差距、独立/耦合成本杠杆和真实可执行边界，不宣称有限候选为全局最优或不可达。
U2：DEC-92既有RFQ01～05，核查材料与真实供应商/合法渠道/最小披露权限，均明确才实际发送；无通道BLOCKED/WAIT_SEND并交付审核材料；真实发送、回复、有效报价分列，无证据保持0/5；禁止泄露私有工程、下单、采购、付款、预算豁免。交付U0_DEPENDENCY_COST_LEDGER.json、U1_INDEPENDENT_COST_CANDIDATES.json/CSV、U2_RFQ_EVIDENCE.json及必要原始资料/计算代码。
## 统一交付及调度
FIXED_INPUT_INDEX含实际git commit/blob/SHA256、权限及工具预检；输出增量源码、真实反例、执行命令/stdout/stderr/退出码、版本、GATE_AND_DEFECT_MATRIX、SIGNOFF、MANIFEST、SHA256SUMS。仅授权目录普通非强制提交及推送，记录实际父/HEAD/关键Blob；失败保留本地及原因。自动打包到仓库外 ZYD_HALO_IC01_R1_U_{00_MASTER,01_QA,05_SCM}.zip，每窗口仅自身包，最终关闭ZIP后独立计算同名.zip.sha256（64位十六进制+文件名），不可用内部摘要替代；无权限BLOCKED。部分交付可限定验收。
02 de0dd2d0fa33ff22b1c80297f814ed23319b2f00、04 b54a45ed21193ff29a3e6ce09d01eac3d0c71288 WAIT_PIN；03 6b7d4934c4ec42394aa3d0737991bcefb84baadf HOLD；06 374018b7bfbea621a95bfebc5d33f70ca6fcb2b9只读；INFRA BLOCKED；PERF-00 CONDITIONAL 0/7，8遥测UNKNOWN，PERF-01～06 WAIT_APPROVAL。不提前进入下一轮；下一DEC-103。
