# HALO-INT02-ENERGY-ARCH-03　OD367-EA03-r1

2026-12-15　00 MASTER　DEC-205～210　INT-02 REWORK_SCOPED　NOT FROZEN / NOT FOR FAB

固定父 2f1e24fe75e1498344050406b4d4bcc8aa5da42a　中央 7fd0329aaa6c49d67d46f4995939fd0ad1fb61ed  
唯一候选 engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01/　分支 agent/master-r5-r6-r3

## 从工程开始

1. 原候选 ecad/kicad_project 下三套板级文件、ecad/symbols/HALO_IC01.kicad_sym 和 mechanical/HALO.FCStd 是整机原件。修改 PCB1、PCB2 的原理图、库、网表和 9 个未接铜封装位置。第三板只回核同版关系。主装配新增 EA03_VENT_TRIAL 可调深度导声截面，AcousticSection.step 可单独打开。历史主 STEP 和 CE02 量规保持原用途。
2. 本目录 Lab.kicad_pro 打开 Lab.kicad_sch。四个槽在上方，独立监视和串行接口在下方，所有端口均为隔离研究。Study.kicad_sym、sym-lib-table、Lab.net 与 lab.json 配套。被动端口 ERC 零项只校验连接。Section.pretty 仅含 BAT54CT 几何试件。不得用夹具替代产品原理图。
3. [量化验收](acceptance.csv) 和 [最小裁定](decisions.md) 给出适用边界。FACT.json、RC.csv、native.lib 由同版源抽取。BOM.csv 将目标与物理数量分开。原始测点与故障见 peaks.json、native/results.json、keeper.json、lock.json、por.json、charge.json 和 reset.json。charge_logic.csv 是失效时应达到的逻辑要求，模拟器没有执行或签认全部安全动作。sources.md 记录器件出处。
4. 从工程根执行 `python -B ce3/cross.py`，需要启用断言的 Python 3.11 或以上。只读复核原件、畸变拒绝、波形、事件窗与验证结果。可在工程内包解压根运行。以 ngspice 42 为例，解压后可在空的 ce3/_run 下暂存输出，从根执行 `ngspice -n -b ce3/native/smoothfine.cir`。不同平台数值和原始文件头时间可变。对原始字节使用 `python -B -c "import sys,pathlib as p;sys.path.insert(0,'ce3');import trace;print(trace.cols(trace.unpack(p.Path('ce3/charge/detail_hi.raw.bp.xz')))['time'][-1])"`。字节转置 XZ 可由 trace.unpack 无损恢复，未抽点。不要直接重复执行一次性写入脚本。原生重放需要固定父、合法 WSL 工具和新的受控环境。
5. 保护测量按 RB、RR、LB、LR，放电取 −I(Vcell)，充电夹具取 +I(Vpack)。peaks.json 中 ramp 两列仅为 U4、U5 电容电流。事件峰值覆盖起点到下一起点，另核全窗及末事件后 1 ms。等压截断数据只作反例。未分配能量含路径与储能变化，不能作为实测损耗。不得将不完整轨迹或进程零退出当作技术通过。
6. [CE02 包外证据摘录](CE02_A_evidence.json) 绑定上轮历史回执，未重读或重传已验大波形。内包 VERSION_INDEX.json 记录载荷 C。归档 A 的实际远端回执在外部，旧归档不进新包。执行器的字节核验与技术结果供中央独立验收。

## 门禁

WBS 38/100，正式 2/11，38 门禁 6 限定 PASS、29 OPEN、1 CONDITIONAL、1 FAIL、1 BLOCKED。TB6 每支路双向绝对峰值严格小于 10 mA。历史 16/16 和 DG01/CE02 同 8 组失败原证据保留，本轮 10 组完整工况均失败，不重复计独立缺陷。M09 FAIL，T02 OPEN，D08-B 未冻结，G26 ≤41°C。A0 无显示，最终双目光学 6～8 g。四电池、独立充电、双侧快拆、USB-C、眉框 FPC、后头围电池接口、靠耳麦、冻结外观、普通通孔优先、01005 下限。整机 ≤50 g，目标 <40 g。实际现金 ≤2000 元，目标 1500 元，报价 0。

SNAP-1 BLOCKED　FINAL NOT_GENERATED　formal_routing_authorized=false　RFQ WAIT_SEND 0/5　S0～S5 PLAN_ONLY  
01 隔离，02/03 HOLD，04 WAIT_PIN，05 无新任务，06 只读，INFRA BLOCKED，EDA v3.2.7，PERF-00 CONDITIONAL 0/7，100× 未证。无采购、外发、制造、实体上电、图像采集、正式布线、阶段晋升或正式缺陷关闭。
