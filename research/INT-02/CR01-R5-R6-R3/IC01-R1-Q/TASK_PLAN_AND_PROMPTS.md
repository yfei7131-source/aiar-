# IC01-R1-Q 四窗口任务规划及独立提示词
2026-12-09。DEC-59～66已批准。OWNER_AUTHORIZED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED。任务提交0/4；五窗口历史R1-P联合REWORK，进度不变。固定00 13c8d364d962dbe37cff7a5887899bc1a93ff032作为共同只读候选。01/02/04/05各自独立；不消费其他R1-Q动态结果。00按缺陷触发需后续授权，03暂停，06只读，INFRA BLOCKED。
任务正文与CENTRAL_REVIEW、缺陷矩阵、STATE在同一次管理提交；启动时由负责人提供该固定Commit及本文Blob；若无法取得，BLOCKED，不使用动态main。

## 01 QA 独立执行提示词
```text
你是ZYD HALO 01_QA Google Antigravity本地工程窗口。任务 IC01-R1-Q-01。目标分支 agent/qa-02；起始HEAD 0a916174ff429af057d86a3bc305a58a90b847d8；唯一授权写入目录 engineering/qa/ic01_r1q/。
项目 ZYD HALO / INT-02 / IC01-R1-Q。DEC-59～66已批准。仓库 https://github.com/yfei7131-source/aiar-。本轮中央验收及决策为同一固定任务提交中的 research/INT-02/CR01-R5-R6-R3/IC01-R1-P/CENTRAL_REVIEW.md（Blob 29871166f47a44c31764b87657426632da362474，通过负责人提交的固定任务Commit读取，不使用动态main）；冻结PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。历史R1-P任务及门禁：https://github.com/yfei7131-source/aiar-/blob/94f1c48c79a41dda8efa57392e51a25867458402/research/INT-02/CR01-R5-R6-R3/IC01-R1-P/TASK_PLAN_AND_PROMPTS.md (Blob 567f1ae1fc5953a6a77b16cb8f738002883f964f)。
前置：核对固定任务Commit/Blob、实际本地工具版本、权限、git status、远端目标分支HEAD与起始HEAD；用 git rev-parse <commit>:<path> 核验下列Blob，固定Commit只读提取，记录完整输入索引。发现HEAD漂移、缺权限/工具/关键输入或冲突，受影响项BLOCKED并记录真实原因；其他独立项可继续。不自动rebase/reset/clean，不覆盖用户工作区。隔离worktree，仅授权目录可写；提交前核对diff、父基线及远端HEAD，禁止force push、跨窗口写入、PR合并。推送失败记录本地SHA/原因。四窗口不等待彼此、不消费动态R1-Q成果。
冻结约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、隐蔽摄像头、01005最小常规无源（禁008004）、普通通孔优先、POFV另审；板框42×7.8/30×7.4/17×7.4mm，标称0.8mm；正式338封装/86走线/0孔/815未连/189警告不变。整机≤50g硬门禁、<40g优化、光学6/7/8g、结构/电池净减2～3g、8%裕量仅一次；A0无显示、单套现金≤3000元、目标2000元。TB6四支路反向峰值绝对值严格<10mA，38.1mA/264uF既有约束及520ms/5us覆盖、2us收敛诊断不放宽或自立新门禁。D08-B/35ms未冻结，M09 FAIL、T02 OPEN、CMRR/实体DET/电芯/SOA BLOCKED，38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/APG切口/正式BOM结构冻结/预算豁免/采购付款/制造/部署/生产密钥/真实账本/进入INT-03/自行激活Stage1。00固定只读按缺陷触发，03暂停，06 v3.2.7固定只读，INFRA BLOCKED，KiCad9.0.9主平台，嘉立创辅助候选，Allegro未批。模型/文件完整性/窗口自述不等于实体或中央PASS。
交付：授权目录内实际增量工程、FIXED_INPUT_INDEX.json、命令/工具版本/退出码/stdout/stderr及可复现输入输出、逐项门禁与缺陷矩阵、SIGNOFF.json（证据等级及PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED/NOT_RUN理由）、MANIFEST.json及内部SHA256清单；清单覆盖实际文件、明确排除自引用，安全相对路径ZIP及CRC复查。ZIP最终写完后独立生成外部同名.zip.sha256（64位十六进制+文件名），记录实际路径、摘要、文件数、远端Commit及关键Blob。原始ZIP不上传main。实际失败也交付，不重复制造报告；禁止mock冒充原生、典型值冒充厂家保证、估算冒充实测。
固定工程输入：
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P01_HIGH_INTEGRATION_ENVELOPE_AND_DELTA.json (Blob 9ef52417a0fbeda4d79c4e55c419c62e32ba640d)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P01_P04_SAME_VERSION_INTEGRATED_MATRIX.json (Blob 7a97158e29986d7559222680eefd812fa4370801)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json (Blob 97417da499a441c912412d3dc2c9f61e67c1d489)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P03_U40_POR_VPOR_SAFETY_REGRESSIONS.json (Blob e5a6ee66d7abcc1e937767574766f4f72b92546c)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json (Blob 14d9e993765dd9cadf33357b4b27812624a20972)
https://github.com/yfei7131-source/aiar-/tree/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/
https://github.com/yfei7131-source/aiar-/blob/0a916174ff429af057d86a3bc305a58a90b847d8/engineering/qa/ic01_r1p/SIGNOFF.json (Blob cbe8df0d71e729ff048fa37fecdab453c72a5767)
https://github.com/yfei7131-source/aiar-/blob/0a916174ff429af057d86a3bc305a58a90b847d8/engineering/qa/ic01_r1p/offline_v327_verify_kit/FROZEN_7CLI_CONTRACT.json (Blob 0b8a98580c17cb885f47c154d0d6bb1fbe1807cd)
https://github.com/yfei7131-source/aiar-/blob/0a916174ff429af057d86a3bc305a58a90b847d8/engineering/qa/ic01_r1p/offline_v327_verify_kit/verify_v327_offline.py (Blob 94a8a005fba2806a341a5e80282bee525fb85827)
https://github.com/yfei7131-source/aiar-/blob/0a916174ff429af057d86a3bc305a58a90b847d8/engineering/qa/ic01_r1p/offline_v327_verify_kit/test_offline_kit_contract.py (Blob c3c76c5554a4c59946f6483669eddac5f9d10a81)
https://github.com/yfei7131-source/aiar-/blob/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03/SIGNOFF.json (Blob 1a3aed3c74c74a0af0d2c6c454a4946035298ca1)
唯一目标：独立验收固定R1-P电源及定向关闭QA-01/02合同缺陷，不修改00/06源码。
QQ1：原生ngspice-42独立从固定P01～P04网表/模型验证同版A100/B80主备、520ms/实际单电池驻留≥500ms、5us全覆盖和2us收敛诊断；独立积分完整参考源、电池、负载、损耗、储能与行为源，保留全分辨率原始波形及归档误差；验证历史276uJ根因和新崩溃区非物理行为处理，保留A120/180、B100/120/180、M09失败。215mW双电池DET_L A/B分列复验1.055149V异常、实际保护时序、触发及测量窗；不把A模型3.01824V直接当正式通过。复验四支路TB6、24/50mV/us、40～600ns、0/27/60℃、40/100/250mA、10/47uF、原容差及阶跃、静耗2.5759/3.8528mW同版口径、D1～D7/DF1～DF9、U40 POR/VPOR、慢跌落、CMRR/DET/异步反灌和双通道共因失效。厂家低过驱10/20mV最大传播延迟与输出类型及工况必须有原始版本页码，缺保证标BLOCKED，不用典型值替代。分别裁定模型、保证及实体。
QQ2：复制固定QA离线包至新目录，先实际复现重复7个CLI+单条观察及错误故障路径误PASS。以固定0b8a...合同原始Blob为外部可信基线（实际核验全长SHA与SHA256，禁止从被测输入自算自证）；从固定06源码/故障注入点核实权威7个CLI准确集合及预期故障路径。锁定合同摘要和唯一标识，拒绝重复/缺项/未知/多余合同及观察、合同摘要篡改、路径缺失/错配/伪造、错误权限授权、错误failure_code、错误正控制、缺字段。实际故障路径由独立可追溯注入/执行证据绑定，不能仅用报告回显自证。对每个CLI实际核查结构化拒绝原因、预期路径、退出码、零产出、PCB及账本哈希和合法无故障正控制。执行全部受影响既有Contract v3.0/EDGE五时间点及新增反例；逐项预期FAIL实际必须非PASS，合法控制必须PASS，禁止全部拒绝。固定运行时10模块/bundle哈希不变；原始36/38与QA副本38/38分别记录。
QQ3：自包含离线复验包，POSIX/WSL2 KiCad9.0.9与Windows NTFS原生分别取证；缺pcbnew或平台时按合同PARTIAL/BLOCKED/NOT_RUN，退出码PASS0/FAIL1/PARTIAL2/BLOCKED3，必需项全PASS才整体PASS；缺字段/错指纹/未执行不计通过。物理断电NOT_RUN，Stage1仅给准入建议不激活；Stage2～7/Windows生产/INFRA保持BLOCKED。输出QQ1独立电源报告、QQ2合同差异+反例及合法控制记录、QQ3准入证据和中央可运行离线包；分轨裁定，不重复R1-O基础研究。
交付 ZIP：ZYD_HALO_IC01_R1_Q_01_QA.zip 及独立外部同名.zip.sha256。
```

## 02 FW 独立执行提示词
```text
你是ZYD HALO 02_FW Google Antigravity本地工程窗口。任务 IC01-R1-Q-02。目标分支 agent/fw-02；起始HEAD be07d18d8ea89ed3f55f90fbb08a9d7c74c0ff42；唯一授权写入目录 firmware/docs/ic01_r1q/。
项目 ZYD HALO / INT-02 / IC01-R1-Q。DEC-59～66已批准。仓库 https://github.com/yfei7131-source/aiar-。本轮中央验收及决策为同一固定任务提交中的 research/INT-02/CR01-R5-R6-R3/IC01-R1-P/CENTRAL_REVIEW.md（Blob 29871166f47a44c31764b87657426632da362474，通过负责人提交的固定任务Commit读取，不使用动态main）；冻结PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。历史R1-P任务及门禁：https://github.com/yfei7131-source/aiar-/blob/94f1c48c79a41dda8efa57392e51a25867458402/research/INT-02/CR01-R5-R6-R3/IC01-R1-P/TASK_PLAN_AND_PROMPTS.md (Blob 567f1ae1fc5953a6a77b16cb8f738002883f964f)。
前置：核对固定任务Commit/Blob、实际本地工具版本、权限、git status、远端目标分支HEAD与起始HEAD；用 git rev-parse <commit>:<path> 核验下列Blob，固定Commit只读提取，记录完整输入索引。发现HEAD漂移、缺权限/工具/关键输入或冲突，受影响项BLOCKED并记录真实原因；其他独立项可继续。不自动rebase/reset/clean，不覆盖用户工作区。隔离worktree，仅授权目录可写；提交前核对diff、父基线及远端HEAD，禁止force push、跨窗口写入、PR合并。推送失败记录本地SHA/原因。四窗口不等待彼此、不消费动态R1-Q成果。
冻结约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、隐蔽摄像头、01005最小常规无源（禁008004）、普通通孔优先、POFV另审；板框42×7.8/30×7.4/17×7.4mm，标称0.8mm；正式338封装/86走线/0孔/815未连/189警告不变。整机≤50g硬门禁、<40g优化、光学6/7/8g、结构/电池净减2～3g、8%裕量仅一次；A0无显示、单套现金≤3000元、目标2000元。TB6四支路反向峰值绝对值严格<10mA，38.1mA/264uF既有约束及520ms/5us覆盖、2us收敛诊断不放宽或自立新门禁。D08-B/35ms未冻结，M09 FAIL、T02 OPEN、CMRR/实体DET/电芯/SOA BLOCKED，38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/APG切口/正式BOM结构冻结/预算豁免/采购付款/制造/部署/生产密钥/真实账本/进入INT-03/自行激活Stage1。00固定只读按缺陷触发，03暂停，06 v3.2.7固定只读，INFRA BLOCKED，KiCad9.0.9主平台，嘉立创辅助候选，Allegro未批。模型/文件完整性/窗口自述不等于实体或中央PASS。
交付：授权目录内实际增量工程、FIXED_INPUT_INDEX.json、命令/工具版本/退出码/stdout/stderr及可复现输入输出、逐项门禁与缺陷矩阵、SIGNOFF.json（证据等级及PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED/NOT_RUN理由）、MANIFEST.json及内部SHA256清单；清单覆盖实际文件、明确排除自引用，安全相对路径ZIP及CRC复查。ZIP最终写完后独立生成外部同名.zip.sha256（64位十六进制+文件名），记录实际路径、摘要、文件数、远端Commit及关键Blob。原始ZIP不上传main。实际失败也交付，不重复制造报告；禁止mock冒充原生、典型值冒充厂家保证、估算冒充实测。
固定工程输入：
https://github.com/yfei7131-source/aiar-/blob/be07d18d8ea89ed3f55f90fbb08a9d7c74c0ff42/firmware/docs/ic01_r1p/SIGNOFF.json (Blob 3d8d07be66fd4eb743687fabe94dc8f9f1332dc1)
https://github.com/yfei7131-source/aiar-/blob/be07d18d8ea89ed3f55f90fbb08a9d7c74c0ff42/firmware/docs/ic01_r1p/isolated_candidate/patches/gap_r1o_02_nv_safety_minimal.patch (Blob 1481744fc926e1a29b0511171505279cd33a1e5a)
https://github.com/yfei7131-source/aiar-/blob/be07d18d8ea89ed3f55f90fbb08a9d7c74c0ff42/firmware/docs/ic01_r1p/PF3_POWER_AND_STATE_MATRIX.json (Blob 42da348dbfd9ae423d3560be05fd605592fedd40)
https://github.com/yfei7131-source/aiar-/blob/0ca5e6a92f374685f47fc159b5b1de563b187904/firmware/src/core/fw_app.c (Blob 692817ccd7fe08f419eca0bf096740ee151defe9)
https://github.com/yfei7131-source/aiar-/tree/0ca5e6a92f374685f47fc159b5b1de563b187904/firmware
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P01_P04_SAME_VERSION_INTEGRATED_MATRIX.json (Blob 7a97158e29986d7559222680eefd812fa4370801)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json (Blob 14d9e993765dd9cadf33357b4b27812624a20972)
唯一目标：隔离验证R1P-GPT-FW-01供电安全风险、最小受影响补证与OTA安全边界研究；不修改正式firmware/src、配置、镜像，不部署。
QF1：从固定生产基线重建R1-P隔离补丁，验证父源码、patch apply及字节一致性；先构造可复现源切换（健康多电芯→不稳定USB、USB→电芯、USB重插、健康数变化/未知、时间回绕/抖动等）和稳定计时继承反例。USB存在/协商值/500mA、3450mV/200ms等提案不是已冻阈值；区分实际可用供电路径能力、瞬态裕量与估算。若实际复现错误，在授权目录做最小隔离修正或给出BLOCKED证据，稳定性证据须绑定来源及状态，变化或未知安全拒绝/延期，合法正控制不可被一律拒绝。测试0～4电芯、USB稳定/不稳、欠压、门限抖动、紧急/清除记录、ISR、flush、重试、双槽CRC/掉电恢复；不安全NV调用0，合法按合同写入，RTC锁存不冒充完全掉电持久化。复跑9项PF2、19项核心及受影响历史失败R1F-T06:318/R1H-T04:333；保留原断言失败，不通过删除测试抹平。
QF2：只读审查固定生产dfu_mgr.c/battery_mgr.c及OTA全部写入口，输出调用链、实际准入绕过风险、最小隔离验证建议/必要反例；GAP-R1P-OTA-01限边界研究，不实施生产OTA架构。原始与新候选证据分列。
QF3：基于固定R1-P账本更新S1深度休眠/S3安全关机优先候选（S2历史比较），3V3/1V8/idle、完整电源树静耗、峰值/持续/占空比、唤醒、看门狗和安全巡检、215mW双电池风险单列；未知实测标BLOCKED，不冻结D08-B/35ms/新阈值。执行实际宿主及可用ESP32-S3核心编译，完整IDF缺依赖则BLOCKED，不安装/部署生产环境。输出最小隔离patch/复现测试、OTA边界与应急预算报告、原生编译证据；真实Flash/EVT未执行标NOT_RUN。
交付 ZIP：ZYD_HALO_IC01_R1_Q_02_FW.zip 及独立外部同名.zip.sha256。
```

## 04 ME 独立执行提示词
```text
你是ZYD HALO 04_ME Google Antigravity本地工程窗口。任务 IC01-R1-Q-04。目标分支 agent/me-02；起始HEAD 5e464d9bf30d53208c065cbed02e17a57c80ba64；唯一授权写入目录 engineering/me/ic01_r1q/。
项目 ZYD HALO / INT-02 / IC01-R1-Q。DEC-59～66已批准。仓库 https://github.com/yfei7131-source/aiar-。本轮中央验收及决策为同一固定任务提交中的 research/INT-02/CR01-R5-R6-R3/IC01-R1-P/CENTRAL_REVIEW.md（Blob 29871166f47a44c31764b87657426632da362474，通过负责人提交的固定任务Commit读取，不使用动态main）；冻结PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。历史R1-P任务及门禁：https://github.com/yfei7131-source/aiar-/blob/94f1c48c79a41dda8efa57392e51a25867458402/research/INT-02/CR01-R5-R6-R3/IC01-R1-P/TASK_PLAN_AND_PROMPTS.md (Blob 567f1ae1fc5953a6a77b16cb8f738002883f964f)。
前置：核对固定任务Commit/Blob、实际本地工具版本、权限、git status、远端目标分支HEAD与起始HEAD；用 git rev-parse <commit>:<path> 核验下列Blob，固定Commit只读提取，记录完整输入索引。发现HEAD漂移、缺权限/工具/关键输入或冲突，受影响项BLOCKED并记录真实原因；其他独立项可继续。不自动rebase/reset/clean，不覆盖用户工作区。隔离worktree，仅授权目录可写；提交前核对diff、父基线及远端HEAD，禁止force push、跨窗口写入、PR合并。推送失败记录本地SHA/原因。四窗口不等待彼此、不消费动态R1-Q成果。
冻结约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、隐蔽摄像头、01005最小常规无源（禁008004）、普通通孔优先、POFV另审；板框42×7.8/30×7.4/17×7.4mm，标称0.8mm；正式338封装/86走线/0孔/815未连/189警告不变。整机≤50g硬门禁、<40g优化、光学6/7/8g、结构/电池净减2～3g、8%裕量仅一次；A0无显示、单套现金≤3000元、目标2000元。TB6四支路反向峰值绝对值严格<10mA，38.1mA/264uF既有约束及520ms/5us覆盖、2us收敛诊断不放宽或自立新门禁。D08-B/35ms未冻结，M09 FAIL、T02 OPEN、CMRR/实体DET/电芯/SOA BLOCKED，38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/APG切口/正式BOM结构冻结/预算豁免/采购付款/制造/部署/生产密钥/真实账本/进入INT-03/自行激活Stage1。00固定只读按缺陷触发，03暂停，06 v3.2.7固定只读，INFRA BLOCKED，KiCad9.0.9主平台，嘉立创辅助候选，Allegro未批。模型/文件完整性/窗口自述不等于实体或中央PASS。
交付：授权目录内实际增量工程、FIXED_INPUT_INDEX.json、命令/工具版本/退出码/stdout/stderr及可复现输入输出、逐项门禁与缺陷矩阵、SIGNOFF.json（证据等级及PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED/NOT_RUN理由）、MANIFEST.json及内部SHA256清单；清单覆盖实际文件、明确排除自引用，安全相对路径ZIP及CRC复查。ZIP最终写完后独立生成外部同名.zip.sha256（64位十六进制+文件名），记录实际路径、摘要、文件数、远端Commit及关键Blob。原始ZIP不上传main。实际失败也交付，不重复制造报告；禁止mock冒充原生、典型值冒充厂家保证、估算冒充实测。
固定工程输入：
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P01_HIGH_INTEGRATION_ENVELOPE_AND_DELTA.json (Blob 9ef52417a0fbeda4d79c4e55c419c62e32ba640d)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P01_P04_SAME_VERSION_INTEGRATED_MATRIX.json (Blob 7a97158e29986d7559222680eefd812fa4370801)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json (Blob 97417da499a441c912412d3dc2c9f61e67c1d489)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json (Blob 14d9e993765dd9cadf33357b4b27812624a20972)
https://github.com/yfei7131-source/aiar-/blob/5e464d9bf30d53208c065cbed02e17a57c80ba64/engineering/me/ic01_r1p/SIGNOFF.json (Blob f97f1cdc39168e05adae23c1ff61e1166e7e2cd9)
https://github.com/yfei7131-source/aiar-/tree/5e464d9bf30d53208c065cbed02e17a57c80ba64/engineering/me/ic01_r1p/
https://github.com/yfei7131-source/aiar-/tree/1db37ef340f7be0386f54af3e274f8d554732c5b/engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project
唯一目标：仅固定R1-P四组候选独立真实空间、机械/热/重量可实现性验证；不重跑R1-O四组旧候选完整研究。
QM1：从P01和同版矩阵逐件核对真实可订购MPN、最大XY/Z包络、焊盘/Courtyard、引脚、实际净增与新增/替换分母，区分正式338与R1-L隔离351；Option1 A+16/B+12、Option2 A+18/B+14为净增不是全部新放置数量。核实TLV9002SIRUGR、TLV9022DSGR、MCP6566、BAS16LP-7、TPS3808G12、BAT54CT-7-F、MMBT3904LP-7、电感及U39连接的真实原厂资料，保持无效旧MPN/二极管拓扑及共因失效观察；不把典型高度作为最大值。不自行替换器件，无法核实标BLOCKED。
QM2：使用实际FreeCAD原生（既有1.1.3优先，记录真实版本），固定PCB1/2/3边界、锚点、厚度、现有结构与最坏装配公差；四组分别输出可重载FCStd/STEP、实际逐件坐标及包络、最小间隙、碰撞体积、放置成功数/完整分母和失败件，复查U40/FPC/SPK_R、APG_R、电感、背面Z2及前后区、焊接返修/走线可用性与U39约30.65mm连接风险。缺位时提供真实空间下界及机器可读约束；不以占用率<100%或强制重叠证明可行，不将85%/0.74/0.85mm研究建议擅自升级成正式门禁；不扩板、不APG切口、不改正式PCB。
QM3：四组同版重量和热账本，TR90/SLA互斥、PACK142优先/PACK149备选、A0与双目AR6/7/8g分列、8%一次，计入P02实际模型静耗及P04转换损耗，热源、热路径、温升假设及最坏公差标明。50g硬门禁与<40g优化分列，实体称重/皮肤热/可靠性未执行标NOT_RUN。输出四组原生CAD、机器可读放置/碰撞/器件约束、质量热账本及独立可行性裁定，不以重量达标覆盖空间FAIL。
交付 ZIP：ZYD_HALO_IC01_R1_Q_04_ME.zip 及独立外部同名.zip.sha256。
```

## 05 SCM 独立执行提示词
```text
你是ZYD HALO 05_SCM Google Antigravity本地工程窗口。任务 IC01-R1-Q-05。目标分支 agent/scm-02；起始HEAD 58846bb53439c8dd1ff2e5da5ebc911df644abe1；唯一授权写入目录 sourcing/ic01_r1q/。
项目 ZYD HALO / INT-02 / IC01-R1-Q。DEC-59～66已批准。仓库 https://github.com/yfei7131-source/aiar-。本轮中央验收及决策为同一固定任务提交中的 research/INT-02/CR01-R5-R6-R3/IC01-R1-P/CENTRAL_REVIEW.md（Blob 29871166f47a44c31764b87657426632da362474，通过负责人提交的固定任务Commit读取，不使用动态main）；冻结PROMPT-QA：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md (Blob dd034304425696daa5f3883c36d4a04ef03fffae)。历史R1-P任务及门禁：https://github.com/yfei7131-source/aiar-/blob/94f1c48c79a41dda8efa57392e51a25867458402/research/INT-02/CR01-R5-R6-R3/IC01-R1-P/TASK_PLAN_AND_PROMPTS.md (Blob 567f1ae1fc5953a6a77b16cb8f738002883f964f)。
前置：核对固定任务Commit/Blob、实际本地工具版本、权限、git status、远端目标分支HEAD与起始HEAD；用 git rev-parse <commit>:<path> 核验下列Blob，固定Commit只读提取，记录完整输入索引。发现HEAD漂移、缺权限/工具/关键输入或冲突，受影响项BLOCKED并记录真实原因；其他独立项可继续。不自动rebase/reset/clean，不覆盖用户工作区。隔离worktree，仅授权目录可写；提交前核对diff、父基线及远端HEAD，禁止force push、跨窗口写入、PR合并。推送失败记录本地SHA/原因。四窗口不等待彼此、不消费动态R1-Q成果。
冻结约束：四电池、USB-C、眉框FPC、左右独立充电、双侧快拆、后头围接口、靠耳麦克风、隐蔽摄像头、01005最小常规无源（禁008004）、普通通孔优先、POFV另审；板框42×7.8/30×7.4/17×7.4mm，标称0.8mm；正式338封装/86走线/0孔/815未连/189警告不变。整机≤50g硬门禁、<40g优化、光学6/7/8g、结构/电池净减2～3g、8%裕量仅一次；A0无显示、单套现金≤3000元、目标2000元。TB6四支路反向峰值绝对值严格<10mA，38.1mA/264uF既有约束及520ms/5us覆盖、2us收敛诊断不放宽或自立新门禁。D08-B/35ms未冻结，M09 FAIL、T02 OPEN、CMRR/实体DET/电芯/SOA BLOCKED，38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、SNAP-1 BLOCKED、FINAL未生成。禁止正式ECO/布线/扩板/APG切口/正式BOM结构冻结/预算豁免/采购付款/制造/部署/生产密钥/真实账本/进入INT-03/自行激活Stage1。00固定只读按缺陷触发，03暂停，06 v3.2.7固定只读，INFRA BLOCKED，KiCad9.0.9主平台，嘉立创辅助候选，Allegro未批。模型/文件完整性/窗口自述不等于实体或中央PASS。
交付：授权目录内实际增量工程、FIXED_INPUT_INDEX.json、命令/工具版本/退出码/stdout/stderr及可复现输入输出、逐项门禁与缺陷矩阵、SIGNOFF.json（证据等级及PASS_SCOPED/CONDITIONAL/REWORK/BLOCKED/NOT_RUN理由）、MANIFEST.json及内部SHA256清单；清单覆盖实际文件、明确排除自引用，安全相对路径ZIP及CRC复查。ZIP最终写完后独立生成外部同名.zip.sha256（64位十六进制+文件名），记录实际路径、摘要、文件数、远端Commit及关键Blob。原始ZIP不上传main。实际失败也交付，不重复制造报告；禁止mock冒充原生、典型值冒充厂家保证、估算冒充实测。
固定工程输入：
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P01_HIGH_INTEGRATION_ENVELOPE_AND_DELTA.json (Blob 9ef52417a0fbeda4d79c4e55c419c62e32ba640d)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P01_P04_SAME_VERSION_INTEGRATED_MATRIX.json (Blob 7a97158e29986d7559222680eefd812fa4370801)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json (Blob 97417da499a441c912412d3dc2c9f61e67c1d489)
https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/P03_U40_POR_VPOR_SAFETY_REGRESSIONS.json (Blob e5a6ee66d7abcc1e937767574766f4f72b92546c)
https://github.com/yfei7131-source/aiar-/blob/58846bb53439c8dd1ff2e5da5ebc911df644abe1/sourcing/ic01_r1p/SIGNOFF.json (Blob 292014ab7e5e9f505359b4976b56e0f1a632cc3d)
https://github.com/yfei7131-source/aiar-/tree/58846bb53439c8dd1ff2e5da5ebc911df644abe1/sourcing/ic01_r1p/
唯一目标：固定R1-P四组真实MPN、厂家保证及A0单套现金独立复算，不重复R1-O四组旧BOM研究。
QS1：A Opt1/B Opt1/A Opt2/B Opt2四套从固定历史账本逐行净增删改，核对P01同版网表/封装增量与实际采购数量；区分实际可取消采购、沉没成本、MOQ、余料复用、摊销和单套真实现金；基础/优化、Lab/AXI、税运/加工/240元耗材分列。逐行可复算，禁止重复抵扣、旧方案互斥71.11元再次纳入、未实现RFQ当降本、五套均摊替代单套。≤3000元硬门禁，目标2000；未达标明确缺口，缺有效料号/报价的估算不冒充可采购。
QS2：独立核实P01全部精确MPN（特别TLV9002SIRUGR、TLV9022DSGR、MCP6566、BAS16LP-7、TPS3808G12、BAT54CT-7-F、MMBT3904LP-7、电感/电阻），厂家原始数据手册版本/页码、订购后缀、最大尺寸、引脚/拓扑、开漏与推挽、低过驱10/20mV保证条件、POR/VPOR/CT时序、共同失效及机械影响。不可保证/无法取得原始资料标BLOCKED，典型不冒充最大保证；供应证据来源、日期、币种、库存、MOQ、有效期及税运。旧MCP6567T-E/MF无效根因保留，新替代不自动通过。
QS3：书面RFQ仅在已有授权及真实渠道可用时执行；发送、回复、有效报价分列，0/5如实保留直到真实改变，缺渠道BLOCKED；禁止采购、付款、共享未授权私有CAD、正式换料冻结及预算豁免。CD-ECO-02候选、CD-ECO-03禁止。输出四组逐行BOM及独立复算脚本/记录、真实器件与报价证据、RFQ及剩余缺口矩阵；不擅自变更固定硬件候选。
交付 ZIP：ZYD_HALO_IC01_R1_Q_05_SCM.zip 及独立外部同名.zip.sha256。
```

## PROMPT-QA V1.0文本预审
直接构建优化后的独立正文，无独立原稿分数；不虚构前后差。冻结规则实际19行按原100权重，各窗口及联合文本预审95/100：A 24/25(8,6,6,4)，B 15/15(5,5,5)，C 20/20(5,5,5,5)，D 19/20(5,4,5,5)，E 17/20(5,5,2,5)。扣分：判据仍依赖固定历史工程及本地前置、部分器件保证/原生可用性待执行；未确认工具不标PASS。PQ01～06、08～09、11～15文本审查PASS（PQ05/06固定对象已回读；任务提交后须回读本文件并校验固定入口）；PQ07/10 UNVERIFIED，实际技术/工具/权限前置待核实。联合职责、写入范围、固定依赖、无循环等待、独立验收通过文本检查；未发现已知V01～08否决项，不表示未经检查的条件已通过。不得把工程缺陷P0/P1未闭环误作提示词缺陷已关闭。状态PREFLIGHT_REQUIRED而非全面APPROVED。仅前置实际满足后执行受影响项，不满足即BLOCKED。
