# IC01-R1-W｜中央限定验收及DEC-118～125
日期：2026-12-11 UTC+8。REWORK / SCOPED_RESULTS_RETAINED。负责人已明确批准全部八项；不晋升正式阶段。
## 实际证据及交付
中央父 584d88e4cf0670247d770e7b3b538ef071ac5191 / Tree 55b0797ae5cb0f20397a3fd0b0ea593199861763 / STATE 9c27accaadde0316987325ae44327451115b6bad。R1-W固定合同 https://github.com/yfei7131-source/aiar-/blob/0e3c6e628da93e82109eae2054c9afbe6f922dbd/research/INT-02/CR01-R5-R6-R3/IC01-R1-W/TASK_PLAN_AND_PROMPTS.md Blob bd8c428eaa2cb41e028ec50f9ee93523f45fb342。
00 f622db77cc5403b9196087eaa0163da0236c3ec5 Tree c1be3bf2a15f297d27c4e5ccf970d6f8745f2089，199文件；02 6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188 Tree 86807df9fd75e6fc47dd9d4526d020871a0198aa，16文件；04 40a448cf44b599acec912d677d7b1aa4ef19d901 Tree 2007d2a70745088bc877e028991e13da1f43011d，33文件；05 3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab Tree 72bcdd310b14efb8afead5a5e90562bacbe5411f，19文件。四角色均ahead1/behind0，267授权内/0外；本次再次回读四HEAD一致。
R1-W外层及内层ZIP CRC 8/8；工程ZIP独立SHA256 4/4通过；随附内层ZIP及摘要与单独上传一致；277成员（199/21/33/24），主Manifest269/269、SHA273/273、嵌套Manifest31/31、SHA33/33，为上一轮中央实际核查记录。本次再次读取原件，重新计算四内层及外层SHA256与CRC：
00 内层 399901789081c542a4ccc55b5c26abcdaca18cef6bc0e2d26b4168fe4e821167；外层 e6d4db2f5c9f052b2b67bc910874667a6c776f6cf8f36f8ece9fac4f34796900。
02 内层 1d88f878e77e64a7d16d6e504372e94da31abeeea6f0f0ecd4fcec4503eaa12a；外层 9304ba83820bc8d1ffa19cb9912efe327141ffab0d0d01b91180558548523cba。
04 内层 4eb569eb82efadd300e88107652f8565239db769c66f6535f357caa5ae345b6c；外层 f6da4fe78ebad2fa7ecf81a036edaf856bc845c2bfdcd0e6de27bb32116d87d2。
05 内层 bb664199228ac96008061edc96b5f41b87195eb2495bf78d1a9913ed164e24ec；外层 8711e55d851686cd3eb20aa3d6258531eb3e52eb6afccd367a59a836f251a6c0。
00/02/05 234远端文件路径及Blob摘要汇总一致（非逐文件原始字节远端下载）；04 16/33原始字节对应Blob，17份文本CRLF/LF转换后33/33对应，不能冒充原始字节一致。原件保留，不重构ZIP冒充原件；本次不上传原始二进制包。HALO-DELIVERY-SHA256-V1.0首次四窗口实际交付验证。前轮独立波形峰值140/140、FW时延6/6、机械同层矩形间距32816组复算记录保留；中央未独立执行ngspice/KiCad/FreeCAD原生重跑及实体测试。历史R1-V原件及全量SHA复算缺口仍开放，不追溯关闭。
## 技术裁定
00 SCOPED_MODEL_CLOSURE：W0双重分离因果与W1有限候选报告接收；W2隔离回归报告保留，正式关闭仍待独立QA。K2-OD优先、PP次选，基础统计363=206+141+16、359=204+139+16，较C2/C3各减14；20颗精密0402为研究增量口径，需逐位号区分整板采购数；0.40mm器件被替换为0.50mm WSON，普通通孔仅报告必要条件可行，不是实际制造PASS。旧C2/C3/K1/K3/K4与停止直接替换路线保留历史证据，不重启。
K2-OD/PP最坏已测弹跳峰值7.265129/8.370241mA，50mV/us TB6最坏7.454153/7.575043mA，严格逐支路绝对值<10mA不变；600ns仅压力模型、非原厂MAX。电芯瞬态SOA、Pogo真实参数、共享分压节点耦合、快限流稳定性、低过驱最大传播延迟仍未物理保证。K2-OD B170/A190 S0 4ms最坏2.802029/2.873996V、S1 2ms 2.960343/2.997720V均失败；S_HW_COORD模型3.074322/3.083029V，仅候选。c05报告ibatt_pk_30_40_mA=136.7753，c07=136.4911；须重新分辨总电流/各支路、脉宽、SOA、容差，不将总峰值直接当单电芯。K2基础363/359不含可选辅助硬件降载+2 FPs；365/361仅假设各自加2的算术参考，不是已验证工程总数。原报告示例提及Wi-Fi PA/传感器子轨，必须核实真实独立可关断负载、实际供电连接及能量，不可假定ESP32-S3片内RF独立可切断或存在95–115mW可用负载；若不足则保留FAIL/BLOCKED，不用理想负载开关替代实际电路证明。
02 CONDITIONAL：理论时延6/6复算，宿主逻辑及核心目标.o编译仅窗口报告；完整ESP-IDF BLOCKED、实体NOT_RUN。2ms软件候选在K2中仍失败；原线性下降模型与阶跃保持电荷比1.6，仅特定波形比较，不当实测。保留真实台架方案，02 WAIT_PIN，不开新任务。
04 REWORK：C2/C3固定非生产空间模型PCB1 213/213、211/211，DFM口径166/213、166/211；PCB2 148/148、146/146，不能移植K2。中央复算发现 J_FPC_R1/2—TH_SKIN_R间距0.040mm vs 0.050mm，需合法固定锚点例外证据或整改。声孔/机械占位与真实PCB footprint/采购件分列。旧C2/C3 A0模型39.1134/39.1121g不转移K2，0.8mm WSON不能直接置于0.700mm TAIL_FPC Z3。
05 CONDITIONAL：原C2/C3数量及部分原厂数据纠偏；C2 S3运费保留2535.21、条件DDP2355.21、乐观2245.62；成本门禁FAIL，RFQ0/5，实际结账UNKNOWN，预备金150/耗材240保留。00报告K2-OD节省55.88～103.33、条件DDP2251.88～2299.33仅工程估算，未计新增辅助轨完整成本且非05同版报价；不得直接兑现。
## 缺陷登记及历史关联
DEC-119登记 W1-CODE-01 P1（ISR/通知）、W1-CODE-02 P0（针对2ms的RF负载停止无保证）、W1-CODE-03 P1（I2C优先阻塞）、W1-CODE-04 P0（Flash并发）、W1-WAVEFORM-STEP-01 P0（波形差异）；保留02原始ID，关联既有降载根因，不重复计根因；R1W-GPT-ME-01 P1（0.040/0.050mm两个器件对）。统一实体/封装/采购计数及可选HW增量为同版证据审查项，不虚构独立缺陷关闭。R1V-HW-POGO-BOUNCE-BREAK-BACKFEED-01等既有P0保持OPEN，模型限定缓解不是实体关闭；R1U-HW-DERATE-B170-01仍OPEN。ME八项历史及低过驱MAX、SOA/CMRR/DET、M09 FAIL、T02 OPEN、独立QA、成本门禁保留。
## 负责人批准决策
DEC-118：四窗口R1-W有效成果及交付校验限定接收，保持REWORK和正式进度。
DEC-119：按上述登记五项FW问题和一个中央ME反例；实体统计证据纠偏；历史P0保留。
DEC-120：K2-OD优先、PP次选；C2/C3历史参考，不生产冻结或修改正式PCB。
DEC-121：00 K2瞬态正向电流、电芯SOA、真实硬件降载与波形有限攻关。
DEC-122：04 固定K2同版实体、封装、普通通孔、声孔与空间研究，不改外观。
DEC-123：05 K2真实单套成本/MOQ/采购及合法RFQ，不采购付款。
DEC-124：02 WAIT_PIN，保留研究；01隔离固定、03 HOLD、06只读、INFRA BLOCKED，不增资源。
DEC-125：授权R1-X三个隔离窗口及中央治理同步，公开PROMPT-QA与双层ZIP；禁止重复科研、动态HEAD、正式ECO/布线/制造/部署/采购/PR合并。
未选择事项保持待审批；下一DEC-126。A0 75%、AR40%、正式2/11=18.18%、历史82/100、38门禁6/29/1/1/1、SNAP-1 BLOCKED、正式PCB338/86/0/815/189保持。