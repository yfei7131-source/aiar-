# IC01-R1-V｜三窗口固定执行合同
DEC-103～110负责人明确批准。OWNER_AUTHORIZED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED；初始提示词提交0/3。只执行本角色及公共合同。中央固定入口Commit和本文件Blob由GPT给出；核对后读取同提交R1-U CENTRAL_REVIEW.md及STATE首段，旧合同完整继承，不重复历史研究。
## 公共约束
仓库 https://github.com/yfei7131-source/aiar- 。固定上一合同 https://github.com/yfei7131-source/aiar-/blob/a62a1efb87ecaac268b343b932905942343bcc3b/research/INT-02/CR01-R5-R6-R3/IC01-R1-U/TASK_PLAN_AND_PROMPTS.md Blob 5c0325fb04328f09198da222d6428ee64bcf0bd5。
冻结 https://github.com/yfei7131-source/aiar-/blob/b519e93d2c0675047263241965c16aa751276254/research/PRODUCT/COST_GATE_V2.0.md Blob bda91732430b008ec65e8c088b14aa2df4f63731；https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md Blob dd034304425696daa5f3883c36d4a04ef03fffae；https://github.com/yfei7131-source/aiar-/blob/c0c1923bcfc02fe28463305780243b0fe7e6810a/research/PERF-100X/PERF_CONTRACT_V1.0.md Blob 7692d648cc436ff67f90ef0993b7b416f5bc59a4。
预检实际HEAD、固定输入Blob、隔离目录、工具/权限/资源，git rev-parse固定commit:path核对；本合同中附加原始文件Blob由交付本地计算，执行前仍需远端核验。缺输入/工具/授权标BLOCKED/NOT_RUN并保留有效增量。禁止动态main替代固定输入、消费其他V动态HEAD、循环等待、跨窗口写入、自动rebase/reset/clean/force push及覆盖负责人工作区。既有资源内最多三窗口，不增人员/计算/预算/额外依赖预算或挤占其他项目。只跑实际缺陷和必要受影响回归。模型、原厂保证、实体实测、估算、UNKNOWN分列。
保留四电池、双快拆、USB-C、眉框FPC、左右独立充电、后头围接口、双靠耳麦、隐蔽摄像头、A0无显示、最终双目全彩AR；01005下限禁008004，普通通孔优先，POFV另审、禁提前HDI，0.8mm板；≤50g硬门禁、<40g优化、双目光学6～8g、结构/电池净减2～3g、8%裕量仅一次；A0真实单套现金≤2000元/目标1500元。38门禁、TB6逐支路反向峰值绝对值严格<10mA、真实最坏PVT、低过驱最大保证、SOA/DET/CMRR、完整能量、M09 FAIL/T02 OPEN、D08-B/35ms未冻全部继承。禁止正式ECO/换件/布线/扩板/APG切口/加粗镜腿/POFV/正式冻结/采购付款/预算豁免/投板制造/部署/生产密钥操作/真实账本操作/PR合并/Stage1/INT-03/PERF实施。
## 固定工程输入（相对各固定目录，按适用读取，不重复全量历史）
00 https://github.com/yfei7131-source/aiar-/tree/c556216f2f7717f63d7bc86a091b681c5fa02a6a/engineering/master_r5_r6_r3/ic01_r1u_closure
- SIGNOFF.json 91a5f18010460bca29ad4026b6978c83d9b49e1a
- U0_HOTPLUG_ROOT_CAUSE.json 1a07e8fe1dc4c0e25d3107724a5f80fcc58de93f
- U1_POWER_CANDIDATE_NECESSARY_GATES.json cdb7f49d2b4bbd6d56efa4a37ec539a985ac3a55
- U2_GEOMETRY_AND_JOINT_MATRIX.json 68371c37da1c92cc737a771aa60cfc92fe94f793
- scripts/run_u2_geometry_and_joint_matrix.py 571ed3dc166d63a763174ace783a540163e236ee
- power_validation/netlists/u1_f08_u1c12_dual_small_190mW_route_a_unfrozen.cir 9739ac31ffa0eeb436e75e13190cfcc576003be1
- power_validation/netlists/u1_f09_u1c12_dual_small_170mW_route_b_unfrozen.cir 4d29138c0942d31449c3f3bcfc181a62cdf8c8a6
- geometry_proof/u2_freecad_input.json a26007a42563343e1b2a15c28dcdc322fc50fb0c
- geometry_proof/u2_freecad_3d_audit.json 0dc7f068fb3aef4b40b806936d696f98a3d7eba7
- 其他实际受影响网表/库/归档由固定U0/U1及MANIFEST索引，核对实际摘要，不使用动态输入。
04 https://github.com/yfei7131-source/aiar-/tree/b54a45ed21193ff29a3e6ce09d01eac3d0c71288/engineering/me/ic01_r1q
- SIGNOFF.json 790f5a74bc91d1d9e1aba62a74578032390589f3
- ME_R1Q_QM1_QM2_QM3_VERIFICATION.json e70683f1a7d787aab68917cbf1dc5a930ea2a828
- 同固定树 mechanical/cad/ZYD_HALO_ME02_Master_Assembly.FCStd Blob 22a7247d0145ca627cc74a9566b95f9120cabc50（历史330封装模型，不能冒充同版）
- 正式PCB https://github.com/yfei7131-source/aiar-/tree/1db37ef340f7be0386f54af3e274f8d554732c5b/engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project 固定只读。
05 https://github.com/yfei7131-source/aiar-/tree/893949ccc2e9cf6a15259cbad3992c5b35725731/sourcing/ic01_r1u
- SIGNOFF.json 3cd8cdfa4b1183f5391dc8a2c4b56a81055a9f55
- U0_DEPENDENCY_COST_LEDGER.json e905432305a772e77f7e5659a2bd47b628b8678d
- U1_INDEPENDENT_COST_CANDIDATES.json bfab3c47066e0f3b1c2ccd6a763a1e251a70f114
- U1_INDEPENDENT_COST_CANDIDATES.csv fe18e6b78911ce53546147aac807719b334df95a
- U1_PRIMARY_SUPPLY_EVIDENCE.json a826efec6379472d53539a0fd2c5b3d0e83d93aa
- U2_RFQ_EVIDENCE.json fd47c95cfbb98bc447d10a94e436866904471a27
- IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md fd7ee9f29f55741b555304984d03f383b7c4b422
- 原95行 https://github.com/yfei7131-source/aiar-/blob/6d60306845c8e6fa84b16c3ff779da9f82477dc3/sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv Blob 74cdf2f912d0ab4e6cdad7c74d24d1d5e23d6b02。
01固定 https://github.com/yfei7131-source/aiar-/tree/037fe3e022048aa2beb657b56c8e37354f2cd8d6/engineering/qa/ic01_r1u SIGNOFF da665de4835cf2f8df4c259d73b9f32ba8fd9088，隔离v5.1只读，不修改、不启动新QA任务。
## 00 MASTER / IC01-R1-V-00（DEC-106）
分支 agent/master-r5-r6-r3，固定父c556216f2f7717f63d7bc86a091b681c5fa02a6a，唯一写入 engineering/master_r5_r6_r3/ic01_r1v_closure/。目标：收口新电源候选剩余安全及证据缺陷，不重做拓扑大筛选。
V0：原生ngspice42复现F08/F09及相应测量窗口；B170 2.98258V、峰值76.1272mA对照该模型限值75.76mA；A190 3.05039V距3.05V参考仅0.39mV。确认实际电压/电流判据来源、限流真实容差、PVT、时域收敛、持续与瞬态区间；不能混用原76.2mA及本轮75.76mA。只研究必要安全降额边界与最小控制候选，输出合法参数范围及反例，不预设170/190一定通过；无原厂保证/实体证据保持BLOCKED。保留A100/B80、正确215拆除及双小电池215失败，适用TB6、能量、静耗、保护回归。C2优先/C3次选，C1参考；不再做已停止候选布局。
V1：对U0实际组合网表做参数/拓扑差分，仅对影响候选晋升的因果假设做真正单变量对照；明确AC预触发与Pogo RLC关联P0，组合结果不得称单独参数证明；保留有限母线、FPC、Pogo、DCIR、不对称及独立保护。必要覆盖接触弹跳及最坏 PVT/延迟/能量，条件缺失标BLOCKED，不声称模型=实体。纠正>3.28V摘要，按真实工况区间及波形数值、单位、来源绑定。
V2：复现极端整数OverflowError，在数值转换边界结构化拒绝非法/非有限输入；保留原非数值、重复位号、空集合、Big-M及必要相邻合法探针。非法输入不得归为合法不可行；仅最小修复，不重写求解器、不替04做完整布局。交付 V0_DERATE_SAFETY_BOUNDARY.json、V1_CAUSAL_AND_REPORT_EVIDENCE.json、V2_GEOMETRY_INPUT_REGRESSION.json 及实际增量和原始证据。
## 04 ME / IC01-R1-V-04（DEC-107）
分支 agent/me-02，固定父b54a45ed21193ff29a3e6ce09d01eac3d0c71288，唯一写入 engineering/me/ic01_r1v/。目标：固定R1-U C2/C3同版完整空间及制造必要条件，独立于00本轮动态结果。
V0：固定00 U1/U2与正式PCB、历史ME逐实体映射，分列正式338、C2 376～377及C3 372～373研究账本；核对实际数量/复用/条件去耦、24颗0402的真实MPN/尺寸及面积，U40/U41厂家最大包络/焊盘/Courtyard/公差、Z2/Z3/APG/FPC/SPK/返修间隙；缺数据UNKNOWN，不默认2.40mm可用。仅C2/C3，不研究停止路线或假定电气通过。
V1：KiCad9.0.9只读输入、FreeCAD1.1.3隔离装配；建立同版两侧全部实体及正装配间隙验证，PCB1/2/3固定板框，0.40mm间距普通通孔扇出DFM必要条件（仅隔离分析、非正式布线），真实厂家工艺/焊接/返修/公差。给出实际可行见证/碰撞体积、最小间隙、未放置清单、真实约束下的不可行证据或UNKNOWN；不得用零间隙或缩小Courtyard、忽略0402来PASS；固定模型失败非全局不可行。
V2：同一候选、同一实体账本计算重量、热源/损耗、散热路径及热裕量；TR90/SLA互斥，PACK142优先/149备选，8%一次，A0和最终AR分列，光学6/7/8g。≤50g硬门禁、<40g优化；未实体称重或温升NOT_RUN。候选电源仍未正式通过，机械仅隔离条件结论。交付 V0_ENTITY_AND_PACKAGE_LEDGER.json、V1_NATIVE_SPACE_DFM_EVIDENCE.json、V2_SAME_VERSION_WEIGHT_THERMAL_MATRIX.json、必要隔离CAD、原始日志及可复核见证。
## 05 SCM / IC01-R1-V-05（DEC-108）
分支 agent/scm-02，固定父893949ccc2e9cf6a15259cbad3992c5b35725731，唯一写入 sourcing/ic01_r1v/。目标：固定R1-U C2/C3同版真实单套现金及RFQ，不消费00/04动态V。
V0：原95行base3259.30、opt3105.42、opt DigiKey623.94、180海外运输、历史估算3285.42分列；不重复历史金额纠偏。按00固定U2候选逐项增删、复用/条件去耦、实际24颗0402及真实封装，输出C2/C3各自实体与采购映射、原厂PDF及页码/精确MPN/最大包络/工艺/供货。若固定账本不能闭合则UNKNOWN，不将其他版本的低价拼接。核实低过驱最大保证、0.40mm制造与精密电阻等条件；技术适配未证实不得正式换料。
V1：保留S1～S4原条件场景，重算各候选乐观/基准/保守与2000/1500差额；六层拼板、同MPN国内渠道、运输/免运费条件、四电池MOQ、结构/FPC独立及耦合项。实际订单数量、税运、加工贴装、验证返工、240耗材、预备金，库存/余料/摊销/Lab/AXI分列；无真实RFQ及风险证据不减预备金；原79/71.11及失败170.87/430不得重叠兑现。实时原厂/供应商/报价条件无证据则UNKNOWN；不把窗口报告300元免运费当已核实结账。有限候选不宣称全局最优/不可达。
V2：DEC-92合法RFQ01～05，真实供应商、合法通道、资料权限与最小披露均明确才发送；否则WAIT_SEND/BLOCKED并保留已审核材料。实际发送、回复、有效报价分列，无证据0/5。不采购、不下单、不付款、不预算豁免。交付 V0_SAME_VERSION_BOM_LEDGER.json/CSV、V1_CASH_COST_AND_DEPENDENCY_MATRIX.json、V2_RFQ_EVIDENCE.json及必要原厂/采购证据与计算代码。
## 统一交付与退出
每窗口仅自身增量、FIXED_INPUT_INDEX（实际commit/blob/SHA256、权限与工具预检）、真实命令/stdout/stderr/退出码、GATE_AND_DEFECT_MATRIX、SIGNOFF、MANIFEST、SHA256SUMS。授权目录内普通非强制提交及推送，记录实际父/HEAD/关键Blob；推送失败保留本地及原因。自动打包仓库外 ZYD_HALO_IC01_R1_V_{00_MASTER,04_ME,05_SCM}.zip，ZIP最终关闭后独立生成外部同名.zip.sha256（64位十六进制+文件名）；内部摘要不能替代。部分交付可独立验收。正式工程零变更，不提前下一轮。
02 de0dd2d0fa33ff22b1c80297f814ed23319b2f00 WAIT_PIN；03 6b7d4934c4ec42394aa3d0737991bcefb84baadf HOLD；01 v5.1固定按缺口另行批准；06 374018b7bfbea621a95bfebc5d33f70ca6fcb2b9 v3.2.7只读；INFRA BLOCKED。PERF-00 CONDITIONAL 0/7、8遥测UNKNOWN、PERF-01～06 WAIT_APPROVAL。不提升正式进度。下一DEC-111。
## PROMPT-QA文本预审
采用一个固定完整合同+三个独立入口，避免历史重复。A24 B15 C20 D19 E17=95/100（每窗口及联合文本预审）；PQ07/10本地实际技术条件及环境/权限UNVERIFIED，附加原件Blob预检；其余在文本及已核固定范围内通过，无已知V01～08否决。原始独立草稿未留存，不编造前评分。PREFLIGHT_REQUIRED，非全面APPROVED。
