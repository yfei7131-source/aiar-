# HALO-INT02-ENERGY-ARCH-04　OD367-EA04-r1

**FAIL / REWORK_SCOPED / NOT FOR FAB**　2026-12-15（上海）　00 MASTER

工程父 3cc79dc911df03c196988e2709d4dc5c9f2a99a5　中央 085f4afc19f2a9a75e95664ce2065131699650ce。单一工程分支 agent/master-r5-r6-r3。DEC-01～216 约束不变。中央独立验收待办。

## 先看结论

只保留欠压、温度、湿检、监视和隔离功能的候选存在有限条件下的供能解。以 3.30 V 两基座为例，边界 50 ms 周期可以回充，诊断试验最小 RAW 2.654809 V、输出 1.769798 V。3.20 V 时即使已在运行也不能推断可自行冷启动。高压降、信号不可信、剩余电量过低或任一保护链失效必须撤销业务并锁断。监控自身能量失证时断开全部可控输出。当前主板未实现该方案，不能承诺热插拔、持续监听或正式充电安全。

[独立验收矩阵](acceptance.csv) 将 19 项结论绑定到 8 个包和原件，分列资源优先级和风险。S0 是本轮安全及许可风险标识，S1 是功能、装配或成本风险标识，未改正式缺陷。参数、边界、失败与最小待裁定见 [decisions.md](decisions.md) 和 [原厂索引](sources.md)。[V.json](V.json) 给出每个波形的四路有符号峰值、采样数、能量复算和负控。原板同版核对见 [FACT.json](FACT.json)、[BOM.csv](BOM.csv)、[drivers.csv](drivers.csv)、[changes.csv](changes.csv)。量化差异和后续恢复按矩阵执行，不按文件数量计完成度。

## 原生入口

1. 原有 ecad/kicad_project 三组 KiCad 源文件和网表、ecad/symbols/HALO_IC01.kicad_sym 与 mechanical/HALO.FCStd 直接增量编辑。六个器件修正40个引脚定义，八处回填已有型号。板2单个悬空封装按基准镜像并局移，三板铜链无改动。中央 KiCad 10.0.8 为 54/812/21。本地 9.0.9 旧同版为 68/812/21，当前为 67/812/25。前者不可直接相减。新暴露的四个供电域仍开放。量测样条、旧封装失配、三板层叠和装配问题未放行。
2. ce4/Rig.kicad_sch 对照被动 P、主动 A 和独立充电，Ahead.kicad_sch 研究触点前 H，Veto.kicad_sch 研究温感短地禁止。三张独立台架图均有自绘符号、原生网表、端口映射和 ERC。图中功能块不能直接采购或装配，只在 ce4 隔离研究，不接主机。温感、系统和电芯保护使用不同测点。ICD.svg 是可编辑接口图，接点见 ends.csv 和 spring.csv。Clearance.step 只有试件，FCStd 保留原始结构，隐藏的 EA04FoldR/L 是替代扫掠件。
3. ce4/power 和 ce4/charge 保留 ngspice 网表、全时序原始双精度数据和结果。结果同名 JSON 与 CSV 配对，results.json 对应 peaks.csv。事件从所列开始至下一事件前，FULL 包括零时刻与末样本。供电正号流出电芯，充电正号流入。最高严格限值始终按绝对值判断。适用性见下表。

|激励|证据和例外|
|---|---|
|四源、左右单拆、双拆、恢复、同时异步抖动|watch/half、pack/packhalf 及其同序列故障。全程 1.35 s，最后接通后 260 ms。短窗 edge、active、fast、aperture 专看首次接触到 2.4 ms，无长期许可推断。|
|SOC/DCIR 不均、反流、满电单短、一路失联、低压及温差|imbalance、limit、one、brown、packshort、packhot 和 cycle.csv。两个基座的独立上电用 start 和 proof。高压降与正常轨的差异仅为假设角。|
|监视、粘连、短路、开路、湿检、过热|stall 未收敛、latched、timeout、weld、common、moist、thermal、ground、lost、trip、tripfine、held。时钟和复位逻辑是功能激励。未验证看门狗实体、外部控制器和全温漂。|
|充电、失效与复位|v_ 前缀为有效四槽激励，含 DC、全电、跳过预充、基线、复位、PCM、TS1/TS2。hw_ 和 fine_primary 为独立窗口试验。供电和充电试台分开，左右拆时禁止充电，真实接口互锁未实现，不推定同时路径通过。|
|历史负控和错误实现|在固定工程实际恢复 EA03 10/10 原板失败，保留 ce3/native/balanced.partial 550 µs 截断。充电初版 eRR 与 err 大小写冲突的17组无效激励、原始波形与日志逐字节保留在 rejected.tar.xz，禁止计为物理电流。stall 无完整输出，保留 .cir 和日志。|

## 复核

在候选根执行 `python -B ce4/cross.py`。验证环境为 Python 3.14.6 和 NumPy 2.5.0，未使用优化模式。完整原始字节、严格时间和所有事件窗均由独立路径复算，失败反例不能按进程码判断。独立内包保留必要历史依赖及截断负控，旧十个大波形留在同一 Git 树 ce3/native 下，独立解包时只引用其已保存结果。旧解析器 ed.py 按原路径层级索引工作区，独立解压时需使用至少六级父目录，建议在固定仓库候选根只读复算。不要将内包覆盖至工作工程。

- 无损格式的 ngspice 头不变，Binary 后按双精度逐字节平面排列再 XZ 压缩。ce4/waves.py 的 unpack(path) 还原 native .raw，cross.py 以 NumPy 独立还原并校验。各 .cir 的 write 仅在 ce4/_run 输出，用已有 ngspice 42 运行 `ngspice -n -b ce4/power/qualfine.cir` 前确保隔离临时目录存在且无同名待保留文件。V 默认不写文件。
- 生成顺序为 service、rig、ahead、veto、analog、pack、startup、admission、cut、charge、vcheck、interface、boards、copper、fit、facts、cross。原件生成脚本仅在固定父且验证依赖时使用，不在 C/A 上重新执行。copper 用 WSL KiCad 的 Python，fit 用 FreeCAD 1.1.3 / OCC 7.9.3，验证读回后才将自有临时 Fit04.FCStd 字节写回 mechanical/HALO.FCStd。原生命令和标准输出、错误在 log 下，ngspice.json 按试验名汇集原始记录。铜连通核对保留98段既有走线。重新导出网表应比对节点、引脚和器件身份，时间戳可能改变。
- 归档在载荷 C 回读后由 ce4/seal04.py 生成。已封存分支可从候选根执行 `python -B ce4/seal04.py verify`。外层只有内包、其独立 SHA256 和 DELIVERY_RECEIPT.json。独立 SHA 文件和 ENGINEERING_INDEX.json 保存在 deliveries/ENERGY-ARCH-04。A 的完整证据在包外，不允许自指。EA03_archive.json 为上一轮原始包外回执的 A 段，不重复上传旧包。

## 执行资源和门禁

T0 核验了 109 项固定依赖，模型可见声明为 Codex GPT-6，精确部署及额度 UNKNOWN。12 逻辑核，WSL 可用内存 7177 MiB，开始时余盘约 57.56 GB。KiCad、FreeCAD、ngspice 和解析器实际试跑，许可、资源和远端权限见 T0.json。全程单写入者。63 组新完整波形有 1744548 个时间点和 2640 个事件支路窗口。12 组配对步长均未改变越限归类。10 条新反例含步长对照，不能算作10个独立根因。24/24 负控拒绝。V 所计原生命令累计约175秒，含一次中止及原生验证，排除无效初版、资料核查、脚本编写、外部同步和等待。总推理资源及精确资源分配比例 UNKNOWN。8/8 任务均有定量证据或真实缺口，正式缺陷关闭 0 项。

WBS 38/100，正式 2/11。TB6 每支路双向绝对峰值严格小于 10 mA，原板 FAIL，M09 FAIL，T02 OPEN，D08-B 未冻结，G26 ≤41°C 未核准。A0 无显示，最终双目光学预留 6–8 g，四电池独立充电和双侧快拆保留。质量 ≤50 g、目标 <40 g，现金 ≤2000 元、目标 ≤1500 元均无实测或有效报价。未采购、未发 RFQ、未带电、未采集、未制造、未正式布线或发布。SNAP-1 BLOCKED，FINAL NOT_GENERATED，formal_routing_authorized=false，NOT FOR FAB。
