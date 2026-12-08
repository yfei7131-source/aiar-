# IC01-R1-M 双窗口任务规划与提示词
DEC-29～36 OWNER_AUTHORIZED / PREFLIGHT_REQUIRED / LOCAL_EXECUTION_UNVERIFIED

## PROMPT-QA V1.0文本预审
两窗口均按唯一目标、职责、固定版本、独立依赖和交付边界重构；未声称本地原生工具及所有模型判据已核实。A25 B15 C20 D20 E15=95/100（E技术正确性/实际环境待实查，非最终APPROVED）。PQ01–06、08–09、11–15文本检查符合；PQ07/10 UNVERIFIED，所有输入链接的目录内具体依赖须本地预检。无已知否决项，若前置不通过即阻塞，不可执行。未独立获得原始草案评分，不虚构优化前分数。联合调度无循环等待、写入域不同、00/01固定各自HEAD、06暂停。

# IC01-R1-M-00｜ZYD-HALO-00-MASTER
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/master-r5-r6-r3；起始HEAD 1db37ef340f7be0386f54af3e274f8d554732c5b。只写 engineering/master_r5_r6_r3/ic01_r1m_closure/；正式PCB、BOM、历史目录只读。输入：
- https://github.com/yfei7131-source/aiar-/tree/1db37ef340f7be0386f54af3e274f8d554732c5b/engineering/master_r5_r6_r3/ic01_r1k_closure
- https://github.com/yfei7131-source/aiar-/blob/d2cd80bd231419ca82fb305e58c864b41020b3cf/engineering/qa/ic01_r1l/R1L_DEFECT_AND_VERIFICATION_MATRIX.json
- https://github.com/yfei7131-source/aiar-/tree/d2cd80bd231419ca82fb305e58c864b41020b3cf/engineering/qa/ic01_r1l
- https://github.com/yfei7131-source/aiar-/blob/3a33999549dc636de5f0bb83446d18856c6ac020/engineering/me/ic01_r1l/SIGNOFF.json
- https://github.com/yfei7131-source/aiar-/blob/91e7002316ba14df88d6ef40b8f2a89a1e5cabc6/sourcing/ic01_r1l/SIGNOFF.json
共同约束（各窗口独立执行）：继承中央验收及DEC-29～36：https://github.com/yfei7131-source/aiar-/blob/bf7def11fdc30d872b2e6f274ac779dfe4d95531/research/INT-02/CR01-R5-R6-R3/IC01-R1-L/CENTRAL_REVIEW.md；PROMPT-QA V1.0：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md。先 git fetch origin --prune，核验固定Commit/关键Blob、实际工具版本、权限、清洁工作树；版本漂移或关键输入缺失则BLOCKED，禁止自动rebase/覆盖。记录输入SHA256、实际命令/退出码/日志；只做定向增量，使用隔离工作树，禁止正式ECO/正式布线/正式BOM或结构冻结、采购付款、制造、生产部署、生产密钥及真实账本、PR合并、INT-03；不改main及其他窗口。继承D01–D09/D09-W01，38门禁6/29/1/1/1、D08-B未批、T02 OPEN、M09 FAIL、CMRR/实体DET/SOA BLOCKED、DEC-11未选、SNAP-1 BLOCKED；KiCad9.0.9主平台、嘉立创仅辅助候选、01005下限/禁008004、普通通孔优先/POFV另批/不提前HDI，四电池及原产品接口不变，≤50g/<40g优化、光学6–8g、A0≤3000元目标2000元。不可自授新阈值。独立于另一窗口，不等待对方。交付只含增量源码、网表/测试、原始证据、缺陷矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、远端HEAD/Blob核验；原始失败和NOT_RUN/BLOCKED保留；仅推本窗口分支，若权限不足交付本地包并如实标注。自动ZIP及外部同名.zip.sha256，外部摘要基于最终ZIP字节计算，不放入自身。
目标：关闭或明确阻塞六项R1L-HW缺陷，输出可独立复验的电源隔离候选，不做整机重新设计。
M01 用原始QA刺激复现两P0，锁定基准波形/网表/模型，禁止缩窗或修改负载掩盖失败。建立输入功率=负载+转换/静耗+储能变化的账本，核算38.1mA限流、1V8 LDO及3V3 DC-DC；保留100/120/180mW与历史M09分别记录。研究更高效率转换、负载分级或合理拓扑；限流提高只能在电芯/保护/SOA有保证且获批准后采用，不以增大电容掩盖持续亏电。各候选用原生ngspice延长至明确稳态或失效（至少复现200ms；继续延长直到储能与功率平衡可证明），报告电压、电流、能量、负载、收敛/步长敏感性。可持续功率上限按模型条件提案，不冻结D08-B。
M02 K03D-CHATTER/TPD：比较修正阈值/迟滞、线性栅极控制或专用理想二极管候选，使用同一工况，保留40/100/250mA正向负载及10uF/47uF原QA电容、负载阶跃；报告门极波形、振荡频率、导通损耗；保留四支路TB6反向峰值<10mA历史门禁，延迟150/250/400/600ns、50mV/us及QA原温度/容差压力，典型值不冒充保证值；若缺保证数据保持BLOCKED。不得用理想开关隐藏振荡。
M03 K02B-CH2/POR/VPOR：复验原D1–D7与双故障刺激、正常3.8V全容差（R_VM/U12/U38/VOS）、U40 POR min/typ/max及U39低于VPOR不保证状态，覆盖USB/调试器异步反灌；核查厂商资料版本，输出固件接口变化提案但不修改FW；历史CMRR压力及安全判据不放宽。
M04 对可行候选按电气安全、体积、功耗、可采购性、同版增量成本比较；引用ME前置U39间隙/走线风险与SCM成本锁，禁止虚构报价或重跑机械全量，若无合格候选则保留反例和根因，不宣布通过。提交独立可执行验证脚本及完整波形/网表（原生工具、实际退出码，失败保留）。模型通过与实体BLOCKED分列。
交付 ZYD_HALO_IC01_R1_M_00_MASTER.zip + 同名.zip.sha256。SIGNOFF须逐项列6缺陷、历史门禁、改动范围、复验命令、候选选择依据、未批准事项。

---

# IC01-R1-M-01｜ZYD-HALO-01-QA
仓库 https://github.com/yfei7131-source/aiar-；分支 agent/qa-02；起始HEAD d2cd80bd231419ca82fb305e58c864b41020b3cf。只写 engineering/qa/ic01_r1m/；06源代码固定只读，不修补被测对象。输入：
- https://github.com/yfei7131-source/aiar-/tree/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03
- https://github.com/yfei7131-source/aiar-/blob/374018b7bfbea621a95bfebc5d33f70ca6fcb2b9/engineering/eda/EDA-03/SIGNOFF.json （Blob 1a3aed3c74c74a0af0d2c6c454a4946035298ca1）
- https://github.com/yfei7131-source/aiar-/tree/c51f9415c79f1afb8b3e1d0a0587782ad4c24cff/engineering/eda/EDA-03
- https://github.com/yfei7131-source/aiar-/tree/cd3b0286058216b677f15274216e540a536da3e2/engineering/qa
共同约束（各窗口独立执行）：继承中央验收及DEC-29～36：https://github.com/yfei7131-source/aiar-/blob/bf7def11fdc30d872b2e6f274ac779dfe4d95531/research/INT-02/CR01-R5-R6-R3/IC01-R1-L/CENTRAL_REVIEW.md；PROMPT-QA V1.0：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md。先 git fetch origin --prune，核验固定Commit/关键Blob、实际工具版本、权限、清洁工作树；版本漂移或关键输入缺失则BLOCKED，禁止自动rebase/覆盖。记录输入SHA256、实际命令/退出码/日志；只做定向增量，使用隔离工作树，禁止正式ECO/正式布线/正式BOM或结构冻结、采购付款、制造、生产部署、生产密钥及真实账本、PR合并、INT-03；不改main及其他窗口。继承D01–D09/D09-W01，38门禁6/29/1/1/1、D08-B未批、T02 OPEN、M09 FAIL、CMRR/实体DET/SOA BLOCKED、DEC-11未选、SNAP-1 BLOCKED；KiCad9.0.9主平台、嘉立创仅辅助候选、01005下限/禁008004、普通通孔优先/POFV另批/不提前HDI，四电池及原产品接口不变，≤50g/<40g优化、光学6–8g、A0≤3000元目标2000元。不可自授新阈值。独立于另一窗口，不等待对方。交付只含增量源码、网表/测试、原始证据、缺陷矩阵、SIGNOFF.json、MANIFEST.json、SHA256SUMS.txt、README、远端HEAD/Blob核验；原始失败和NOT_RUN/BLOCKED保留；仅推本窗口分支，若权限不足交付本地包并如实标注。自动ZIP及外部同名.zip.sha256，外部摘要基于最终ZIP字节计算，不放入自身。
目标：独立判定v3.2.7 PROOF-01～04及受影响历史回归；仅提交Stage1准入建议，不自行放行。
Q01 校验候选完整运行时依赖（SIGNOFF的10模块哈希及bundle、实际工具链fingerprint），从固定旧QA脚本复现v3.2.6原反例，再在v3.2.7相同刺激复验；失败复现不了如实说明，不用开发者自测替代独立QA。使用临时隔离副本与测试密钥，禁止真实账本。
Q02 分别注入temp write/file fsync/replace/directory fsync/cleanup叠加故障；检查零字节证明、旧证明保护、barrier残留、重启恢复、重复恢复、并发/锁顺序、checkpoint/ledger互相pending和seal状态。原子性、fail-closed及恢复一致性均须有实际证据；任何不确定状态不得返回可信DURABLY_COMMITTED或允许消费。覆盖原7 CLI入口相关路径，核实真实目标/身份/证明绑定，无权限越界。
Q03 POSIX/WSL2及Windows NTFS分别运行；实际原生环境缺失则对应BLOCKED，不能用mock冒充Windows；真实物理断电NOT_RUN。Windows生产始终BLOCKED。复跑v324/v325/v326受影响历史测试及v327新增测试，保留原始36/38（含2项版本硬编码断言）和实际退出码；仅在QA副本新增等价语义断言证明版本差异与安全行为独立，不修改原测试或改写失败。
Q04 独立构造故障边界反例、确认旧版缺陷无回归；每个PROOF项分别PASS_SCOPED/REWORK/BLOCKED，明确平台范围、原始与独立测试数、缺陷等级和重现命令。关键反例、原生环境/依赖未验证或历史安全回归未排除均不得建议Stage1通过。Stage2–7、生产部署保留BLOCKED。不得执行00电源任务。
交付 ZYD_HALO_IC01_R1_M_01_QA.zip + 同名.zip.sha256。提交独立测试源码、故障注入日志、原始结果、准入建议及可复验命令，禁止修补06候选。
