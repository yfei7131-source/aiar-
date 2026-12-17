# ZYD HALO · HALO-INT02-CORE-ENGINEERING-02

OD367-CE02-r1 · 2026-12-14 UTC+8 · INT-02 REWORK_SCOPED · NOT FROZEN · NOT FOR FAB

本轮在 agent/master-r5-r6-r3 的固定父 5f8c55e622e475298a5d53fe1bc768d731205d46 上直接修改唯一主候选。中央入口 930682963290b819080a22096136d3390a5c660f。中央合同、验收、规范、固定树和依赖见 ce2/T0.json。根目录旧任务签收、索引及结果均指 DG01。当前实物设计文件在原 ecad 与 mechanical 路径，当前数据、试验件和证据在 ce2。工程包的根清单和入口在封存后生成，归档提交回执另附。

## 先看约束与决策

请从 ce2/acceptance.csv 的 20 个分项按行核对来源、目标、方法、原件、实测或计算、缺口和恢复条件。ce2/decisions.md 汇集 A 至 D 四项最小裁定。ce2/sources.md 区分原厂条件、历史依赖与试验假设。ce2/V.json 记录执行器交叉复核。独立中央验收待定。

- C1　无外源、周期净储能不减、同一测量边界时，3.2 V 四路与两路的可供功率分别严格低于 128 和 64 mW。若持续负载为原 OD 的 334.5984 和 205.785 mW，稳态即不可行。实物 A0 负载未知。先裁定最小持续服务与降载，再决定硬件准入和支路保护。ce2/energy.json、load_window.json、filter_gap.json 记录反例与极限。实板滤波和旧模型时间常数相差 100 倍。模型不能代表实板响应。
- ce2/waves 保留 8 个带符号四支路 SPICE 工况、原始二进制及索引。最后变化后均另算 1 ms，完整窗未证明恢复，最大绝对值 988.442 mA。ce2/recovery.json 逐路给出峰值、反灌和能量。每支路绝对峰值严格小于 10 mA。历史 16/16 及 DG01 的 8/8 FAIL 保留。此次对同 8 项补窗仍全部失败，不能累加为八个独立新缺陷。
- C2　ce2/ports.kicad_sch、Study.kicad_sym 和 ports.net 是四槽、保护与接口观测的隔离研究夹具，禁止照图上电或导入主板。1 kΩ 与 10 nF 仅用来试验 ISET 阻抗，闭环稳定性未证。RR/LR 的 00 最宽松裕量仍为 −20.2 mV。U10/U25 保持身份待定。见 slots.json 与 c2。需要电芯 SOA、保护延迟、独立温感和失效证据。
- C3　GPIO.csv、ICD.json、FPC.csv、contact84.csv、privacy.csv 共同约束数据与隐私。DVP8 乐观仍缺 3 根数据线。两座 FPC 位置已重算，84 项接触先后均缺实证。保留主控，禁采集。原夹具试导出的偏网格和库链接问题见 ki 过程文件，最终以 ports.net、port_graph.json、ki/bench_link.json 为准。
- C4　三块 KiCad 工程见 ecad/kicad_project。原位加宽 4 段 VBAT，按项目库校正 50 个双端封装，原皮温器件不动，周边位置调整后双侧名义 0.060 mm。庭院反例 23→13，DRC 警告 153→68，丝印在两次方案后暂停。真实引脚角色暴露 3 个额外电源驱动问题，ERC 错误 13→16，见 drivers.csv。812 未连接、98 线段、0 过孔均保留。没有授权新连线。ki/pcbnew.json 中字面数组另存对比含角度和序列差异，按 UUID、等价角、几何、网及铜连通组复核见 verify.py、native.json、ki/final*.json。阻焊、散热盘和板厂叠层待证，见 DFM.json。
- mechanical/HALO.FCStd 保留主体并加入量规。ce2/Interface_gauges.step 只含 71 个检查实体，mechanical/HALO_screen.step 延用原主体。第二个出口方案下两侧局部静态板间隙 0.25 mm。右麦偏移 3.60 mm、天线条件交叠 1.224 mm³，翻转又侵入排线。见 assembly.json。材料、动态弯折、压合、射频、热和重量未通过验证。
- C5　UID.csv 逐项保留 322 共有、45 缺位、16 旧件。identity.csv、BOM.csv、FACT.json 约束 367 目标位置。217 精确料号未知，19 项身份疑点。quote_input.csv 与 RFQ.md 仅为内部草稿。历史条件估算 2636.89 元，距 2000 元硬门禁和 1500 元目标分别差 636.89 和 1136.89 元。实际同版报价与现金未知，耗材 240、预备 150 各计一次。

## 复核

在候选根或工程内包解开后的根用 Python 3.14 运行 `python -B ce2/cross.py`，只读复算原始波形、引脚、器件和装配证据。用 `python -B ce2/seal02.py verify` 在含 deliveries/CORE-ENGINEERING-02 的候选根核对双包和索引。启用断言。原始波形用下列代码在内存中无损恢复，raw 可直接交 ngspice 读取。

```python
import sys
sys.path.insert(0, 'ce2')
from bounce import B, obj, sha, thaw
for name, entry in obj('ce2/waves/index.json').items():
    raw = thaw((B / 'waves' / (name + '.raw.bp.xz')).read_bytes())
    assert sha(raw) == entry['uncompressed']['sha256']
```

原生命令、返回码和失败尝试见 ce2/log。工具为 WSL Ubuntu 24.04、KiCad 9.0.9、ngspice 42、FreeCAD 1.1.3。波形网表从候选根引用 spice/od.lib，原始输出目录为 delivery/ce2。c1 与 c2 中压缩文本用 gzip 读。变更脚本依赖固定父及其当时的网表、坐标和局部工作文件，按阶段执行，禁止对已封存的设计重复套用位移或覆盖日志。初始 CAD 试验和两轮局部布局作为过程证据保留。以最终 native.json、assembly.json、V.json 及实际文件为准。

## 执行边界

20 行验收矩阵有 4 项局部数字限定通过、9 项失败、6 项阻塞、1 项部分完成。独立关闭根因 0/7。该矩阵包含反例、证据覆盖与局部几何检查，无法据此给出全部产品需求的实测达成率或有效测试覆盖率。整机实测未执行。独立验收制品完成率、单位时间有效产出、重复开发和测试比例、全部历史复用率、整改工时及效率均为 UNKNOWN。T0 列明复用的固定输入，未全量重跑。已计时原生子进程合计 261.5553 s，其中 P0 仿真 189.3538 s，P1 设计和验证 72.2015 s。P2、P3 在此计时范围外，全任务占比 UNKNOWN。归档以包外实际回读为准，分母为本次 1 个交付任务。零分母用 NA。

继承 DEC-01～204、HK-01～06、V1 否决及全部历史约束。WBS 38/100，正式 2/11，38 门禁 6 限定通过、29 OPEN、1 CONDITIONAL、1 FAIL、1 BLOCKED。M09 FAIL，T02 OPEN，D08-B 未冻结，G26 ≤41°C，总重 ≤50 g、目标 <40 g。四电池独立充电、双侧快拆、USB-C、眉框 FPC、后头围电池接口、靠耳麦、冻结外观、A0 无显示、最终光学 6～8 g、普通通孔优先及 01005 最小保持。SNAP-1 BLOCKED，FINAL NOT_GENERATED，formal_routing_authorized=false。RFQ WAIT_SEND 0/5，S0～S5 PLAN_ONLY，01 隔离，02/03 HOLD，04 WAIT_PIN，05 无新任务，06 只读，INFRA BLOCKED，EDA v3.2.7，PERF-00 CONDITIONAL 0/7，100× 未证。无采购、外发、制造、上电、采集、生产放行或晋升。
