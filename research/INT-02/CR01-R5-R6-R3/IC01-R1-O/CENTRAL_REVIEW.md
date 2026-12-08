# IC01-R1-O 中央限定验收及负责人决策
2026-12-09 UTC+8。负责人明确批准 DEC-51～58。联合 REWORK / SCOPED_RESULTS_RETAINED。AR40%、A0 75%、正式2/11=18.2%、历史82/100不变。
## 固定工程版本
00 de4ac840a319fb5150e04a3e9730ec09775adf04 SIGNOFF d6311dc41cd83f6df5da6b6c817a40b8d654f3f5；01 8bf74a8d62ea53a915bb6933d893068f990ba6d6 SIGNOFF 351f08c54cefe2744087e51dad2126faae4f9e4d；02 dbb936f96cd9033a850a0fa0bec64bd538376cb2 SIGNOFF 5eb279f1bda9c47d7f19ac35a5091d04c994c943；04 24c76c2fa22f4294f14589c6d8e41b2c427d53ab SIGNOFF 90020e52c1802be7d319c6fadd1840acb64fd1c3；05 85abc5b284a4a8ebe3f4a2b43deb32b692f6d96a SIGNOFF 70cfed21da01294e833d3a936ed476541de85ea8。03 6b7d4934c4ec42394aa3d0737991bcefb84baadf 暂停；06 374018b7bfbea621a95bfebc5d33f70ca6fcb2b9 固定v3.2.7只读。
## 上一对话中央验收记录（历史记录，非本次重新运行）
5/5 ZIP，261文件，CRC5/5，MANIFEST251/251，SHA256清单254/254，外部独立摘要0/5，五SIGNOFF匹配。历史中央报告记载11份波形、178行BOM复算、QA入口5项及PROOF01～03底层复验；本次批准轮不冒充重跑。未全量远端逐Blob验证，未原生重跑ngspice/FreeCAD/KiCad/Windows，实体未验。
00 CONDITIONAL：80ns/50mV/us反灌14.9676->7.9264mA（扫描），三温四支路7.3875mA，150ns 22.4515mA FAIL，静耗3.169->7.2136mW。A100/B80 520ms、5us最低3.107833/3.110331V；A 2us账本报告276.5763uJ、中央归档复算275.4704uJ约0.46%，5us及B小残差，崩溃区账本仍需解释。O04 Option1相对R1-L新增A30/B26（PCB1 20/16，PCB2各10），Option2 A32/B28（21/17+11）。器件精简只是候选，真实引脚/封装/延迟/共因及供应待核。U40 TPS3808G12 CT open 12/20/28ms厂家条件待绑定，不等于全部POR安全。MAX9140典型值不等于保证，TLV3201推挽接口需重审。
01 REWORK_SCOPED：入口历史中央实际PARTIAL rc2 all_checks_passed=false，5项回归通过，PROOF01～03底层通过。R1N-GPT-QA-01限定整改接收；R1N-GPT-QA-02 EDGE-01五时间点证据限定接收，原生复验仍保留。七CLI仅rc3/无输出/哈希不变不足以证明目标拒绝原因，需正控制及具体failure_code。原始36/38与QA副本38/38分列，Stage1不激活。
02 PASS_SCOPED（研究而非技术模式通过）：固定R1-N Route B 57/20/3mW负载，输入104.751mW历史口径；正常单电池AI/RF/音频/Flash不可行，优先应急休眠/安全关机研究。生产固定0ca5e6a9 fw_app.c Blob 692817ccd7fe08f419eca0bf096740ee151defe9，safe_for_flash=USB||!active||VSYS>=3050mV 缺电芯及供电安全约束。GAP-R1O-02 P1，风险为源码审查不是实体损坏。
04 REWORK：固定R1-N A/B双路线原板框FAIL，Z2 111.8%/108.0%，删全部0201假设仍106.1%/102.3%；A35/41、B32/37新增不可放置。固定锚点与包络限定，85%参考非正式IPC门禁。PCB1正面0.74mm/PCB2 0.85mm、PCB1净增Courtyard 10mm²为研究建议，非冻结。A/B净增质量0.1176/0.0984g，TR90 A0 39.1923/39.1716g，AR7g 39.6660/39.6453g（已含8%）。新版O04未审。
05 CONDITIONAL：固定R1-N MCP6566 A/B Lab3364.90/3367.60元，AXI3442.60/3445.30；优化候选3235.60/3238.30，AXI3313.30/3316.00；均超3000，RFQ0/5。保留NCS2252比较候选，不能混算。2.2nF C0G 0201未找到合格料号非全球不存在；E192/15M供应、BAT54CW/CT差异待核。
## 缺陷增量矩阵（继承历史全部编号及严重度）
R1O-GPT-HW-01 P1 厂家低过驱保证及输出接口冲突 OPEN；R1N-GPT-HW-01 P1 继承能量账本、增加A收敛及崩溃区异常 OPEN；R1O-GPT-QA-01 P1 拒绝原因未绑定 OPEN；GAP-R1O-02 P1 Flash安全准入 OPEN；R1L-ME-SAT-01 继承 固定R1-N双路线空间FAIL；R1O-SCM-BUDGET-01 P0门禁阻塞（预算非安全缺陷）OPEN；R1O-SCM-N03-CAP-01 继承窗口登记；R1O-ME-PIN-01及R1O-ME-PKG-01 待分级，继承同根因编号。R1N-GPT-QA-01/02限定接收不等于整体准入。R1-L六项正式关闭0/6，R1M-GPT-HW-02及03既有模型限定收口不扩大。其他历史缺陷见父管理记录。
## 批准决策
DEC-51 接收五窗口有效成果，REWORK及进度不变。
DEC-52 登记新增及继承缺陷，限定接收QA入口及EDGE-01采样证据，保留七CLI、实体及全部历史门禁。
DEC-53 00固定R1-O精简候选低过驱、静耗、能量收敛、封装、引脚联合整改，以真实机械及供应条件为输入。
DEC-54 单电池优先应急休眠或安全关机研究，正常AI由健康多电池或满足安全条件外部供电承担；D08-B不冻结。
DEC-55 02隔离候选Flash安全最小整改，紧急/清除记录、延期、电芯数、掉电恢复及无电源写入反例；不部署。
DEC-56 04/05固定de4ac840新版增量CAD、公差、热、重量和BOM；RFQ保留，不采购。
DEC-57 01七CLI拒绝原因、正控制、原生复验及固定R1-O独立电气验收；06只读，Stage1不自动激活。
DEC-58 中央管理同步及获准任务规划，PROMPT-QA V1.0，自动ZIP及外部SHA256。
## 门禁
继承DEC-01～50、D01～09/D09-W01、38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED，M09 FAIL/T02 OPEN/CMRR/实体DET/电芯/SOA BLOCKED。SNAP-1 BLOCKED，FINAL未生成，NOT FROZEN / NOT FOR FAB，formal_routing_authorized=false。正式PCB338封装/86走线/0孔/815未连/189警告固定1db37ef3，隔离研究不混入正式统计。禁止正式ECO、布线、扩板、冻结、预算豁免、采购付款、制造、生产部署、生产密钥/真实账本、PR合并、INT-03。06只读、INFRA BLOCKED，嘉立创辅助候选不动。原始ZIP不上main。
