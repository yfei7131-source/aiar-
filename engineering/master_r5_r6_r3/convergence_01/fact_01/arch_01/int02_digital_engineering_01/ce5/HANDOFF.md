# HALO-INT02-ENERGY-ARCH-05　OD367-EA05-r1

DEC-223　2026-12-16 上海　单一工程分支 agent/master-r5-r6-r3

中央 52dd2dde0b19baac66ec28715720fe39999b46e4，父工程 44a69ae37d09c5a8512bfa30e4f98a6ac0e00056。正式授权以发布版为准。[T0 绑定](T0.json) 含正式合同 d3f668e27351f338a94fb9d934e12808a105bc51、治理、前件和工具。[原A完整回执](EA04_ARCHIVE_RECEIPT.json) 继承5项85016009字节的外部验证。未重传或重新封装EA04。

**技术 FAIL / REWORK_SCOPED / NOT FOR FAB**。WBS 38/100，正式2/11，TB6双向逐支路绝对峰严格小于10 mA未满足。M09 FAIL，T02 OPEN，D08-B未冻，G26≤41°C未证。SNAP-1 BLOCKED，FINAL NOT_GENERATED，formal_routing_authorized=false。继承全部历史门禁，等待中央独立验收。无支出、询价外发、实物、采集、部署、制造文件或正式布线。

[量化矩阵](acceptance.csv) 对应八包20项。[最小裁定](decisions.md) 给出冷态和运行区别、测点、材料与停项。[原厂依据](sources.md) 绑定研究角，不满足条件即锁断。

## 原生设计

- ecad/kicad_project 三组工程及 net、ecad/symbols/HALO_IC01.kicad_sym 原地修改。校正27脚，11个原理图和4个封装补MPN，PCB仅属性。检查表见 changes.csv、FACT.json、BOM.csv。中央10.0.8三板32/18/3 DRC，441/311/60未连，11/11/3 ERC。本机9.0.9前后分别40/22/5、441/311/60、11/11/3。完整 pre/post 原始JSON与 comparison.csv、edges.csv、nets.csv、drivers.csv 分开记录。两对重选在 RF_50OHM 和 CMP_OUT_RB。无铜岛拆并。3个库不符是D_SUP_RR、D_SUP_LR、J_BAT_LB，未授权改动关联铜。未把812条飞线当作812个逻辑缺陷。
- mechanical/HALO.FCStd 保留冻结外壳和原试件。VentDims 为声道可编辑参数，Fit05为隐藏量规组，弯折由 flex.py 参数控制。Envelope.step 中的四种姿态互斥，另有导声件与天线量规，禁止按总装体使用。occ_readback.json 对原件二次校验。ICD.svg、fanout.csv、timing.csv、spring.csv 约束接口，原板未重分配。
- Sentinel.kicad_sch、Limit.kicad_sch 及同名库、项目、网表是两种隔离台架。Limit仅替换四个接触元件。主机保持原架构。bench.py 和 insert.py 自绘功能端口，ERC为0仅说明端口一致。模拟电源和充电域用 G 与 Z 分开。E1 的降额包络、启动、保持和掉电见 bounds.csv、energy.json、supervision.dot。E2和E3按槽序RB、RR、LB、LR，充电流入为正，放电流出为正，均以电芯源为测点，不以平均代替绝对峰。每个 .cir 对应原始 .raw.bp.xz，单个资源截停病例只有网表、原因与日志。目录内 campaign.json 含测点、事件窗、步长和最大值。

## 故障覆盖与限度

|范围|原始数据与限度|
|---|---|
|四槽、左右及双拆、恢复、同步与异步抖动、不等SOC和DCIR|power/cycle、interlock 复用父激励，1.35 s至末事件后260 ms，短窗fast等只观察首次接触至2.4 ms。拆卸针对两可拆支路。充电外源独立，原生插拔须先禁能，未声称新充电台架在任意带电插拔时合格。|
|低压、满电、压降、温度及容差|cold、sag、hot、lowbias、leak、ideal、barrier、fullcell、guardhot。热角以电阻和电压代理。hot的5.3k导致拒绝探测，不能按已服务处理。无环境温箱、动态电化学、皮温实测。|
|反流、断路、卡滞和监视器丧失|双向采样，collapse两基座断路，shed/weld/double开关单/双粘，anti辅助掉电。EA04的单路丢失、反流、主动迟滞、监视失效和阈值反证保留在父树。将3.3 V带载服务与仅允许维持分开，所有指定时刻命令均是压力激励，自动准入电路未签。|
|预充及保护|原充电v_skip2、v_reset155、fine_primary由父树抽验。gear与trap同时改变算法与容差，不能唯一归因为某个算法。双粘试验skipweld、独立门guard、单粘weldB、二次许可qualify及错序gearlock。尾流按52 ms起至110 ms正向电荷积分，10 µA为观测线。skipclose2500在52.0039 ms处停滞204.49 s，人工资源截停，未产生完整波形。单列不计合格，不再盲调。|
|必要安全回归|EA03 10组失败、EA04 63组中10越限及截断样本与本轮分列。其余历史16/16等全部原样保留。本轮62组完整、1组截停。V.json列出22对步长对照、8个负控、2352个支路时窗、原始有符号峰。细步与粗步差值不构成误差上界。|

## 复核与资源

在含父对象的原候选根，Python 3.14.6和NumPy 2.5.0执行 `python -B ce5/cross.py` 只读复算。只读脚本从Git读取固定父PCB、线路与原始历史负控，离线ZIP须配合固定父对象。每个原始波形可用 ce5/waves.py 的 unpack(Path) 无损还原 ngspice little-endian binary。日志容器 native_logs.tar.xz 保留逐次命令、退出、完整标准输出与错误；logs.py 的 native_logs() 返回原字节。occ.py 另在 occ_readback.json 记录。缺对应工具不把静态检查计作原生验证。

复现实验时使用空的临时输出路径，禁止在已封存路径覆盖。顺序为父版 native5.py pre，eco.py，copper.py 在KiCad Python执行，facts.py 和 trace.py，bench.py、insert.py，sweep.py 和 charging.py，energy.py、interfaces.py、flex.py，核对试件后绑定 mechanical/HALO.FCStd，再 facts.py、occ.py、logs.py、cross.py --record 和 matrix.py。脚本含父版与单写入保护，封存后不自动重放。历史脚本和同步代码仅作溯源。CAD依赖固定工作环境见 T0.json；本机FreeCAD 1.1.3与OCC 7.9.3，ngspice 42。Windows主机12逻辑核，可用内存T0时1079548 KiB，D盘54948859904字节可用，WSL可用7200 MiB。精确模型部署、配额及总工时未知。

[计量](scope.json) 仅含89次实录子进程338.186 s。P0约83.9%，P1约14.6%，P3约1.5%，P2无单独过程计时。模块另列，充电包含204.4945 s停滞，不能外推全程占比。执行窗20项中2项限定达标，9失败、4部分、2条件、3阻塞。17/20具有非阻塞范围的数值或反证，3项缺验收条件，20项均关联工程证据。原生制品按8包提交、中央接收数待定。正式关闭0，工时效率及重复消耗 UNKNOWN。合同6项固定EA04工程依据复用6/6。唯一归档任务的实际成功状态见包外回执，载荷C先于归档A。
