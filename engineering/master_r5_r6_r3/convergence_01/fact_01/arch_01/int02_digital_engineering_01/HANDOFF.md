# HALO INT-02 数字工程主候选 OD367-DG01-r1

**NOT FROZEN / NOT FOR FAB**　仅封存研究快照。INT-02 维持 REWORK_SCOPED，SNAP-1 阻塞，未产生 FINAL。不得用于带电、生产布线、投板、装配、采购或部署。

## 工程入口

从 VERSION_INDEX.json 核对版本。T0.json 记录固定输入和树，IMPORT.json 记录导入来源。三块 KiCad 工程位于 ecad/kicad_project，保留历史文件名以维持项目关联。主候选只在此处维护。项目级库表指向相邻 footprints 与 symbols。另从固定工程父按原生引用补齐 8 个 R6R2 封装。没有获得完整器件 STEP 库。mechanical/HALO.FCStd 保留可编辑包络、板形实体与历史结构参考。板形的可编辑几何输入来自 KiCad Edge.Cuts，转换见 assembly.py。HALO_screen.step 只含 3 块板和 22 个条件包络。

本轮保留安全关键身份和已布铜。OD367 是研究起点，尚未完整映射到原生三板。BOM_OD367.csv 按 UID 查每一位的目标、板上身份和采购限制。FACT_COST.json 提供差量、共用证据及历史审核稿。REPRICE_OD.csv 按设计数量汇总，不能用组名下单。PP363 只供比较。旧脚本或历史对象名如出现供应商型号，不得覆盖 IDENTITY_HOLD 或 UNKNOWN。

## 联合验证结论

| 检查项 | 修改前 | 封存候选 | 判读 |
|---|---:|---:|---|
| 实际封装 / 走线段 / 过孔 | 338 / 86 / 0 | 338 / 98 / 0 | 保留原段，新增 12 段 0.12 mm 外层 ADC 信号线 |
| 未连接 | 815 | 812 | 接通 3 对局部端点，未完成整板和返回路径 |
| DRC 警告 | 189 | 153 | 36 项坐标系差异已消除，仍有 54 项库差异、95 项丝印与 4 项电源线宽警告 |
| ERC 错误 | 0 | 13 | 端子类型细化后暴露电源驱动缺失，未添加虚假驱动或豁免 |
| 同侧矩形庭院低于 0.050 mm | 53 | 23 | 含 TH_SKIN_R 两处 0.040 mm，固定位置间横移无解 |
| 原理图与 PCB 对照错误 | 0 | 0 | 仅指已导入部分，不能证明整机齐全 |

原始 ERC 及网表保留 post1～3。最终 DRC 以 checks/persist1_drc.json 至 persist3_drc.json 为准。pre 是同一工具和规则下的导入态。post2 首版 ADC_VBAT_LB 入口穿过 C_ADCLB 接地焊盘，final2 是从上方进入的局部修正。final1 同时处理 U1 圆标记和 C_INMB_RR 文本。orient 恢复 36 个双端封装的库坐标，随后 persist 写入器件描述和禁止制造标识。对照原生连通图和所有焊盘，实物坐标保持不变。注意 netlist 导出存在标注警告，非数字结尾位号清单仅供排查。未改变历史编号。

1. 原生数据以 NATIVE.json、checks/pcbnew.json、三份 .net 和 KiCad 源为准。336 个符号，另含两个声孔封装。逐板校验了 1,125 个逻辑引脚、1,139 个带号焊盘和 1,051 个有网端点。无网脚保留。100 个引脚名称更新，NC 处理仍需系统复核。U19 按双比较器核查。5 个共用库模板取消默认订货身份，19 个板上疑点原 MPN 见 ECAD_DELTA.json。型号冲突未签认。U38、U39、U40_G12 尚无当前板位。
2. E1 使用固定历史 OD 支路的可达子电路及新增激励。spice/inputs.json 指明来源和工况。spice/results.json 给出全窗极值、方向、能量、误差与求解状态。*.dat.gz 为无损压缩的 ngspice wrdata 原始行，列头及时间单位秒。四列电流为电源向外输出为正，监测位于等效源，未测到实际电芯端或 PCM 两侧。电压源场景只代表荷电边界敏感性，不能换算 SOC 或寿命。分支延时参数不等于 U19 的低过驱最大响应。实体负载、SOA、保护限值和硬件降载闭环均未获得保证。
3. 记录窗为 290 至 462 µs。stagger 在动作前 RR 已约 40.19 mA，不能把全窗失败全部归因于触点。LR 约 400.68 µs 出现 896.88 mA 正向峰值，步长减半时约 896.20 mA。reverse 的 LR 反向约 153.71 mA。假设提前切走部分负载依旧失败。BOUNDARY_CHECKS.json 对四路端电压和源内耗作独立数值核算。其残差只反映测试电路一致性。charger 与 shed 是设定点和静态反馈台架，排除闭环稳定性和实物响应签认。保护 00 与 03 不可混用，充电补偿和传感器回路仍缺证据。
4. ICD.json 的 111 个连接器引脚只承诺三板网名和位置映射。R2.12 为空，R2.25 接地。CONTACT_ORDER.csv 为待测序列。摄像默认禁止，interface.py 只检查合法告知、可辨识状态、撤销和故障锁止的要求，无采集程序和驱动，PERMITTED 为抽象状态。无独立物理关断签认。
5. DFM.json、PACKAGE_IDENTITY.json 和 checks/assembly.json 给出图纸条件和装配反例。U1 仅处理标称 EP 及试验性分窗，外围焊盘未定。CSD85301Q2 用 DQK0006B 外形上限。两侧镜腿参考采用板长向后、正面向外、KiCad 局部 y 向下的右手变换试算。右侧与旧坐标存在镜像争议。麦克风孔偏移和天线干涉是该假设下的数字反例，需确认板面、键向和外形公差。两侧动态铰链 FPC 的旧实体未通过 OCC 有效性检查。没有取得弯折、密封、整机实重或皮温证据。历史 APG 最差间距负值保留。
6. GATE_PRESERVATION_MATRIX.json 与 INT02_EXIT_ASSESSMENT.json 是本轮权限和退出结论。原始异常和命令退出码见 log 与 STAGE_TASK_LEDGER.json。中央独立复核尚未执行。

## 复现和断点

- 离线验包可使用可信副本中的 guards.py 和 verify_delivery.py。运行 `python -B verify_delivery.py <外层ZIP的绝对路径>`。此命令只读，校验三成员、两层 CRC、成员与路径、清单、Git Blob、哈希、回执和回读记录。校验回执不等同实时远端查询。实际提交与 GitHub 回读在外层 DELIVERY_RECEIPT.json 内。
- 在已含固定 Git 对象的原工作区，从本目录运行 `python -B validate.py`。该检查使用 Python 标准库、固定父的 FACT 及 HW，不允许优化标志。只读取原始文件并和已存结果比较。不会运行生产软件、发送 RFQ 或推送。缺少必要对象必须报告依赖阻塞。
- 原生工具使用已准入的 WSL Ubuntu 24.04。精确参数、路径、环境和退出码见 log 各条记录。KiCad 9.0.9 对同名 .kicad_pro、.kicad_dru 和 .kicad_sch 执行全严重性检查，并对 PCB 开启 schematic parity。ngspice 42 使用 -n -b，从候选根解析 spice/od.lib。FreeCAD 1.1.3 通过 Python 接口执行 OCC 实体与 STEP 回读。重算只应在获准的临时输出位置运行，切勿把 .dat、报告或 FreeCAD 保存输出覆盖本次证据。压缩波形解压后的摘要以 results.json 为准。
- 原生脚本为分阶段写入程序。start.py 一次导入，ec.py 先预览后落盘，repair.py、orient.py、identity.py 分别对应铜线、坐标及料号差量。joint.py 关联网表，assembly.py 和 rebind.py 关联机械。中间态保留日志和输入摘要，未保留第二套可写工程。不要在已封存候选直接重放写入脚本。恢复时先核对 Git、版本索引和传输检查点，已经推送的版本不重发。后续工作只增量处理已获得证据的根因。
