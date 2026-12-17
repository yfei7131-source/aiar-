"""EA04 operating envelope, explicit terminal allocation. No field IO."""
from ea import *
# theta in degC, resistance ohm. Conservative illustrative transfer interval, not certification.
def ntc(theta,r=1,b=1):
 return 10000*r*math.exp(3380*b*(1/(theta+273.15)-1/298.15))
def solve_temperature():
 cuts=[]
 for p,r,b,vp,eps,err in itertools.product([.99,1.01],[.99,1.01],[.99,1.01],[1.773,1.827],[-.001,.001],[-.033,.033]):
  ratio=100e3*(1+eps)/(100e3*(1+eps)+365e3*(1-eps))+err/vp
  critical=24900*p*ratio/(1-ratio)
  trip=1/(1/298.15+math.log(critical/(1e4*r))/(3380*b))-273.15
  cuts.append(dict(pull_fraction=p,R25=r,beta=b,Vout=vp,divider=eps,comparison_error_V=err,trip_degC=trip))
 tab('trip.csv',cuts)
 return [min(o['trip_degC']for o in cuts),max(o['trip_degC'] for o in cuts)]
def load_parts():
 return [
 ('RAW','TPS3431',1,19,'SNVSB66A p5 supply maximum. Pullup fault adds up to RAW/100k separately'),
 ('RAW','TPS3840PL25 trial',1,1,'allocation, actual suffix and valid POR to verify'),
 ('RAW','reverse interlocks and independent latch',4,5,'allocation only'),
 ('RAW','LDO + leakage',1,10,'allocation incl board, input and ground current. Test at full bias'),
 ('V18','skin window pull',2,1.827e6/(24900*.99+ntc(41,.99,1.01)),'hypothetical separate 24.9k + NCP15XH103F03RC at 41C. Native 10k untouched'),
 ('V18','TLV7032',4,.75,'4 channels. Per channel conditioned at 1.8V output low'),
 ('V18','ref threshold chains',1,1.827e6*(1/465e3+1/500e3),'divider currents 365/100k and 100/400k'),
 ('V18','wet inhibit + continuity input',1,20,'allocation only. No dependence on ESP except observations'),
 ('V18','logic + heartbeat source',1,20,'allocation, local independent, no shared supply assumption'),
 ('V18','diagnostic pulse',1,400,'2ms/50ms maximum allocation. Pausable. Default off')]
def schedule():
 w=load_parts()
 tab('rails.csv',[dict(rail=r,function=k,qty=n,unit_uA=i,subtotal_uA=n*i,basis=b)for r,k,n,i,b in w])
 assert sum(n*i for r,k,n,i,b in w if r=='RAW')<=50
 demand=sum(n*i for r,k,n,i,b in w[:-1] if r=='V18')
 assert demand<180
 states=[
 ('COLD','reset or no source','hard open workload and battery charge','valid RAW and rail + proved heartbeat + latched manual qualification','PROVE'),
 ('PROVE','before any grant','monitor only. Hold both independent gates low','only explicit authorization after power-good and self-test','WATCH'),
 ('WATCH','normal and left/right/both removal','electronic supervision only. No listening or app load','both alive and approved pulse and adequate energy','PROBE'),
 ('PROBE','2ms or earlier inhibit','only isolated non-application diagnostic','pulse ended and recharge sustainable','WATCH'),
 ('ANY','wet, thermal, monitor invalid, timeout, rail failure, unknown contact, brownout or common-cause doubt','open both outputs and charger. Remove credits and latch','no automatic return','LOCK'),
 ('LOCK','rejoin or new voltage','continue monitors only if guaranteed supply else de-energize everything','new independent manual assessment and cold requalify','COLD')]
 tab('states.csv',[dict(state=s,condition=a,action=b,exit=c,next=d)for s,a,b,c,d in states])
 return demand
def transition(state,verified=False,raw=0,rail=0,fault=False,cmd=False,manual=False):
 if state=='LOCK':return 'COLD'if manual and not fault else 'LOCK'
 if fault or (state in ('WATCH','PROBE') and (not verified or raw<2.5 or not 1.75<=rail<=1.85)):return 'LOCK'
 if state=='COLD':return 'PROVE'if raw>2.60 and 1.75<=rail<=1.85 else state
 if state=='PROVE':
  if raw<=2.60 or not 1.75<=rail<=1.85:return 'LOCK'
  return 'WATCH' if verified and manual else state
 return 'PROBE' if state=='WATCH'and cmd and raw>=2.65 else 'WATCH'
def interval(E,R,Z,VF,C,U,dt,I):
 # solve C*dU/dt=sum((E-VF-U)+/(R+Z))-I, with fixed directional state over a short dt
 g=[1/(r+Z) if v-VF>U else 0 for v,r in zip(E,R)]
 if not sum(g):return U-dt*I/C
 node=(sum((v-VF)*q for v,q in zip(E,g))-I)/sum(g)
 return node+(U-node)*math.exp(-dt*sum(g)/C)
def budget():
 check();demand=schedule();bounds=solve_temperature()
 ref=2*(3.7-.01*1.1323)*10
 proxy=(18.8+2+.685+.330+3.3/553+.1*(6.6/2.2+6.6/4.7))*3.3/.9+3.7*(.002+.02+.10+.0078+4*.111)+5
 assert abs(ref-73.77354)<1e-7 and abs(proxy-88.74817)<5e-6
 f=obj('ce3/FACT.json')['physical']
 assert all(f[k]['value']=='GRM188R60J476ME15' for k in ['PCB1:C2','PCB2:C5'])
 assert all(f['PCB'+str(i)+':TH_SKIN_'+s]['value']=='NCP15XH103F03RC'for i,s in enumerate('RL',1))
 E=[3.2,3.6,3.2,3.7];R=[1.1323,1.0478]*2
 cases={'all':E,'no_R':[3.2,0,3.2,3.7],'no_L':[3.2,3.6,3.2,0],'double':[3.2,0,3.2,0],'one':[3.2,0,0,0],'skew':[3.05,0,3.44,0],'low':[2.8,0,2.8,0],'full':[4.2,4.35,4.2,4.35],'none':[0]*4}
 a=[]
 # Evaluate map starting exactly at conditional UV-sustain threshold + RC guard, no use of unreached high rail.
 for (k,src),vf,c in itertools.product(cases.items(),[.36,.50,.70],[10.4,34.2,76.6]):
  z=2*499*1.01+2;C0=c*1e-6
  floor=2.55;u0=floor;u=u0;lo=u;peak=0;dt=50e-6
  for j in range(1000):
   i=(230+400*(j<40))*1e-6
   q=[max(0,(e-vf-u)/(r+z))for e,r in zip(src,R)]
   peak=max(peak,max(q))
   u=interval(src,R,z,vf,C0,u,dt,i);lo=min(lo,u)
  q=[max(0,(e-vf-floor)/(r+z))for e,r in zip(src,R)]
  term=sum((e-r*i)*i for e,r,i in zip(src,R,q))
  loss=sum((vf+z*i)*i for i in q)
  assert abs(term-loss-floor*sum(q))<1e-12
  min_e=2.55+vf+.000246*(z+1.1323)/max(1,sum(e>0 for e in src))
  a.append(dict(mode=k,cell_V=src,drop_pair_V=vf,raw_eff_uF=c,starting_V=floor,source_terminal_mW=term*1000,path_loss_mW=loss*1000,at_floor_uA=sum(q)*1e6,worst_mA=peak*1e3,trial_cycle_min_V=lo,end_V=u,delta_storage_uJ=.5*c*(u*u-u0*u0),bound_equal_OCV_V=min_e if any(src)else U,sustains_trial=(u>=u0 and lo>=2.50),startup_proven=False))
 tab('cycle.csv',a)
 refcase=[h for h in a if h['mode']=='double'and h['drop_pair_V']==.5 and h['raw_eff_uF']==34.2][0]
 record('service.json',dict(control_terminal_mW=ref,listen_proxy_mW=proxy,deficit_mW=proxy-ref,skin_window_C=bounds,allocated_V18_uA=demand,model_V18_uA=180,raw_direct_uA=50,cycle_ave_uA=246,cycle_ms=50,pulse_ms=2,base_W_at_2p55=.0005865,refcase=refcase,limit='Maintaining a trial safety domain only. No automatic reset. Need worst-case startup, true local component and battery guarantees. Temperature trip is B-law envelope at sensor location only, no G26 clearance. Screen assumes 0.1% divider and 33mV absolute combined error. TPS7A02 1.8V active only above 2.5V in permission model. Unknown hardware delay, bias and watchdog loads block qualification.',control='ce3 cases: assumed 90% buck, CPU 18.8 mA, 2x1 mA mic, IMU, skin, feedback, pullups, direct bias and 5mW residual. No optics.',storage='Two test MLCC 47u from installed family. 10/35/80 percent retained + local capacitors approximated. No VSYS energy counted. N=0 requires immediate cut. The 2.55V cycle map is a sufficient local floor test in a scalar model. A negative result at this start does not exclude every higher starting voltage.'))
 print(refcase,bounds,demand)
if __name__=='__main__':budget()

