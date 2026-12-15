"""Second interruption trial. Regeneration beyond threshold, no self-reset during this run."""
from analog import *
import ahead,analog as lib
def verify():
 lib.a=ahead.readnet();assert lib.a==obj('ce4/ahead.json')
 r={};w=[]
 for k,h,step in [('trip',3.2,50000),('tripfine',3.2,25000),('held',3.7,50000)]:
  s,e,z=supply(k,tr=.1,dt=step,ocv=[h,4.35,h,4.35],fault='weld')
  s=s.replace('min(1,max(0,(2.51-v(raw))*100))','min(1,max(0,(2.5375-v(raw))*100)+max(0,(v(trip)-.0005)*1000))').replace('17.5043900121',f'{math.log(1e9/225):.12g}').replace('v(pg)\nquit','v(pg) v(trip)\nquit')
  s=s.replace('BS1 V18 JOIN I=V(V18,JOIN)/1000000000.0*exp(15.3071765265*(v(aen)))','BS1 V18 JOIN I=V(V18,JOIN)/1000000000.0*exp(17.5043900121*(v(aen)))')
  c,m=run('power',k,s,z);w+=stats(c,m,e);t=c['time'];x=c['v(probe)'];b=c['v(ben)']
  m.update(last_permitted_ms=max(t[j]*1e3 for j,v0 in enumerate(b)if v0>.01),last_over50mV_ms=max(t[j]*1e3 for j,v0 in enumerate(x)if v0>.05),rejoined_probe_V=max(x[bisect_left(t,1.1):]),min_raw_V=min(c['v(raw)'][bisect_left(t,.68):]),stored_trip_end=c['v(trip)'][-1])
  print(k,*[m[u]for u in ['last_permitted_ms','last_over50mV_ms','rejoined_probe_V','min_raw_V','stored_trip_end']]);r[k]=m
 record('power/cut.json',r);tab('power/cut.csv',w)
if __name__=='__main__':verify()
