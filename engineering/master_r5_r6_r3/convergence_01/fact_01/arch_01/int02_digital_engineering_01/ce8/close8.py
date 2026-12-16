from base8 import *
z=[]
def line(i,p,s,req,method,inputs,files,result,gap,root0,maturity,status):
 z.append(dict(id=i,priority=p,severity=s,requirement=req,source='Z EXECUTION §2-3 '+i.split('.')[0]+' + sources.md',method=method,conditions=inputs,artifacts=files,result=result,gap=gap,root=root0,maturity=maturity,verdict=status,parent=P,central=Z,design='J08 C in VERSION_INDEX.json / ce8, otherwise explicit relative path',official_close='NO'))
line('T01.1','P0','S0','四方案同工况持续供能','轨积分和DCIR反解，先能量后峰值','60×4路线×4角×5状态','budget8.py ABCD.csv architecture.csv faults.csv conditions.csv','六项卸载后仍各80/80负裕量','要求同服务电流、效率和启动实证','A/B','条件反证','FAIL')
line('T01.2','P0','S0','隔离重构','电源分域，逐源限流，独立否决','E1/E2，USB有条件供业务，电池供监视','iso/Power08.kicad_sch iso/Power08.kicad_sym check/iso1.net E_boundary.csv state.csv','中值上界19.14/9.57mW，USB边界独立','不提供脱线业务，硬件否决未实现','A/B/C','隔离原理图与降阶模型','FAIL')
line('T02','P0','S0','G01至11两形态','射频、唤醒、等待、外设同周期积分','Z A0_MARGIN和P ce7/routes，双模式含并发','services.csv events.csv legacy880.csv reduction.csv','880/880对齐，22/22建模，0/22实测','无负荷、HFP、光机、隐私联锁或容量保证','D','条件计算','PARTIAL')
line('T03.1','P0','S0','历史阈值和测点','按原文逐行核Git对象，重算原始波形','P/ce7/trace及四组双步长','trace.csv trace8.py historic.csv','23/23历史行一致，充电反例4568.54mA','最早正式批准与物理带宽未知','D/E','历史来源','PARTIAL')
line('T03.2','P0','S0','各槽绝对峰<10mA及断能','ngspice有符号极值和关断后监听','26对新试验，52波形×4槽','energy8.py lab/ tb6.csv state.csv','E2寄生12.129mA，共因误许可4.703V','两次失败停止，需寄生上限和独立关断证据','A/C','降阶反例','FAIL')
line('T04.1','P0','S0','三图驱动及回流','源端回溯和原生再导出','25/25，含反供断电与回流','../ecad/ chains.csv erc25.csv schematic.py schematic_validation.json check/after*','20条显式连线，1051实节点守恒，ERC仍25','未证器件真实驱动与回流，不制造驱动','A/D','主候选原件','PARTIAL')
line('T04.2','P0','S0','11处局部外围','接回实际管脚，RLC与偏压试验','8个板网，G02+摄像负载+四路充电压力','caps11.csv periph8.py periph.csv lab/cap* iso/nodes.json','11/11隔离图，0主版新增，半容峰410.55mA','偏压角失败，环路、装配及回路未证','B/C','降阶反例','FAIL')
line('T05.1','P0','S0','三族引脚视图','引脚1、镜像、极性和既有铜岛','22对象88个焊盘记录','manuals.json inspect8.py pins.csv families.csv','NST七处错误，13个RB极性一致，双麦阻断','结论限引脚几何，非制造认证','B','原件对照','PASS_SCOPED')
line('T05.2','P0','S0','声孔与载板冲突','真实环形焊盘导入，孔口净空','MK1、MK2','iso/Preview.pretty/ mic_failure.json pins.csv','偏心0.25，径向余量−0.175mm','须另裁连铜、声孔、密封公差与掩膜','E','仅独立封装','BLOCKED')
line('T06.1','P0','S0','白名单纠错及负控','预像+原生+SWIG+独立解析+临时索引','先拒共享库后独立新库，错UUID、哈希及铜','allowlist.json reject2.json first_trial.json pads42.csv adoption.json reverse.patch rollback.json','7封装42焊盘，3/3拒绝，回退树等于P','量产DFM未验证','B','主候选对象级','PASS_SCOPED')
line('T06.2','P0','S0','图板逐项核对','原图原板UUID及网络','124网项+75字段','parity199.csv islands.json drc53.csv','199→159，候选消除40，新增0','10麦克风、74 NC、75字段未解','A/E','三板原生检查','PARTIAL')
line('T07.1','P1','S1','空间装配','XY区间+OCC实体与公差，重开原件','2套×46个，三板占用','cad8.py envelopes.py assembly.csv free.csv iso/*.FCStd cad.json','标准36紧凑20个名义碰撞','无合规联放，公差及声道、天线和返修待证','A/C','局部装配反例','FAIL')
line('T07.2','P1','S0','G26≤41℃','反求总等效热阻','35°C、中值需求强制供能、含充电压力','thermal.csv cost8.py','E2 G08无充电需≤11.69K/W','非实测，皮温与热点热路未知','D','上界试算','CONDITIONAL')
line('T08','P1','S1','≤50g及≤2000元','UID和同版封装重联，质量与MOQ模型','383行，338个板实体，45缺位','bom.csv iso/BOM.csv cost.json cost8.py','主版数量差0，7条封装差，合格报价0','缺价、材料、损耗、称重及含税运费','D','缺实证','PARTIAL')
line('T09.1','P0','S0','无新增图板退化','原件重导+独立复核','KiCad10.0.8全严重度含走线，三板','facts.json check/ log/ audit8.py joint8.py verify8.py','未新增，53 DRC 812未连25 ERC，仍有159项差异','仅回归有效，非准入','C','候选回归','PASS_SCOPED')
line('T09.2','P3','S0','量产与布线禁令','继承冻结','234网6个B','islands.json P/ce7/net_hold.csv','0提名，0授权，无实测','超范围，不开展','E','无放行','NOT_RUN')
tab('acceptance.csv',z)
logs=[json.loads(s)for s in read('lab/log.json').values()]+[read('log/'+p.name)for p in (B/'log').glob('*.json')]
tot=sum(x['s'] for x in logs)
g={k:sum(x['s']for x in logs if x['task_priority']==k)for k in ['P0','P1','P2','P3']}
m={k:sum(x['s']for x in logs if x['module']==k)for k in ['ECAD','Power','CAD']}
a=dict(coverage='execute8 subprocess elapsed only. 84/84. Design, data reduction, earlier runs, T0, Git and delivery time, total tokens, actual engineering hours UNKNOWN',observed_s=tot,priority_s=g,fractions={k:x/tot for k,x in g.items()},module_s_separate=m,new_unique_spice=len(read('lab/log.json')),repetition_without_basis='0/58 new SPICE, distinct stimuli or required step checks. Outside denominator UNKNOWN.',reuse='6/6 frozen ce7 named originals, 880/880 A0 comparisons',tech_delta='40/199 parity candidate elimination, 0/25 ERC, 0/53 DRC, 0/812 opens resolved. No physical verification.',matrix=Counter(x['verdict']for x in z),formal='0 new roots accepted. Independent throughput and closure rate UNKNOWN. No PERF/WBS change.',sync='1 final checkpoint, actual status in detached receipt. No archive counted before verification.')
put('resources.json',a);print(a)
