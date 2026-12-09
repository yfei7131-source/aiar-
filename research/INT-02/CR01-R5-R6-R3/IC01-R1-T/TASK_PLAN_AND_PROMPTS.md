# IC01-R1-T｜三窗口固定任务及独立执行合同
负责人批准DEC-86～94；任务未确认提交0/3。OWNER_AUTHORIZED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED。每窗口仅读公共合同、自己任务及适用固定依赖，不执行其他窗口章节。
## 公共执行合同
仓库 https://github.com/yfei7131-source/aiar-。从独立启动入口取得本合同固定管理Commit及Blob，git rev-parse <commit>:<path>核验；同一Commit读取R1-S CENTRAL_REVIEW.md、STATE最新段，继承历史；旧R1-S任务固定 b519e93d2c0675047263241965c16aa751276254，不得以动态main替换。冻结成本 https://github.com/yfei7131-source/aiar-/blob/b519e93d2c0675047263241965c16aa751276254/research/PRODUCT/COST_GATE_V2.0.md Blob bda91732430b008ec65e8c088b14aa2df4f63731；PROMPT-QA https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md Blob dd034304425696daa5f3883c36d4a04ef03fffae；PERF https://github.com/yfei7131-source/aiar-/blob/c0c1923bcfc02fe28463305780243b0fe7e6810a/research/PERF-100X/PERF_CONTRACT_V1.0.md Blob 7692d648cc436ff67f90ef0993b7b416f5bc59a4。
先核查本地/远端分支HEAD、工具版本/原生能力、权限、干净隔离写入范围、可用既有资源；不符合则对应BLOCKED/NOT_RUN，保留已完成增量；禁止自动rebase/reset/clean/force push、覆盖负责人工作区、跨窗口写入、消费本轮其他窗口动态HEAD或循环等待。不新增窗口、计算资源、额外依赖预算、人员；不挤占其他项目。不得虚构证据；区分实测、模型、估算、UNKNOWN。仅缺陷及受影响项回归，不重复完整历史研究。冻结四电池、双快拆、USB-C、眉框FPC、左右独立充电、后头围接口、双靠耳麦、隐藏摄像头、A0无显示及最终双目全彩AR，01005下限、禁008004，普通通孔优先，0.8mm正式板，整机≤50g/优化<40g，光学6～8g，8%裕量一次，成本2000/1500。历史全部安全门禁不得降低：TB6逐支路反向峰值绝对值<10mA、厂家最坏保证、实体SOA/DET、D08-B/35ms未冻、M09 FAIL/T02 OPEN。禁止正式ECO/换料/布线/扩板/APG切口/加粗镜腿/采购/付款/预算豁免/制造/部署/生产密钥/真实账本操作/PR合并/Stage1激活/INT-03；PERF后续未批准。仅独立隔离研究。
## 固定输入索引（只消费适用项）
### 00 固定输入
父版本/只读输入树 https://github.com/yfei7131-source/aiar-/tree/9a842f7a8e65cee106afce74e71b27aa9edc2693/engineering/master_r5_r6_r3/ic01_r1s_closure/
- https://github.com/yfei7131-source/aiar-/blob/9a842f7a8e65cee106afce74e71b27aa9edc2693/engineering/master_r5_r6_r3/ic01_r1s_closure/SIGNOFF.json | Blob 6b61bdf9faad7007ec35ef15939fff28b4104279
- https://github.com/yfei7131-source/aiar-/blob/9a842f7a8e65cee106afce74e71b27aa9edc2693/engineering/master_r5_r6_r3/ic01_r1s_closure/S0_CONTINUOUS_COUNTEREXAMPLES_AND_PCB1_EXACT_PROOF.json | Blob 0a4ad5f7de2790be606e32d42db64e496367fbe3
- https://github.com/yfei7131-source/aiar-/blob/9a842f7a8e65cee106afce74e71b27aa9edc2693/engineering/master_r5_r6_r3/ic01_r1s_closure/scripts/run_s0_counterexamples_and_exact_continuous_pcb1.py | Blob 759df70a14a5f301c88a6dca9755b65b28a5f6c0
- https://github.com/yfei7131-source/aiar-/blob/9a842f7a8e65cee106afce74e71b27aa9edc2693/engineering/master_r5_r6_r3/ic01_r1s_closure/S1_COMPLETE_SPICE_PHYSICAL_LEDGER_AND_SCM_CONFLICTS.json | Blob 64b31e753d788987e5c2feea76e85ee077d2e4a1
- https://github.com/yfei7131-source/aiar-/blob/9a842f7a8e65cee106afce74e71b27aa9edc2693/engineering/master_r5_r6_r3/ic01_r1s_closure/S2_AFFECTED_REGRESSIONS_AND_DEC77_MATRIX.json | Blob 6e1946a5c22e92925234bdbe82b6cedb6085f828
### 01 固定输入
父版本/只读输入树 https://github.com/yfei7131-source/aiar-/tree/436d6822a3a571aeaa5f99ed91bae4cd85f9601b/engineering/qa/ic01_r1s/
- https://github.com/yfei7131-source/aiar-/blob/436d6822a3a571aeaa5f99ed91bae4cd85f9601b/engineering/qa/ic01_r1s/SIGNOFF.json | Blob 605441659545c48b8e8e732f4f0492c55924e783
- https://github.com/yfei7131-source/aiar-/blob/436d6822a3a571aeaa5f99ed91bae4cd85f9601b/engineering/qa/ic01_r1s/offline_v327_verify_kit/verify_v327_offline.py | Blob 723aad6331a718010e3a3efbda4d7aea403cbba4
- https://github.com/yfei7131-source/aiar-/blob/436d6822a3a571aeaa5f99ed91bae4cd85f9601b/engineering/qa/ic01_r1s/offline_v327_verify_kit/test_offline_kit_contract.py | Blob f71f6d83da5bbc69be81c82296b02890d0f8ad5c
- https://github.com/yfei7131-source/aiar-/blob/436d6822a3a571aeaa5f99ed91bae4cd85f9601b/engineering/qa/ic01_r1s/offline_v327_verify_kit/FROZEN_7CLI_CONTRACT.json | Blob 0b8a98580c17cb885f47c154d0d6bb1fbe1807cd
- https://github.com/yfei7131-source/aiar-/blob/436d6822a3a571aeaa5f99ed91bae4cd85f9601b/engineering/qa/ic01_r1s/R1S_CE01_CE04_BEFORE_AFTER_MATRIX.json | Blob b40cbadfbec3ff0b978f12fad7366e5a15d08364
### 05 固定输入
父版本/只读输入树 https://github.com/yfei7131-source/aiar-/tree/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/SIGNOFF.json | Blob bd99f201c3f3d9911829d352969f57963da3e91d
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/SCM_R1S_S0_PARETO_AND_00_05_CONFLICT_RECONCILIATION.json | Blob 640b67d3c5b29c4b3186c0d2aad1da4757df726a
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/SCM_R1S_S1_SYSTEM_CANDIDATES_AND_IMPACT_MATRIX.json | Blob c00fb883fe552b15dfb1e30f9307eba48d43e1c6
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/SCM_R1S_S2_AFFECTED_DELTA_LEDGER.csv | Blob 4a7f173a0f0eec24a904096bc28ab1dad0ba421b
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/SCM_R1S_S2_COMPATIBILITY_AND_SCENARIOS.json | Blob 1a132b3e7010a6170ceb216b4044566113e64773
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/SCM_R1S_EXECUTIVE_REPORT.md | Blob 8523bc5fa508555f7a854536e9e89bd9a50e9e47
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/SCM_R1S_RFQ_REGISTER.json | Blob a4d0a1e983bbd6df44dcbdfbc03daa8a3c664e6e
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/IC01_R1S_RFQ_01_TO_05_DISPATCH_PACK.md | Blob 99ca71e5aece860bf37f8c3b36e0520282edadf4
- https://github.com/yfei7131-source/aiar-/blob/9be92e9e6da035831b23cbe5ead2eef338909bcc/sourcing/ic01_r1s/scm02_r1s_system_costdown_model.py | Blob 77005566f6cf33f819cebf724a453a1b7ad26ade
### 其他固定依赖
- ME https://github.com/yfei7131-source/aiar-/blob/b54a45ed21193ff29a3e6ce09d01eac3d0c71288/engineering/me/ic01_r1q/ME_R1Q_QM1_QM2_QM3_VERIFICATION.json Blob e70683f1a7d787aab68917cbf1dc5a930ea2a828。
- 历史BOM https://github.com/yfei7131-source/aiar-/blob/6d60306845c8e6fa84b16c3ff779da9f82477dc3/sourcing/ic01_r1q/SCM_R1Q_4GROUP_CASH_COST_LEDGER.json Blob 7aa837707abdc902f63f7b65eecb718da00490b7。
- 06 https://github.com/yfei7131-source/aiar-/tree/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03 固定v3.2.7，历史SIGNOFF Blob 1a3aed3c74c74a0af0d2c6c454a4946035298ca1；QA七CLI权威SHA256 aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c。
## 00 MASTER / IC01-R1-T-00（DEC-88/89）
分支 agent/master-r5-r6-r3，父9a842f7a8e65cee106afce74e71b27aa9edc2693，唯一写入 engineering/master_r5_r6_r3/ic01_r1t_closure/。核心目标：可靠判定空间与集成电源必要条件；分离T0/T1/T2，不因T0失败强行推进布局。
T0：先用固定R1-S函数复现zone=(0,0,1,1)、items=[("X",0.95,1)]、clearance=0，障碍(0,0,0.05,1)与(-100,0,0.05,1)应同为可行；有效zone空items应平凡可行。证明每类Big-M松弛边界在真实变量域有效（或等价裁剪/无损精确约束），覆盖外延四方向、平移不变性、正间隙、旋转、互斥、子集模式、非法/非有限输入、求解超时/数值误差、空/退化域；保留原六项测试。实际独立检查几何见证、间隙和公差；浮点求解状态2不是数学完备证书，不能扩大为连续空间全局不可行。复核受影响四组PCB1固定模型，记录旧新判据、放置、模型边界、证据和UNKNOWN，必要时原生FreeCAD对实际间隙限定复算。不正式改布局。
T1：依据固定05研究候选，先建立四电池双快拆独立充电/保护等价功能矩阵与真实原厂引脚、工作范围、最大额定、反向阻断响应、低过驱条件、漏电、POR/UVLO、失效模式、热与封装证据。评估两颗LM66200DRLR及有依据同功能备选；不能把2us典型当最大保证，不能仅凭典型延迟断言峰值。先拓扑/保护可行，后隔离原生SPICE必要工况；覆盖不同电池电压/DCIR、不同步插拔/失效、真实有限阻抗母线及耦合、24/50mV/us等适用原冻结压力、最坏PVT/传播延迟；TB6每支路严格<10mA，输出每支路波形、峰值、事件时间及必要边界。缺厂家模型/最坏保证或实际工具时BLOCKED，实体EVM/SOA NOT_RUN，禁止模型替代实体。保留原分立A100/B80、215mW及190/170mW、无DET负裕量、原失败工况；只重跑受影响项。不得降低独立保护或擅改正式FW。必要条件失败即停止该候选后续布局，不强行PASS。
T2：逐实体参考位号增删/复用及行为模型分列，核查+25/21/27/23及U41去耦条件，核查60+封装宣称及新候选最大XYZ/空间、热、重量、同版成本（仅固定05输入），分列未知。纠正215mW 40～50ms平均与50ms单点表述。给出候选保留/淘汰/UNKNOWN和触发后续联合设计的必要条件，不授权四层布线、正式ECO或扩板。交付T0_GEOMETRY_REGRESSION.json、T1_INTEGRATED_POWER_NECESSARY_GATES.json、T2_CANDIDATE_JOINT_MATRIX.json及实际增量源码/原始数据。
## 01 QA / IC01-R1-T-01（DEC-90）
分支 agent/qa-02，父436d6822a3a571aeaa5f99ed91bae4cd85f9601b，唯一写入 engineering/qa/ic01_r1t/，只修改隔离QA副本，不动06十模块与bundle。唯一目标：真实独立注入来源、事务新鲜性及账本/checkpoint语义可信。
先在v4.2实际复现新三CE：任意injection_source；完整上下文+七CLI观察重放；无效账本/checkpoint真实摘要+配套记录、verify_on_disk=True误PASS。用独立可信测试执行器产生实际注入上下文，不接受调用者自报字符串/同报告回显为权威；绑定本次测试nonce/事务、唯一CLI、输入输出路径及实际观测，防新运行签认重放；区分历史归档离线复验（允许重复阅读但不得重新声明新鲜执行）与当前运行签认。隔离测试状态而非真实账本/生产密钥；原子消费、异常/并发、重启或缺失状态的失败关闭依据；无法建立可信根则BLOCKED，不做自证。复用固定v3.2.7真实语义验证或有独立依据的最小验证，对账本/checkpoint格式、签名/链、事务/路径/状态绑定等适用契约逐项验证，文件存在/摘要不是语义；不得修改运行时。保留原五CE、R1-R新四CE及正控制，新三CE预期拒绝；增加错类型/缺失/错绑定/完整重放/非法文件及并发最小反例，错误输入结构化FAIL非零退出码。验证七唯一CLI、错权限、failure_code、退出码、零产出、PCB/账本哈希及受影响PROOF01～04/EDGE五时间点；原始36/38与隔离38/38分列。实际本地原生WSL2/KiCad9.0.9及Windows NTFS范围分列，缺环境PARTIAL/BLOCKED，不冒充原生；PASS0 FAIL1 PARTIAL2 BLOCKED3。Stage1不激活，Stage2～7/INFRA/Windows生产BLOCKED，物理断电NOT_RUN。交付可实际运行独立离线包、T0_BEFORE_AFTER_COUNTEREXAMPLES.json、T1_TRUST_AND_REPLAY_CONTRACT.json、T2_NATIVE_REGRESSION_EVIDENCE.json及原始命令/日志。
## 05 SCM / IC01-R1-T-05（DEC-91/92）
分支 agent/scm-02，父9be92e9e6da035831b23cbe5ead2eef338909bcc，唯一写入 sourcing/ic01_r1t/。唯一目标：验证新成本候选的可采购、同功能及账本真实性。
T0：逐项复算95行3105.42+180=3285.42及条件79/3206.42，纠正SIGNOFF304/报告385差81、Tier1乐观2053.52/2043.52差10（以原账本为准），九场景及互斥关系；1500目标仅当前研究情景未达，不能宣称全局不可达；同样不得以有限方案证明增量路线全局不可达。保留240耗材、真实单套MOQ/税运/加工/验证返工、Lab/AXI/库存/余料/摊销分列，旧71.11和79不得重复抵扣。
T1：基于固定00 R1-S分立账本及05 Tier2，核查LM66200DRLR/备选的原厂PDF原件与页码、最大保证、完整MPN/封装、实际渠道价格/库存/交期/适用数量及替代功能；明确缺口，不把典型值当最大。60+封装节省、4层拼板、PDM、充电、四电池MOQ、结构等依赖分列，未获工程等效证明仅条件估算。重新输出乐观/基准/保守与2000/1500差距，证明每个降本项互斥及兼容，不消费00动态HEAD；不能假定未来的00验证已PASS。禁止正式换件、采购、付款、预算豁免及正式架构变更。
T2：核查固定RFQ-01～05材料、供应商真实通道、既有授权和最小可披露内容；仅真实合法通道与资料权限明确时实际发送，不泄露私有工程资料，不下单。真实外发记录、回复及有效报价分别计数；无通道则BLOCKED/WAIT_SEND并提供已审核可供负责人手动发送材料，禁止虚报已发送或未证实折扣。交付T0_COST_RECONCILIATION.json、T1_CANDIDATE_COST_COMPATIBILITY.json/CSV、T2_RFQ_EVIDENCE.json及必要原厂证据，保持历史RFQ0/5直到有真实证明。
## 统一交付
各窗口先FIXED_INPUT_INDEX（实际git commit/blob、SHA256、工具及权限预检），输出实际增量、原始反例前后、可重跑命令、stdout/stderr、真实退出码、工具版本、GATE_AND_DEFECT_MATRIX、SIGNOFF、MANIFEST、SHA256SUMS。每个隔离分支只提交授权目录，普通非强制推送，记录实际父/HEAD及关键Blob；失败记录本地提交/原因，不覆盖。最终自动打包到仓库外 ZYD_HALO_IC01_R1_T_{00_MASTER,01_QA,05_SCM}.zip（各窗口只交付自身包）；最终ZIP关闭后独立算SHA256生成同名.zip.sha256（64位摘要+文件名），不得用内部摘要替代，不循环自哈希。提供真实ZIP及外部摘要；无输出权限明确BLOCKED。不以未运行测试或报告自述签发PASS。
## 联合管理
02 de0dd2d0fa33ff22b1c80297f814ed23319b2f00、04 b54a45ed21193ff29a3e6ce09d01eac3d0c71288 WAIT_PIN；03 6b7d4934c4ec42394aa3d0737991bcefb84baadf HOLD；06 374018b7bfbea621a95bfebc5d33f70ca6fcb2b9只读；INFRA BLOCKED；PERF-00 CONDITIONAL/0/7，PERF-01～06 WAIT_APPROVAL。各自独立固定父，无本轮动态依赖；中央收到部分包即限定验收，全部交付后再联合决策，下一DEC-95。
