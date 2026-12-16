"""Power at useful rails, then battery-side scenarios. Never turn an event peak into a measured mean."""
from base7 import *
# id, function, host, cloud, link, event, ms, period ms, duration s, mic, speaker, camera, final optical, cpu
cases=[
('G01','智能助手','唤醒后编排、ASR/TTS','授权推理','语音16k×16 mono 256kb/s + reply','BLE_TX',.4,5,60,1,1,0,0,28.4),
('G02','视觉识别','JPEG解码与识别','可选授权推理','32KiB/frame × 1/s, 4ms×2 Wi-Fi 54Mb/s payload benchmark','WIFI_TX',8,1000,30,0,0,1,1,33.1),
('G03','实时翻译','连续转写、翻译和合成','可选语言模型','双麦降采样16k mono，双工另验','BLE_TX',.4,2,600,1,1,0,1,28.4),
('G04','AR导航','手机GNSS与路线解算','地图更新','指令32B/100ms，视场与定位未证','BLE_RX',.4,100,1800,0,1,0,1,16.2),
('G05','会议纪要','时间戳与加密存储','授权总结','双麦48k×64帧内，单声道压缩后上行目标32kb/s','BLE_TX',.4,20,3600,1,0,0,0,28.4),
('G06','记忆回溯','授权检索与本地索引','可选向量查询','已授权内容回放，无后台采集，64kb/s','BLE_RX',.4,10,120,0,1,0,1,16.2),
('G07','智能提词器','文稿和滚动同步','无','文本64B/200ms，A0音频提示','BLE_RX',.4,200,600,0,1,0,1,16.2),
('G08','高清拍照录像','接收存储与编码','可选备份','32KiB×15fps 3.932Mb/s仅链路试例，非HD证明','WIFI_TX',8,1000/15,120,0,0,1,0,49.6),
('G09','消息提醒','通知授权与过滤','无','64B/秒，提示音','BLE_RX',.4,1000,10,0,1,0,1,13.2),
('G10','蓝牙免提通话','电话和音频网关','运营商','HFP需BR/EDR，LE接收仅替代压力','BLE_RX',.4,2,300,1,1,0,0,28.4),
('G11','手机无线投屏','投屏编码','无','Wi-Fi接收假设8Mb/s，解码与显示接口未证','WIFI_RX',5,10,300,0,0,0,1,49.6),
('W','正常佩戴','连接管理','无','周期接收','BLE_RX',.4,1000,60,0,0,0,0,13.2),
('ST','待机','连接管理','无','轻睡唤醒假设，不含重联','BLE_RX',.4,2000,3600,0,0,0,0,.28),
('SL','休眠','无','无','RTC only，掉线','OFF',0,1000,3600,0,0,0,0,.007),
('CC','并发 会议+导航','同时记录与地图','条件','同一周期复用无线，单主控一次计，非两个均值相加','BLE_TX',.4,10,900,1,1,0,1,33.1)]
radio={'BLE_RX':93,'BLE_TX':176,'WIFI_RX':88,'WIFI_TX':291,'OFF':0}
slots=['RB','RR','LB','LR']
states={'four':[0,1,2,3],'left_out':[0,1,2],'right_out':[0,2,3],'both_out':[0,2],'recover':[0,1,2,3]}
def rail(cpu,mic,amp,cam,opt,v=3.7,scale=1):
 # audio power model, upstream boost/buck excluded, do count LDO dissipation.
 i=cpu+(.685 if cpu>1 else .0035)+(2*(.82 if mic else .005))
 c18=cam*120*scale
 d=opt*200*scale
 audio=amp*(v*2*2.4+20*scale/.8)
 return [3.3*i,c18,c18*(3.3/1.8-1),audio,d,2*scale]
def budgets():
 curves=[];f=[];legacy=obj('../ARCH_01_REVIEW.json')['function_map']['functions']
 for phase in ['A0','AR']:
  for g,title,phone,cloud,link,w,t,T,d,m,a,c,o,base in cases:
   opt=o*int(phase=='AR');k=int(g[1:])if g.startswith('G')else 0
   reason={'G10':'HFP BLOCKED，仅LE负载代理','G08':'HD未证，传输压力代理','G02':'相机和隐私联锁未证'}.get(g,'条件工况')
   if phase=='A0'and g in ('G03','G04','G07'):reason='仅听觉替代试算，显示子功能不可用'
   if phase=='A0'and g=='G11':reason='无显示不可用，仅无线压力'
   if opt:reason+='，双目光机负载代理'
   if g=='G06':reason+='，仅授权检索，不含建库'
   start='允许佩戴+电源/温度健康+用户授权'+(' + 独立指示及物理允许（未证）'if c or m else '')
   module='U1/S3+U3 IMU+监控'+('+MK1/2 I2S 48k×64'if m else '')+('+U11/20'if a else '')+('+U5/相机待定'if c else '')+('+双目待定'if opt else '')
   w0=radio[w];part=t/T
   vals=[]
   for scale in [.5,1,2.1]:
    u=rail(base,m,a,c,opt,scale=scale);v1=rail(w0,m,a,c,opt,scale=scale)
    P=sum(u)*(1-part)+sum(v1)*part;vals.append(P)
    if scale==1:
     peak=max(sum(u),sum(v1));mean=P
     for name,t0,t1,arr in [('event',0,t,v1),('rest',t,T,u)]:
      if t1<=t0:continue
      curves.append(dict(phase=phase,id=g,segment=name,t0_ms=t0,t1_ms=t1,period_ms=T,P33_mW=arr[0],P18_mW=arr[1],ldo_loss_mW=arr[2],VSYS_audio_mW=arr[3],display_mW=arr[4],monitor_mW=arr[5],total_mW=sum(arr)))
   f.append(dict(phase=phase,id=g,title=title,applicability=reason,glasses=module,phone=phone,cloud=cloud,data=link,start=start,concurrency='同一事件外设同时开，RF取代CPU值，双工时序未测'if g!='CC'else 'G05+G04 共用U1/IMU/射频',rails='3.3V / VSYS 3.70V'+(' / LDO1.8V'if c else '')+(' / 光机电压 UNKNOWN'if opt else ''),base_mA=base,rf=w,rf_mA=w0,peak_ms=t,period_ms=T,duration_s=d,average_mW=mean,peak_mW=peak,energy_mWh=mean*d/3600,scenario_range_mW=[vals[0],vals[-1]],source='sources.md S1-S4; load7.py; curves.csv; no physical data',uncertainty='UNKNOWN. 0.5/2.1× scenario on camera, audio output, optics, monitor only. not guaranteed',legacy_same_id=legacy[k-1]['requirement_I10']if k else 'NA',verified='NO'))
 tab('curves.csv',curves);tab('budgets.csv',f)
 return f
def energy(f):
 # Scenarios use a constant-voltage energy proxy only, no capacity, ESR or thermal guarantee.
 corners={'mid':(25,[3.7]*4,[.4,.6,.4,.6],1,1,1,.88),'cold_aged':(-10,[3.2]*4,[1.4,1.8,1.4,1.8],.7,.8,.25,.75),'unequal':(40,[3.75,4.2,3.22,3.8],[.2,.9,1.1,.4],.9,.85,.65,.82),'full_event_only':(25,[4.2,4.35]*2,[.2,.3]*2,1,1,1,.9)}
 sl=[];res=[];front=[];power=[]
 for corner,(temp,vol,dc,kt,age,soc,eff)in corners.items():
  for st,active in states.items():
   mwh=0;mic=0
   for j in active:
    cap=[40,31][j%2];usable=cap*kt*age*soc
    v=vol[j]-.010*dc[j]
    mwh+=usable*vol[j];mic+=10*v
    sl.append(dict(corner=corner,state=st,slot=slots[j],T_C=temp,OCV_V=vol[j],DCIR_ohm=dc[j],capacity_mAh_unverified=cap,SOC_usable_proxy=soc,temp_capacity_factor=kt,SOH=age,available_mAh=usable,Wh_ocv=usable*vol[j]/1000,V_at_limit=v,exclusive_mW=10*v,discharge_loss_mW=.1*dc[j]))
   for row in f:
    p=row['average_mW'];pk=row['peak_mW'];g=row['id']
    for name,eta,I,iq in [('A',eff,10,0),('B',eff*.96,7.5,.3),('C',eff*.95,10,.6),('D',min(.96,eff+.04),10,0)]:
     # equal independent extraction ceiling, no credit for perfectly matched sharing in verdict
     sup=sum(I*(vol[j]-.001*I*dc[j])for j in active)
     railmax=sup*eta-iq;net0=railmax-p;T=row['period_ms'];win=row['peak_ms']
     e=max(0,pk-railmax)*win/1000
     result='FAIL_PERIOD' if net0<=0 else 'HOLD_PEAK' if railmax<=pk else 'CONDITIONAL_ONLY'
     if name=='A' and max(vol[j]for j in active)<3.318:result+=' + FAIL_BUCK_TARGET'
     if st=='recover':result+=' + SEQUENCE_OPEN'
     res.append(dict(phase=row['phase'],id=g,route=name,corner=corner,state=st,demand_mW=p,peak_mW=pk,slot_limit_mA=I,eta=eta,loss_mW=(p+iq)*(1/eta-1)+iq,ceiling_rail_mW=railmax,margin_mW=net0,net_storage_mJ_per_period=net0*T/1000,min_peak_buffer_mJ=e,min_uF_at_3p6_to3p0=2000*e/eta/(3.6**2-3**2),result=result))
     if name=='B'and corner=='mid' and st=='four':
      front.append(dict(phase=row['phase'],id=g,allowed_mW=railmax,required_reduction_pct=max(0,-net0/p*100),required_slots_3p7_exclusive=math.floor(p/(37*.88))+1,min_pack_OCV_ideal_4slot=p/40))
    # general conditional runtime via independent sharing proportional to usable charge. Correct for resistive loss.
    capsum=sum([40,31][j%2] for j in active)
    w=[([40,31][j%2]/capsum if j in active else 0) for j in range(4)]
    V=sum(x*y for x,y in zip(vol,w));R=sum(x*y*y for x,y in zip(dc,w))
    need=p/eta0 if (eta0:=eff) else 0
    disc=V**2-4*R*need/1000
    im=2000*need/1000/(V+math.sqrt(disc)) if disc>=0 else math.inf
    time0=capsum*kt*age*soc/im; feasible=im*max(w)<10 and corner!='full_event_only'and st!='recover'
    power.append(dict(phase=row['phase'],id=g,corner=corner,state=st,assumed_eta=eff,rail_mean_mW=p,Wh_OCV=mwh/1000,required_total_mA=im,required_mA_RB_RR_LB_LR=[im*x for x in w],cell_ohmic_mW=im**2*R/1000,strict_terminal_limit_mW=mic,conditional_energy_hours=time0 if feasible else 'NA',explanation='perfect buffered allocation only, peak and rail not certified'if feasible else 'constant full voltage / recovery nonstationary or average current infeasible',actual_h='UNKNOWN'))
 tab('battery.csv',sl);tab('runtime.csv',power);tab('routes.csv',res);tab('D_threshold.csv',front)
def parts():
 z=[]
 for j,k in enumerate(slots):
  hv=j%2
  ri=[15,19.1][hv];v=[4.2,4.35][hv];ov=[4.275,4.425][hv];p=[1,1,2,2][j]
  z.append(dict(board=p,slot=k,charger=['U7','U8','U22','U23'][j],VSET_k=[27,24][hv],ISET_k=ri,Vreg=v,reg_hi_25C=v*1.005,nom_mA=300/ri,lo_mA=270/(ri*1.01),hi_mA=330/(ri*.99),excess_mA=330/(ri*.99)-10,precharge='actual UNKNOWN, 30k test only 1.4..2.6mA',pcm=['U9','U10','U24','U25'][j],identity=['BQ29700DSER','BQ29703DSER HOLD'][hv],ovp_nom_V=ov,ovp_delay_s_nom=1.25,uvp_nom_V=[2.8,2.3][hv],uvp_delay_ms_nom=[144,20][hv],ovp_guard_mV_25C=(ov-.010-v*1.005)*1000,margin_to_cell_SOA='UNKNOWN',current_shutdown='FAIL: PCB does not prove hard branch cutoff, status NC, NTC '+k+' return/thermal independence UNKNOWN'))
 tab('slots.csv',z)
if __name__=='__main__':energy(budgets());parts()
