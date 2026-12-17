"""Rail ledger for A0 only. Voltages V, currents mA, power mW. Never infer full product load."""
from base3 import *
def calculate():
 a=obj('ce3/FACT.json')['physical']
 def get(r):return a[r]['value']
 assert get('PCB1:U1')=='ESP32-S3FH4R2'
 assert get('PCB1:R_FB_3V3_1')=='453k_1pct' and get('PCB1:R_FB_3V3_2')=='100k_1pct'
 rails={}
 for k in ['3V3','1V8','VSYS']:
  rails[k]=[n for n,u in a.items()if u['ref'][0]=='C' and set(u['nets'].values())=={k,'GND'}]
 assert not rails['3V3'] and not rails['1V8']
 assert all(get('PCB%d:C%d'%(i,3*(i-1)+j))==('T527I107M006ATE100' if j==1 else 'GRM188R60J476ME15') for i in (1,2)for j in (1,2,3))
 reg=[v*(1+4.53*x/y) for v,x,y in [(.591,.99,1.01),(.6,1,1),(.609,1.01,.99)]]
 # Per-part current rather than extrapolation from the historic aggregate. Separate model knobs and unknowns.
 components=[]
 def part(rail,ids,purpose,current,source,rule):
  keys=ids.split()
  assert all(k in a for k in keys),keys
  components.append(dict(rail=rail,UID=ids,count=len(keys),function=purpose,each_mA=current,source=source,classification=rule))
 part('3V3','PCB1:U1','CPU / memory',U,'ESP v2.2 pp64,67-68. See scenario rows','series proxy, extra R2 SRAM, boot and peripheral current unknown')
 part('3V3','PCB1:U3','IMU',.685,'Bosch -08 p26','normal typ. Suspend 0.0035, LP accel as low as 0.004')
 part('3V3','PCB1:MK1 PCB2:MK2','stereo inputs',1,'PUI p1','normal 0.82..1.0; clock off 0.005')
 part('3V3','PCB1:R_SKIN_R PCB2:R_SKIN_L','skin sensing',.165,'10k/10k at nominal','derived 25C per divider, higher hot. Keep for all modes')
 part('3V3','PCB1:R_FB_3V3_1','feedback',3.3/553,'Rtop+Rlow','DC only')
 part('3V3','PCB1:R_I2C0_SCL PCB1:R_I2C0_SDA','held low',3.3/2.2,'2.2k','I2C duty 0..1, stuck low limit')
 part('3V3','PCB2:R_I2C1_SCL PCB2:R_I2C1_SDA','held low',3.3/4.7,'4.7k','I2C duty 0..1')
 part('3V3','PCB1:U5','1V8 supply',U,'1V8 terminates at FPC','LDO enabled. Idle and external loads unknown. No display, not a 35mW subtraction')
 part('VSYS','PCB1:U11 PCB2:U20','stereo amplifiers',2.4,'ADI MAX98357A','quiescent proxy. Muted 0.001 each trial. Speaker efficiency hypothetical')
 part('VSYS','PCB1:U4','buck',.020,'TI DRL p5','non-switching only; treated as overhead outside incremental efficiency')
 part('VSYS_SRC','PCB1:U6 PCB2:U21','fuel gauge',.050,'TI p1','normal typ. 0.009 asleep. Integrated 7 milliohm typical. Cannot identify individual sources')
 part('VSYS','PCB1:U12 PCB2:U26','reference',.0039,'TI REF33 p1','typical')
 part('cell','PCB1:U13 PCB1:U16 PCB2:U29 PCB2:U32','current sensor',.085,'SGM p1','typical, excludes input bias')
 part('cell','PCB1:U14 PCB1:U17 PCB2:U30 PCB2:U33','error amplifier',.010,'TI TLV904x','typical excluding gate drive')
 part('diode OR','PCB1:U15 PCB1:U18 PCB2:U31 PCB2:U34','reverse protection',.016,'inherited scenario','bias assumption. Not the 22k output pull current')
 part('various','PCB1:U2 PCB1:U19 PCB2:U27 PCB3:U36 PCB3:U35 PCB2:U28 PCB3:U37','control, detect, wet, privacy',U,'combined residual swept below','preventive default-off, no sensor acquisition')
 part('cell','PCB1:U7 PCB1:U8 PCB2:U22 PCB2:U23 PCB1:U9 PCB1:U10 PCB2:U24 PCB2:U25','PCM and charger leakage',U,'cell-specific external pack and reference unknown','no USB or RFQ')
 tab('rails.csv',components)
 # Differentiated CPU points at 3.3 V. all mode currents remain conditional even with named loads.
 modes={'deep_latched':(.007,0,0,0),'sleep_wake':(.240,0,0,0),'idle40':(13.2,0,0,0),'idle40_io':(18.8,0,0,0),'listen40':(18.8,1,0,0),'active80':(28.4,1,0,0),'audio20':(18.8,1,1,20),'RX_peak':(93,0,0,0),'TX0_peak':(176,0,0,0),'boot_trial':(60,0,0,0),'fault_i2c_low':(.240,0,0,0)}
 def demand(name,V,eta,extra):
  cpu,mic,audio,spk=modes[name];asleep=name in ['deep_latched','sleep_wake','fault_i2c_low']
  d=1 if 'fault' in name else .1 if mic else 0
  rail=3.3*(cpu+2*(1 if mic else .005)+(.0035 if asleep else .685)+2*.165+3.3/553+d*(2*3.3/2.2+2*3.3/4.7))
  direct=V*(2*(2.4 if audio else .001)+.020+2*(.009 if asleep else .05)+2*.0039+4*(.085+.010+.016))+spk/.8
  return rail,direct,rail/eta+direct+extra
 def upper(vc,rs,im):return sum((v-im*.001*r)*im for v,r in zip(vc,rs))
 states=[];pulses=[];caps=[]
 for net in ['both_connected','one_removed','both_removed','one_base_fault']:
  N={'both_connected':4,'one_removed':3,'both_removed':2,'one_base_fault':1}[net]
  for V in [3.2,3.7,4.35]:
   for name in modes:
    r,d,p=demand(name,V,.90,5);lo=demand(name,V,.95,0)[2];hi=demand(name,V,.8,15)[2]
    rs=[1.1323,1.1323,1.0478,1.0478][:N]
    b=upper([V]*N,rs,10);q=upper([V]*N,rs,8)
    # 1.8 V output unspecified. extra mW accounts for assumed residuals only. upper bounds never prove service.
    states.append(dict(event=net,n=N,OCV=V,mode=name,rail3_mW=r,direct_mW=d,terminal_proxy_mW=p,optimistic_mW=lo,stress_mW=hi,strict_10mA_bound_mW=b,trial_8mA_bound_mW=q,unknown_allowance_at8_mW=q-d-r/.9,largest_branch_lower_mA=p/(V*N),buck_can_reach_nominal_even_ideal=V>=reg[1],result='POWER_DEFICIT_AT_NAMED_LOAD' if p>=b else 'NOMINAL_RAIL_UNREACHABLE' if V<reg[1] else '8mA_TRIAL_DEFICIT' if p>q else 'ENERGY_ONLY_CONDITIONAL'))
  for name in ('TX0_peak','RX_peak','boot_trial','audio20','active80'):
   # Storage upstream of converter at 3.7..3.42, explicit terminal-to-bus transfer loss. Current allowance must also cover controls.
   hiV=3.70;vmin=3.42;eff=.95
   peak=demand(name,3.7,.90,5)[2];idle=demand('sleep_wake',3.7,.90,5)[2]
   continuous=upper([3.7]*N,[1.1323]*N,8)*eff
   for c in [131,2*(80+94*.16),262,2*(100+94*.33),388]:
    for esr in [.02,.10]:
     vlo=vmin+peak*.001/vmin*esr
     E=.5*c*(hiV**2-vlo**2)
     deficit=max(0,peak-continuous);spare=continuous-idle
     pulses.append(dict(n=N,mode=name,Ceff_uF=c,ESR=esr,E_uJ=E,hiV=hiV,min_bus=vmin,peak_mW=peak,idle_mW=idle,available_mW=continuous,upper_pulse_us=E/deficit*1000 if deficit else 'no steady deficit in screen',recover_full_ms=E/spare if spare>0 else 'never',duty_max=min(1,max(0,spare/(peak-idle))),need_C_for400us=2*.400*deficit/(hiV**2-vlo**2)))
 for f in [0,.16,.33,.5,1]:
  for cp in [80,100,120]:
   cap=2*(cp+94*f)
   caps.append(dict(assumed_total_retained_MLCC=f,poly_each_uF=cp,system_uF=cap,precharge_to_3p6_ms_no_load_min=cap*3.6/32,energy_at_3p6_uJ=.5*cap*3.6**2))
 tab('modes.csv',states);tab('duty.csv',pulses)
 record('budget.json',dict(mode_inputs_CPU_mA_audio_flags_speaker_mW=modes,stage='A0 no display. No optics dummy and no historical total used. 4.35 all cells is an overgenerous mathematical ceiling only. RR/LR 4.35, RB/LB 4.20.',cap_connections=rails,postbias=caps,postbias_actual_uF=U,why='C1/C4 T527 100u ±20%, 100mΩ catalogue. Four 47u X5R in parallel across two electrically separated reservoirs. MLCC ageing, bias, frequency and interconnect inductance unknown. 262u requires 32.98% net retention with nominal polymer. One-sided access is less. No guaranteed minimum including polymer without conditions.',u4_regulation_V=reg,u4='0.6V nominal PWM, 591..609mV, +/-1% resistors. No IFB or layout error in bounds. Buck cannot boost. 3.2V input excludes full nominal rail, not necessarily all operation at lower voltage. 3V3 native direct C absent; L1 marking 2R2 not proven against TI 1u design matrix. Never use VSYS capacitance as output filter.',u5='No direct 1V8 cap across three boards. U5 DQN pin 1 OUT, 2 GND, 3 EN and 4 IN verified against TI. Both EN and IN on 3V3. No independent sequencing on the schematic. Load unverified.',boot='60mA proxy. Real inrush unknown. An added 22u to 3.318V stores 121uJ and draws 73mA for a 1ms linear ramp before active load. Not installed. Need output capacitance, soft start timing and simultaneous rail capture.',uncertainty='Independent scenario points. 0/5/15 mW placeholder residual incl 1V8 idle, pulls, LDO, U19, external loads and bias not upper guarantees. Efficiency 95/90/80% separate. Sleep transitions require external isolation; light sleep may float GPIO. Safety sensing, wet/undervoltage inhibit, PCM, thermal and unambiguous camera-off mandatory. No assumption that sleep implements all. RF peak duration and duty unknown. 20mW is two speaker sum hypothesis.',limits='All battery-only, DC resistance screen inherited adverse pair, no sharing guarantee. Identical SOC hypothetical. Actual load UNKNOWN. duty uses terminal-to-bus factor .95 and treats rail demand as bus power including direct overhead, conservative on duplicated margin. Include ESR, recovery and positive cycle surplus. No operating approval.'))
 print(rails,reg)
 for x in states:
  if x['n']==2 and x['OCV']==3.7: print(x['mode'],round(x['terminal_proxy_mW'],3),x['result'])
if __name__=='__main__':check();calculate()
