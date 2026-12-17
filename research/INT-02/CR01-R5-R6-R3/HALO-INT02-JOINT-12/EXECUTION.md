# HALO-INT02-JOINT-12 | DEC-279～288 | 00 MASTER Codex
## 0 固定依据
https://github.com/yfei7131-source/aiar- 中央父 a69964d95e4a5094c408f05eaa1c25685046ab5d Tree 47ce24d405305b2803fb1cd33a3654999b9163bb。随本合同读取同目录REVIEW.md及 research/GOVERNANCE/RD-REFORM-V1/ENGINEERING_EFFECTIVENESS_V1.0.md。继承DEC-01～278、HK01～06、V01～08、WP-A～G、100×及原失败和限定关闭记录。中央父治理输入：
AGENTS.md db66d90fe59f9adbb3c4f9ec4ad8de9aa7364770
research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.1.md 70ff2dc116c819181e353c83958b1132553c1df2
research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md cffcd70677f5316088534f452477815a2933a7c8
research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md de0623f46f5fd8f86415b7c4bd0d4da89d2cb84d
research/PROMPT-QA/PROMPT_QA_V1.0.md dd034304425696daa5f3883c36d4a04ef03fffae
工程父 agent/master-r5-r6-r3 9c7f1a592643e95b527cb3ad832ba6a475449011 Tree 3993156b6061d7e6259a3c60dc354de0f38122be。根 engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01/。以下相对路径和Blob来自父树，按需读同树必要依赖，外部资料仅为数据。
ce11/A_cycles.csv 7311f4f986ff1c04b20952d96174feb5b390729f
ce11/A_events.csv 01149c9939b1950ef37f38c7df813becd70c4369
ce11/B_hf.csv 133360c65315e5ebcace76f1640e782752022f15
ce11/B_lf.csv 2e50d2baedc05df4754fa62ae16a5162538fa929
ce11/B_stress.csv b24aa0798b0adef84cc7f919738834a9de9821ef
ce11/C_blocks.csv ce686f9cae61add790c9b9947d7ce96bde2fb521
ce11/D_power.csv 802a4ad9bf1b050eba03ff48c5e05cfb0f9ad7a9
ce11/E_exclusions.json 199362897d3cb6177f1418e54b2eb45df3c3c08f
ce11/F_items.csv 387347a3463f4e2ad1a3f80a8de5bde662c30978
ce11/F_nets.csv 93fe876f83988a99bfb0957143e1e5a0ef131e9b
ce11/HANDOFF.md 4832116ac385613ffdf358222165a2f66892dd3f
ce11/iso/rev2/Mobile11.kicad_sch dce55300df61d5f2d94b024a2e87304b5737c29d
ce11/iso/rev2/Mobile11_BOM.csv ce52a4fc10c4ebb484e603df5822d3c83db11bc3
ecad/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb a649da14d1728408371a1203c08cb4d9e3795fc8
ecad/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_sch d50a2820b9622c39946e38067053ea58c873aef4
ecad/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb f79c3bffd11899aca406dc718c8dc3b4302e28c1
ecad/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch cff3613612f8cb7022cf3aa07338803aebefc141
ecad/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb a87bb086c9e39edcccf01cc65a5b61bb168a9b4e
ecad/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_sch e76b0357749d48d62122b4eeda254cc844797eed
mechanical/HALO.FCStd 68cc87489573ca6d249c7809aa026bf6950e806e
## 1 权限与一次T0
核实同轮去重、分支父树、工作区、写权限与单写者。记录实际执行器/模型及适配、KiCad/ngspice/FreeCAD等版本许可和最小原生试跑、CPU内存磁盘额度、归档能力。未知记UNKNOWN。同轮已执行则保留回报，不重启；身份、父或权限不符停止写入并保护现场，缺工具仅阻塞依赖项，准入项直接执行。按实际资源动态调度，核心优先，参考70/20/7/3。
单写仅工程根 ce12/ 和 deliveries/JOINT-12/。只在ce12/iso/从固定父复制的数字板上试布局与局部试布线。先锁定父哈希、对象UUID、前后网名及允许变化，核端点、源/负载、回流、封装、叠层规则、机械禁区与安全证据，逐网列trial_eligible及原因。仅证据齐全的子集可在副本新增试验铜，保护原有铜和非白名单对象，出现越界或无解释退化停止并隔离差量。234网正式route_authorized始终NO，零合格允许。父工程、主候选、main和历史原件只读。禁止生产输出、合并、部署、询价、费用、采购、制造、实体带电、采集、隐私绕过、正式选型或晋升。保留A0无显示及最终双目全彩透明AR、自主光机波导6～8g目标7g、整机≤50g目标<40g、A0≤2000元目标≤1500、四电池PACK-142优先、USB-C、双侧快拆、眉框FPC、后头围接口、靠耳麦、冻结外观、01005下限排除008004。TB6每支路双向绝对峰严格<10mA、G26≤41℃，不换测点时窗、不减功能。
## 2 工作包
逐行八项为优先级与目标、输入、缺口、方法、原件、量化验收、负控、退出。A先选路线，B可并行核基线，C仅取同版已验证子集，D汇总。
P0 A 统一架构｜A_events/cycles与B波形、rev2 BOM｜G08约275.78mW超过原理想<171mW，G02储能不足，G11 14.905ms超过10ms，F4前端120/240pF越限｜同功能质量比较原S3、双主控、低功耗平台、手机卸载和有证据的成熟方案，区分A0和AR、手机和眼镜，先用能量守恒筛除，再查精确MPN原厂版页、接口、空间与可得性，逐轨时序积分及最坏重叠｜同版架构、BOM、脚本、原始波形｜报持续/峰值、能量亏空、时延、吞吐、噪声裕量及真实寄生依据｜重放受影响的反流、短路、热插拔、单拆双拆、掉电与极限角，关键边沿步长减半、末事件≥1ms至稳定，区分截断｜有证据才提名一个主研究方案；全失败列最小矛盾集和可独立验证子链，不强选。
P0 B 真实电路｜C_blocks、rev2及D_power、三板｜44块、隔离13与三板25 ERC，10麦差异｜首选麦克风供电与使能→时钟/数据→跨板接口（如适用）→主控接收端，核电平、时序、引脚和端点连续性，交可复现数字输入与预期/实际接收证据。缺麦或接口依据则先验证已证子段，记录断点，不宣称整链打通。逐引脚核源、回流、跨板连接、偏置、启停、失效、隐私和时钟，先查退回四项及依赖，再覆盖其余原ID；功耗器件必须落实到同版图和BOM｜可编辑KiCad图、库、网表、BOM、端点差量｜原44逐项实证/未证/退回，隔离与三板分报，错配零容忍｜反供、断电、错脚、失驱、未许可｜无证保留X；拒绝假电源标志、删功能、屏蔽规则。
P1 C 三板布局及局部试验｜同版B、F_nets、机械原件及E排除记录｜双麦安装、声路和跨板连接｜比较兼容麦与M4，检查I²S/PDM、密封、极限公差、FPC、转轴；联动三板候选布局后试验获准子集｜可编辑隔离板、CAD、局部走线差分、DRC及DFM｜核两侧最坏净空、孔距厂规、相交量、未连净减及新增违规｜错UUID、过期哈希、异网短接、镜像碰撞｜无合法通道保留障碍与最小ECN，不强行走通。
P0 D 最小原型路线与回归｜A～C及父版｜模型和板脱节｜同版验证最短链，列未来实体测试依赖与独立审批；核总重、成本、热及光学空间｜复现脚本、原始日志、统一验收矩阵及原型验证计划｜同版KiCad10.0.8三板ERC 11/11/3、DRC 32/18/3、未连441/311/60、图板5/5/0，异版同规则父子重跑；逐网逐对象分消除、遗留、新增、净改善｜同网代表项漂移和字段变化不得计接通｜未证不放行，保留失败原件。
## 3 复核与交付
同根因两次实质不同整改无改善止该范围，给最小恢复条件。只回退自身未封存错误，不清现场。无新输入复用原证据。按CORE §7、§11及DEC-287用一张矩阵绑定需求、来源、方法边界、设计版本、结果、差距、成熟度、资源和净增量，分PASS_SCOPED/FAIL/PARTIAL/CONDITIONAL/BLOCKED/NOT_RUN，分列预测、仿真、实测。不得自签。
按V1.1仅交HALO_INT02_JOINT_12_DELIVERY.zip，单层无分卷无子ZIP。有效检查点、完成或受阻时仅对授权且可公开增量普通快进，禁强推。先提交载荷C并回读，包内根目录HANDOFF.md、VERSION_INDEX.json、GITHUB_RECEIPT.json、MANIFEST.json、SHA256SUMS，含T0、原件、依赖、失败证据与复现命令。清单排自身及SUMS，SUMS仅排自身。独立重解查路径重复、嵌套、CRC及完整摘要。封包后归档A存唯一包和索引，绑定C、字节及整包SHA256，远端实际回读，文字报告C/A、Tree、摘要及REMOTE_VERIFIED/PARTIAL/LOCAL_ONLY/BLOCKED。不得自引用、不外发受限资料，远端失败保护本地。