# IC01-R1-H｜三窗口定向工程整改与授权登记

日期：2026-12-07
状态：OWNER_AUTHORIZED / PROMPT_PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED
中央起点：8915a157caf3bfcabc81e2fe3445bdb65003675b
负责人本轮明确批准DEC-06-R1、DEC-09、DEC-10；DEC-11不选宿主。任务下发文本不等同于Antigravity已启动或已取得本地工具/权限。

## OWNER_DECISIONS（本轮明确授权）
- DEC-06-R1 历史铜层正式清理：批准QA核验通过的3颗过孔及9段短桩，按固定UUID及对象哈希原子清理；禁止其他铜层改动。
- DEC-09 独立QA信任根：批准独立qa_trust_root.json设计方向，MASTER与QA签名权分离；暂不授权生产密钥生成、安装或部署。
- DEC-10 电源、固件及EDA定向整改：启动00/02/06三窗口并行，仅针对本轮实际缺陷及受影响项回归，不放宽技术门禁。
- DEC-11：暂不选择宿主，保持BLOCKED。
- 未选择事项保持待审批。D08-B具体功率/时序/电压包络、CD-ECO-02、SCM替代料及新增数量优化的最终采纳、机械冻结、采购/付款、生产部署、正式布线、投板与PR合并均未获本次授权。
- DEC-06-R1仅解除固定白名单的负责人二次审批阻塞，不等于SNAP-1、生产EDA准入、产品冻结或授权其他铜层变化。旧QA报告的待审批字段作为历史证据保留，不回写。

## COMMON｜三个窗口共同执行约束

仓库：https://github.com/yfei7131-source/aiar-
固定中央验收：https://github.com/yfei7131-source/aiar-/blob/8915a157caf3bfcabc81e2fe3445bdb65003675b/research/INT-02/CR01-R5-R6-R3/IC01-R1-G/CENTRAL_REVIEW.md
冻结质量规范：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md

| 窗口 | 分支 | 固定HEAD | 本轮状态 |
|---|---|---|---|
| 00 MASTER | agent/master-r5-r6-r3 | 32aa4c89694ee1cde41ece02cd264523a6ecfe06 | EXECUTE_AFTER_PREFLIGHT |
| 01 QA | agent/qa-02 | 3d1cf2ff1334ef8740366ea6d895a715c7082e5d | PAUSED_DEPENDENCY |
| 02 FW | agent/fw-02 | 329b4a60ae3851d9345cb4744887153e38ed91ac | EXECUTE_AFTER_PREFLIGHT |
| 03 SW | agent/sw-02 | 6b7d4934c4ec42394aa3d0737991bcefb84baadf | PAUSED |
| 04 ME | agent/me-02 | 79fe8d93ffc64ab32f90aedfb08dce5acf35b82e | PAUSED_DEPENDENCY |
| 05 SCM | agent/scm-02 | 77eab5842f4807211f9f505b57e771554f22ac5c | PAUSED_DEPENDENCY |
| 06 EDA | agent/eda-03 | 9e3c45cac33f0661b2951a46cb6cab52d669a067 | EXECUTE_AFTER_PREFLIGHT |
| INFRA | agent/infra-r1f | dd1b01071df9e600a7c5b3b7774a1f2934a8af89 | BLOCKED_HOST_UNSELECTED |

先在各自独立worktree做有界只读PREFLIGHT：git fetch、所需固定commit及文件hash、自己分支HEAD与工作树洁净、工具版本及实际权限、写域、测试隔离域；记录实际命令、退出码及结果。关键检查通过方可执行对应授权工作；缺工具/权限/输入或有版本漂移则相关项BLOCKED，禁止reset、覆盖、强推或伪造，允许完成不依赖缺项的工作。中央仅核实远端对象，不声称已核实本机。
只写自身分支和任务指定路径；禁止改main、合并/自动创建PR、跨窗口写入、实际采购/付款、投板、正式自动布线、部署生产或读取/生成生产私钥。所有历史D01–D09/D09-W01/DEC-01–04及既有门禁继承；01005最小常规封装、普通通孔优先、POFV另批，A0现金<=3000元、2000优化、整机<=50g硬门禁/<40g优化、双目光学6–8g、结构/电池净减2–3g。M09 2.330011V FAIL、T02 OPEN、100mW模型候选及120mW失败反例保留；不提前关闭D08-B或实体门禁。38正式门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED；AR40%、A0 75%、2/11=18.2%、历史82/100；SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。

只复跑本轮反例与受影响回归，不重复历史全量研究。证据必须区分真实原生、模型、模拟、实物与NOT_RUN/BLOCKED；不能以旧产物证明新源码。
每窗口正常非强制推送自身候选分支，远端回读HEAD和关键Blob；保留PR OPEN。输出固定任务编号、输入锁及哈希、实际新增/修改源码及最小必要证据、真实测试命令/版本/退出码/输出、SIGNOFF.json逐缺陷verdict、剩余阻塞及待审批事项。自动打包指定ZIP，内含MANIFEST.json、SHA256SUMS.txt，明确两清单自引用排除，外部另交同名.zip.sha256。不得重复打包历史交付ZIP；必要固定输入以commit/hash索引，最小fixture注明来源。推送失败或任务阻塞仍交真实本地证据及ZIP，不伪造远端结果。

## 00_MASTER｜IC01-R1-H-00
唯一执行窗口ZYD-HALO-00-MASTER，写agent/master-r5-r6-r3，起始32aa4c89694ee1cde41ece02cd264523a6ecfe06。唯一硬件候选写入者；限定工程目录engineering/master_r5_r6_r3/及受影响contracts/HARDWARE_INTERFACE.json。其他机械/固件/EDA分支只读。

固定输入：
- QA审批矩阵 https://github.com/yfei7131-source/aiar-/blob/3d1cf2ff1334ef8740366ea6d895a715c7082e5d/engineering/qa/ic01_r1g/R1G_COPPER_WHITELIST_APPROVAL_MATRIX.json （Git Blob 5410a4a28636f4d3226ff1f963e8aae52e1e6c40）。
- QA缺陷 https://github.com/yfei7131-source/aiar-/blob/3d1cf2ff1334ef8740366ea6d895a715c7082e5d/engineering/qa/ic01_r1g/R1G_DEFECT_MATRIX.json。
- R1-F工程 https://github.com/yfei7131-source/aiar-/tree/32aa4c89694ee1cde41ece02cd264523a6ecfe06/engineering/master_r5_r6_r3/ic01_r1f_closure
- ME https://github.com/yfei7131-source/aiar-/blob/79fe8d93ffc64ab32f90aedfb08dce5acf35b82e/engineering/me/ic01_r1g/SIGNOFF.json。
- SCM https://github.com/yfei7131-source/aiar-/blob/77eab5842f4807211f9f505b57e771554f22ac5c/sourcing/SCM_SIGNOFF.json。
- 当前硬件契约 https://github.com/yfei7131-source/aiar-/blob/32aa4c89694ee1cde41ece02cd264523a6ecfe06/contracts/HARDWARE_INTERFACE.json。

### H00-A｜唯一授权正式铜层动作（先做独立清理提交）
从固定MASTER原始三板字节开始，检查PCB1/2/3 SHA256与QA矩阵一致：
- PCB1: abed0ebf47b8d891922ed7cb42e1b18c27c5a78d0ee14041ad258e8ad21ab82a
- PCB2: 77a64da48157af348d54e1c003367c4d295fc9e6e3d46d2754e649162c859f9f
- PCB3: 86c5c84f3a42c59dab76a3557afff309b4793eb9af85261aef14b4e9c2281ab1
采用原QA相同canonical object hash口径，逐个核对12/12 UUID、board、net、layer、坐标、未锁定、对象hash及拓扑；所有条件通过才在隔离工作副本构造跨PCB1/2的一个原子变更，正式候选只在全部前后检查通过后一次提交。预先备份输入，提交前失败则整个清理回退，不发布部分删除；不得用未准入EDA执行器或绕过现有治理。采用现有获授权的MASTER工程编辑流程及KiCad9.0.9原生校验；若实际环境不能满足治理要求，BLOCKED并保留原候选。

负责人批准的精确对象（仅删除，不重建）：

| 板 | 类型 | UUID | canonical object SHA256 |
|---|---|---|---|
| PCB1 | PCB_VIA | 0f940fa3-2272-4207-81b0-66b0a39955a3 | 99a825711a235772a6e6e45fc334ae7a9d4d7e5f05f959039146c20c93751f04 |
| PCB1 | PCB_TRACK | 62629f53-6257-4f03-abcc-a47f0e80204e | f3821285fa339cff033495e6a48c0d1ddfda9f33133b0c71b87b3b118b29b4fc |
| PCB1 | PCB_TRACK | 9e819391-8500-4450-940e-c14a0db39900 | b4d20883740907e7269e5face9770e5021ebc178b6a54ec345029096a46ee875 |
| PCB2 | PCB_VIA | 913d34af-cd6f-4a7b-9875-b9b30b305ed9 | e36bc86aaf681633d738a019e0d3a31ad46be6715a962f2a2460659818bb9555 |
| PCB2 | PCB_TRACK | 6ce36c53-0b9f-42f2-9418-6a07cefae7f2 | 1eca3b8b348d0bdbaecd511e3686d2dc0fc85f9271eb532ba51570ade5ae0edd |
| PCB2 | PCB_TRACK | 8d5f0c68-314e-43e4-9fd5-bf0fc1744457 | fa7318b2ff6c1ba7b41ca77855c1a6c21f9c780ceb0d3393c4f76d3e355117d6 |
| PCB2 | PCB_VIA | 371cd670-620e-4e0e-97cf-a98ea9fc5bd9 | 36e99afc1532f497ea005aa8b0154d59e818bdb1fb2cdd02a2d11533660da876 |
| PCB2 | PCB_TRACK | aa4b961b-f934-4651-a5e2-3ce09d8bce83 | 4ef5b39edb0ad47f19545ea8642a7e6630b124648c292be029e59b33db3cd0d4 |
| PCB2 | PCB_TRACK | 24c5f430-fcf0-4517-9fdf-00b87ef48f3a | 2661022931ff6a215c6d8e9a6b7ff82e2538a0929c12be0dadaab20d14d409a6 |
| PCB2 | PCB_TRACK | 7c64a160-174b-4ab5-aedb-b0b2db9437a0 | b96b9b443d778d19d0d33feaf4b33249c15f4faa831b5880737317ce19edab6b |
| PCB2 | PCB_TRACK | abfe3282-5545-4fb7-b771-6a553a47cf18 | a980539784e6998f73744fd21dddbd7700e5ac2c21cd05d1254ab980ee3fe9bd |
| PCB2 | PCB_TRACK | c0d35565-78b2-467c-8840-14407af1ec07 | bde327d7b6741ef8274420f5794d461b3b3e5e0e1f3b9776f4ea09a86a674536 |

必须保留全部其他铜对象、焊盘铜几何/层/连接、规则及锁定对象不变；PCB3字节不变。使用同一KiCad9规则、库、网络、参数和统计口径执行前后DRC（--severity-all --all-track-errors --schematic-parity，实际支持以本地版本核查）与ERC/连通性差分；要求0新增规则错误/短接/悬空/原理图一致性错误、无连通性退化、非白名单零漂移；预计338封装/86线段/0孔/815未连接/189警告（仅清理时的QA预期，实际不同需解释，不能硬编码或虚报）。保留3 via单独删除负例作为已有证据，不重跑，除非修改的清理实现必须复验。禁止原F.Cu dog-bone；XTAL_P e9140517-3bd9-47d8-b74c-8d4c3526cb41历史未授权删除如实保留。清理单独commit，记录前后对象、板哈希及实际差分；未经核查不发布。
本授权只允许这12个铜对象删除。H00-B若需改任何其他铜层、焊盘/过孔/走线/铜区、封装移动影响铜几何或连通性，只能在独立隔离候选进行并提交ECO差异待二次审批，不得写入正式候选。不得产生正式PCB/原理图/BOM/契约相互不一致的伪集成版本。

### H00-B｜电源、精密料及U19公差定向整改
仅针对R1F-HW-CMRR-01、REF3312启动毛刺/有限增益误差、R1G-SCM-01、R1G-ME-TOL-01A及受影响BOM/机械接口。
1. 重建可审计保证误差账本，核实真实VS/VCM、VOS/CMRR、基准初始精度/线性与负载调整率/温漂、分压电阻比值/温漂/偏置、迟滞、模型开漏增益/输出负载。以原厂适用条件为证据，候选TLV9022/REF3312不强行保留；对无法提供保证条件的路线保持REWORK。优先现有器件或可采购精密候选，不以54dB插值、典型曲线、重复计误差或理想模型代替保证值。引用QA原厂文献标识并核对真实适用版本。
2. 只复跑失败角及受影响工况：Vfall>3.05V、Vrise<=3.10V、3.12V可靠释放、0–60°C完整保证范围；复现并关闭3.100784V及新增QA压力反例，证明真实冷启动/掉电恢复、基准滞后时HW_SHED_N与实际负载使能安全默认。用真实初态、供应上下限、顺序变化及失败反例；不以事件前DC代替真实启动。保留<6μs候选及3.5ms模型边界，3.00V候选下限、M09/T02实体阻塞及100/120mW反例；变更传播到F03仅做受影响回归。
3. 处理U5-05F 16颗历史分压料（8×150k、4×1.40M、4×1.50M）的真实MPN、容差/比值/温漂、漏电、功耗、动态误差、尺寸与成本；1%料不是0.1%等价，缩放阻值也必须重新证明适用。无供应保证则保留BLOCKED。SCM最终优化路线未经本次批准，不能直接采纳。
4. 对U19/APG_R B.Cu基准-0.055mm最坏软接触，比较不引入新铜层的局部APG避让或基准方案；核对完整最坏公差、绝缘、热扩散、装配及质量。允许形成隔离机械变更建议，不修改04正式机械目录；新结构冻结待审批。禁止把RSS替代最坏保证，禁止重开全量机械研究。
5. 输出最小真实ECO方案、保证值/启动证据、失败角、器件/成本增量、受影响高度坐标、固件接口差分与审批项。只有铜层不变且工程映射一致的已授权候选才可写入正式MASTER分支；涉及额外铜层的设计放在明确标注NOT_FROZEN/NOT_FOR_FAB的隔离候选目录，并保留正式清理候选作为独立有效成果。无可行路线则交付真实REWORK，不放宽判据。

ZIP：ZYD_HALO_IC01_R1_H_00_MASTER.zip。

## 02_FW｜IC01-R1-H-02
唯一执行窗口ZYD-HALO-02-FW。写agent/fw-02，起始329b4a60ae3851d9345cb4744887153e38ed91ac；仅firmware/，正式硬件/协议契约只读。
固定输入：
- QA原始反例 https://github.com/yfei7131-source/aiar-/blob/3d1cf2ff1334ef8740366ea6d895a715c7082e5d/engineering/qa/ic01_r1g/qa_r1g_bq27427_persist_counterexamples.c
- QA缺陷 https://github.com/yfei7131-source/aiar-/blob/3d1cf2ff1334ef8740366ea6d895a715c7082e5d/engineering/qa/ic01_r1g/R1G_DEFECT_MATRIX.json
- FW生产源码 https://github.com/yfei7131-source/aiar-/tree/329b4a60ae3851d9345cb4744887153e38ed91ac/firmware
- R1-F契约 https://github.com/yfei7131-source/aiar-/blob/32aa4c89694ee1cde41ece02cd264523a6ecfe06/contracts/HARDWARE_INTERFACE.json
- BQ27427原厂TRM参考 https://www.ti.com/lit/ug/sluucd5b/sluucd5b.pdf （核实实际文档版本、命令权限和完成条件；不将QA建议时序当成保证值）。

1. 保留原始QA六反例及哈希；先在固定旧生产源码复现，再针对新源码构造等价正向断言与新增边缘反例，不通过篡改旧测试定义制造PASS。CE-FW-01/02：明确充电盲区会话及新鲜度，旧OCVTAKEN=1不能直接标MEASURED；双侧独立追踪新鲜观测、异常回退、大幅SOC变化、重复插拔和自然重新学习。区分measured/estimated/stale/invalid，协议v1.1.0不变。
2. CE-FW-03/04：非阻塞异步状态机，命令发出与完成分离；按实际器件文档验证Flags/CONTROL_STATUS、SEALED/UNSEALED权限和刷新边界。真实异步mock、明确时间基准、有限超时/重试/退避，覆盖两侧独立延迟、无响应、I2C失败、重入/取消/恢复；禁止100ms无限SOFT_RESET风暴，禁止擅自解封或硬编码生产密钥。具体timeout/retry候选给依据，不机械采用QA示例。
3. CE-FW-05/06：IRQ立即进入安全态，ISR安全最小锁存/事件传递，非阻塞任务持久化；处理IRQ后任务尚未运行就复位的窗口，不把dirty flag本身当成掉电安全证明。严禁ISR直接阻塞写Flash。真实目标HAL绑定RTC及NVS/分区双槽（如可用SDK）；CRC/版本/序列/写中断/掉电/双槽故障、旧REC_CLEARED与低压新事件、复位原因不确定均保守恢复，冷启动在无线启用前执行真实安全探测。RTC掉电丢失、Flash欠压不可写的边界必须诚实报告，不声称软件可跨完全断电保留所有状态。
4. 修复R1G-FW-DOC-01，TRM版本引用正确、U19元数据与固定R1-F v1.6契约一致；不写contracts或DEVICE_PROTOCOL。并行期间不等待H版MASTER；新候选接口变更另交差分，后续独立签认，不能假设新接口。
5. 新测试覆盖六项原反例的正确行为及受影响既有C11/协议/故障注入回归，GCC严格警告；新源码重新ESP32-S3目标编译并记录ELF/MAP哈希及链接符号。若可用ESP-IDF，真实编译带目标RTC/NVS绑定的可烧录镜像；缺SDK则明确BLOCKED，区分core ELF与完整镜像，不用stub/mock/旧ELF代替。实际t0–t5、RF停止、负载下降、USB-C、RTC/NVS物理掉电与电芯SOA仍须实物。保留100mW候选与D08-B未批状态。

ZIP：ZYD_HALO_IC01_R1_H_02_FW.zip。

## 06_EDA｜IC01-R1-H-06
唯一执行窗口ZYD-HALO-06-EDA。写agent/eda-03，起始9e3c45cac33f0661b2951a46cb6cab52d669a067；仅engineering/eda/EDA-03/及直接关联调用入口、skill契约。正式PCB、MASTER/FW/INFRA配置只读。
固定源码及证据：
- https://github.com/yfei7131-source/aiar-/tree/9e3c45cac33f0661b2951a46cb6cab52d669a067/engineering/eda/EDA-03
- https://github.com/yfei7131-source/aiar-/blob/9e3c45cac33f0661b2951a46cb6cab52d669a067/engineering/eda/EDA-03/tools/halo_trust_core.py
- https://github.com/yfei7131-source/aiar-/blob/9e3c45cac33f0661b2951a46cb6cab52d669a067/engineering/eda/EDA-03/V323_CANDIDATE_PROTOCOL_AND_ENTRYPOINT_DELTA.json
- https://github.com/yfei7131-source/aiar-/blob/dd1b01071df9e600a7c5b3b7774a1f2934a8af89/engineering/infra/ic01_r1g/EDA_V323_INTERFACE_AND_QA_ACCEPTANCE_PLAN.json
- 中央R1G-EDA-LEDGER-01见COMMON固定报告。
建议版本v3.2.4（候选编号，不代表发布）。仅定向整改账本、独立QA信任根与相关凭证绑定，保持v3.2.3有效分类/命名空间/路径及原子事务保护。

1. ReplayLedger fail closed：严格解析及验证已支持schema和每条消费记录、必需字段/类型/身份唯一性，拒绝损坏JSON、未知schema、无效结构、I/O错误、意外缺失或空账本、回滚/截断及不匹配独立检查点；禁止把异常变成[]或未消费状态。区分合法隔离测试初始化与生产首次引导；生产首次建立及旧schema迁移需受控独立授权及可审计完整消费保留，本轮仅设计/fixture验证，不接触真实生产账本。保留原始异常证据，严禁自动重置、吞错、清空。
2. 明确可信外部检查点/单调序列与实际账本绑定、安全锁/并发消费、事务日志/目标变更/消费的崩溃顺序及恢复策略；在不确定状态保守拒绝继续写入；跨所有类别/命名空间保持nonce/approval_id/auth摘要全局唯一。不能用存放在同一可回滚域的自校验hash声称防回滚。Windows缺少等价锁及持久化语义时不得无锁放行生产。INFRA宿主未选，所有真实部署连续性保持BLOCKED。
3. DEC-09：独立qa_trust_root.json设计及代码实现，候选生产路径/etc/zyd-halo/trust_root/qa_trust_root.json，继承安全文件读取/所有权、0444只读、单链接及禁止别名/替换策略；仅允许01_QA公钥角色域，MASTER/CENTRAL_SECURITY_ADMIN不能代签QA，两根公钥实体不得重用，信任链注册及指纹需后续独立带外确认。QA根不可授权MASTER变更，两类QA凭证独立域与用途，严格验签、有效期、实际执行器可执行代码/依赖摘要、两根摘要、受控测试证据及正式目标hash绑定。平台准入formal_routing_authorized=false且不得替代正式目标准入。正式写入需两凭证及独立MASTER正式授权；受控测试不依赖尚未签发的平台凭证，防止循环依赖。
4. 所有实际CLI/API/skill mutation入口统一拒绝逻辑与失败审计；模板通过真实结构校验且不能充作生产授权。保留原有隔离、目标分类、签名、规则、锁铜、路径、原子回滚及正式工程只读。用合成对象及非生产测试密钥验证正常、损坏/缺失/回滚/未知schema、受控迁移、全局重放、并发、崩溃恢复、双根交叉签名/同公钥/缺根/过期/错误摘要、凭证替换/测试冒充正式、失败目标零写入及相关历史回归。实际平台无法测则NOT_RUN；底层探针与完整路径验证分别登记，禁止夸大通过范围。
5. 只交付新代码、必要测试及候选信任/账本接口差分、后续01独立QA要求。生产私钥、公钥安装、真实根部署、宿主权限、正式账本迁移/签名/准入/PCB布线均禁止。不得因DEC-09设计批准自动开启生产授权。Stage1新版待独立验收，Stage2–7 BLOCKED；formal_routing_authorized=false。

ZIP：ZYD_HALO_IC01_R1_H_06_EDA.zip。

## 联合执行与准入
00/02/06同时准备各自限定任务，不相互等待。00清理先做独立变更；电源新铜层候选另隔离。02用固定R1-F契约及QA反例，不等待00新候选。06只用合成测试域、不依赖INFRA。01/04/05等待新固定候选由中央触发增量签认；03暂停、INFRA BLOCKED，不增加窗口。后续01独立审查新版EDA、铜层精确差分及FW反例；04/05仅核对新ECO实际差异。未获得实体证据及全门禁，不提升正式进度。

## PROMPT-QA V1.0 质量记录
原始输入为上一轮方案建议及负责人决策，非完整提示词；不虚构优化前分数。实际列出的二级指标19项，冻结标题称20项为已知计数笔误，不改变原权重、总分或冻结规则。
文本审查与复评（五维100分）：
A 25/25（8/6/6/5）；B 15/15（5/5/5）；C 20/20（5/5/5/5）；D 20/20（5/5/5/5）；E 15/20（5/5/0/5；技术与本地实际可执行性未全部核实，整项扣5）。合计95/100，管理文本预审，非正式APPROVED。关键GitHub路径/HEAD及QA12对象来源已远端核实；原厂具体适用保证条件、实际KiCad/ngspice/FreeCAD/ESP-IDF/Windows权限及生产宿主不预判通过。
PQ01–04 PASS（独立目标/只增量/不复跑/共用约束）；PQ05 PASS（必要GitHub工程链接已核实，外部原厂资料作为核查输入而非已完成验证）；PQ06 PASS（固定HEAD）；PQ07 UNVERIFIED（具体器件保证边界、实际工具命令兼容及安全实现留待实际核查）；PQ08–09 PASS（写域互斥、无相互等待）；PQ10 UNVERIFIED（本地环境与权限）；PQ11–15 PASS（权限/真实性/验收/交付/失败退出文本）。
重构处理的风险：铜层授权与新ECO混淆（P0，已在文本隔离）；FW等待新契约形成串行（P1，固定现有契约）；账本损坏被误作初始化或QA根被误作生产授权（P0，明确拒绝与权限隔离）；重复历史包/全量测试（P2，增量交付）；宿主未选导致循环依赖（P1，隔离fixture与部署分离）。文本层未识别剩余P0/P1指令缺陷或V01–08已命中事项；但PQ07/10尚未完全核实，关键本地运行条件为PREFLIGHT_REQUIRED，不得假称全项通过。最终准入需实际前置检查记录，未知条件不得执行相关操作。工程缺陷本身不等于提示词缺陷。未授权内容保持待审批。无额外关键业务问题需询问负责人。
