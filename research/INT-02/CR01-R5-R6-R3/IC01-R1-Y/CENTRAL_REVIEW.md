# IC01-R1-Y 中央限定验收｜DEC-139～144｜2026-12-12 UTC+8
负责人明确批准全部六项；下一DEC-145。仅接收限定成果，归档PASS，00 REWORK_SCOPED、02 CONDITIONAL、联合REWORK / SCOPED_RESULTS_RETAINED；不关闭历史安全缺陷，A0 WBS36/100、正式2/11=18.18%不变。
## 固定来源及证据
中央父 48731d40b048148b82d450bbdcecd00c328e1a3b；00 ee3afb9047511f90f721842d8a38535f746364a5、02 c9eb00fadb57df8638746f88c568bddbc5ca0fff。本次实际compare各ahead=1/behind=0，92+15=107路径、授权外0；04/05 HEAD fc87a044cb28d9666f4b2b67eabf18cf1f6850e2 / 001fd2a2ccd0e1c0116f87d5d6874956dc61fe17。上轮中央核查13/13关键Blob、405/405 JSON/CSV、31/31网表/日志摘要、16/16电压日志；本次再次核查独立SHA及内外CRC。00内层SHA256 761b61e522842e2fb01514a02d254d56f4f313eb532fbd44b444215620c0a42a；外层9e9d6604cbef481907b06bba2aa8ba3f07c1ab5ca12a469192ff77583a873a2e；02内层6391e14af2b609f5c40dd15e024ee5aa8c38b88c30960f68dbdca11076fd9e23；外层a5054e65e2218846a12f18898d150e951dbc241e73cc84b1b342cec9ffabf6f3。内层92+20=112文件，00 Manifest90/90、SHA91/91；02主18/18、19/19，工程13/13、14/14。两外层内ZIP与独立上传一致。R1-X ME重复包不算新增。本轮仅归档验收记录与固定证据索引，未上传原始ZIP至main；未全量远端逐Blob，未原生重跑，ngspice当前中央环境缺失，gcc存在不代表完整FW/ESP-IDF环境，实体NOT_RUN。
00核心来源 https://github.com/yfei7131-source/aiar-/blob/ee3afb9047511f90f721842d8a38535f746364a5/engineering/master_r5_r6_r3/ic01_r1y_closure/Y0_UNIFIED_REFDES_LEDGER.json Blob 65921fc78ef18a018bd79e09088157eaa57269c5；CSV 38b52e20378d56127122256e3867ed7a7080c5d8；Y1 92e2c2e84e33aba61e89558eaaee3a305de60daf；Y2 bf62e34cb1f3dcf63418f5fdfd758646a3991212；SIGNOFF c5e42cd2213dfb7936db165c6f06d7c09dfaefb3；MANIFEST 020519a5761249b332924160c810df0861e9f942；命令日志 3d92ba8843eae0ca3dc20af8394c27f4c7cb301f。
02核心来源 https://github.com/yfei7131-source/aiar-/blob/c9eb00fadb57df8638746f88c568bddbc5ca0fff/firmware/docs/ic01_r1y/Y1_FUNCTION_AND_CONTROL_FEASIBILITY.json Blob 5c8a1ee42fc68b718cf124c248600818efafab56；Y0 3334b70357647142d9de1d411380324745b323d9；Y2 1208bb6f9da3f05c97a6e66a4a50b6c2d74fea30；SIGNOFF f7a4cab4aae423ce7f5e73fa54ebf00a554e764c；MANIFEST d89cd0536b27d7ae6c3bd702e9cba89479a1307f；主机日志 8ec974dc23b8daf5ae5302b0e3dd5bf8e1bd9fdf。
## DEC-141 限定交换冻结
K2-OD-UNIFIED-367：PCB1/2/3=208/143/16，实体贴装357；K2-PP-UNIFIED-363：206/141/16，贴装353；各10非元件特征。旧363/359幽灵C_SP_B扣减撤销，371/367仅C_SM_B虚拟应力口径；虚拟组4非采购件。C_COMP/R_COMP等保留。只冻结数量/逐位号来源候选供研究，非完整BOM、封装、采购、生产电路或安全冻结；有争议项显式OPEN；不得更改固定原件。R1-Y Y2是交换输入，任何后续改动由中央另行固定。
## DEC-140 根因登记（保留源ID；新增中央五项审查记录，不重复创建历史根因ID）
Y1-CE-01（P0，低SOC基础电池被聚合掩盖）→R-A/真实负载及观测；02。
Y1-CE-02（P1，现有最低220mW模式）→R-A/功能能力；02。
Y1-CE-03（源P1，中央P0安全影响候选，待实际等级复核，STALE SOC放行）→R-A/观测失效；02。
Y1-CE-04（源ARCHITECTURAL_BOUNDARY，中央P0安全影响候选，100ms轮询/1s平均不能保证4ms）→R-A/W1-CODE；02/00。
Y1-CE-05（P0，OTA/NV写入未按供电复核）→历史GAP_R1P_OTA_01及R-A；02。
Y1-CE-06（P0，平均不保证峰值）→R-A/R1X-X1-DEF-04及W1-WAVEFORM-STEP-01；00/02。
R1Y-GPT-01 P1：至少144个主候选MPN字段仅参数值→R-C/R-E，05逐项证据或UNKNOWN。
R1Y-GPT-02 P1：274项尺寸字段为封装标识而非XYZ→R-C/R-D，04真实尺寸或UNKNOWN，05原厂资料。
R1Y-GPT-03 P2：历史363标志统计367→R-C/X0-LEDGER-RECON-01，00保留历史并标记语义差异，不修改固定原件。
R1Y-GPT-04 P1：00/02电池端功率不同口径→R-A/R-C，分别列域、效率、工况及守恒，不拼接结论。
R1Y-GPT-05 P2：00门禁矩阵仍列A0 75%→R-F治理证据；纠正为36主指标，75历史。全部OPEN/REVIEW，源ID及等级保留，等级提升建议不冒充原源。
## DEC-142 技术边界
155mW仅3V3直接负载，非整机或电池功率。A190 Route A 155mW无FW 50ms模型3.087864V，B170 Route B 135mW 3.083428V、155mW无FW 2.529474V、155mW 4ms 3.071781V；不同工况不可直接排名。330mW 2/4ms模型2.621163/1.333083V；低温2倍ESR 3.049301V。极端C_LOC四工况反向最大3.8729mA，正向最大1747.132mA，SOA/低OD MAX/DC-bias缺证。五主机反例是交付方执行，CE06数学；独立原生及实体未证。正常/低/临界功能候选、峰值/时窗/瞬态能量及硬件自主安全设计研究，不能提前冻结SOC/阈值/功能降级或更改生产。Route A/B与OD/PP是不同维度，禁止混称或组合扩大候选数；若无新证据按DEC-135停止规则转WAIT_EVIDENCE。
## DEC-143/144
04/05同版研究准入，00/02功能驱动研究准入；下轮固定合同、文本预审及本地预检后执行，最多两个窗口并发。原生复验计划：固定31组原输入及日志，独立环境优先复现155/135无FW、330mW峰值、极端C_LOC/SOA控制及五个FW反例；有合格环境、输入及授权方运行，必要完整回归不减；01隔离保持，未授权另开QA窗口或生产部署；无环境BLOCKED/NOT_RUN，不能把00/02自测算独立。实体/采购另批。全部原门禁、WBS及外观保持。
