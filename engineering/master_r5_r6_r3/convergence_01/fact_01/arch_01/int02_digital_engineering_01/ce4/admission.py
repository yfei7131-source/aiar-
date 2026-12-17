"""Independent commissioning constraints. No automatic grant after sag. Surgical timestep checks at contact."""
from analog import *
from service import transition
import ahead, analog as lib
def accept():
 lib.a=ahead.readnet()
 assert lib.a==obj('ce4/ahead.json')
 r={};w=[]
 for k,vv,dt in [('qual',3.30,60000),('qualfine',3.30,30000)]:
  z=(B/'power/coldpair.cir').read_text('utf8').replace('100u 3.2)','100u 3.3)').replace('coldpair.raw',k+'.raw').replace('60000n',str(dt)+'n')
  assert z.count('100u 3.3)')==2
  # stimuli include explicit manual proof after 559 ms. Check all preconditions separately against waveform.
  c,m=run('power',k,z,1350000);t=c['time']
  ev=[(0,'start'),(559000,'manual'),(560000,'pulse'),(1250000,'periodic')]
  w+=stats(c,m,ev);armed=bisect_left(t,.559);raw=c['v(raw)'];vo=c['v(v18)']
  assert min(raw[armed:])>2.65 and min(vo[armed:])>=1.75 and max(vo[armed:])<=1.85
  state='COLD';i0=next(j for j in range(len(t)) if raw[j]>2.60 and 1.75<=vo[j]<=1.85)
  assert t[armed]-t[i0]>=.23
  for j in range(i0,len(t)):
   state=transition(state,j>=armed,raw[j],vo[j],False,False,j==armed)
   assert state==('PROVE' if j<armed else 'WATCH')
  for j in range(560,1350,50):
   i=bisect_left(t,j/1000);assert transition('WATCH',True,raw[i],vo[i],False,True)=='PROBE'
  m.update(first_qualified_ms=t[i0]*1e3,raw_min_V=min(raw[armed:]),vo_min_V=min(vo[armed:]),probe_max=max(c['v(probe)']),manual_assumed=True,diagnostic_starts=16,late_storage_uJ=.5*34*(raw[bisect_left(t,1.3099)]**2-raw[bisect_left(t,1.2599)]**2))
  r[k]=m;print(k,m['first_qualified_ms'],m['raw_min_V'],m['vo_min_V'],m['late_storage_uJ'])
 for k,ns in [('aperture',2),('aperture2',1)]:
  z,e,end=supply(k,tr=.1,short=True,dt=1000)
  z=z.replace('.tran ', 'Vstep marks 0 '+pw([(0,0)]+[(300+j*.001,j%2)for j in range(0,201,ns)])+'\n.tran ')
  # Alternate tiny voltage corners on unused node so the breakpoints cannot be coalesced.
  z=z.replace('Vstep marks 0 '+pw([(0,0)]+[(300+j*.001,j%2)for j in range(0,201,ns)]),'Vstep marks 0 '+pw([(0,0)]+[(300+j*.001,(j//ns)%2)for j in range(0,201,ns)]))
  c,m=run('power',k,z,end);w+=stats(c,m,e);t=c['time']
  m['tip_interval_max_ns']=1e9*max(y-x for x,y in zip(t,t[1:]) if x>=.0003 and y<=.0003001)
  assert m['tip_interval_max_ns']<ns+.01
  r[k]=m;print(k,m['tip_interval_max_ns'],m['worst_mA'])
 assert transition('PROVE',True,2.55,1.8,manual=True)=='LOCK' and transition('LOCK',True,3.8,1.8,cmd=True)=='LOCK'
 tab('power/proof.csv',w);record('power/proof.json',r)
if __name__=='__main__':accept()
