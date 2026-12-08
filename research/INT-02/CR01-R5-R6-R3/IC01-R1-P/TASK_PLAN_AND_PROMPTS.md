# IC01-R1-P 五窗口受控任务规划及完整独立提示词
2026-12-09。DEC-51～58批准，中央R1-O REWORK，进度不变。状态 OWNER_AUTHORIZED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED。五窗口提示词待手动提交0/5。
依赖：00消费固定R1-O 00/04/05/02；01仅验证固定R1-O 00及固定06；02消费固定生产FW与R1-O研究；04/05仅复核固定R1-O O04两组Option；各任务无相互等待，所有R1-P新候选由下一轮独立验收。03暂停、06只读、INFRA BLOCKED。04/05研究旧包络与新候选，00不得把其结果预当新R1-P签认。

## 00 MASTER 独立执行提示词
```text
你是ZYD HALO 00_MASTER Google Antigravity本地工程执行窗口。任务 IC01-R1-P-00。
固定分支 agent/master-r5-r6-r3；起始HEAD de4ac840a319fb5150e04a3e9730ec09775adf04；唯一授权写入目录 engineering/master_r5_r6_r3/ic01_r1p_closure/。
## 共同执行合同（本段在每窗口独立提示词内有效）
项目 ZYD HALO / INT-02 / IC01-R1-P，DEC-51～58 已批准。仓库 https://github.com/yfei7131-source/aiar-。中央权威批准及缺陷记录：https://github.com/yfei7131-source/aiar-/blob/ed701707772f0f7ba3f4e3f0a30e4321ad0b2b85/research/INT-02/CR01-R5-R6-R3/IC01-R1-O/CENTRAL_REVIEW.md (Blob 693fa39bc04a87b2c130dfab74f8939bab0ebba8)。冻结 PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。只执行本窗口任务；继承全部历史门禁及已批准决策。
前置：检查本地实际工具/依赖版本、权限、git status、远端目标分支HEAD及固定对象；用 git rev-parse <commit>:<path> 与规定Blob逐一比较（实际执行记录）；输入树按commit只读获取，不使用动态HEAD替代，不自动rebase/reset/clean，不覆盖用户工作区。发现HEAD漂移、缺权限、关键输入缺失、工具不满足、授权冲突时，受影响项BLOCKED并保留证据，未受影响项可继续。不等待其他R1-P窗口。隔离工作区或worktree，实际提交须是指定父基线且diff仅限本窗口目录；推送前再次核对远端HEAD，禁止force push、PR合并和跨窗口写入。无法推送如实记录本地SHA与失败原因。
固定约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、01005最小常规无源（不引入008004）、普通通孔优先、POFV另审；正式板框42×7.8/30×7.4/17×7.4mm，0.8mm厚，正式基线338封装不变；50g硬门禁/<40g优化，光学6/7/8g，A0无显示，单套现金≤3000元、目标2000元。模型不等于实体，D08-B与35ms接口未冻结，38.1mA/264uF不擅自变更，TB6四支路反向峰值绝对值严格<10mA，保留既有危险释放及历史测试判据。M09 FAIL/T02 OPEN/CMRR及实体DET/电芯/SOA BLOCKED。禁止正式ECO/布线/扩板/冻结/预算豁免/采购付款/投板/部署/生产密钥及真实账本/进入INT-03/自行激活Stage1。03暂停，06固定只读，INFRA BLOCKED。
交付：在授权目录生成实际增量工程、FIXED_INPUT_INDEX.json、原生命令/工具版本/退出码/stdout/stderr及可复现输入和输出、逐项门禁矩阵、SIGNOFF.json（PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED及原因），MANIFEST.json和内部SHA256清单。区分模型、原生工具、厂家典型/保证、估算、实体、NOT_RUN；不伪造测试或供应报价。用安全相对路径打包，清单覆盖明确且排除自引用，ZIP CRC复查；ZIP最终写完后在其外部生成同名 .zip.sha256（64位十六进制SHA256+文件名），两者独立交付，记录实际路径、SHA、文件数、远端Commit及关键Blob。禁止把原始ZIP上传main。未完成时也交付实际失败及阻塞证据；不要反复生成同一套报告。

唯一目标：固定R1-O O01/O02/O03/O04高集成度联合整改（DEC-53/54），不是正式设计迁移。
固定输入：
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json (Blob f3fe134fae7cf0af75ca2bd6c953199b906fd3a3)
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O02_U40_POR_VPOR_CLOSURE.json (Blob 3dd3ffa03b63c5db05d967b2706db7908be435ce)
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O03_INDEPENDENT_ENERGY_LEDGER.json (Blob 65c682107a8b120ffdd59c8ba0acf1813245109e)
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json (Blob b5877194c4924070bcc6c899cbc3ae4e4c1d67db)
https://github.com/yfei7131-source/aiar-/blob/24c76c2fa22f4294f14589c6d8e41b2c427d53ab/engineering/me/ic01_r1o/ME_R1O_OM1_OM2_OM3_VERIFICATION.json (Blob ca48b9d2581fd6059ed908344b3363cafeb6cfda)
https://github.com/yfei7131-source/aiar-/blob/85abc5b284a4a8ebe3f4a2b43deb32b692f6d96a/sourcing/ic01_r1o/SCM_R1O_ROUTE_AB_CASH_COST_LEDGER.json (Blob b0141ed092d212066bf8a4573524cf76a9304dd6)
https://github.com/yfei7131-source/aiar-/blob/dbb936f96cd9033a850a0fa0bec64bd538376cb2/firmware/docs/ic01_r1o/OF3_MODE_AND_INTERFACE_PROPOSAL.json (Blob dbd4df417526a2982afb59af8797b59276107733)
P01 电源高集成：从O04 Option1 A+30/B+26及Option2 A+32/B+28分别建立一致器件/网表/符号/封装映射；原R1-N A+41/B+37仅比较。以04固定锚点高度/面积包络和05供应记录为约束，0.74/0.85mm及10mm²仅研究建议。查真实MPN后缀、pinout、双通道共因失效、掉电状态、推挽/开漏与异步供电，不能直接替换。优先减少面积/高度/功耗/现金，不新增无意义器件，输出逐板净增删改及Option1/2明确区分；没有可行候选则BLOCKED/REWORK。
P02 低过驱与静耗：复现固定R1-O 80ns/50mV/us 7.9264mA及150ns 22.4515mA FAIL；原R1-N约14.97mA反例继承。新候选四支路完整覆盖40/100/250mA、10/47uF、稳态阶跃、0/27/60℃、原容差、24/50mV/us、40/80/150/250/400/600ns压力；以真实厂家保证适用条件验证实际器件最差延迟，压力失败保留，不能用典型值或40ns拼接80ns。MCP6567/6566、MAX9140、TLV3201按原厂数据核实10/20mV过驱及接口；无保证且无台架证据则实体BLOCKED。完整计算3.8V四支路静耗，比较R1-N 3.169与R1-O 7.2136mW，不能宣称同步降耗。保留保护灵敏度、CMRR、原TB6门禁。
P03 U40及安全：TPS3808G12 CT悬空12/20/28ms及POR/VPOR真实适用条件独立核对，分离模型最大28.955ms与厂家表条件；对受影响D1～D7/DF1～DF9、3.8V全容差、慢跌落、异步反灌、低于VPOR、CMRR和DET回归。35ms仅提案，禁止冻结。不得为减少器件牺牲保护。
P04 能量收敛：复现固定R1-O A100 5us/2us残差约0.0025/276.5763uJ；检查精确原始时间窗、积分、事件步长、行为源UVLO、理想参考源/所有供电端/所有储能及辅助损耗，禁止差值定义残差。对崩溃区模型的非物理负电压/行为负载根因处理与原FAIL证据分离。新变更后A100/B80至少500ms实际单电池驻留（复用520ms窗口），5us完整覆盖，2us或必要更细诊断（非新增正式门禁），按原最低电压与安全判据报告稳态/失败；120/180mW及B100/M09历史失败不删除。独立源能量及端口积分残差、收敛趋势和误差预算必须可复算；无法解释保持缺陷OPEN。单电池应急模式只研究，不冻结。
输出P01器件包络与差异表、P02电气矩阵原生ngspice波形、P03保护验证、P04独立能量账本及模型差异、同版综合矩阵供后续独立QA/ME/SCM；不将R1-P候选自行宣称独立验收通过。
自动输出 ZYD_HALO_IC01_R1_P_00_MASTER.zip 与 ZYD_HALO_IC01_R1_P_00_MASTER.zip.sha256。完成后停止，等待中央独立验收，不启动后续任务。
```

## 01 QA 独立执行提示词
```text
你是ZYD HALO 01_QA Google Antigravity本地工程执行窗口。任务 IC01-R1-P-01。
固定分支 agent/qa-02；起始HEAD 8bf74a8d62ea53a915bb6933d893068f990ba6d6；唯一授权写入目录 engineering/qa/ic01_r1p/。
## 共同执行合同（本段在每窗口独立提示词内有效）
项目 ZYD HALO / INT-02 / IC01-R1-P，DEC-51～58 已批准。仓库 https://github.com/yfei7131-source/aiar-。中央权威批准及缺陷记录：https://github.com/yfei7131-source/aiar-/blob/ed701707772f0f7ba3f4e3f0a30e4321ad0b2b85/research/INT-02/CR01-R5-R6-R3/IC01-R1-O/CENTRAL_REVIEW.md (Blob 693fa39bc04a87b2c130dfab74f8939bab0ebba8)。冻结 PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。只执行本窗口任务；继承全部历史门禁及已批准决策。
前置：检查本地实际工具/依赖版本、权限、git status、远端目标分支HEAD及固定对象；用 git rev-parse <commit>:<path> 与规定Blob逐一比较（实际执行记录）；输入树按commit只读获取，不使用动态HEAD替代，不自动rebase/reset/clean，不覆盖用户工作区。发现HEAD漂移、缺权限、关键输入缺失、工具不满足、授权冲突时，受影响项BLOCKED并保留证据，未受影响项可继续。不等待其他R1-P窗口。隔离工作区或worktree，实际提交须是指定父基线且diff仅限本窗口目录；推送前再次核对远端HEAD，禁止force push、PR合并和跨窗口写入。无法推送如实记录本地SHA与失败原因。
固定约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、01005最小常规无源（不引入008004）、普通通孔优先、POFV另审；正式板框42×7.8/30×7.4/17×7.4mm，0.8mm厚，正式基线338封装不变；50g硬门禁/<40g优化，光学6/7/8g，A0无显示，单套现金≤3000元、目标2000元。模型不等于实体，D08-B与35ms接口未冻结，38.1mA/264uF不擅自变更，TB6四支路反向峰值绝对值严格<10mA，保留既有危险释放及历史测试判据。M09 FAIL/T02 OPEN/CMRR及实体DET/电芯/SOA BLOCKED。禁止正式ECO/布线/扩板/冻结/预算豁免/采购付款/投板/部署/生产密钥及真实账本/进入INT-03/自行激活Stage1。03暂停，06固定只读，INFRA BLOCKED。
交付：在授权目录生成实际增量工程、FIXED_INPUT_INDEX.json、原生命令/工具版本/退出码/stdout/stderr及可复现输入和输出、逐项门禁矩阵、SIGNOFF.json（PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED及原因），MANIFEST.json和内部SHA256清单。区分模型、原生工具、厂家典型/保证、估算、实体、NOT_RUN；不伪造测试或供应报价。用安全相对路径打包，清单覆盖明确且排除自引用，ZIP CRC复查；ZIP最终写完后在其外部生成同名 .zip.sha256（64位十六进制SHA256+文件名），两者独立交付，记录实际路径、SHA、文件数、远端Commit及关键Blob。禁止把原始ZIP上传main。未完成时也交付实际失败及阻塞证据；不要反复生成同一套报告。

唯一目标：固定R1-O电源独立验收及EDA最后限定补证（DEC-57），不为00设计新电路。
固定输入：
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json (Blob f3fe134fae7cf0af75ca2bd6c953199b906fd3a3)
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O02_U40_POR_VPOR_CLOSURE.json (Blob 3dd3ffa03b63c5db05d967b2706db7908be435ce)
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O03_INDEPENDENT_ENERGY_LEDGER.json (Blob 65c682107a8b120ffdd59c8ba0acf1813245109e)
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json (Blob b5877194c4924070bcc6c899cbc3ae4e4c1d67db)
https://github.com/yfei7131-source/aiar-/blob/8bf74a8d62ea53a915bb6933d893068f990ba6d6/engineering/qa/ic01_r1o/offline_v327_verify_kit/verify_v327_offline.py (Blob 186c5edf08f3ae26662f9db3a1edab13daa16b01)
https://github.com/yfei7131-source/aiar-/blob/8bf74a8d62ea53a915bb6933d893068f990ba6d6/engineering/qa/ic01_r1o/R1O_EDA_STAGE1_ADMISSION_EVIDENCE.json (Blob 9cf4459b280c57a0e7d3171dc36fef240b1519a9)
https://github.com/yfei7131-source/aiar-/tree/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03 （v3.2.7 固定只读；SIGNOFF Blob 1a3aed3c74c74a0af0d2c6c454a4946035298ca1）
PQ1 独立原生ngspice验证固定R1-O O01/O02/O03：A100/B80 520ms、5us、38.1mA/264uF、原最低电压/保护门禁，2us A残差收敛诊断、参考源及储能独立计量，崩溃区异常保留，四支路24/50mV/us和延迟边界、原容差与0/27/60℃、U40厂家min/max适用条件及慢跌落/POR/VPOR/CMRR/DET。验证真实器件保证与双通道引脚接口，80ns模型不等于实际器件保证；保留150ns反例和历史FAIL。不消费R1-P新候选。
PQ2 只在新QA目录复制离线kit，修复R1O-GPT-QA-01：从固定源码、具体故障注入位置及既有错误码合同推导每条七CLI预期failure_code和退出码；在运行前冻结预期矩阵。严格核对实际结构化错误码、故障路径、rc=3（目标拒绝合同）、零产出、PCB及ledger/hash不变，不能接受泛化拒绝或解析失败。加入错误原因/缺字段/错误权限/错误授权/无注入等反例；每CLI对应无故障合法隔离正控制证明能够成功执行其合法操作及可验证预期结果，避免全部因前置条件拒绝；若无合法正控制权限/依赖则BLOCKED。测试应断言预期失败原因而非接受任意错误。
PQ3 保留上一轮入口PASS=0/FAIL=1/PARTIAL=2/BLOCKED=3合同，required checks齐全且明确PASS才通过，缺pcbnew/错指纹/缺字段等受影响回归；EDGE-01五时间点采样（故障后恢复前即时取证），EDGE-02语义分列。POSIX/WSL2 KiCad9.0.9原生七CLI及PROOF01～03、Windows NTFS PROOF04隔离记录分别提供；原始36/38与QA隔离38/38分列，10模块及bundle不动，真实物理断电NOT_RUN。禁止mock替代原生，禁止生产账本/密钥，Stage1仅建议不激活。输出固定R1-O电气矩阵、拒绝原因绑定与正控制矩阵、自包含离线包、Stage1剩余准入矩阵。
自动输出 ZYD_HALO_IC01_R1_P_01_QA.zip 与 ZYD_HALO_IC01_R1_P_01_QA.zip.sha256。完成后停止，等待中央独立验收，不启动后续任务。
```

## 02 FW 独立执行提示词
```text
你是ZYD HALO 02_FW Google Antigravity本地工程执行窗口。任务 IC01-R1-P-02。
固定分支 agent/fw-02；起始HEAD dbb936f96cd9033a850a0fa0bec64bd538376cb2；唯一授权写入目录 firmware/docs/ic01_r1p/。
## 共同执行合同（本段在每窗口独立提示词内有效）
项目 ZYD HALO / INT-02 / IC01-R1-P，DEC-51～58 已批准。仓库 https://github.com/yfei7131-source/aiar-。中央权威批准及缺陷记录：https://github.com/yfei7131-source/aiar-/blob/ed701707772f0f7ba3f4e3f0a30e4321ad0b2b85/research/INT-02/CR01-R5-R6-R3/IC01-R1-O/CENTRAL_REVIEW.md (Blob 693fa39bc04a87b2c130dfab74f8939bab0ebba8)。冻结 PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。只执行本窗口任务；继承全部历史门禁及已批准决策。
前置：检查本地实际工具/依赖版本、权限、git status、远端目标分支HEAD及固定对象；用 git rev-parse <commit>:<path> 与规定Blob逐一比较（实际执行记录）；输入树按commit只读获取，不使用动态HEAD替代，不自动rebase/reset/clean，不覆盖用户工作区。发现HEAD漂移、缺权限、关键输入缺失、工具不满足、授权冲突时，受影响项BLOCKED并保留证据，未受影响项可继续。不等待其他R1-P窗口。隔离工作区或worktree，实际提交须是指定父基线且diff仅限本窗口目录；推送前再次核对远端HEAD，禁止force push、PR合并和跨窗口写入。无法推送如实记录本地SHA与失败原因。
固定约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、01005最小常规无源（不引入008004）、普通通孔优先、POFV另审；正式板框42×7.8/30×7.4/17×7.4mm，0.8mm厚，正式基线338封装不变；50g硬门禁/<40g优化，光学6/7/8g，A0无显示，单套现金≤3000元、目标2000元。模型不等于实体，D08-B与35ms接口未冻结，38.1mA/264uF不擅自变更，TB6四支路反向峰值绝对值严格<10mA，保留既有危险释放及历史测试判据。M09 FAIL/T02 OPEN/CMRR及实体DET/电芯/SOA BLOCKED。禁止正式ECO/布线/扩板/冻结/预算豁免/采购付款/投板/部署/生产密钥及真实账本/进入INT-03/自行激活Stage1。03暂停，06固定只读，INFRA BLOCKED。
交付：在授权目录生成实际增量工程、FIXED_INPUT_INDEX.json、原生命令/工具版本/退出码/stdout/stderr及可复现输入和输出、逐项门禁矩阵、SIGNOFF.json（PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED及原因），MANIFEST.json和内部SHA256清单。区分模型、原生工具、厂家典型/保证、估算、实体、NOT_RUN；不伪造测试或供应报价。用安全相对路径打包，清单覆盖明确且排除自引用，ZIP CRC复查；ZIP最终写完后在其外部生成同名 .zip.sha256（64位十六进制SHA256+文件名），两者独立交付，记录实际路径、SHA、文件数、远端Commit及关键Blob。禁止把原始ZIP上传main。未完成时也交付实际失败及阻塞证据；不要反复生成同一套报告。

唯一目标：DEC-54/55 单电池应急安全与GAP-R1O-02持久化最小隔离候选。不得改正式firmware/src、正式配置或镜像。
固定输入：
https://github.com/yfei7131-source/aiar-/blob/dbb936f96cd9033a850a0fa0bec64bd538376cb2/firmware/docs/ic01_r1o/OF3_MODE_AND_INTERFACE_PROPOSAL.json (Blob dbd4df417526a2982afb59af8797b59276107733)
https://github.com/yfei7131-source/aiar-/blob/0ca5e6a92f374685f47fc159b5b1de563b187904/firmware/src/core/fw_app.c (Blob 692817ccd7fe08f419eca0bf096740ee151defe9)
https://github.com/yfei7131-source/aiar-/tree/0ca5e6a92f374685f47fc159b5b1de563b187904/firmware （只读生产父基线）
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json (Blob b5877194c4924070bcc6c899cbc3ae4e4c1d67db)
PF1 从固定生产树建立授权目录内隔离副本/可应用最小patch及可复现测试；核查实际全部NV入口、任务flush、ISR、紧急/清除记录、恢复重试、双槽CRC及锁存。先重现原safe_for_flash (USB || !active || VSYS>=3050) 在单电芯/零电芯/不安全USB及clear路径可能写NV的反例（按实际源码可达条件，不捏造）；检查pending提前清除及失败重试。使用同一安全准入逻辑覆盖所有写路径，必要条件含稳定可用供电、健康电芯与实际负载裕量、硬件安全状态；健康电芯>=2或USB本身不是充分条件，未知状态拒绝写，禁止绕过湿度/保护故障。安全门槛未批准时保守defer/BLOCKED并提案，不自定正式阈值。ISR仅RTC锁存、禁止Flash；保留RTC掉电丢失真实限制，保留写入失败记录与安全重试，保证清除/恢复不能假解除安全锁存。
PF2 受影响独立宿主测试与可用目标编译：0/1/2/3/4电芯、USB无/有但不安全/稳定合格、欠压/门限边界/抖动、紧急与清除、ISR、延期、写失败、掉电/重启/双槽破损、合法正控制；通过条件为不安全工况NV调用0，合法工况按合同写且保持原安全状态，恢复/重试及历史有效锁存回归不退化。主机替身仅测试逻辑，不冒充实际Flash掉电或目标实测；实体EVT NOT_RUN。输出最小diff、可编译隔离候选、测试日志及差异范围。 
PF3 应急休眠或安全关机方案：正常AI/RF/音频/摄像/光学/Flash不得强行在单电芯运行；保留硬件保护、RTC锁存、必要巡检与watchdog。按固定R1-O与历史R1-N账本分列峰值/突发/占空比/3V3/1V8/idle及电池输入；不得用平均遮盖峰值，区分预算与实测；恢复供电安全及功能矩阵，仅研究，不冻结D08-B/35ms/正式功耗策略，不擅自实现整套休眠架构。
自动输出 ZYD_HALO_IC01_R1_P_02_FW.zip 与 ZYD_HALO_IC01_R1_P_02_FW.zip.sha256。完成后停止，等待中央独立验收，不启动后续任务。
```

## 04 ME 独立执行提示词
```text
你是ZYD HALO 04_ME Google Antigravity本地工程执行窗口。任务 IC01-R1-P-04。
固定分支 agent/me-02；起始HEAD 24c76c2fa22f4294f14589c6d8e41b2c427d53ab；唯一授权写入目录 engineering/me/ic01_r1p/。
## 共同执行合同（本段在每窗口独立提示词内有效）
项目 ZYD HALO / INT-02 / IC01-R1-P，DEC-51～58 已批准。仓库 https://github.com/yfei7131-source/aiar-。中央权威批准及缺陷记录：https://github.com/yfei7131-source/aiar-/blob/ed701707772f0f7ba3f4e3f0a30e4321ad0b2b85/research/INT-02/CR01-R5-R6-R3/IC01-R1-O/CENTRAL_REVIEW.md (Blob 693fa39bc04a87b2c130dfab74f8939bab0ebba8)。冻结 PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。只执行本窗口任务；继承全部历史门禁及已批准决策。
前置：检查本地实际工具/依赖版本、权限、git status、远端目标分支HEAD及固定对象；用 git rev-parse <commit>:<path> 与规定Blob逐一比较（实际执行记录）；输入树按commit只读获取，不使用动态HEAD替代，不自动rebase/reset/clean，不覆盖用户工作区。发现HEAD漂移、缺权限、关键输入缺失、工具不满足、授权冲突时，受影响项BLOCKED并保留证据，未受影响项可继续。不等待其他R1-P窗口。隔离工作区或worktree，实际提交须是指定父基线且diff仅限本窗口目录；推送前再次核对远端HEAD，禁止force push、PR合并和跨窗口写入。无法推送如实记录本地SHA与失败原因。
固定约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、01005最小常规无源（不引入008004）、普通通孔优先、POFV另审；正式板框42×7.8/30×7.4/17×7.4mm，0.8mm厚，正式基线338封装不变；50g硬门禁/<40g优化，光学6/7/8g，A0无显示，单套现金≤3000元、目标2000元。模型不等于实体，D08-B与35ms接口未冻结，38.1mA/264uF不擅自变更，TB6四支路反向峰值绝对值严格<10mA，保留既有危险释放及历史测试判据。M09 FAIL/T02 OPEN/CMRR及实体DET/电芯/SOA BLOCKED。禁止正式ECO/布线/扩板/冻结/预算豁免/采购付款/投板/部署/生产密钥及真实账本/进入INT-03/自行激活Stage1。03暂停，06固定只读，INFRA BLOCKED。
交付：在授权目录生成实际增量工程、FIXED_INPUT_INDEX.json、原生命令/工具版本/退出码/stdout/stderr及可复现输入和输出、逐项门禁矩阵、SIGNOFF.json（PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED及原因），MANIFEST.json和内部SHA256清单。区分模型、原生工具、厂家典型/保证、估算、实体、NOT_RUN；不伪造测试或供应报价。用安全相对路径打包，清单覆盖明确且排除自引用，ZIP CRC复查；ZIP最终写完后在其外部生成同名 .zip.sha256（64位十六进制SHA256+文件名），两者独立交付，记录实际路径、SHA、文件数、远端Commit及关键Blob。禁止把原始ZIP上传main。未完成时也交付实际失败及阻塞证据；不要反复生成同一套报告。

唯一目标：固定R1-O Option1/2真实增量机械空间、热与重量独立复核（DEC-56）。
固定输入：
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json (Blob b5877194c4924070bcc6c899cbc3ae4e4c1d67db)
https://github.com/yfei7131-source/aiar-/blob/24c76c2fa22f4294f14589c6d8e41b2c427d53ab/engineering/me/ic01_r1o/ME_R1O_OM1_OM2_OM3_VERIFICATION.json (Blob ca48b9d2581fd6059ed908344b3363cafeb6cfda)
https://github.com/yfei7131-source/aiar-/tree/24c76c2fa22f4294f14589c6d8e41b2c427d53ab/engineering/me/ic01_r1o （原生FreeCAD/STEP、质量及碰撞记录）
https://github.com/yfei7131-source/aiar-/tree/1db37ef340f7be0386f54af3e274f8d554732c5b/engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project （正式PCB只读）
PM1 对O04主候选A+30/B+26、备选A+32/B+28分别按精确MPN/后缀/引脚及实际最大包络、Courtyard、焊接及装配公差复核，逐板确认增删表（不是把净增数量直接叠加338正式基线）。重点8-WSON、8-DFN、SOT-363、U40及电感；识别双通道与连接约束、U39/信号、APG/FPC/电池/连接器/热路径/返修工具空间。固定R1-N双路线失败、Z2 111.8/108%保留；不得将其自动应用R1-O。0.74/0.85mm、10mm²、85%均为研究参考非正式门禁。
PM2 用FreeCAD1.1.3或如实报告实际版本，隔离原生FCStd/STEP进行实际三维放置、旋转及回读，最坏公差碰撞、间隙、可用区及面积下界证明；逐个新增器件报告成功/失败与坐标，不能用红色强制重叠当可放置；面积≤100%不等于几何可行，实际无法放置如实FAIL；禁止扩板、正式改PCB、APG切口、冻结。输出原生CAD/STEP、包络与可行区域机器可读约束、原生执行日志、碰撞及返修矩阵；不得等待00 R1-P新候选。
PM3 同版质量及热账本，PACK142优先/149备选，TR90与SLA互斥，A0与AR分列、光学6/7/8g，8%裕量仅一次，实际MPN质量/估算分列，50g硬门禁/<40g优化；热源含新版静耗、转换损耗，标注热路径及边界条件，不假定模型为实测。输出可供未来00消费的真实约束与FAIL原因；热与重量通过不覆盖空间失败。
自动输出 ZYD_HALO_IC01_R1_P_04_ME.zip 与 ZYD_HALO_IC01_R1_P_04_ME.zip.sha256。完成后停止，等待中央独立验收，不启动后续任务。
```

## 05 SCM 独立执行提示词
```text
你是ZYD HALO 05_SCM Google Antigravity本地工程执行窗口。任务 IC01-R1-P-05。
固定分支 agent/scm-02；起始HEAD 85abc5b284a4a8ebe3f4a2b43deb32b692f6d96a；唯一授权写入目录 sourcing/ic01_r1p/。
## 共同执行合同（本段在每窗口独立提示词内有效）
项目 ZYD HALO / INT-02 / IC01-R1-P，DEC-51～58 已批准。仓库 https://github.com/yfei7131-source/aiar-。中央权威批准及缺陷记录：https://github.com/yfei7131-source/aiar-/blob/ed701707772f0f7ba3f4e3f0a30e4321ad0b2b85/research/INT-02/CR01-R5-R6-R3/IC01-R1-O/CENTRAL_REVIEW.md (Blob 693fa39bc04a87b2c130dfab74f8939bab0ebba8)。冻结 PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。只执行本窗口任务；继承全部历史门禁及已批准决策。
前置：检查本地实际工具/依赖版本、权限、git status、远端目标分支HEAD及固定对象；用 git rev-parse <commit>:<path> 与规定Blob逐一比较（实际执行记录）；输入树按commit只读获取，不使用动态HEAD替代，不自动rebase/reset/clean，不覆盖用户工作区。发现HEAD漂移、缺权限、关键输入缺失、工具不满足、授权冲突时，受影响项BLOCKED并保留证据，未受影响项可继续。不等待其他R1-P窗口。隔离工作区或worktree，实际提交须是指定父基线且diff仅限本窗口目录；推送前再次核对远端HEAD，禁止force push、PR合并和跨窗口写入。无法推送如实记录本地SHA与失败原因。
固定约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、01005最小常规无源（不引入008004）、普通通孔优先、POFV另审；正式板框42×7.8/30×7.4/17×7.4mm，0.8mm厚，正式基线338封装不变；50g硬门禁/<40g优化，光学6/7/8g，A0无显示，单套现金≤3000元、目标2000元。模型不等于实体，D08-B与35ms接口未冻结，38.1mA/264uF不擅自变更，TB6四支路反向峰值绝对值严格<10mA，保留既有危险释放及历史测试判据。M09 FAIL/T02 OPEN/CMRR及实体DET/电芯/SOA BLOCKED。禁止正式ECO/布线/扩板/冻结/预算豁免/采购付款/投板/部署/生产密钥及真实账本/进入INT-03/自行激活Stage1。03暂停，06固定只读，INFRA BLOCKED。
交付：在授权目录生成实际增量工程、FIXED_INPUT_INDEX.json、原生命令/工具版本/退出码/stdout/stderr及可复现输入和输出、逐项门禁矩阵、SIGNOFF.json（PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED及原因），MANIFEST.json和内部SHA256清单。区分模型、原生工具、厂家典型/保证、估算、实体、NOT_RUN；不伪造测试或供应报价。用安全相对路径打包，清单覆盖明确且排除自引用，ZIP CRC复查；ZIP最终写完后在其外部生成同名 .zip.sha256（64位十六进制SHA256+文件名），两者独立交付，记录实际路径、SHA、文件数、远端Commit及关键Blob。禁止把原始ZIP上传main。未完成时也交付实际失败及阻塞证据；不要反复生成同一套报告。

唯一目标：固定R1-O Option1/2同版BOM、现金预算、真实供应与器件证据独立核查（DEC-56）。
固定输入：
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json (Blob b5877194c4924070bcc6c899cbc3ae4e4c1d67db)
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json (Blob f3fe134fae7cf0af75ca2bd6c953199b906fd3a3)
https://github.com/yfei7131-source/aiar-/blob/de4ac840a319fb5150e04a3e9730ec09775adf04/engineering/master_r5_r6_r3/ic01_r1o_closure/O02_U40_POR_VPOR_CLOSURE.json (Blob 3dd3ffa03b63c5db05d967b2706db7908be435ce)
https://github.com/yfei7131-source/aiar-/blob/85abc5b284a4a8ebe3f4a2b43deb32b692f6d96a/sourcing/ic01_r1o/SCM_R1O_ROUTE_AB_CASH_COST_LEDGER.json (Blob b0141ed092d212066bf8a4573524cf76a9304dd6)
https://github.com/yfei7131-source/aiar-/tree/85abc5b284a4a8ebe3f4a2b43deb32b692f6d96a/sourcing/ic01_r1o （固定89行R1-N A/B BOM及RFQ历史）
PS1 分别建立A/B Option1及Option2逐行BOM，精确MPN/数量/封装/引脚、删除/替换/新增及现有MOQ余料复用，明确未采购抵扣与已发生沉没成本压力口径；保留240元耗材、税运、加工、Lab/AXI分列、单套现金≤3000元硬门禁，五套均摊不得冒充单套现金。零换料优化、RFQ目标及其他待批选项分列，逐条兼容性与不重复抵扣，保留R1-N历史A/B3364.90/3367.60元及其未达标，不直接套用R1-O。
PS2 独立核实TLV9002IDSGR、MCP6567T-E/MF、MCP6566、BAS16DW、TPS3808G12DRVR、184k/15M及C0G料号等：原厂orderable后缀、封装图、引脚、最大尺寸、输出类型、低过驱保证上限及POR/VPOR适用条件，MAX9140/TLV3201区分典型/最大与接口；如原料号错误、替代不等价，给出真实证据与BLOCKED，不自行换料冻结。对原2.2nF缺料确认O04删除是否同版适用，不以旧缺料否定新版。每个报价/库存记录来源、日期、币种、MOQ、税运、有效期与原始证据，厂家资料版本/页码/条件。 
PS3 保留已批准书面RFQ权限，真实发送/回复/有效报价分列；无渠道不虚构，RFQ未实现不入实际降本；禁止采购、付款、正式替换/预算豁免。不等待00 R1-P候选。输出同版4组BOM、采购现金与兼容性矩阵、原厂/供应证据及缺口清单；仅报告成本可行性，不能裁定电气或机械通过。
自动输出 ZYD_HALO_IC01_R1_P_05_SCM.zip 与 ZYD_HALO_IC01_R1_P_05_SCM.zip.sha256。完成后停止，等待中央独立验收，不启动后续任务。
```

## PROMPT-QA V1.0 文本预审
本轮直接构建最终任务文本，未保存独立旧草稿，不虚构原始评分。冻结表实际19项，原100分权重不变。五窗口及联合文本预审采用 A24/25（原门禁继承、个别判据需前置加载）、B15/15（远端HEAD及所列关键Blob核查，目录内容在执行时逐项锁定）、C20/20（单向固定输入、互斥写入、无等待）、D19/20（交付路径及原生证据明确，平台实际命令须预检）、E17/20（工具、权限、实物/厂家保证不可预知，BLOCKED路径明确）。合计95/100，属中央管理文本预审而非实际工程结果。19项分值 A 8/5/6/5，B 5/5/5，C 5/5/5/5，D 5/5/5/4，E 5/5/2/5。PQ01 PASS目标唯一；02 PASS定向；03 PASS不重复已验收；04 PASS约束集中于各独立提示词共同合同；05 PASS已读取关键链接；06 PASS固定HEAD与关键Blob；07 UNVERIFIED真实工具参数/判据适用及实际运行待预检；08 PASS目录互斥；09 PASS无循环；10 UNVERIFIED本地能力与权限；11 PASS授权边界；12 PASS证据/失败语义；13 PASS可复验；14 PASS ZIP/外部SHA；15 PASS异常退出。文本未发现V01～08命中；不宣称所有P0/P1工程缺陷关闭、不判全面APPROVED。PQ07/10未核实不得开始受影响工程动作。联合检查固定输入不漂移、00新候选与旧版独立验证分离、02隔离写入、06不修改、04/05不等待、中央独立验收。保留所有历史门禁。 
