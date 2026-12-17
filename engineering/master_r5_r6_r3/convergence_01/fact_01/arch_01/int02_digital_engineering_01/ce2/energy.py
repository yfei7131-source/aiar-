from core import *
import gzip
def bench(tag,shed=True,fault=False,boot=False):
 # Isolated feasibility bound. 1.1323/1.0478 ohms from ARCH. No TB6 reinterpretation.
 d='* CE02 four nonphysical ideal unilateral limiters. No USB. No PCB connection.\n.options method=gear reltol=1e-5 abstol=1e-11\n'
 for i,branch in enumerate(('rb','rr','lb','lr')):
  r=[1.1323,1.0478][i%2]
  cap=.080 if i==0 and fault else .008
  gate='1' if i%2==0 or boot else 'v(att)'
  d+=f'V{branch} s{i} 0 3.2\nR{i} s{i} p{i} {r}\nB{i} p{i} bus I={gate}*min({cap},max(0,(v(p{i})-v(bus))/0.25))\n'
 d+='Vatt att 0 PWL(0 1 1m 1 1.001m 0)\nRser bus store 0.02\nCbuf store 0 262u ic='+('0' if boot else '3.18')+'\n'
 if boot:d+='Vcmd cmd 0 PWL(0 0 27m 0 27.01m 0.030)\n'
 else:d+='Vcmd cmd 0 PWL(0 .030 0.5m .030 .501m .3345984 1.005m .3345984 1.006m '+('.030' if shed else '.205785')+')\n'
 d+='Bload bus 0 I=v(cmd)/max(v(bus),2.5)\n.tran '+('5u 32m 0 5u' if boot else '1u 8m 0 1u')+' uic\n.control\nset numdgt=12\nset wr_singlescale\nset wr_vecnames\nrun\n'
 d+=f'wrdata delivery/ce2/{tag}.dat v(bus) v(store) v(cmd) i(vrb) i(vrr) i(vlb) i(vlr)\nquit\n.endc\n.end\n'
 p=f'ce2/c1/{tag}.cir';out(p,d)
 log=native(tag,linux('ngspice','-n','-b',p))
 b=(D/f'delivery/ce2/{tag}.dat').read_bytes()
 out('ce2/c1/'+tag+'.dat.gz',gzip.compress(b,mtime=0))
 z=[list(map(float,r.split())) for r in b.splitlines()[1:]]
 assert z[-1][0]>=(.03199 if boot else .00799) and all(len(x)==8 and all(map(math.isfinite,x)) for x in z)
 def first(pred):return next((p[0]*1e3 for p in z if pred(p)),None)
 i=[max(abs(p[j])*1000 for p in z) for j in range(4,8)]
 def residual(p):
  return -sum(p[4:])*p[1]-p[3]*p[1]/max(p[1],2.5)-(p[1]-p[2])**2/.020
 res=sum((residual(a)+residual(b))*(b[0]-a[0])*5e5 for a,b in zip(z,z[1:]))-131*(z[-1][2]**2-z[0][2]**2)
 return dict(samples=len(z),raw_sha256=sha(b),min_bus_V=min(x[1] for x in z),end_bus_V=z[-1][1],abs_peak_mA=i,first_below_3p07_ms=first(lambda p:p[1]<3.07),first_ge_3p18_ms=first(lambda p:p[1]>=3.18),back_above_3p17_after_pulse_ms=None if boot else first(lambda p:p[0]>.00101 and p[1]>=3.17),KCL_energy_error_uJ=res,strict_current_model_only=max(i)<10)
def solve():
 check();a=doc('ARCH')['power'];ref=doc('s3/POWER_FEASIBILITY.json')['recalculation_vs_archived_power_references']
 rows=[];buffer=[]
 for r in ref:
  n=r['N'];p=r['archived_P_term_mW'];V=3.2
  for I in (10,8):
   rs=[1.1323,1.0478]*2 if n==4 else [1.1323]*2
   lim=sum(I*(V-I*.001*x) for x in rs)
   q=dict(ref=r['ref_id'],terminal_mW=p,branches=n,V=V,limit_mA=I,ideal_upper_mW=V*I*n,dcir_ceiling_mW=lim,peak_lower_bound_mA=p/(n*V),deficit_mW=p-lim,active_duty_max_if_30mW_idle=(lim-30)/(p-30))
   rows.append(q)
   for Ceff in (131,262):
    for esr in (.02,.08):
     peakA=p/3070
     vlo=3.07+esr*peakA
     available=.5*Ceff*(3.18**2-vlo**2)
     buffer.append(dict(case=r['ref_id'],limit_mA=I,Ceff_uF=Ceff,ESR_ohm=esr,E_usable_uJ=available,t_ms_optimistic_at_cut=available/(p-lim),recharge_min_ms_at_30mW=available/(lim-30),Cmin_for_400us_uF=.8*(p-lim)/(3.18**2-vlo**2)))
 sims={tag:bench(tag,*flags) for tag,flags in [('hold',(False,)),('shed',(True,)),('single_override',(True,True)),('precharge',(True,False,True))]}
 loads=[dict(mode=k,I_mA=i,rail_mW=3.3*i,terminal_mW_if_90pct_no_aux=3.3*i/.9,required_share_2_at3p2_mA=3.3*i/.9/6.4) for k,i in [('40MHz WAITI typ1',13.2),('40MHz WAITI typ2',18.8),('80MHz WAITI typ1',22),('BLE RX',93),('BLE TX 0dBm',176)]]
 record('energy.json',dict(version=version,terminal_modes=ref,history=a['reconciliation'],actual_scenarios=a['voltage']['fixed_points'],active_budget=rows,buffer=buffer,external_proxy=loads,physical_load=U,models=sims,boot_charge_uC=262*3.18,boot_lower_ms_no_load_at_4x8=262*3.18/32,
 observations=dict(H=[[1,1,0,0],[0,0,1,1]],rank=2,nonidentifiable_mA=[[4,4,4,4],[24,-16,-14,22]],same_output_mA=[8,8],error_rule='max |Iobs| + abs(gain/offset/bandwidth/timing uncertainty bound in mA) < 10 on EACH branch. No quantified error floor.',od_target_mA_at_1p25V_gain100=[1250/100/r for r in [.330,.215]],sense_mV_at_10=[3.30,2.15],U19_dVinput_for_10mV_bus_mV=10*13.7/33.7,voltage_thresholds=obj('POWER.json')['comparator']['results']),
 scope='3.2 V open circuit. 10 mA strict supremum. Positive internal resistances per ARCH A_OD_307_aged. Ceff across rails lumped, illustrative 3.18 to 3.07 V envelope. At full deficit and no auxiliary losses. ESR debit uses load current bound at 3.07 with no cross-current, not certified. 30 mW is a hypothesized minimum service, not measured. Proxy modes from S3 series tables do not guarantee FH4R2. No telemetry or display credit. Discharge and intentional charging remain subject to current gate. Ranges do not map to measured SOC.',
 bench='uic pulse at 500us, both removables disconnect by 1001us, illustrative shed at 1006us or residual 205.785mW. 334.5984mW reused as synthetic bus demand, not equated to a measured bus load. Below 2.5V load limited to avoid singularity. Single_override increases one limit x10. Precharge is isolated zero load until 27 ms. 8mA is a behavioral upper bound by construction, no device claim.'))
 print(sims)
if __name__=='__main__':solve()
