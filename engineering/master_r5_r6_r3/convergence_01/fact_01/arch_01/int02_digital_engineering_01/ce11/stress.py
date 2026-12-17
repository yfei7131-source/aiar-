"""F4 external capacitance / barrier loss falsification. Same pre-shunt cell source and 50 ns edges."""
from B import *
def test(case,h):
 s=read(I/f'spice/B_F4_p_short_h{h}_FULL3ms.cir').split('\n',1)[1].split('.options')[0].strip()
 # Sweep residual differential feedthrough ahead of the filter. Outgoing and return paths matter.
 # No layout parasitic has been measured. UPPER CHALLENGE, NOT A GUARANTEED REALIZATION.
 if case.startswith('front'):
  c=case[5:];s+=f'\nCposbypass cposRR outRR {c}p\nCnegbypass cnegRR 0 {c}p\n'
 else:
  # Single command failure: simultaneous higher limit request at three behavioral guards.
  s=re.sub('^(Bg[012]RR .*)0.00714',r'\g<1>0.012',s,flags=re.M)
  if case=='stuck':s=s.replace('(0.5-0.5*tanh((v(detRR)-0.85)/0.01))','1')
 key=f'B4_{case}_h{h}_FULL3ms'
 a=simulate(key,s,'v(outRR) v(detRR) v(permitRR) v(monRR) '+' '.join('i(V'+z+')' for z in slots),.003,2e-6)
 t=a[0];idx=np.flatnonzero(a[2]>=.85);obs=max(max(np.diff(t)[(t[1:]>(q-5)*1e-9)&(t[:-1]<(q+80)*1e-9)]) for q in (10000,10200,10700,10900,11400,10350,10550,11050,11250,11750))*1e9
 for z,cur in zip(slots,-1000*a[-4:]):
  i=np.argmax(abs(cur));yield dict(key=key,slot=z,step_ns=h/2,dtmax_edge_ns=obs,lo_mA=min(cur),hi_mA=max(cur),peak_mA=abs(cur[i]),at_us=t[i]*1e6,RR_sense_cross_us=t[idx[0]]*1e6 if len(idx) else 'NONE',end_ms=t[-1]*1000,tail_ms=1000*t[-1]-.0118,last1ms_pp_mA=np.ptp(cur[t>=.002]),final_mA=cur[-1],diff_mA='',verdict='')
if __name__=='__main__':
 rows_out=[]
 for case in ['front20','front120','front240','overdrive','stuck']:
  a,b=[list(test(case,h)) for h in (2,1)]
  for x,y in zip(a,b):
   delta=abs(x['peak_mA']-y['peak_mA']);pk=max(x['peak_mA'],y['peak_mA'])
   conv=all(z['last1ms_pp_mA']<=.001 and z['dtmax_edge_ns']<=z['step_ns']*1.04 and z['tail_ms']>=1 for z in (x,y)) and delta<.01
   for z in (x,y):z.update(diff_mA=delta,verdict='FAIL' if pk>=10 else ('PASS_SCOPED' if conv and pk+delta<10 else 'UNRESOLVED'))
  print(case,b[1]['peak_mA'],b[1]['diff_mA'],b[1]['last1ms_pp_mA'],b[1]['verdict'])
  rows_out+=a+b
  tab(J/'B_stress.csv',rows_out)
