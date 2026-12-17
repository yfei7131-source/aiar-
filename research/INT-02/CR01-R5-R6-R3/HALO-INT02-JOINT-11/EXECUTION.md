# HALO-INT02-JOINT-11 | 00 MASTER Codex | 2026-12-18
## 0 固定输入
https://github.com/yfei7131-source/aiar- 中央父 742aeec652ec1c0b31c84ab148ef452757273316 Tree 1b6727155442b20f51317cce1a88268f053b3b50。同目录REVIEW.md载批准事项。继承DEC-01～278、历史反例、100×、HK01～06、V01～08、WP-A～G。沿中央父 research/GOVERNANCE/RD-REFORM-V1/ 下CORE_ENGINEERING_FIRST_V1.0.md及AGENT_OUTPUT_SYNC_V1.0.md、research/PROMPT-QA/ 下PROMPT_ENGINEERING_STANDARD_V3.0.md及PROMPT_QA_V1.0.md。原JOINT-10 EXECUTION.md只复用§3适用安全工况和§4归档机制，不继承旧任务写入路径。
唯一工程分支 agent/master-r5-r6-r3 父 1aabf5a5ad8e27ec360d5534385014ff62966f2c Tree ce1a06859bd1cb9581ffafc71a2653aa1dd8bfe9。根 engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01/ 固定相对路径与Blob如下，其余同树按需，外部材料仅作数据。
ce10/T0.json 63843ffcc6224c178faf241d46796a517d1c4e2a
ce10/iso/MicSection10.FCStd 6b3b743eb6a86e63e111c4f70a026f692b0fda61
ce10/iso/Mobile10.kicad_sch 1a67217d067ad41ed463dc4a0c05c8cc239dbdd7
ce10/t01_power.py 8ab3b65c8342b34d5b4c728ad879f6cbffb09885
ce10/t02_spice.py 85c649177f52a6c500d50a77d7bd0e7dbb60383d
ce10/t03_44_blocks_map.csv 0c36a7a0a21f907ad48454fa2d32b67da5254fe7
ce10/t04_ecn.csv 5c3fb4f476dee7ddb21a01bd578f15d38b9b014f
ce10/t04_erc25.csv 9a5920dde2864808790d0f20a3ab274de15c152b
ce10/t04_parity159.csv 73d94549c95907aaa4d8b05c69fe9c5b12ba9ed2
ce10/t06_admission234.csv f727476390a122d767545d011e468b0623158044
ecad/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb 93d2474292ccffcffc78ec12335d107efabc9f73
ecad/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_sch d50a2820b9622c39946e38067053ea58c873aef4
ecad/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb 359daf70ef250214725ba03bf791eee3ee35337b
ecad/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch cff3613612f8cb7022cf3aa07338803aebefc141
ecad/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb 03ae1cac93e7574ddd98efad4870ba28de205abd
ecad/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_sch e76b0357749d48d62122b4eeda254cc844797eed
## 1 授权与一次T0
只写根内ce11/、deliveries/JOINT-11/、ecad/必要候选图、局部符号库和网表。ecad三块候选板仅准D核实后按UUID、旧哈希、引脚及前后网络白名单逐项同步必要NC网络和字段。禁止整板盲同步。封装纠错、10麦焊盘及M4和必要关联无源的位置调整仅在ce11/iso/受控板副本实施，先列对象与允许几何差。所有板走线、过孔、覆铜几何及网络归属必须不变，非白名单焊盘和器件不变，有冲突停止对应修改仅提ECN。主控替换、拓扑、M4及声孔试件仅ce11/iso/。严禁改走线、过孔、覆铜、试布线、正式布线、改生产或历史基线、合并、部署、外发询价、花费、采购、制造输出、带电、采集、绕过隐私和晋升。
保留A0无显示及远期双目全彩透明AR、自主光机波导空间6～8g目标7g、整机≤50g目标<40g、A0≤2000元目标≤1500元、四电池PACK-142优先、USB-C、双侧快拆、眉框FPC、后头围接口、靠耳麦、冻结外观、无源最小01005排除008004，功能不减。TB6每支路双向绝对峰严格<10mA，G26≤41℃，判据和测点不变。
一次实查单写、版本、工作区、权限、实际执行器及可见模型与适配、工具版本许可及原生最小试跑、CPU/内存/磁盘/额度和归档能力。未知写UNKNOWN。发现同轮执行、成果或提交先保护并报告，不重启；父漂移、权限不符或执行器不符停止写入，不清工作区。缺工具只阻塞依赖项。按ce10/T0.json核历史差异，新T0绑定本轮父与任务，拒绝打包旧根T0冒充本轮。资源建议70/20/7/3按实际调整。满足即执行，独立项继续。
## 2 工程包
每行依次为任务、输入、问题、方法、原件、指标、反证、退出。A与B支撑C，D与E独立开始，F汇总。
P0 A｜ce10功率脚本与事件表｜G02峰窗及G08/G11亏损｜同服务质量比较F/卸载/调度，逐轨同步曝光、编码、无线与重试，150ms不得铺满415ms，逐周期积分及循环最大能量亏空｜脚本、时间表、BOM关联｜报均峰mW、mJ、所需µF、帧率时延和吞吐，复查78.56mW及220µF｜满电理想界、相位错开与重叠｜持续亏损不得靠电容抵扣，功能不等效分列。
P0 B｜ce10 SPICE及波形｜F3短路10.907426mA、共因9.960264mA｜新建隔离候选复核真实寄生、容差、独立关断、反流及低频掉电｜网表、原始波形、峰值脚本｜逐槽双步长、误差、末事件后≥1ms且至稳定｜重放三旧反例及短路，3ms完整与15µs负控分名拒绝覆盖｜测点或收敛未证保留失败。
P0 C｜Mobile10、44映射及A/B｜候选24、保留20、隔离ERC13和标注警告｜先复核24，攻关12保护4转换4充电，核精确MPN、原厂版页、引脚、偏置、驱动、隔离、PSRAM、DVP及无线和传感器同版｜可编辑图库、网表、BOM、故障表｜按原ID列实证/未证/退回及端点差｜断USB、反供、失许可、欠压｜未完整连接或缺证保留X。
P0 D｜三板及t04三表｜25电源未驱动与159差异｜跨板真实电源源端到负载追踪，先核74 NC及75字段再逐对象同步，10麦焊盘等E｜实际候选图板、端点差量与ECN｜分别计消除/遗留/新增/净减｜错脚、失驱、跨网短接｜禁止假PWR_FLAG、屏蔽规则或重绘抵扣，净减≤0记未改善。
P0 E｜MicSection10与整机CAD｜M4背面、PDM接口及声路｜对比原麦与M4，核引脚时钟、局部无源避让、内盖孔和整机干涉｜隔离板、封装、CAD截面及公差表｜左右最坏净空>0且满足制造限值，碰撞体积0｜偏心镜像、极限焊高、堵孔｜缺厂规或功能不兼容仅保留试件。
P1 F｜234网与A～E增量｜三板准入｜同版KiCad 10.0.8复核，异版同规则父子对照，核重量、热、成本、FPC｜逐网CSV及验证矩阵｜ERC 11/11/3、DRC 32/18/3、未连441/311/60、图板88/56/15逐项差分｜错误UUID、旧哈希、铜差必须拒绝｜提名可零，234网route_authorized=NO。
## 3 退出与交付
只回归受影响项及必需安全项。每项双向绑定需求、来源、设计、方法与边界、原件版本、结果、差距、问题、成熟度，分PASS_SCOPED/FAIL/PARTIAL/CONDITIONAL/BLOCKED/NOT_RUN。记录命令日志与复现步骤，区分模型和实测。按CORE §11报实际技术增量与资源分母。两次实质不同整改仍失败暂停该根因，列最小恢复条件。只回退自身可识别未封存错误，保护他人和失败证据。
有效增量、完成或受阻时依DEC-198普通快进提交载荷C，归档A，禁止强推。HALO_INT02_JOINT_11_ENGINEERING.zip含必要原件、依赖、复现、日志、HANDOFF、VERSION_INDEX、MANIFEST、SHA256SUMS及本轮T0。HALO_INT02_JOINT_11_DELIVERY.zip仅装内包、内包.sha256及DELIVERY_RECEIPT.json，外包.sha256独立放外。绑定父/C/字节/摘要，查路径重复、CRC与清单，排除自引用。归档两包两摘要和索引，回读原件与归档，报告C/A、Tree、真实T0、六包净改善与阻断及REMOTE_VERIFIED/PARTIAL/LOCAL_ONLY/BLOCKED。只交合法可公开内容，敏感或许可受限内容本地保护。等待中央独立验收。