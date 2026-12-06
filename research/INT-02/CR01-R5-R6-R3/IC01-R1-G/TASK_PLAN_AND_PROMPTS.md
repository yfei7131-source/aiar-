# IC01-R1-G｜增量复验与EDA最小安全整改

日期：2026-12-07。依据负责人对上一轮建议回复“好的”，按建议范围推进任务规划：DEC-05 EDA最小整改、DEC-07 INFRA方案研究、DEC-08 成本继续优化；DEC-06仅独立白名单验证，不授权任何正式铜删除。上述为对简短同意的限定解释，非新增采购、生产部署、签名或正式布线授权。
状态：PLANNED / PREFLIGHT_REQUIRED。仅允许执行各窗口前置只读核查；通过相应本地工具、权限及依赖检查后方执行限定工作。不得将计划或提示词评分等同工程验收。
中央基线 d22129ca7142799cec3e318adcb7e4975ddd4ba1；R1-F输入锁仍保留。历史评分82/100、AR40%、A0 75%、2/11=18.2%；38正式门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED；SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。

## COMMON｜每个窗口共同执行约束

仓库：https://github.com/yfei7131-source/aiar-
中央验收：https://github.com/yfei7131-source/aiar-/blob/d22129ca7142799cec3e318adcb7e4975ddd4ba1/research/INT-02/CR01-R5-R6-R3/IC01-R1-F/CENTRAL_REVIEW.md
冻结规则：https://github.com/yfei7131-source/aiar-/blob/98622a5ba2def0882f2a435cea3d8b994c524ea1/research/PROMPT-QA/PROMPT_QA_V1.0.md
固定版本（只使用本任务需要的对象）：
- MASTER agent/master-r5-r6-r3 32aa4c89694ee1cde41ece02cd264523a6ecfe06
- QA agent/qa-02 bbb89bd6053854618cdcb22d39d3e9f0dfaeba95
- FW agent/fw-02 329b4a60ae3851d9345cb4744887153e38ed91ac
- SW agent/sw-02 6b7d4934c4ec42394aa3d0737991bcefb84baadf
- ME agent/me-02 639b3ad58441489aed3ab9429f6ce163c26e34a1
- SCM agent/scm-02 d43bdfb9eb03d4ea22689597ebfb226196ce73a4
- EDA agent/eda-03 215e90f86ca5869c6278d7cc8cea434b7d8d9e04
- INFRA agent/infra-r1f 7aa00eecc97f924b110226147537ca43a38f3897

使用各自独立worktree。先git fetch并只读核对所需commit、当前写入分支HEAD、工作区洁净、原生工具版本和实际权限；如有漂移/缺权限/缺关键输入，禁止reset、覆盖或假造，记录BLOCKED并仅做不依赖缺项的授权工作。固定输入不得改写。各窗口只写本窗口分支、指定目录；不合并PR、不创建额外PR、不强推、不改main、不正式布线、不冻结、不采购/付款、不投板、不碰生产私钥。00/02/03暂停写入。保留D01–D09、D09-W01、DEC-01–04、D08-B未批准包络、M09 FAIL/T02 OPEN、历史XTAL_P未授权删除及所有门禁。既有测试不重跑，除修复受影响路径与必要安全回归。真实原生测试记录命令/版本/输入hash/退出码/输出；不可执行为BLOCKED或NOT_RUN。测试fixture不得冒充生产凭证。
每窗口结束仅交付真实新增/修改源码、必要固定输入索引及证据、SIGNOFF.json（任务、输入commit/hash、测试、缺陷、剩余阻塞、verdict），自动打包指定ZIP，内含MANIFEST.json与SHA256SUMS.txt，外部另出同名.zip.sha256；主清单明确自引用排除规则。正常非强制推送自身分支，核对远端HEAD及关键Blob；失败保留本地证据并如实报告。不重复输出历史包。

## 01_QA｜IC01-R1-G-01

唯一目标：独立判定R1-F硬件/铜层/固件候选的新增问题，输出精确反例和可审批清单。只写agent/qa-02的engineering/qa/ic01_r1g/（新增目录），不得改生产源码。
固定MASTER证据：https://github.com/yfei7131-source/aiar-/tree/32aa4c89694ee1cde41ece02cd264523a6ecfe06/engineering/master_r5_r6_r3/ic01_r1f_closure
固定FW证据：https://github.com/yfei7131-source/aiar-/tree/329b4a60ae3851d9345cb4744887153e38ed91ac/firmware/docs/ic01_r1f
1. R1F-HW-CMRR-01：对照 https://www.ti.com/lit/ds/symlink/tlv9022.pdf 原厂保证条件、实际供电/共模轨迹、VOS/CMRR相关性和电阻/基准/迟滞/温度保证值，独立复算最坏角并只复跑受影响ngspice工况。验证Vfall>3.05V、Vrise<=3.10V、3.12V可靠释放及真实启动边界；3.10078V反例未证明排除前不得通过，不能以典型参数替代保证值。保留F03最差7.4mV裕量、100/120mW反例及实体阻塞。
2. 独立核对R1F_COPPER_CLEANUP_WHITELIST.json的3 via+9 stub全部UUID、板、网、坐标、对象哈希、拓扑；使用独立副本KiCad9前后DRC及连通性对比，非白名单零变化；给出逐对象可审批动作及反例。原dog-bone禁止，历史XTAL_P删除只记录，不追溯授权。正式铜层零写入。
3. 核对FW实际源码及硬件契约增量；依据BQ27427原厂TRM https://www.ti.com/lit/ug/sluucd5b/sluucd5b.pdf 和实际适用版本，构造OCVTAKEN新鲜性、SOFT_RESET异步完成/超时/重试、真实RTC/NV边界反例；只运行新增或受影响测试，保持既有25/25中央结果。无实板/SDK不宣称物理通过。
输出逐缺陷PASS/REWORK/BLOCKED、铜层待审批矩阵及独立复验记录。06新版代码独立QA另设后续任务，不等待、不自签生产准入。
ZIP：ZYD_HALO_IC01_R1_G_01_QA.zip。

## 04_ME｜IC01-R1-G-04

唯一目标：签认MASTER固定R1-F ECO机械公差与质量，写agent/me-02新增engineering/me/ic01_r1g/，正式硬件不写。
固定输入：https://github.com/yfei7131-source/aiar-/tree/32aa4c89694ee1cde41ece02cd264523a6ecfe06/engineering/master_r5_r6_r3/ic01_r1f_closure （PLACEMENT_AND_HEIGHT_R1F.csv、R1F_HARDWARE_ECO_MATRIX.json、UPDATED_BOM.csv）；三板及CAD从同一固定MASTER树获取。
只核查U19 TLV9022DSGR WSON-8、分压电阻/旁路电容及C_FG_VDD_R迁移及其他实际变更对象的最大封装厚度、焊接公差、FPC/结构/装配变形、热路径及净距；0.23mm为名义含锡膏结果，不能替代最坏组合。按对象差分执行FreeCAD 1.1.3必要增量碰撞及质量复算；记录受影响对数、最坏净距、排除项、质量增量。W0-SLA/W1-TR90互斥，分别计算含8%裕量，不叠加减重；保留光学6–8g、整机<=50g硬门禁/<40g优化、结构/电池净减重2–3g，模型非称重。不重新研究结构路线、不改PCB。输入或保证厚度缺失则BLOCKED。
ZIP：ZYD_HALO_IC01_R1_G_04_ME.zip。

## 05_SCM｜IC01-R1-G-05

唯一目标：按固定MASTER最终候选重新计算同版A0真实QTY=1现金预算及RFQ实际状态。写agent/scm-02的sourcing/相关增量文件，不修改MASTER正式BOM。
输入：https://github.com/yfei7131-source/aiar-/blob/32aa4c89694ee1cde41ece02cd264523a6ecfe06/engineering/master_r5_r6_r3/ic01_r1f_closure/UPDATED_BOM.csv
上一轮模型：https://github.com/yfei7131-source/aiar-/blob/d43bdfb9eb03d4ea22689597ebfb226196ce73a4/sourcing/SCM_R1F_CASH_COST.json
逐项核对TLV9022DSGR、20k/13.7k 0402 0.1%、100nF、Samsung电容实际MPN/数量/MOQ/备件/最大厚度/保证值及16颗历史料；真实渠道证据带日期。2999.99+36.95=3036.94仅中央暂估，重新同版复算，不重复计费。税运、耗材240元完整保留，80元无证据不得扣；CD-ECO-02候选未批准，03拒绝。给出<=3000的证据化数量/询价优化路径及2000目标差距；QTY=5独立不替代单台。RFQ01–05仅通过已授权身份和已核实联系人询价；无渠道则WAIT_SEND，记录真实发送/回复/报价数，不虚构报价或采购。只执行新成本模型及受影响回归。
ZIP：ZYD_HALO_IC01_R1_G_05_SCM.zip。

## 06_EDA｜IC01-R1-G-06

唯一目标：修复固定v3.2.2三项生产安全机制缺口及模板漂移，形成独立候选，非生产准入。写agent/eda-03的engineering/eda/EDA-03/及其直接相关skill调用入口；正式PCB、契约、INFRA配置均只读。
固定代码：https://github.com/yfei7131-source/aiar-/tree/215e90f86ca5869c6278d7cc8cea434b7d8d9e04/engineering/eda/EDA-03
固定缺陷证据：https://github.com/yfei7131-source/aiar-/blob/7aa00eecc97f924b110226147537ca43a38f3897/engineering/infra/ic01_r1f/evidence/M04_V322_SCHEMA_AND_VERIFIER_AUDIT.json
仅针对GAP-V322-M04-01..03、OBS-04。先冻结候选协议差分及入口清单，建议版本v3.2.3（非已发布版本）。实现：
- 受签名保护的target_class、授权/目标/路径哈希绑定；测试目标与正式目标互斥，规范化路径、别名/链接及跨入口一致拒绝；旧schema或未知类在生产写入fail closed，不靠文件名或前缀授权。
- 测试/正式授权命名空间由验签后的字段强制关联；连续防重放账本不清空，跨类别复用及重放拒绝；不破坏现有原子回滚、路径隔离、锁铜及网表规则。
- 平台能力凭证与正式目标准入凭证独立受保护、可信角色及签名校验、绑定实际版本和目标hash；平台凭证不得授权正式布线。受控测试阶段不得循环依赖尚未签发的平台凭证；测试只依据独立签名测试授权与隔离路径，正式写入必须另满足平台和正式目标准入及正式任务授权。签名角色和信任链变更若超既有授权，提交方案并BLOCKED，不自行创造生产签名权。
- 模板严格通过真实validator，明确测试fixture与生产凭证；审计记录包含target_class/admission_stage/approval_namespace、实际凭证hash及拒绝原因。
仅用隔离合成目标和测试密钥运行新增正负向矩阵：缺字段/篡改签名、跨类跨路径跨入口、凭证互换/缺失、旧schema、重放、模板漂移、失败零写入、原子回滚、受保护对象不变及受影响既有安全回归。Windows/NTFS/DrvFs无法执行则标记NOT_RUN。提交候选接口及兼容性差分给中央；不得自产生产密钥、伪造QA凭证、实际部署、接触正式目标或自签准入。
ZIP：ZYD_HALO_IC01_R1_G_06_EDA.zip。

## INFRA｜IC01-R1-G-INFRA

唯一目标：提出真实可落实的独立宿主隔离与持久化方案，非部署任务。写agent/infra-r1f的engineering/infra/ic01_r1g/；只读宿主探测，不变更系统权限、挂载、账本、信任根。
固定输入：https://github.com/yfei7131-source/aiar-/tree/7aa00eecc97f924b110226147537ca43a38f3897/engineering/infra/ic01_r1f
针对同一Windows会话可wsl -u root、DrvFs可写、重启持久化与独立管理员问题，列出现实威胁模型及主机信任边界。比较独立管理的原生Linux/独立VM等可落地方案，核查权限与资源可用性（未知则UNKNOWN）；明确受信宿主管理员的责任，不能声称在宿主管理员不可信时WSL内部权限足以隔离。给出最小成本方案、只读基线/执行器、独立写目标、持久账本、重启恢复、离线签名及带外公钥核验、后续独立QA正负向验收和回滚方案。仅做当前已有权限的非侵入性预检；禁止主动尝试提权、重启、清账、装公钥或部署生产。与06只共享接口要求；不等待新版完成即可交付方案，正式部署须另行批准且新版独立QA通过。
ZIP：ZYD_HALO_IC01_R1_G_INFRA.zip。

## 执行顺序与准入

五窗口可并行做各自独立任务；01/04/05只读R1-F固定候选，不等待06；06与INFRA分别交付候选及方案；后续中央独立验收后另行安排01对新版EDA复验、00针对实证缺陷定向整改及负责人铜层二次审批。不得将06候选完成等同阶段1新版准入；阶段2生产BLOCKED，3–7 BLOCKED。

## PROMPT-QA V1.0 审查记录

原输入为上一轮任务建议而非完整提示词，原始分不适用，不虚构优化前分数。当前文本以冻结19个实际列明二级条目计100分（冻结文件标题误称20，不改动规范）。
文本层复评A 25/25、B 15/15、C 20/20、D 20/20、E 16/20（扣4：本地实际工具及独立权限未核实），合计96/100为管理文本预审分，不是工程验证。PQ01–09、11–15在文本/远端证据范围通过；PQ10 UNVERIFIED（本地运行环境），实际工具及权限需窗口前置核查；外部数据手册适用条件属于执行验证，不预判技术通过。无已识别文本P0/P1或否决项；关键本地权限/环境仍待证实，最终准入 PREFLIGHT_REQUIRED，不能宣称完整APPROVED。独立前置核查通过才执行相应授权任务；失败则BLOCKED。共同写域互斥、固定输入无循环等待。规则原文计数笔误等待负责人另行批准修订。
