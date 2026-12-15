"""One bidirectional local matrix. Device values from P plus same-version delta. Not a formal acceptance."""
from basis import *
from logs import native_logs
from collections import defaultdict
plan="""P1a|0|1|25个供电域及4个新增暴露|KCL和供电时序|比对真实驱动与被动通路|逐网复核电源引脚和板间路径|四域可定位，25个仍开|P1|trace.py drivers.csv trace.json wet.csv|U6及U21各13个缺连，U27所在网10个，U37所在网7个|开路湿检与干燥等价，供电失效无硬件禁止证明|FAIL
P1b|0|1|812项逐端点和真实铜岛|连通分量及树边数|原理图对照pcbnew|三板全网，焊盘及走线UUID|234网，812边，810对保留，2对重选|P1|edges.csv nets.csv trace.py copper.py copper.json comparison.csv|无网拆并，335条影响ERC域，11条涉及失配库，56条涉及间距筛查|交叉标记可重叠，未授权布铜|PARTIAL
P1c|1|1|信号能力与NC分离，拓扑保持|引脚功能与开漏特性|真实符号代替被动或NC类型|查板库属性和原厂手册|11器件27脚，逐引脚保持原端点|P1|eco.py ECO.json changes.csv FACT.json|同版本67/812/25不变，三板原理图PCB一致性报告均0|缺驱动不消项，标注引脚能力不等于已接线|PASS_SCOPED
P1d|1|1|层叠与制造空间|导体不可相交|对照父板规则和封装库|9.0.9同版全板|98段，零过孔，6/6/4层|P1|native5.py preDRC postDRC FACT.json|3个库不符，另64项丝印类，未放宽|制造方叠层和实际安装尺寸未签|BLOCKED
E1a|0|0|冷起大于2.60及维持至少2.5375V|KVL和有限储能|双基座先起与跌落比较|零初值3.30及3.20V，单支路1013.3123欧|冷起3.20失败，已起维持按角点|E1|energy.py ports.csv supervision.dot power/cold50000.cir power/sag50000.cir|3.20仅2.566901，漏电角2.531614V|缺真实冷启动时序和储能下界|FAIL
E1b|0|0|双基座诊断50ms周期|电荷守恒及RC闭式映射|首拍延迟与缩短激励|34uF及19.9uF，应力2.1ms和1.3ms|1.3ms有效值34u时解析下界2.65746V|E1|bounds.csv energy.json power/brief40000.cir power/defer40000.cir|仿真2.662353V，1V8最低1.770187V，末周期能量净变约0|19.9uF下界2.64456V，缺有效偏压寿命保证|CONDITIONAL
E1c|0|0|自耗和掉电|源端积分及截止能量|持续监听禁用，监视与负载分离|四槽不均，双拆，恢复，失电|1.3ms算例仅约15.51ms保守模型时间|E1|power/campaign.json energy.json V.json|周期源端41.054uJ，断源最终0.140057V|电量温度老化未知，禁止由电容推续航|PARTIAL
E2a|0|0|TB6双向每路严格小于10mA|i随寄生充放电斜率变化|H及单短加0至20pF|四支路电芯端，0.1us接触，节点自适应|原指定3.76465及7.95006mA只限无跨接寄生|E2|Sentinel.kicad_sch sweep.py power/bypass500.cir power/ideal500.cir|20pF单短11.03154mA，细化差约0.00059mA|缺真实耦合与源阻抗界|FAIL
E2b|0|0|单短保护与供能同时成立|串联电阻压降|外加独立470欧±1%试件|20pF单短及双基座两端角|端峰4.55756mA，诊断最低2.580175V|E2|Limit.kicad_sch limit.json power/barrier500.cir power/serviceT40000.cir|保护有条件改善，供能不足，不能发诊断许可|器件前寄生和端口位置未知，禁止合入|FAIL
E2c|0|0|监控丧失后独立断能|储能、锁断及共因|失效下拉和泄放对单粘双粘|611ms撤销，实验观察点100mV|健全及单粘约32.5us，双粘不降至阈内|E2|power/shed40000.cir power/weld50000.cir power/double40000.cir power/collapse50000.cir|双粘1ms约316mV，末态612mV，监视轨也掉压|无第三独立源切断证据|FAIL
E3a|0|0|复位默认充电绝对峰|电流与积分误差|Gear与梯形法加严容差|四电芯10mA名义，步长5与2.5us|两方法峰10.04803与9.99997mA|E3|charging.py charge/gear2500.cir charge/trap2500.cir V.json|原10.04959受数值方法影响，名义10仍无正裕量|复位先禁能及全温保证缺失|FAIL
E3b|0|0|预充失步及双隔离|电容压差和串联阻抗|预充后独立匹配及前端许可|全四槽，异常闭合及粘连|原5.64029A，双粘路径仍4.61050A|E3|charge/skipweld50.cir charge/gearlock2500.cir charge/nonconvergence.json|加入许可后Gear抑制，trap细步停滞，不能判过|缺默认关闭与二次验证保证|FAIL
E3c|0|0|温感短地尾流与双路闭锁|电荷积分与直流余能|两端开断与单粘|52ms故障至110ms，辅助失电|右基座2.46800降至0.03651uC|E3|charge/qualify2500.cir charge/weldB2500.cir protection.csv inhibit.csv|单粘右基座2.46962uC，最大左基座3.35295uC|模拟门限和延迟不构成器件保证|PARTIAL
E3d|0|0|四槽REG、OVP、UVP和SOA|极限值相减|00与03及充电器对照|4.20和4.35，0至60度交集|00配高压最佳仍负11mV，03最小正11mV|E3|protection.csv BOM.csv sources.md|低压00最小13mV，U10/U25隔离|全温单体包络、双NTC和身份缺证|BLOCKED
I1a|0|1|固定主控零非法复用，数据链完整|双射和带宽界|DVP与有重传串行|8MHz，15fps，一次重传|DVP至少12对5，串行缺CS、请求和故障|I1|interfaces.py ICD.svg ICD.json timing.csv privacy.csv|27672字节极限，32768帧超时，隐私双粘63个不安全真值|硬件授权、持续电源、模组和导线未批准|FAIL
I1b|0|1|快拆双侧84及FPC全配对|有向约束最长路径和刚性不变量|5040排列，1um量化|3度及0.05mm相对高度误差|试排0.461mm跨度可84/84，最小5.44um|I1|spring.csv thin_stroke.csv fanout.csv ends.csv|实物签认0/84，径向2度负20.08um，左17个端点仅试排|键位、正反面、行程、磨损和带载顺序无证|PARTIAL
M1a|0|1|眉端连续和板间隙|中性层弧长守恒|分布弯曲替代刚转|左右正负5度，0.5度步进，横偏正负0.1mm|126姿态最大眉端间隙0和交叠0|M1|flex.py CAD.json Envelope.step occ.py occ_readback.json|静板最小0.16856mm，末端漂移最大0.06051mm|应变、连接器、连续轨迹与寿命未签|CONDITIONAL
M1b|1|1|天线装配及声道|实体布尔交与公差|内凹量规、缩孔和偏置|27个天线角和12个声孔角|声孔净间隙最小0.008mm|M1|CAD.json Envelope.step occ_readback.json|天线原交1.224mm³未变，试切最小净距0.05mm|外壳冻结，RF、声压和密封缺试验|FAIL
S1a|1|1|同版BOM和实际现金、重量|物料守恒|原板和目标账本分列|338封装对383行，含缺位|原板未知161至157，账本217不变|S1|facts.py BOM.csv FACT.json cost.json|45缺16旧19争议，实际报价0，质量与G26未测|缺同条件报价、密度、热测和QTY1，未放行|BLOCKED
V1|1|0|独立复算及负控|原始双精度反解|NumPy第二解析和OCC二次读取|每个有效时窗四路及固定父对照|62/62完整重建，8/8负控被拒|V|cross.py V.json native_logs.tar.xz|1476423点，2352个支路窗口，22对细化，6组采样不合格，另1组截停|仅执行窗口复算通过，中央另验|PASS_SCOPED"""
def build():
 matrix=[]
 for r in plan.splitlines():
  key,u,risk,demand,law,route,conditions,goal,ref,files,value,gap,status=r.split('|')
  if 'preDRC' in files:files=files.replace('preDRC postDRC','predrc1.json predrc2.json predrc3.json postdrc1.json postdrc2.json postdrc3.json')
  assert all((B/name).is_file()for name in files.split())
  matrix.append(dict(id=key,task_priority='P'+u,defect_severity='local S'+risk,requirement=demand,source=fixed[1]['sha']+' '+ref+' / sources.md / constraints §3',principle=law,design_method=route,boundary=conditions,finding=goal,raw_and_design=files,version=version,result=value,gap_stop=gap,maturity='digital candidate only',exit=status))
 assert len(matrix)==20
 tab('acceptance.csv',matrix)
 logs={k[:-5]:json.loads(b) for k,b in native_logs().items()};logs['occ']=obj('ce5/occ_readback.json')
 tags={p:g for g in ('power','charge')for p in obj('ce5/'+g+'/campaign.json')};tags['skipclose2500']='charge'
 mod=defaultdict(float);pri=defaultdict(float)
 for k,q in logs.items():
  g=tags.get(k,'M1' if k in ('fold','occ') else 'T0' if k in ('ng','sch','kernel','release')else 'E fixture'if k.startswith(('sentinel','limit'))else 'P1')
  tr='P0'if g in ('charge','power','M1') and k!='occ'else 'P3'if g=='T0'else 'P1'
  mod[g]+=q['elapsed_s'];pri[tr]+=q['elapsed_s']
 record('scope.json',dict(counts=Counter(x['exit']for x in matrix),native_calls=len(logs),native_elapsed_s=sum(pri.values()),priority_s=pri,module_s=mod,unconverged_s=logs['skipclose2500']['elapsed_s'],scope='Exclusive logged child process wall time, including failed run. Module and priority are separate views. Code, reasoning, uninstrumented calls, compression, sync and central acceptance excluded. No estimate of entire resource shares.'))
 print(obj('ce5/scope.json'))
if __name__=='__main__':build()
