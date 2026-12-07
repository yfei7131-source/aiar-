# IC01-R1-K / EDA-04-CLI-EVAL-01 三窗口受控规划
2026-12-07。负责人对00电源整改、01独立QA、06嘉立创新官方CLI独立研究方案回复“好的”。仅登记限定执行同意；不解释为正式ECO、平台切换、生产部署、购买或额外管理员授权。DEC-21～24如需独立编号正式批准仍待确认，本轮不虚构逐项审批。管理基线636e68d36575f2aaa8029ec0abac9026f139c542。06研究分支已由中央创建自固定v3.2.6，原agent/eda-03保持。00/01/06独立并行，02/03暂停，04/05依赖触发，INFRA BLOCKED。LOCAL_EXECUTION_UNVERIFIED。

# ZYD-HALO-00-MASTER｜IC01-R1-K-00
唯一目标：R1-J电源未闭环项最小整改，隔离候选，不放宽判据。
仓库 https://github.com/yfei7131-source/aiar-
分支 agent/master-r5-r6-r3；HEAD 50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0；PR https://github.com/yfei7131-source/aiar-/pull/14
中央验收 https://github.com/yfei7131-source/aiar-/blob/2e23ce71136ff28bb63dc09e482a18410ae4c851/research/INT-02/CR01-R5-R6-R3/IC01-R1-J/CENTRAL_REVIEW.md
固定源：自身HEAD engineering/master_r5_r6_r3/ic01_r1j_closure/（原T01、T02B、T03、T04网表/波形/报告）；QA原反例 https://github.com/yfei7131-source/aiar-/blob/684702c7c579a6bedbdae02c00173506b032cdb8/engineering/qa/ic01_r1i/R1I_VERIFICATION_EVIDENCE.json。正式清理锚 bbb4ee3d46d0f6fe2199a4b716148a5e0646220f。仅新增 engineering/master_r5_r6_r3/ic01_r1k_closure/，历史及正式设计只读。
1. R1J-HW-STIMULUS-01：ngspice42先固定原D1–D7激励/初态/负载/采样时间窗；特别D3约500us跌落再恢复、D5 REF先失效约400us再棕断，复用原网表激励，原/新候选同口径。新增测试不得替代原反例。
2. R1J-HW-DOUBLEFAULT-01：双参考同时/错时失效及恢复，核实真实器件传播延迟、供电、失效默认态和最坏角；原2.63665V/1.311us反例须关闭，不用未批25us条件。Vfall>3.05V、Vrise≤3.10V、3.12V可靠释放、0–60°C；50/60dB模型压力不作原厂保证，实际CMRR/实物缺失继续BLOCKED。不得强制选择未验证器件。
3. Option C TB6四支路反向峰值最差76.5398mA，保持绝对值<10mA；-15mV稳态阻断、H05/TB7及正向压降、全温压和偏置/公差/寄生/开关动态受影响回归。保留静态改善，电荷量不得替代峰值；不布局正式板。
4. 仅回归受影响电源与接口，5.73us模型与物理DET分列；100mW候选/120mW FAIL，M09历史2.330011V、H00-B 0.327858V、R1-J H04 0.361824V分别FAIL；T02 OPEN。R1J-SCM-COST-01纠正成本算术，3108.72+102.38=3211.10仅暂加，输出新候选MPN/数量/最大尺寸/功耗/接口及真实差分，待05同版核算，禁止宣称预算达标。无权启动其他窗口。
执行前置：独立worktree，git fetch只读核实固定HEAD、输入SHA256、洁净状态、工具版本及权限；不重置、不覆盖、不强推、不换基线。缺失则对应项BLOCKED/NOT_RUN，独立可执行项继续。只写指定目录，正常push自身分支并回读HEAD/Blob；不合并PR、不改main。继承全部已批准决策及38门禁（6/29/1/1/1）、AR40%、A0 75%、2/11=18.2%、历史82/100；A0现金≤3000元目标2000，整机≤50g、<40g优化，光学6–8g，结构/电池净减2–3g，01005最小无源、禁008004，普通通孔优先、POFV另批。D08-B未批、DEC-11宿主未选、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。禁止正式ECO/布线/制造、采购、付款、生产部署、生产密钥及账本变更。自动交付指定ZIP、外部.zip.sha256、内部MANIFEST.json及SHA256SUMS.txt（明确自引用排除）、SIGNOFF.json（逐项裁定/阻塞/实际HEAD）、最小必要源码、原生输出、输入hash、工具版本/命令/退出码；CRC/路径安全/摘要复算。不得嵌套历史ZIP或虚构结果；push失败仍交本地真实包。
ZIP ZYD_HALO_IC01_R1_K_00_MASTER.zip。

# ZYD-HALO-01-QA｜IC01-R1-K-01
唯一目标：对固定v3.2.6候选独立安全验收，不生产写入、不等待00/06。
仓库 https://github.com/yfei7131-source/aiar-
分支 agent/qa-02；HEAD 684702c7c579a6bedbdae02c00173506b032cdb8；PR https://github.com/yfei7131-source/aiar-/pull/11
中央验收 https://github.com/yfei7131-source/aiar-/blob/2e23ce71136ff28bb63dc09e482a18410ae4c851/research/INT-02/CR01-R5-R6-R3/IC01-R1-J/CENTRAL_REVIEW.md
被测只读候选 c51f9415c79f1afb8b3e1d0a0587782ad4c24cff（agent/eda-03）；在该commit读取 engineering/eda/EDA-03/tools/halo_trust_core.py、tests/test_v326_dirfsync_durability_matrix.py、tests/test_v326_windows_ntfs_matrix.py及SIGNOFF.json。对照旧版2ea4779aef389d5b846d38280ea2cd12793d311e。只新增 engineering/qa/ic01_r1k/；不修生产源码、不替06签字。
1. 独立构造隔离有效账本/检查点，复现v3.2.5后置目录fsync EIO与同序重试错误；新版本文件fsync、replace、目录fsync分别故障，持续故障下封存/读取/消费拒绝、恢复真实同步后合法恢复、重启、并发、历史链断裂、同序异链、重复消费及目标零非法写入；原始错误码、前后摘要及真实执行证据。重点审查持久化证明本身的事务与恢复边界，不假设旧报告正确。
2. 原生KiCad9.0.9 CLI/WSL及Windows NTFS可用时跑受影响真实入口矩阵；明确底层/完整CLI、模拟崩溃/实断电差异。核实v3.2.5回归5/6 rc1的版本断言，保持原结果，独立验证版本感知断言及安全行为，禁止删失败或自称历史6/6。
3. 核对DEC-09独立QA根、凭证、摘要、目标绑定、路径/锁/事务、消费身份，禁止使用生产密钥/账本。给逐项PASS_SCOPED/REWORK/BLOCKED及Stage1技术建议；正式Stage1仍由中央裁定，Stage2–7 BLOCKED，formal_routing_authorized=false。发现反例交最小复现，不写06源码。不得把CLI研究分支当成被测版本。
执行前置：独立worktree，git fetch只读核实固定HEAD、输入SHA256、洁净状态、工具版本及权限；不重置、不覆盖、不强推、不换基线。缺失则对应项BLOCKED/NOT_RUN，独立可执行项继续。只写指定目录，正常push自身分支并回读HEAD/Blob；不合并PR、不改main。继承全部已批准决策及38门禁（6/29/1/1/1）、AR40%、A0 75%、2/11=18.2%、历史82/100；A0现金≤3000元目标2000，整机≤50g、<40g优化，光学6–8g，结构/电池净减2–3g，01005最小无源、禁008004，普通通孔优先、POFV另批。D08-B未批、DEC-11宿主未选、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。禁止正式ECO/布线/制造、采购、付款、生产部署、生产密钥及账本变更。自动交付指定ZIP、外部.zip.sha256、内部MANIFEST.json及SHA256SUMS.txt（明确自引用排除）、SIGNOFF.json（逐项裁定/阻塞/实际HEAD）、最小必要源码、原生输出、输入hash、工具版本/命令/退出码；CRC/路径安全/摘要复算。不得嵌套历史ZIP或虚构结果；push失败仍交本地真实包。
ZIP ZYD_HALO_IC01_R1_K_01_QA.zip。

# ZYD-HALO-06-EDA｜EDA-04-CLI-EVAL-01
唯一目标：实际接入最新可用嘉立创专业版官方CLI+Skill，对HALO隔离副本做A/B工程兼容性、效率及安全评估，非主平台切换。
仓库 https://github.com/yfei7131-source/aiar-
独立研究分支 agent/eda-cli-eval-r1；固定HEAD c51f9415c79f1afb8b3e1d0a0587782ad4c24cff。agent/eda-03 v3.2.6保持不动，01独立QA不等待本任务。只新增 engineering/eda/EDA-04-CLI-EVAL-01/；正式工程、EDA-03及契约只读。
正式三板固定输入 50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0（正式铜层锚bbb4ee3d46d0f6fe2199a4b716148a5e0646220f）；通过git ls-tree定位三板及规则、库、网表，核实正式文件hash与清理锚一致。不是H00-B/R1-J隔离电源候选。
官方来源：
https://github.com/easyeda/easyeda-client-cli
https://github.com/easyeda/easyeda-cli-skill
https://github.com/easyeda/using-easyeda-cli-to-design-pcb-with-ai
https://prodocs.lceda.cn/docs/cli-for-ai.md
https://lceda.cn/
1. 只读检测现有安装/版本/发行版/路径，CLI最低4.1.70、推荐4.1.118以上，以官方最新稳定版实际可用版本为准。仅经既有本机权限下载官方包/配置研究工作区Skill，记录版本/build/下载来源/摘要、Skill commit及许可。无授权安装权限、需管理员/登录/重启/联网上传时BLOCKED，不提升权限，不覆盖现有Skill或全局配置。Antigravity不支持Skill自动加载时直接读取SKILL.md，不假定Claude目录生效。
2. 按本机--help、doctor及内置doc发现API，国内lceda-pro/国际easyeda-pro；不猜命令。先公开最小fixture，独立会话、隔离本地工程、真实创建/读取/编辑/等待落盘与画布一致性/保存重开/导出净表、BOM、DRC及可用制造文件；只关闭自己创建的会话。不得把私有设计上传云端、公开分享、自动下单或调用未授权服务。若无法确保本地隔离，HALO数据不得进入工具。
3. 通过前置后，仅尝试HALO三板隔离副本的KiCad9.0.9导入；若格式不支持则记录BLOCKED，不手工重建后宣称无损迁移。逐板比对器件/引脚映射100%、网表零非授权差异、板框坐标及公差、层叠、铜层/过孔/自定义封装、规则（不弱化）、STEP干涉及保存重启读回。原正式338封装/86走线/0过孔/815未连接/189警告为历史基线，实际原生读数为准；不得以零规则错误冒充完成布线。只在合成fixture测试局部走线及逆向转换，不对正式板执行布线。
4. A/B用同一最小任务、相同输入与验收口径比较KiCad CLI/pcbnew和嘉立创CLI，记录实际耗时、命令次数、成功率、人工干预、可测Token（无遥测UNKNOWN）、原生输出。测试非法目标、会话误选、保存失败、重开/异常退出及原件hash不变。仅提出未来适配层能力矩阵及主/辅/不适用建议，不开发生产适配器，不修改v3.2.6，不替代QA。
执行前置：独立worktree，git fetch只读核实固定HEAD、输入SHA256、洁净状态、工具版本及权限；不重置、不覆盖、不强推、不换基线。缺失则对应项BLOCKED/NOT_RUN，独立可执行项继续。只写指定目录，正常push自身分支并回读HEAD/Blob；不合并PR、不改main。继承全部已批准决策及38门禁（6/29/1/1/1）、AR40%、A0 75%、2/11=18.2%、历史82/100；A0现金≤3000元目标2000，整机≤50g、<40g优化，光学6–8g，结构/电池净减2–3g，01005最小无源、禁008004，普通通孔优先、POFV另批。D08-B未批、DEC-11宿主未选、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。禁止正式ECO/布线/制造、采购、付款、生产部署、生产密钥及账本变更。自动交付指定ZIP、外部.zip.sha256、内部MANIFEST.json及SHA256SUMS.txt（明确自引用排除）、SIGNOFF.json（逐项裁定/阻塞/实际HEAD）、最小必要源码、原生输出、输入hash、工具版本/命令/退出码；CRC/路径安全/摘要复算。不得嵌套历史ZIP或虚构结果；push失败仍交本地真实包。
ZIP ZYD_HALO_EDA_04_CLI_EVAL_01_06_EDA.zip。

## PROMPT-QA V1.0
原输入为方案同意，原始评分N/A。三窗口各文本95/100，A25(8/6/6/5) B15(5/5/5) C20(5/5/5/5) D20(5/5/5/5) E15(5/5/0/5)，实际19二级项，冻结标题20笔误不改。PQ01–06/08–09/11–15在已核实文本范围PASS，PQ07/10 UNVERIFIED（原生工具、API、真实器件保证及本机权限）；PREFLIGHT_REQUIRED非全面APPROVED。V01–08未见已知文本否决；关键阻塞保留。潜在P0：研究分支污染正式EDA/私有设计上传/正式布线，已以独立分支、本地隔离与只读正式输入约束；P1：原反例激励变化、QA版本漂移、猜测CLI命令，已固定输入/运行时发现；P2：重复全量测试，改为定向回归及最小A/B。联合文本95，三窗口无共同写域及循环等待，中央后续验收。官方CLI、Skill及案例仓库链接已实际核实；文档/客户端实时版本与能力须执行端复验。