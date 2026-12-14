"""Read binary vectors independently of ngspice .meas. No ADC decimation."""
from bounce import *
from bisect import bisect_left
def analyze(k,entry):
 raw=thaw((B/f'waves/{k}.raw.bp.xz').read_bytes())
 assert info(raw)==entry['uncompressed']
 h,d,n,N=split(raw)
 names=[r.decode() for r in re.findall(rb'(?m)^\s*\d+\s+(\S+)\s+\S+',h)]
 assert names==['time']+['i(i_'+t+')' for t in tags]+['v('+t+')' for t in 'vbus_r vbus_l n_hp ctrl_r n_rb n_rr n_lb n_lr n_esr_r n_esr_l'.split()]
 import array
 z=[]
 for j in range(n):
  x=array.array('d',d)[j::n]
  assert sys.byteorder=='little' and all(map(math.isfinite,x))
  z.append(x)
 t=z[0];us=array.array('d',(v*1e6 for v in t));c=entry['spec'];E=c['OCV']
 delta=[y-x for x,y in zip(t,t[1:])]
 assert min(delta)>0 and max(delta)<=1.00001e-9*c['maxstep_ns'] and t[0]<=1e-12
 e=events((D/entry['deck']).read_text());last=e[-1][1]
 assert us[-1]>=last+999.999
 def bound(a):return bisect_left(us,a-1e-7)
 win=[]
 for j,(a,b,name,direction) in enumerate(e):
  i=bound(a);w=bound(e[j+1][0]) if j+1<len(e) else N
  if name!='permit':
   x=z[7 if name=='hp_ctrl' else 8]
   assert (x[i]<.1 and x[bound(b)]>3.2) if direction=='rise' else (x[i]>3.2 and x[bound(b)]<.1)
  win.append(dict(event=e[j],until_us=us[w-1],peak_mA=[1000*max(map(abs,x[i:w])) for x in z[1:5]],bus_min_V=[min(x[i:w]) for x in z[5:7]]))
 def trap(x):
  return math.fsum((a+b)*dt*5e5 for a,b,dt in zip(x,x[1:],delta))
 def stable(start,cols,limits):
  for j in range(N-1,bound(start)-1,-1):
   if any(abs(x[j]-x[-1])>lim for x,lim in zip(cols,limits)):
    return None if us[-1]-us[j]<100 or j==N-1 else us[j+1]-start
  return 0
 report=obj('ce2/log/od_'+k+'.json')['stdout'];q={}
 pre=slice(bound(e[0][0]-10),bound(e[0][0]))
 for j,(tag,R) in enumerate(zip(tags,(.44,.55,.40,.48))):
  R*=c['DCIR_multiple'];x=z[j+1];v=z[j+9]
  hi,lo=max(x),min(x)
  for op,y in [('max',hi),('min',lo)]:
   m=float(re.search('(?im)^'+op+'_'+tag+r'\s*=\s*(\S+)',report)[1])
   assert abs(m-y)<1e-6,(k,tag,m,y)
  a=trap(x)*E[j];l=trap([R*p*p for p in x]);b=trap([p*u for p,u in zip(x,v)])
  q[tag]=dict(range_mA=[1000*lo,1000*hi],absolute_mA=1000*max(hi,-lo),at_min_max_us=[us[x.index(y)] for y in (lo,hi)],pre_range_mA=[1000*f(x[pre]) for f in (min,max)],last_mA=x[-1]*1000,reverse_uC=trap([max(0,-p) for p in x]),forward_uC=trap([max(0,p) for p in x]),I2t_A2s=l/R/1e6,source_uJ=a,dcir_uJ=l,terminal_uJ=b,residual_uJ=a-l-b,max_KVL_V=max(abs(E[j]-p*R-u) for p,u in zip(x,v)),TB6='FAIL' if max(hi,-lo)>=.01 else 'BELOW_MODEL_ONLY')
 # Independent check of each bus capacitor energy balance with ESR removed.
 caps=[]
 for u,v in zip(z[5:7],z[13:15]):
  de=.5*131*c['capacitance_multiple']*((u[-1]-v[-1])**2-(u[0]-v[0])**2)
  w=trap([(a-b)*b/.020 for a,b in zip(u,v)])
  caps.append(dict(dE_uJ=de,int_vi_uJ=w,residual_uJ=w-de))
 failed=next((j for j in range(N-1,bound(last)-1,-1) if max(abs(x[j]) for x in z[1:5])>=.01),None)
 danger=None if failed==N-1 else (us[failed+1]-last if failed is not None else 0)
 return dict(points=N,window_us=[us[0],us[-1]],maxstep_ns=max(delta)*1e9,pre_us=[us[pre.start],us[pre.stop-1]],branches=q,events=win,last_edge_us=last,end_buses_V=[x[-1] for x in z[5:7]],cap_energy=caps,bus_settle_us=stable(last,z[5:7],[.001]*2),I_settle_us=stable(last,z[1:5],[.0001]*4),TB6_all_below_to_end_after_us=danger,max_mA=max(r['absolute_mA'] for r in q.values()),decision='FAIL' if any(r['TB6']=='FAIL' for r in q.values()) else 'UNQUALIFIED')
if __name__=='__main__':
 check();index=obj('ce2/waves/index.json')
 outp={}
 for k,e in index.items():
  r=analyze(k,e);outp[k]=r
  print(k,r['max_mA'],r['I_settle_us'],r['bus_settle_us'],r['TB6_all_below_to_end_after_us'],r['cap_energy'][0]['residual_uJ'],flush=True)
 assert len(index)==8
 record('recovery.json',dict(convention='RB RR LB LR positive discharge at Thevenin source. Integral residual limited to DCIR and separate capacitor+ESR ports. Endpoint-relative settling requires last 100us continuously within 1mV / 0.1mA of final samples after last edge, not equilibrium proof. null = no observed recovery. TB6 suffix diagnostic uses strictly <10mA with no minimum dwell. Only full-window absolute peaks decide. Include DC startup point.',cases=outp,step_delta_mA={k:outp['refine']['branches'][k]['absolute_mA']-v['absolute_mA'] for k,v in outp['stagger']['branches'].items()}))
