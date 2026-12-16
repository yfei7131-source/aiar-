from base7 import *
data=[
('T01','P0','S0','TB6 原始阈值和范围','DEC241；P/../req_conv_01/REQ_TRACE.json','10 个历史 Blob 与中央首条措辞对照','10/10 原文，13 个扩展快照','trace.csv applicability.csv trace.py','X 已省略方向，EA04 明确双向','H05 之前的原始批准及探头规范 UNKNOWN','D/E','历史原件','PARTIAL'),
('T02','P0','S0','两阶段11功能','DEC242 + user G01..11 + S1..4','同一事件轨积分，用户定义优先于历史编号','2×11 加待机休眠佩戴并发','budgets.csv curves.csv load7.py transport.csv service.py','22/22建模，G01上行窗口不足，0/22整机实测','无真实负载和光机，隐私、HFP、HD、时长均待证','D','条件计算','PARTIAL'),
('T03.1','P0','S0','同载供需和热启动','DEC237/240 §2','四方案同状态及DCIR，周期净能','4路线×30行×4角×5状态','routes.csv trade.csv D_joint.csv faults.csv','同工况供能反例。0方案通过','真实效率、功能负载和测点未知','A/B/C','上界','FAIL'),
('T03.2','P0','S0','冷起、快拆与恢复','§3 + Study.B / Boost','ngspice储能、独立监视及UVLO','2.4s 两步长，3.2V冷态等','bank.py power.csv boost.csv iso/Boost.kicad_sch lab/b2Wcold50.xz','W冷启改善，G05仍关断','无电源器件实模和多周期稳态保证','C','降阶仿真','PARTIAL'),
('T03.3','P0','S0','每支路绝对峰<10mA','§3 TB6','逐槽电源端含寄生，连续边沿网格','100ns，同时及错相，1和0.5ns，反流、单故障','hf.csv ladder.csv numeric.csv lab/stackshort1.cir lab/stackshort1.xz','单级11.803mA，三级短接10.650mA，跨接10.892mA','两版失败暂停。需故障隔离、寄生和额定保证','C/D','降阶仿真','FAIL'),
('T04','P0','S0','逐槽Wh与续航','PACK-142 + sources.md','SOC/老化/内阻/效率分离','30行×4角×5状态','battery.csv runtime.csv route_runtime.csv D_threshold.csv','可算区间，低压双拆有不可达行','无保证容量、老化、SOA，不能报续航','D','参数敏感性','CONDITIONAL'),
('T05','P0','S0','充电、预充和断能','S3及TI原厂索引 + §3','ISET和OVP最坏侧，复位和两档预充','四槽，未预充、TS切断与卡滞','sources.md slots.csv hf.csv lab/chg1.xz iso/Study.kicad_sch','原ISET越限，替代复位10mA无余量，RR 4.569A','03身份、NTC、测量误差及独立隔离','B/D','规格和反例','FAIL'),
('T06','P0','S0','11点局部旁路','DEC234-235 + ce6/caps.csv','原端点、偏压、ESR、LC和空间','11点8网，无原对地支路','caps.csv cap_step.csv check/iso1.net iso/Study.kicad_sch','11个局部试件，主板新增0，22u截面冲突','未定数量和选型，未验证稳定性','A/D','隔离图和被动阶跃','PARTIAL'),
('T07.1','P0','S0','双麦与互补管功能脚纠错','DEC236 S3、onsemi p1、ROHM p1','同器件保留功能与UUID，库与三板同版导出','22位号82脚，前后网表，左右硬静音','eco.csv net_delta.json bjt.csv check/post1.net ../ecad/symbols/HALO_IC01.kicad_sym','50端点纠错，模型50us内可下拉，局部13.415mA','未通过制造，源端尖峰未知','A/C','原理图功能映射限定','PASS_SCOPED'),
('T07.2','P0','S0','25项电源驱动','DEC234-236 + ce6/ERC25.csv','逐电源网源、回流、关断及失电','3板，电源输入和全部输出端','ERC25.csv audit.py check/*erc.json','25/25仍报错，代表引脚4变，新增网络0','无可证直接驱动，禁止电源标志','D/E','原生ERC','BLOCKED'),
('T07.3','P0','S0','板图与原理图一致','§3 PCB只读','锁原板字节、网图和规则','3板前后 KiCad10.0.8','check/*drc.json net_delta.json mic_land.csv facts.json','53/812保持，净增50一致性冲突','麦克风焊盘2/6重叠，需另批板级ECO','E','原生DRC','FAIL'),
('T08','P1','S0','装配、热和导声','G26、A0、ce6/fit.json','网格与OCC包络相交，热阻上界','三板双面、11截面、环境25/35/40','space.csv sections.csv Sections.FCStd assembly.json thermal.csv charge_heat.csv','U4截面相交，原天线1.224mm3，G26未证','APG、强度、导声、皮肤热实证缺失','C/D','几何与热预算','FAIL'),
('T09','P1','S0','六网准入与配对','DEC238 + DEC234','实读原端、时序、电气、铜岛生成树','6网9行，812复用，7及9分列','six.csv pairs.json net_hold.csv','0提名，全部禁布','时序、ESD、CL和工艺未证，缺中央原始UUID','D/E','原件和计算','BLOCKED'),
('T10.1','P1','S0','同版联合差量','§3 + CORE §7','交叉解析实体、节点、波形与负控','383行，三板1051节点，42有效波形','bom.csv facts.json verify.py validation.json','版本、拓扑差量与结果算术核对','不覆盖实体和独立验收','C','内部数值及一致性','PASS_SCOPED'),
('T10.2','P2','S0','≤50g，≤2000元，G26≤41°C','§0及ce6/cost.json','质量估算与实际实付、实测分列','实测0套，报价0套','sources.md HANDOFF.md thermal.csv','无实测，实际采购0','需受控整套报价和实测验证','D/E','实物','NOT_RUN')]
keys='id task_priority defect_severity requirement source method bounds artifacts result gap root maturity verdict'.split()
matrix=[dict(zip(keys,r),baseline=P,contract=Z,design_version='CR07/C via VERSION_INDEX',formal_closed='NO')for r in data]
tab('acceptance.csv',matrix)
print(Counter(r['verdict']for r in matrix))
print('sch missing',sum(x['sch_MPN']=='UNKNOWN' and x['sch_uuid'] not in ['','ABSENT']for x in rows('ce7/bom.csv')))
print(Counter(v0['properties'].get('MPN','UNKNOWN')=='UNKNOWN' for v0 in read('facts.json')['parts'].values()))
