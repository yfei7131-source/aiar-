# IC01-R1-I｜四窗口增量独立验收及检查点安全整改
2026-12-07。中央基线 8f14d2df57714ff449b253a1c3ef94d9b707c3d3。
状态 OWNER_CONCURRENCE_SCOPED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED。
负责人对上一轮推荐方案回复“好的”；仅解释为同意下一轮限定验证和整改安排，不视为对正式ECO、最终BOM、采购、生产、额外铜层改动的独立审批。
- DEC-12：H00-B候选进入独立QA/ME/SCM验证，禁止正式合入。
- DEC-13：Option C 0402 0.1%仅隔离空间布局研究、电气复核与供应验证；04只写自身研究目录，不修改MASTER候选；未来工程布局及正式采用另批。
- DEC-14：APG 3mm局部避让仅机械及热管理验证，不冻结结构。
- DEC-15：06仅修复R1H-EDA-CHECKPOINT-01及受影响安全回归。
- DEC-16：01/04/05/06并行；00/02/03暂停写入，INFRA继续BLOCKED。
未选择事项保持待审批。D08-B、CD-ECO-02、最终SCM数量/替代料采纳、H00-B正式铜层、Option C正式布局、结构冻结及DEC-11宿主选择未获新增授权。

## COMMON
仓库：https://github.com/yfei7131-source/aiar-
中央R1-H验收：https://github.com/yfei7131-source/aiar-/blob/8f14d2df57714ff449b253a1c3ef94d9b707c3d3/research/INT-02/CR01-R5-R6-R3/IC01-R1-H/CENTRAL_REVIEW.md
冻结规范：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
固定HEAD（各窗口只取所需）：
00 agent/master-r5-r6-r3 cd3015648d24e9dcad156cdf813907c7d0162c7d
01 agent/qa-02 3d1cf2ff1334ef8740366ea6d895a715c7082e5d
02 agent/fw-02 0ca5e6a92f374685f47fc159b5b1de563b187904
03 agent/sw-02 6b7d4934c4ec42394aa3d0737991bcefb84baadf
04 agent/me-02 79fe8d93ffc64ab32f90aedfb08dce5acf35b82e
05 agent/scm-02 77eab5842f4807211f9f505b57e771554f22ac5c
06 agent/eda-03 11ff5973df46d33e61364cec86d9f7558e218fbd
INFRA agent/infra-r1f dd1b01071df9e600a7c5b3b7774a1f2934a8af89
独立铜层清理提交 bbb4ee3d46d0f6fe2199a4b716148a5e0646220f；前版MASTER 32aa4c89694ee1cde41ece02cd264523a6ecfe06。
先git fetch并只读核对所需commit、文件hash、当前分支HEAD、worktree洁净、工具版本/许可/权限和写域。独立工作树；固定输入不变。通过前置检查方可执行对应项；漂移、缺工具/权限/数据则BLOCKED或NOT_RUN，禁止reset/覆盖/强推/伪造；不依赖缺项的授权任务继续。不将计划文本当作本地已启动或已准入。只写自身分支指定范围，正常push并回读实际HEAD/关键Blob，不创建或合并PR，不改main。禁止正式自动布线、非授权铜层修改、投板、采购付款、生产部署、生成/读取生产私钥、安装生产公钥、迁移真实账本。
继承D01–D09/D09-W01/DEC-01–11及已批限定范围，普通通孔优先、POFV另批、01005最小常规封装、008004禁止；A0单台现金<=3000元、目标2000；整机<=50g硬门禁/<40g优化、双目光学6–8g、结构/电池净减2–3g。M09历史2.330011V FAIL、新H报告0.327858V FAIL分别保留并核实工况；T02 OPEN；100mW候选/120mW失败保留；D08-B具体包络未批。38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、AR40%、A0 75%、正式2/11=18.2%、历史82/100不变；SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。
只新增反例、受影响回归及尚未独立验证的指定候选。交付真实源码/原生文件/证据、固定输入hash索引、命令/工具版本/退出码/结果、SIGNOFF.json逐项裁定、阻塞与审批项，自动生成各窗口指定ZIP及内部MANIFEST.json、SHA256SUMS.txt（明确自引用排除），外部同名.zip.sha256。禁止重复打包旧ZIP；必要fixture最小化。远端失败仍交真实本地包。区分原生、模型、主机、目标编译及实物。无工具不得冒充验证。

## 01_QA｜IC01-R1-I-01
唯一目标：对固定H00-A/H00-B与FW新候选做独立工程签认。仅写agent/qa-02新增engineering/qa/ic01_r1i/，生产源码只读。
固定依据：
- https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00A_DEC06_R1_ATOMIC_COPPER_CLEANUP_REPORT.json
- https://github.com/yfei7131-source/aiar-/blob/3d1cf2ff1334ef8740366ea6d895a715c7082e5d/engineering/qa/ic01_r1g/R1G_COPPER_WHITELIST_APPROVAL_MATRIX.json
- https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_POWER_TOLERANCE_LEDGER_AND_RESULTS.json
- https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_U505F_DIVIDER_CLOSURE_STUDY.json
- https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_HARDWARE_ECO_AND_INTERFACE_DIFF.json
- https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/power_validation/netlists/h03_h00b_startup_lag_and_brownout.cir
- https://github.com/yfei7131-source/aiar-/blob/3d1cf2ff1334ef8740366ea6d895a715c7082e5d/engineering/qa/ic01_r1g/qa_r1g_bq27427_persist_counterexamples.c
- https://github.com/yfei7131-source/aiar-/blob/0ca5e6a92f374685f47fc159b5b1de563b187904/firmware/docs/ic01_r1h/FW_SIGNOFF.json
- https://github.com/yfei7131-source/aiar-/blob/0ca5e6a92f374685f47fc159b5b1de563b187904/firmware/tests/test_ic01_r1h_remediation.c
- https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/contracts/HARDWARE_INTERFACE.json
1. 铜层最终签认：固定清理提交及H最终MASTER双锚；与32aa4c89、QA 12对象清单比对UUID/canonical hash/板/网/坐标/拓扑；确认仅3via+9stub删除、非白名单零变更、PCB3字节不变；KiCad9.0.9独立DRC/ERC/网表一致性前后差分，338/86/0及815未连接/189警告仅预期，以实际报告为准。既有dog-bone禁止、XTAL_P历史未经授权事实不回溯改变。H00B隔离与正式清理候选严格分开；不修改任何正式铜层。
2. 电源：核实R1F-HW-CMRR-01的原厂保证适用性（实际VS/VCM、VOS/CMRR、REF35250精度/温漂/线性负载调整/启动稳定性、真实开漏输出与传播延迟）；50dB/60dB压力不能冒充3.08V原厂保证。复算新误差账本，ngspice42针对失败角和R1H-HW-REF-DYNAMIC-01：正常运行且RC已充电后REF瞬时失效、短时跌落/恢复、3V3与VSYS非同步、实际负载门限/POR/供电边界，明确是否出现危险释放及持续时间。要求Vfall>3.05V、Vrise<=3.10V、3.12V可靠释放、0–60°C保证范围，不放宽。复核F03 3.02158V/5.738us及6us候选余量，M09两版模型/负载/初态差分，保留实体时序及D08-B未批。
3. Option C仅独立电气模型及参数可行性：核实16×0402 0.1% 20k/200k/187k及4×3M迟滞、漏电/误差/功耗/反向瞬态与142.5uA静态；不可将未布局方案签为真实PCB通过，不复跑04空间任务，不等待04/05交付。
4. 固件：原始QA六反例保持不变，独立复编新源码验证0/6复现及新增异步/复位窗口/低压掉电边界；核对正向断言而非仅“未触发”；真实ESP_PLATFORM RTC/NVS/ISR安全、SDK目标构建和实际链接路径可用则验证，缺失BLOCKED，不用stub/ELF冒充烧录镜像。对比旧v1.6.0与H00-A v1.6.1实际硬件契约；新H00-B契约未批，协议v1.1.0不变。仅受影响回归，保留已通过31/31及18/18范围。
5. 输出逐项PASS_SCOPED/REWORK/BLOCKED及新增反例证据、正式铜层最终签认、隔离候选是否可提交正式ECO审批。06新版EDA待中央后续固定版本独立任务；本轮不等待，不替代QA正式签名。
ZIP ZYD_HALO_IC01_R1_I_01_QA.zip。

## 04_ME｜IC01-R1-I-04
唯一目标：H00-B局部机械/热管理和Option C隔离空间可行性。写agent/me-02新增engineering/me/ic01_r1i/；00正式及隔离工程均只读，仅在本窗口独立研究副本改变候选空间布局，禁止提交到MASTER工程路径。
输入：
https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_U19_APG_TOLERANCE_PROPOSAL.json
https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_HARDWARE_ECO_AND_INTERFACE_DIFF.json
https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_U505F_DIVIDER_CLOSURE_STUDY.json
https://github.com/yfei7131-source/aiar-/tree/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/isolated_h00b_candidate
1. 只检查345封装隔离候选中7新增封装、迁移电阻、U38 DSBGA封装实际最大尺寸/焊接/装配，局部FPC和结构边界、最坏公差及热源距离；不重跑全板碰撞研究。
2. APG_R延伸3mm候选：用FreeCAD1.1.3等真实可用工具，核查-0.055mm至+0.110mm候选最坏净距、绝缘/压缩/热扩散连续性及装配；热仿真条件不足则报告模型与缺失实测，不声称温升通过。计算-0.002g候选及实际质量增量，W0/W1分别算8%裕量，光学6/7/8g预算明确同口径。
3. Option C仅机械空间研究副本：16×0402及4×3M迟滞元件位置、最大外形/焊盘占位、边界、FPC和器件净距；可提供隔离CAD/PCB占位副本和坐标表，不生成正式铜层、不实际布线、不修改正式设计。电气路由可行性和独立QA后续待验证；MPN不确定按有据的最大包络或BLOCKED。独立签认既有H00-B，不把自己新增的Option C研究当作独立电气验收。05无需等此布局即可先按元件清单核算；新数量变化后续增量同步。
ZIP ZYD_HALO_IC01_R1_I_04_ME.zip。

## 05_SCM｜IC01-R1-I-05
唯一目标：分版本、同口径核算H00-B及Option C候选成本并查明制造/供货证据。写agent/scm-02 sourcing/新增或直接受影响文件；MASTER BOM只读。
输入：
https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_HARDWARE_ECO_AND_INTERFACE_DIFF.json
https://github.com/yfei7131-source/aiar-/blob/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/H00B_U505F_DIVIDER_CLOSURE_STUDY.json
https://github.com/yfei7131-source/aiar-/blob/77eab5842f4807211f9f505b57e771554f22ac5c/sourcing/SCM_R1G_CASH_COST.json
https://github.com/yfei7131-source/aiar-/tree/cd3015648d24e9dcad156cdf813907c7d0162c7d/engineering/master_r5_r6_r3/ic01_r1h_closure/isolated_h00b_candidate
1. 分开核算H00-A正式清理、H00-B隔离ECO、H00-B+Option C研究候选；以真实同版器件清单、数量、MPN、MOQ、备件、税运、耗材及制造报价核对增量46.57/22.51元；3045.86/3068.37与3086.21/3108.72只是此前跨版本估算，不直接冻结。无重复扣费/加费，保留240耗材及80不扣、CD-ECO-02待批、03拒绝、2999.29未批。QTY1与QTY5分开。
2. REF35250YBHR DSBGA原厂封装/高度、真实可订量、焊盘与装配能力、良率/钢网/返修/制造成本、普通通孔约束下可制造证据；无法证明则BLOCKED；REF3425备选需电气/高度签认，不擅自替代。查16×0402 0.1%及4×3M迟滞料真实MPN/保证参数/库存/价格/替代兼容性，禁止1%直接等价。含新增电流对预算的影响仅有据核算。
3. 给出<=3000硬门禁的真实节省路径及2000目标差距，保留无MPN变更数量优化优先。RFQ01–05仅经既有已授权渠道及核实联系人发出；无则WAIT_SEND，真实发送、回复、报价数及日期。不采购、付款、不批准新替代或冻结BOM。只复跑新增成本测试与受影响回归，输出分场景BOM、供应/制造证据和待审批矩阵。
ZIP ZYD_HALO_IC01_R1_I_05_SCM.zip。

## 06_EDA｜IC01-R1-I-06
唯一目标：R1H-EDA-CHECKPOINT-01最小闭环，建议v3.2.5候选（非已发布）。写agent/eda-03 engineering/eda/EDA-03/及必要直接入口，正式PCB/契约/INFRA只读。
固定源码：
https://github.com/yfei7131-source/aiar-/blob/11ff5973df46d33e61364cec86d9f7558e218fbd/engineering/eda/EDA-03/tools/halo_trust_core.py
https://github.com/yfei7131-source/aiar-/blob/11ff5973df46d33e61364cec86d9f7558e218fbd/engineering/eda/EDA-03/tests/test_v324_ledger_and_qa_root_matrix.py
https://github.com/yfei7131-source/aiar-/blob/11ff5973df46d33e61364cec86d9f7558e218fbd/engineering/eda/EDA-03/V324_CANDIDATE_LEDGER_AND_QA_TRUST_ROOT_DELTA.json
中央反例见COMMON报告。
1. 仅修检查点封存连续性：同序号仅允许完全一致的封存状态幂等（不得追加不同内容）；新序号须验证已封存历史前缀连续性、ledger身份及可信旧检查点。拒绝不同历史、回滚、缺失、不完整与异常状态。读取和封存必须在真实一致性锁/事务边界中，跨进程竞争与fsync失败保守拒绝，保留证据和可恢复事务，不吞错或自动重置。
2. 在隔离合成账本用中央反例回归，验证同序号异链拒绝、新序号历史不连续拒绝、合法幂等/合法追加、缺失或损坏检查点、竞争/异常退出/崩溃恢复、持续识别已消费身份及目标零非法写入。核实各实际调用入口与恢复逻辑一致；只复跑受影响的v3.2.4安全、双根、凭证和事务测试，未受影响历史49/49保留原证据。区分底层探针与完整入口验证。
3. 保持独立QA根、生产两类凭证、执行器摘要、目标分类、命名空间、签名、锁铜/原子事务及历史账本连续性。禁止生产账本迁移、真实宿主部署、生成/读取生产私钥、正式公钥安装、生产签认、正式布线。独立检查点信任域需INFRA另批，目前宿主未选。仅使用隔离测试密钥和数据；无本地工具则NOT_RUN。交付新版候选及独立QA复验最小矩阵，不自签Stage1通过，Stage2–7仍BLOCKED。
ZIP ZYD_HALO_IC01_R1_I_06_EDA.zip。

## 联合依赖与准入
四窗口读取固定H版、互不等待；01仅固定H00A/H00B/FW及Option C电气模型，04只做空间/热研究，05按固定清单分场景报价，06修复检查点。新版EDA待中央后续另行固定后安排01独立复验；Option C新布局/新料/正式ECO需后续联合核对与批准，不将本轮部分签认合成正式PASS。00/02/03暂停，INFRA BLOCKED。
PROMPT-QA V1.0：原输入是建议及“好的”，非完整提示词，不虚构原始评分。19个实际二级条目（冻结文本标题称20，计数笔误未修改）。文本联合预审A25(8/6/6/5)、B15(5/5/5)、C20(5/5/5/5)、D20(5/5/5/5)、E15(5/5/0/5)，95/100。PQ01–06/08–09/11–15在文本与已核实远端范围PASS；PQ07/10 UNVERIFIED（实际器件保证、原生工具及本机权限未完全核实），不得冒充APPROVED。原始潜在P0权限混淆：Option C布局明确限04隔离占位、正式工程不写；P1等待新版EDA及跨窗口依赖：拆为后续独立QA、各自固定输入；P2重复回归及旧ZIP：限定增量；P1成本跨版本：分别核算；P0压力仿真冒充保证：明确边界。文本无已识别P0/P1及否决项，最终PREFLIGHT_REQUIRED。仅通过实际前置条件后执行各授权项。没有额外关键问题须询问负责人。
