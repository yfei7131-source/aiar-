# IC01-R1-O 五窗口任务计划与PROMPT-QA V1.0文本预审
DEC-44～50负责人已批准；固定五窗口及06/03 HEAD已实际回读。00/01/02/04/05并行，各自固定起点、独立写入目录，01/02/04/05只消费固定R1-N，不等待00 R1-O，不提前验收新候选。03暂停、06固定只读、INFRA BLOCKED。
文本评分：冻结规范称20项，但实际评分表列19行（4+3+4+4+4），本轮按原100分权重逐项评估，不改规范、不补造指标。各窗口及联合 A 8/8,6/6,6/6,4/5=24/25（历史判据仍须前置确认）；B 5/5,5/5,5/5=15/15；C 5/5,5/5,5/5,5/5=20/20；D 5/5,5/5,5/5,4/5=19/20（最终交付哈希待执行）；E 5/5,5/5,2/5,5/5=17/20（工具、实物/厂家保证待核查）。各95/100文本预审；联合95/100，独立依赖与权限核查而非平均。PQ01～06、08～09、11～15文本范围满足；PQ07/10 UNVERIFIED（本地实际工具、权限及技术判据未实查）。无已知文本P0/P1或否决项；仅PREFLIGHT_REQUIRED，非全面APPROVED。原始未优化稿未独立形成，故不伪造优化前分数。已消除动态HEAD、循环等待、QA越权写源码、正式固件修改、未运行当通过、重复基础研究、RFQ虚报、参数拼接等风险。新目录为本轮中央规划，不表示已存在；实际分支和固定文件已核对，执行前核验全部关键输入。

---
# IC01-R1-O-00｜ZYD-HALO-00-MASTER
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/master-r5-r6-r3；起始HEAD 4fae4ff93d30f750f60f489edc867d873f464d8c；唯一写入目录 engineering/master_r5_r6_r3/ic01_r1o_closure/。
固定公共输入：
https://github.com/yfei7131-source/aiar-/blob/26654c3e9e6d29b81b1ca26763f9022ecdbdc8a9/research/INT-02/CR01-R5-R6-R3/IC01-R1-N/CENTRAL_REVIEW.md （Blob 71d33c49d749fb276d48ed973115a4491e841b3f）
https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
https://github.com/yfei7131-source/aiar-/tree/4fae4ff93d30f750f60f489edc867d873f464d8c/engineering/master_r5_r6_r3/ic01_r1n_closure
MASTER SIGNOFF Blob 0e515d200f8d564e4f88502b865de7e1b6419b6a；N04 Blob 97509d209dce9dd293a01cbcb41545bfd4d24b56。
前置：git fetch origin --prune；核对自身HEAD、固定Commit/Blob、独立工作树、工具版本及权限；仅授权目录可写，其他输入只读，禁止动态HEAD替换/自动rebase/覆盖。输入或权限冲突则对应BLOCKED；不等待其他R1-O窗口。
继承D01～09/D09-W01、DEC-01～50、38门禁6/29/1/1/1。四电池及产品接口不变；≤50g/<40g优化、光学6～8g、A0现金≤3000元目标2000元；01005下限、禁008004、普通通孔优先、POFV另批、无提前HDI；KiCad9.0.9主平台。D08-B未批、M09 FAIL、T02 OPEN、CMRR/DET/SOA BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/冻结/采购付款/制造/生产部署/生产密钥及真实账本/合并PR/INT-03/豁免；不改变main。模型、窗口自测、中央独立验收及实物严格分列。
交付仅新增研究/测试/必要固定输入索引及哈希、真实命令/退出码/原始输出、逐缺陷/工况矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、实际远端HEAD及关键Blob；清单排除自引用。仅推送自身分支授权目录，不能推送则据实记录。使用本地实际交付目录，自动ZIP后计算外部同名.zip.sha256（不放入自身），失败/NOT_RUN/BLOCKED全部保留。
额外输入：https://github.com/yfei7131-source/aiar-/tree/aa49b3759d5e4f5985be80006675805235f751ff/engineering/qa/ic01_r1n（QA SIGNOFF Blob 441c0e33b948a9e46c23df74a1601604c2496752）；https://github.com/yfei7131-source/aiar-/blob/3a33999549dc636de5f0bb83446d18856c6ac020/engineering/me/ic01_r1l/SIGNOFF.json；https://github.com/yfei7131-source/aiar-/blob/91e7002316ba14df88d6ef40b8f2a89a1e5cabc6/sourcing/ic01_r1l/SIGNOFF.json。
唯一目标（DEC-46）：使隔离双候选的安全及实现代价可审计，最小整改TPD-01/HW-05、HW-04、R1N-GPT-HW-01和器件密度，不重复已接收的520ms基础研究。
O01：先复现固定N02-C1 80ns、50mV/us 14.9661mA反例；以同一真实器件/参数版本解决四支路TB6绝对反向峰值<10mA。保持40/100/250mA、10/47uF、静态/阶跃、0/27/60°C及历史容差，24/50mV/us，40/80/150/250/400/600ns延迟压力；列10/20mV低过驱等实际适用厂家保证条件。典型值不得充当max；无保证或需台架则BLOCKED。不得把40ns通过拼接80ns联合结果。
O02：U40 POR/VPOR保证值专项，提供厂家原文版本、页码、适用温度/供电/电容及min/max；保留D1～D7、DF1～DF9、正常3.8V全容差、CMRR、USB/调试异步反灌、低于VPOR边界及10us至50ms/DC慢跌落受影响回归，不放宽危险释放判据、不冻结35ms FW接口。找不到保证则保留BLOCKED。
O03：同一版本真实联合网表计量每个电池端、外部/理想参考源、全部负载、稳压/防倒灌/监控/电阻及动态损耗、全部电容电感储能变化；积分能量、符号、时间窗、单位、独立残差及收敛误差，不以定义差值作独立闭合。38.1mA和264uF不变。A100/B80按实际单电池>=500ms及稳态或失效验证，仅对变更影响回归，保留120/180及M09失败；5us全驻留历史证据保留，必要时2us或更细作收敛诊断，非新增正式门禁。
O04：仅隔离拓扑/器件数量优化，比较A/B同版安全、静耗、封装数量、引脚、Z高、热、重量和成本影响；原A+41/B+37为比较点。输出完整净增删改表及候选版本绑定，不宣称04/05已验新版本。未满足任一硬门禁保留真实失败，不选最终路线。
交付 ZYD_HALO_IC01_R1_O_00_MASTER.zip 及外部同名.zip.sha256。

---
# IC01-R1-O-01｜ZYD-HALO-01-QA
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/qa-02；起始HEAD aa49b3759d5e4f5985be80006675805235f751ff；唯一写入目录 engineering/qa/ic01_r1o/。
固定公共输入：
https://github.com/yfei7131-source/aiar-/blob/26654c3e9e6d29b81b1ca26763f9022ecdbdc8a9/research/INT-02/CR01-R5-R6-R3/IC01-R1-N/CENTRAL_REVIEW.md （Blob 71d33c49d749fb276d48ed973115a4491e841b3f）
https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
https://github.com/yfei7131-source/aiar-/tree/4fae4ff93d30f750f60f489edc867d873f464d8c/engineering/master_r5_r6_r3/ic01_r1n_closure
MASTER SIGNOFF Blob 0e515d200f8d564e4f88502b865de7e1b6419b6a；N04 Blob 97509d209dce9dd293a01cbcb41545bfd4d24b56。
前置：git fetch origin --prune；核对自身HEAD、固定Commit/Blob、独立工作树、工具版本及权限；仅授权目录可写，其他输入只读，禁止动态HEAD替换/自动rebase/覆盖。输入或权限冲突则对应BLOCKED；不等待其他R1-O窗口。
继承D01～09/D09-W01、DEC-01～50、38门禁6/29/1/1/1。四电池及产品接口不变；≤50g/<40g优化、光学6～8g、A0现金≤3000元目标2000元；01005下限、禁008004、普通通孔优先、POFV另批、无提前HDI；KiCad9.0.9主平台。D08-B未批、M09 FAIL、T02 OPEN、CMRR/DET/SOA BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/冻结/采购付款/制造/生产部署/生产密钥及真实账本/合并PR/INT-03/豁免；不改变main。模型、窗口自测、中央独立验收及实物严格分列。
交付仅新增研究/测试/必要固定输入索引及哈希、真实命令/退出码/原始输出、逐缺陷/工况矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、实际远端HEAD及关键Blob；清单排除自引用。仅推送自身分支授权目录，不能推送则据实记录。使用本地实际交付目录，自动ZIP后计算外部同名.zip.sha256（不放入自身），失败/NOT_RUN/BLOCKED全部保留。
额外输入：https://github.com/yfei7131-source/aiar-/tree/aa49b3759d5e4f5985be80006675805235f751ff/engineering/qa/ic01_r1n（SIGNOFF Blob 441c0e33b948a9e46c23df74a1601604c2496752）；https://github.com/yfei7131-source/aiar-/tree/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03（SIGNOFF Blob 1a3aed3c74c74a0af0d2c6c454a4946035298ca1）。
唯一目标（DEC-47）：固定R1-N电源独立验收及QA验证入口缺陷闭环，分开裁定；不修改00/06、不验未生成R1-O。
OQ1：独立原生ngspice复核R1-N A100/B80、520ms实际驻留、5us完整覆盖、38.1mA/264uF、联合能量账本所有电源/储能项、80ns与40ns参数差异、四支路TB6<10mA及24/50mV/us低过驱压力、U40保证与慢跌落/POR/VPOR/CMRR受影响工况。独立数值复算并保留历史失败；检查后续清单的2us建议与5us批准证据边界，必要时收敛复验，不擅增正式门禁；无原生工具标NOT_RUN。
OQ2：只在新QA目录复制并修复offline_v327_verify_kit验证入口：必需项显式PASS才可整体通过；FAIL/NOT_RUN/缺pcbnew/指纹不符/缺结果均不能rc0+all_checks_passed=true。输出明确PASS/PARTIAL/FAIL/BLOCKED及退出码合同，添加缺依赖、缺字段、错指纹、真实通过、实际失败反例；不改v3.2.7运行时代码、10模块哈希和bundle。EDGE-01在故障后、恢复前立即取目标及账本哈希，分别记录恢复后、合法事务后的哈希；EDGE-02字段差异保持记录。
OQ3：提供中央可复跑只读固定源码、依赖版本/哈希、夹具及命令；独立跑未补齐的七CLI拒绝消费/关键PROOF路径，在可用原生KiCad9.0.9 POSIX/WSL2及Windows NTFS分列，不用mock冒充。原始36/38与QA副本38/38分列；物理断电NOT_RUN，Stage2～7/Windows生产BLOCKED。仅提出Stage1准入建议，禁止自行激活。输出电源矩阵、QA入口回归矩阵和Stage1剩余证据，不重复已验收底层测试（仅受影响回归）。
交付 ZYD_HALO_IC01_R1_O_01_QA.zip 及外部同名.zip.sha256。

---
# IC01-R1-O-02｜ZYD-HALO-02-FW
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/fw-02；起始HEAD 0ca5e6a92f374685f47fc159b5b1de563b187904；唯一写入目录 firmware/docs/ic01_r1o/。
固定公共输入：
https://github.com/yfei7131-source/aiar-/blob/26654c3e9e6d29b81b1ca26763f9022ecdbdc8a9/research/INT-02/CR01-R5-R6-R3/IC01-R1-N/CENTRAL_REVIEW.md （Blob 71d33c49d749fb276d48ed973115a4491e841b3f）
https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
https://github.com/yfei7131-source/aiar-/tree/4fae4ff93d30f750f60f489edc867d873f464d8c/engineering/master_r5_r6_r3/ic01_r1n_closure
MASTER SIGNOFF Blob 0e515d200f8d564e4f88502b865de7e1b6419b6a；N04 Blob 97509d209dce9dd293a01cbcb41545bfd4d24b56。
前置：git fetch origin --prune；核对自身HEAD、固定Commit/Blob、独立工作树、工具版本及权限；仅授权目录可写，其他输入只读，禁止动态HEAD替换/自动rebase/覆盖。输入或权限冲突则对应BLOCKED；不等待其他R1-O窗口。
继承D01～09/D09-W01、DEC-01～50、38门禁6/29/1/1/1。四电池及产品接口不变；≤50g/<40g优化、光学6～8g、A0现金≤3000元目标2000元；01005下限、禁008004、普通通孔优先、POFV另批、无提前HDI；KiCad9.0.9主平台。D08-B未批、M09 FAIL、T02 OPEN、CMRR/DET/SOA BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/冻结/采购付款/制造/生产部署/生产密钥及真实账本/合并PR/INT-03/豁免；不改变main。模型、窗口自测、中央独立验收及实物严格分列。
交付仅新增研究/测试/必要固定输入索引及哈希、真实命令/退出码/原始输出、逐缺陷/工况矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、实际远端HEAD及关键Blob；清单排除自引用。仅推送自身分支授权目录，不能推送则据实记录。使用本地实际交付目录，自动ZIP后计算外部同名.zip.sha256（不放入自身），失败/NOT_RUN/BLOCKED全部保留。
额外输入：https://github.com/yfei7131-source/aiar-/tree/0ca5e6a92f374685f47fc159b5b1de563b187904/firmware；FW02_SHA256_MANIFEST.json 位于 firmware/evidence/，Blob 3cc6da44839e2ab8ec55ffbba1818849e0e53856。固定MASTER N04。
唯一目标（DEC-49）：只读评估Route B 80mW最低功能预算57mW(3V3)/20mW(1V8)/3mW(idle)的实际可实现性；不修改正式固件/接口。
OF1：沿固定FW实现和硬件负载映射核查实际用电设备、时钟、采样、无线、音频/摄像头/存储等状态；分列常态、峰值、突发持续时间、占空比、睡眠及切换；各轨电流/功率、idle是否重复计量、调度及测量窗口明确。3mW不能默认当作完整电源静耗；核对N01账本口径，不能直接把电池输入和负载功率相加。
OF2：明确必须保留的安全保护及最低功能、可暂停功能和不可实现的工况；以现有固件及实际可用测量/厂商依据验证，不凭空填写典型值，不用平均值掩盖瞬时超限。区分主机仿真、目标编译、实板测量；无证据标UNKNOWN/BLOCKED，不降低安全机制。
OF3：交付状态/功能/每轨预算及缺口矩阵、建议的受控模式与恢复条件（仅提案）、实际证据及接口差异。35ms解除保护只保留提案，D08-B不冻结，不修改任何正式FW源码、配置或固件镜像。只允许在授权研究目录写报告及独立分析脚本/测试。
交付 ZYD_HALO_IC01_R1_O_02_FW.zip 及外部同名.zip.sha256。

---
# IC01-R1-O-04｜ZYD-HALO-04-ME
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/me-02；起始HEAD 3a33999549dc636de5f0bb83446d18856c6ac020；唯一写入目录 engineering/me/ic01_r1o/。
固定公共输入：
https://github.com/yfei7131-source/aiar-/blob/26654c3e9e6d29b81b1ca26763f9022ecdbdc8a9/research/INT-02/CR01-R5-R6-R3/IC01-R1-N/CENTRAL_REVIEW.md （Blob 71d33c49d749fb276d48ed973115a4491e841b3f）
https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
https://github.com/yfei7131-source/aiar-/tree/4fae4ff93d30f750f60f489edc867d873f464d8c/engineering/master_r5_r6_r3/ic01_r1n_closure
MASTER SIGNOFF Blob 0e515d200f8d564e4f88502b865de7e1b6419b6a；N04 Blob 97509d209dce9dd293a01cbcb41545bfd4d24b56。
前置：git fetch origin --prune；核对自身HEAD、固定Commit/Blob、独立工作树、工具版本及权限；仅授权目录可写，其他输入只读，禁止动态HEAD替换/自动rebase/覆盖。输入或权限冲突则对应BLOCKED；不等待其他R1-O窗口。
继承D01～09/D09-W01、DEC-01～50、38门禁6/29/1/1/1。四电池及产品接口不变；≤50g/<40g优化、光学6～8g、A0现金≤3000元目标2000元；01005下限、禁008004、普通通孔优先、POFV另批、无提前HDI；KiCad9.0.9主平台。D08-B未批、M09 FAIL、T02 OPEN、CMRR/DET/SOA BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/冻结/采购付款/制造/生产部署/生产密钥及真实账本/合并PR/INT-03/豁免；不改变main。模型、窗口自测、中央独立验收及实物严格分列。
交付仅新增研究/测试/必要固定输入索引及哈希、真实命令/退出码/原始输出、逐缺陷/工况矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、实际远端HEAD及关键Blob；清单排除自引用。仅推送自身分支授权目录，不能推送则据实记录。使用本地实际交付目录，自动ZIP后计算外部同名.zip.sha256（不放入自身），失败/NOT_RUN/BLOCKED全部保留。
额外输入：https://github.com/yfei7131-source/aiar-/tree/3a33999549dc636de5f0bb83446d18856c6ac020/engineering/me/ic01_r1l（SIGNOFF Blob c941a1c8140a5497f38c5a6f2c118439583eeaa4）；https://github.com/yfei7131-source/aiar-/tree/1db37ef340f7be0386f54af3e274f8d554732c5b/engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project。
唯一目标（DEC-48）：固定Route A/B新封装空间、装配及热可实现性增量验证。
OM1：逐项核实N04 A+27/+14、B+23/+14的增删改、封装/引脚/实际最大Z高与公差，区分正式338封装与R1-L PCB1 196占位研究，不能混计；对不确定封装用标注包络，不冒充原厂模型。
OM2：在隔离FreeCAD/CAD副本内保持42×7.8、30×7.4、17×7.4mm板框及历史层数/0.8mm标称板厚，基于既有TR90/PACK142与U39前置研究验证新增器件、禁布区、FPC、电池、连接器、装配、返修与最坏公差；保留实际碰撞数量、最小间隙、坐标、原生日志和STEP。空间失败据实记录，不扩板、不正式改PCB、不批准APG切口。
OM3：同版热源功耗及热路径增量、热点及材料/边界不确定性、质量账本；TR90/SLA互斥，A0/AR配置分列，8%裕量一次，光学6/7/8g、≤50g硬门禁/<40g优化。模型非实测；报告U39前置与走线/信号风险，不替00布线。输出A/B空间及热/重量矩阵和最小布局约束，不冻结结构，不验动态R1-O。
交付 ZYD_HALO_IC01_R1_O_04_ME.zip 及外部同名.zip.sha256。

---
# IC01-R1-O-05｜ZYD-HALO-05-SCM
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/scm-02；起始HEAD 91e7002316ba14df88d6ef40b8f2a89a1e5cabc6；唯一写入目录 sourcing/ic01_r1o/。
固定公共输入：
https://github.com/yfei7131-source/aiar-/blob/26654c3e9e6d29b81b1ca26763f9022ecdbdc8a9/research/INT-02/CR01-R5-R6-R3/IC01-R1-N/CENTRAL_REVIEW.md （Blob 71d33c49d749fb276d48ed973115a4491e841b3f）
https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
https://github.com/yfei7131-source/aiar-/tree/4fae4ff93d30f750f60f489edc867d873f464d8c/engineering/master_r5_r6_r3/ic01_r1n_closure
MASTER SIGNOFF Blob 0e515d200f8d564e4f88502b865de7e1b6419b6a；N04 Blob 97509d209dce9dd293a01cbcb41545bfd4d24b56。
前置：git fetch origin --prune；核对自身HEAD、固定Commit/Blob、独立工作树、工具版本及权限；仅授权目录可写，其他输入只读，禁止动态HEAD替换/自动rebase/覆盖。输入或权限冲突则对应BLOCKED；不等待其他R1-O窗口。
继承D01～09/D09-W01、DEC-01～50、38门禁6/29/1/1/1。四电池及产品接口不变；≤50g/<40g优化、光学6～8g、A0现金≤3000元目标2000元；01005下限、禁008004、普通通孔优先、POFV另批、无提前HDI；KiCad9.0.9主平台。D08-B未批、M09 FAIL、T02 OPEN、CMRR/DET/SOA BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/冻结/采购付款/制造/生产部署/生产密钥及真实账本/合并PR/INT-03/豁免；不改变main。模型、窗口自测、中央独立验收及实物严格分列。
交付仅新增研究/测试/必要固定输入索引及哈希、真实命令/退出码/原始输出、逐缺陷/工况矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、实际远端HEAD及关键Blob；清单排除自引用。仅推送自身分支授权目录，不能推送则据实记录。使用本地实际交付目录，自动ZIP后计算外部同名.zip.sha256（不放入自身），失败/NOT_RUN/BLOCKED全部保留。
额外输入：https://github.com/yfei7131-source/aiar-/tree/91e7002316ba14df88d6ef40b8f2a89a1e5cabc6/sourcing/ic01_r1l（SIGNOFF Blob c86c3081531d89f7bdbbf215df04103901a36591）；固定N04。
唯一目标（DEC-48）：固定Route A/B的同版本A0现金成本、器件供应及BOM差异复算，不采购、不冻结。
OS1：基于R1-L 77行BOM，逐行核实A/B N04的MPN、封装、引脚、数量、旧件替代抵扣、新件MOQ/阶梯价、税运及耗材，Lab/AXI分列；修正重复抵扣/互斥方案，保留240元耗材。基线3281.45/3359.15，零换料120.55元候选及3160.90/3238.60分列，不能把未实现RFQ 178元计为实际。
OS2：核实比较器10/20mV低过驱保证上限、U40 POR min/max和备选器件可获得性，仅提供厂家资料及供应证据给00/01，不决定电路。MPN、资料版本/页码、报价来源/时间/币种/库存/MOQ及有效期可追溯；无证据UNKNOWN/BLOCKED，不以典型值或历史库存冒充保证。
OS3：按已有书面RFQ授权推进或如实记录发送/回复/有效报价；无实际通道不虚构，禁止付款、下单、采购、正式换料冻结。A/B同版逐行BOM账本、增量费用、差距及可组合降本候选分列，3000元硬门禁、2000目标不变，CD-ECO-02仅候选、03禁止，不叠加未经兼容验证方案。
交付 ZYD_HALO_IC01_R1_O_05_SCM.zip 及外部同名.zip.sha256。