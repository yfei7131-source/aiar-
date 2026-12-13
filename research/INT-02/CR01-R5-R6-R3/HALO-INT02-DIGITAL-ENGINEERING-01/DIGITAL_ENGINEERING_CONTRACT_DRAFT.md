# HALO-INT02-DIGITAL-ENGINEERING-01｜阶段级实际数字工程合同（待实施授权）
DEC-194：负责人已批准合同制定及工程准备，状态 DRAFT / WAIT_IMPLEMENTATION_AUTHORIZATION / NOT_DISPATCHED。目标：将上一轮研究结论转化为隔离、可编辑、可复验的电子设计及仿真候选、受影响原生封装与结构模型，不再进行无差量的全面只读科研。继承DEC-01～194、HALO-STAGE-RD-001、HK-01～06、PROMPT-QA V2.0及V1安全否决；当前权限不变，以下拟实施事项一律需负责人明确批准后再正式下发。禁止提前开工。
## 1. 固定输入、写入及组织
拟唯一00 MASTER Codex（不新增窗口、不恢复其他HOLD角色），分支 agent/master-r5-r6-r3，固定工程父44335f47532618ae3ec6d2f1f2b09656720e0c93 / Tree 84103786ba02473ab178a04e7a71d479ce65b278；拟唯一新目录 engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01/，中央已核实固定完整树中不存在。只在未来明确授权后在此路径保存隔离原生设计、候选库、SPICE及机械CAD、测试和证据并普通候选提交；历史板、正式库、原固件、原档案、其他目录、main不得修改。05固定6413ffaf2c5bbd38785ba6894979b796e631a1f4 / Tree 406d6aea15d4c6e8edbe8bd4edffc7f9aca50219只读。中央输入固定d4685a3cfa43650ed197d48c686c12bdbbcae3e1 / Tree c3769d4c9b5cdf69f47e8cd8bfa6a8c51b409aaf，本次中央验收 research/INT-02/CR01-R5-R6-R3/HALO-INT02-CONVERGENCE-01/CENTRAL_REVIEW_DEC192_193.md；正式执行时锁定本次实际治理Commit/Blob。阶段规范 https://github.com/yfei7131-source/aiar-/blob/d4685a3cfa43650ed197d48c686c12bdbbcae3e1/research/GOVERNANCE/RD-REFORM-V1/HALO_STAGE_DRIVEN_RD_V1.0.md Blob 860b07468168fe72cdc58b7d3021db15e277c949；WBS Blob 32cd8f6694ea3dfe0cd87172c4df9befa0a1718d；DEC-191合同 Blob 14411c4560a2215748acd109bd100fd9de36fdf4。
工程基线：https://github.com/yfei7131-source/aiar-/tree/44335f47532618ae3ec6d2f1f2b09656720e0c93/engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_convergence_01。固定关键输入：
- COST_EVIDENCE_DELTA.json c11737efe840073ffb349d9acbe65cee4de0f6d8
- DIGITAL_FEASIBILITY.json a389d0b3ecd9b3d8ad43cce8bed6711a767ea60c
- FACT_DELTA.json aa1a64379c219b5e8e228fbf30f7576fdbbcd508
- GATE_PRESERVATION_MATRIX.json fc043e3ff2ab0f69d2d78c047af78b84a43a43bf
- INTERFACE_BUDGET.json 934611137e622a6d22a8556d0e71f1c9f44a0084
- JOINT_VALIDATION.json a4a94b1510e85a2b88659bc1813b76ea6e70024b
- MANIFEST.json f36c04468cd38492532279dfa914b70f22da2beb
- NATIVE_READBACK.json 9ecf970db0ffc7835962a4c4dae91ca90b54171c
- PUBLIC_READS.json a4b9babe8507c77e673fc667377e52cd8552799f
- REMAINING_ROOT_CAUSES.json 8d48231475a790229eb3199e8982cb0c7492ad7d
- SAFETY_AND_INTERFACE_DELTA.json f15f859db79ffe4f9816e21e477a1b293a06266d
- SHA256SUMS.txt 989dc000a7ca74af878d7a9e5ee750ef3b90a6ba
- SIGNOFF.json 7ac7f22f252b65e0685d5f63ca2de0d3c60de71b
- SOURCE_INDEX.json 350a45ac9d4a4326fa63d639f907ef7af60a2d21
- STAGE_TASK_LEDGER.json b8457333acfe0135fac895323b5a74461c5cbe11
- T0.json d9ef7c87c2def62cb399b84943fe81265e582b9e
- VALIDATION_RESULTS.json 3ac30564e710355a68b4a1857623e352281b7697
- guards.py 450235c4d663bf0a3d518920e506f3bc1a11477f
- regression.py 2765ff60f1021af231ab6c1e4481acdd3aebb013
三板固定于同一工程树 engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/，PCB1_Right_Main_r6r3_eco_staging.kicad_pcb Blob cc85d8f231caffcf8fc77f240ef3c4381471e574，PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb 4b9fa2617576c4371237c44a9699523b06524c46，PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb 5c1229831b08d19bab4e262dec9dfa7efde3292d。BOM_r6r3_master_integrated.csv 31fa2b224b00cc8f411888c92701ef4c16b10da8；contracts/HARDWARE_INTERFACE.json c6495ce0f35e95f24d615539b78a0b999a9f93be；FACT_01_LEDGER.json 9c0896df6ee6e1076247539109fcc621fbfddc87；05 sourcing/convergence_01/evidence_01/RFQ_01_05_READINESS.json b2414d8d76b470dac3d2500fcdb912c85b7087db、EVIDENCE_01_REGISTER.json 780179fe4406f81b2ab49832366b95b8d52dac96。其他必要历史源依T0.json及SOURCE_INDEX固定路径按需取得，不能使用动态HEAD或伪造资料；缺失显式UNKNOWN。
## 2. 拟实施工作包、真实产物、准入和验收
T0 增量准入：正式授权与固定版本、合法本地工作区、资源/工具实际版本及只读许可，KiCad现有主平台/EDA v3.2.7生产边界、现有ngspice/FreeCAD或其他已获许可现有工具。首先通过实际help/版本、必要最小隔离例及原生回读核实支持；不安装依赖、增加费用或外传数据；无适用工具不以文本模拟冒充原生工具。模型身份仅实际可得，额度未知记UNKNOWN。一次准入，不重复全面预检。工具不可用停止其依赖任务，已授权独立任务继续；父/权限不符不写不push。
D0 架构与需求裁定准备（DG-RC01/04/05）：建立当前批准要求、历史推导、事实/未知、候选和待决之间的单一差量矩阵，列出必要且足够的重大决策。比较保留当前OD/PP、成熟供电/降载及摄像接口方案的功能、功耗/峰值、体积、成本、热、隐私、可制造性与风险。只做比较及隔离候选，不新增正式活跃架构，不冻结D08-B、电芯/主控、接口改版或阈值。现行TB6每支路绝对峰值严格<10mA保持，SC-01～04仅单独候选合同，任何不符合现行门禁的研究结果必须明确FAIL，绝不更名通过。产物：ARCH_DECISION_DELTA（比较输入、权衡、反例、需负责人签认的具体选择）、SAFETY_REQUIREMENTS_MATRIX。验收：所有建议有唯一需求ID/版本/证据/适用边界，未签认项阻断其后续正式选择；可在批准范围内分支进行隔离比较，但不得擅自替换系统架构。
E1 隔离电源及充电保护电路（DG-RC01/02/05）：拟授权仅隔离原理图/网表及必要独立候选库，不修改正式电路。以现有两候选及真实2+2四槽为边界，针对四路电芯身份、U10/U25属性冲突、BQ25170低电流ISET补偿、比较器低过驱响应、降载、反灌和可观测性选择可追溯原厂模型/参数，建立可编辑原理图、可复现网表和元件/引脚差量。仅在具体模型和安全工况数据可得时实施新隔离SPICE；有缺失时保留参数敏感性或阻塞，不能编造保证值。按历史适用负载、SOC/温度/老化、容差、异步插拔、正/反向、充电与故障必要组合，记录节点、单位、带宽/步长、模型版本、实际工具日志、原始波形、极值和失败/不收敛。现行TB6与待议工况分栏；正向/反向或模型/实体不可互换；16/16历史FAIL不删除。四支路可观测需求与快速降载需同版接口，不因新增模型放宽电芯SOA/PCM/NTC、热或实体准入。验收：原生原理图/网表及模型关联可回读，实际运行可重现、参考解析/边界交叉检查和适用正负对照；缺模型/实际测量记BLOCKED，模型PASS不能当实体/生产PASS。新SPICE和隔离CAD均为本次拟申请专项权限，DEC-194本身未授权。
I1 Pogo及摄像接口工程（DG-RC03/04）：在冻结外观、四电池、双快拆及眉框FPC条件下建立端到端四段带方向的机械/电气候选接口模型；缺签认配对图不生成正式针脚或制造数据。摄像模组精确身份、完整数据/时钟/电源/控制及GPIO合法性、PSRAM/绑带复位边界、带宽/功耗/热/重量/成本比较；只设计接口预算与默认禁止采集的隐私保护需求和安全控制候选，不实现实际采集、自动启动或规避可见状态/知情同意。独立关断、撤销、故障状态、背馈/供电未证均阻断功能；需要改变主控、正式接口或产品外观时请求裁定。产物：可审计ICD、合法引脚预算、配对几何/公差与接触顺序候选，满足原厂及正式接口引用，所有未知保持UNKNOWN。不得以模型或合成夹具证明实物连通。
P1 隔离PCB封装与机械联合整改（DG-RC05/06）：使用原生KiCad候选库/原板隔离副本及现有合法机械CAD，先锁定原厂推荐图与公差、焊盘/阻焊/钢网、Value/MPN/符号引脚一致性，针对U1、四个CSD85301Q2、四BQ25170 EP、真实已证封装错误、U19/尾接口及相关器件，不开展无关整库重写。仅在未来授权的新目录内做候选封装和必要局部摆放/配合验证，标记原始与候选对象及差异；不得正式布局布线、清线、改板框、生成生产Gerber/钻孔等放行文件。原生回读实际几何、网络和叠层，受影响ERC/DRC检查、间距、双面三轴、公差、FPC弯折及声孔、防汗、皮温和质量预算；验证历史0.040mm及APG反例，不把0.05mm矩形筛查当板厂正式门限；普通通孔优先，局部POFV另批、无HDI准入。原生CAD实际输出可编辑源与适用STEP中性研究文件、尺寸/间隙/质量/热边界、冲突和版本矩阵；未签认原厂推荐图、缺273 XYZ上限中的关键位置或板厂资料不可判定全板适配。≤50g硬门禁/<40g优化、G26≤41℃、光学6～8g独立预算，实体未知不升级。实体制造、测量、采购仍禁。
F1 证据和可支付成本准入（DG-RC02/03/05/06/07）：只取得合法公开原厂资料/现有受控工程证据，精准绑定型号、版本、页码、条件/保证或典型、文件哈希；同版候选新BOM/询价需求只计算差量，实际支付未知保留UNKNOWN，不将旧报价代理当真报价。形成最小RFQ草案（电芯/保护/NTC、Pogo配对、PCB板厂普通通孔及装配）、必要字段、候选收件技术方和披露最小范围，发送及对外披露须另行明确批准，禁止自动发送。240耗材、150预备各一次，非重复计费，实际现金≤2000目标1500。禁止付款、采购、承诺订单、上传私有文件。实际缺外部签认停止重复搜索。
V 联合验证及下一步：所有候选以同版唯一事实/需求/门禁/版本索引关联，原生读回、实际仿真日志、CAD测量、差量、独立失败控制与仅受影响的回归。继承73项已接收研究测试，只有改变相关代码/输入/接口才复验适用项，不重新执行已完成的CONVERGENCE-01、无价值82项及全部历史测试。42/786仍为执行窗口报告，适用变更需要真实回归或中央另核。形成可审计 INT02_EXIT_ASSESSMENT，指出未满足门禁、最小外部证据和下一批准事项；禁止宣称SNAP-1/FINAL/INT-03通过。
## 3. 依赖、停止与交付规范
T0→D0；E1、I1、P1的独立先行部分按真实固定证据和获准隔离范围调度，正式架构决策未作则只限比较候选。P1消费确切符号/封装/身份与I1几何，F1贯穿但无外发；V汇总。单窗口、阶段内自主研发，按实际资源划分子任务，逐项记录ID/输入/依赖/写入/产物/验收与状态。新仿真与CAD必须真实使用获准工具，不执行未经审查外部代码、部署、云传私有工程或付费。每根因有明确可证伪标准；无新资料停止，不重复基础科研；连续两次实质不同整改仍失败则记录证据、停止受影响范围、申请必要裁定。重大架构、冻结值、产品、安全、费用或权限改变必须中央复核及负责人授权。原全部冻结约束：四电池/独立充电/USB-C/双快拆/后头围/眉框FPC/靠耳麦/冻结外观/合法知情可辨识采集状态/01005最小/普通通孔/≤50g/<40g/A0无显示/最终双目AR/2000元。38门禁6/29/1/1/1，M09 FAIL、T02 OPEN、D08-B未冻、TB6<10mA及历史16/16 FAIL、G26≤41℃、OD367/PP363唯一研究候选、S0～S5 PLAN_ONLY、01隔离/02与03 HOLD/04 WAIT_PIN/05只读无新任务/06只读/INFRA BLOCKED、PERF-00 CONDITIONAL/0/7、正式PCB338/86/0/815/189、SNAP-1 BLOCKED、FINAL未生成、正式布线false、NOT FROZEN/NOT FOR FAB。未经批准不得解除。
未来一次集中交付：阶段台账、固定源及版本、架构决策/安全需求差量、原生隔离原理图/网表/候选库及实际SPICE模型/原始波形/日志（实际准入才生成）、隔离机械CAD/几何证据及PCB封装差异、统一FACT/BOM/ICD差量、门禁保留矩阵、真实测试及复现、剩余根因、HANDOFF、SIGNOFF、MANIFEST、SHA256SUMS；缺失如实BLOCKED/NOT_RUN，不能用空报告冒充工程交付。只在获准目录普通候选提交并实际回读父/Commit/Tree/Compare与文件，失败LOCAL_ONLY/BLOCKED，不改main不强推不PR合并。内包 HALO_INT02_DIGITAL_ENGINEERING_01_ENGINEERING.zip、独立.sha256、外层 HALO_INT02_DIGITAL_ENGINEERING_01_DELIVERY.zip 三成员含DELIVERY_RECEIPT.json；重新解包、CRC、安全路径、唯一覆盖、SHA及真实回执核对，不自嵌摘要/commit，真实资源/执行反馈与检查点记录。用户只交唯一外包。
## 4. PROMPT-QA V2.0设计准备（非正式派发复评）
初步检查：阶段目标、依赖、固定输入、新目录及原生工程验收已明确，沿用五维及30项。01～24、28～30按此草案审查适用性；08最终正式合同与授权Commit待锁，18具体隔离设计/仿真/候选局部摆放/写入普通推送尚未批准，25～27实际模型、工具/许可与计算资源待证；其余条款设计待最终复评。不以草案分数替代授权；正式入口形成后逐项30项、最低95目标98、P0=0且无影响执行的未关闭P1，禁止重复优化及无授权下发。现仅完成编制及预先界定验收，未执行实际工程或给虚假运行评分。
## 5. 下一授权请求
DEC-195候选：一次性明确授权上述T0/D0/E1/I1/P1/F1/V中限定的隔离电子原理图/网表及新SPICE、候选封装与必要局部摆放和机械CAD、同版验证/必要回归、唯一新目录写入及普通候选推送；条件准入后自主执行。现有正式架构、硬门禁、产品冻结值不变，重大选择另批；正式ECO/生产布局布线、正式库及主线写入、生产FW、RFQ外发、采购付款、制造及实体带电、部署、阶段晋升禁止。必要RFQ外发可后续单独审批明确对象和披露范围，不在本申请内。DEC-194未给予上述实施权限；WAIT_IMPLEMENTATION_AUTHORIZATION。