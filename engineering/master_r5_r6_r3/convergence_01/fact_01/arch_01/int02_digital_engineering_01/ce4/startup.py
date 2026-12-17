"""Cold boot on just the two bases. Include dynamic capacitor and shutdown loads."""
from analog import *
import analog as p
import ahead
def test():
 p.a=ahead.readnet();assert p.a==obj('ce4/ahead.json')
 w=[];r={}
 for k,on,vreg,c5,rating,dt,request in [('railmin',25,1.773,.50,3.2,60000,True),('coldpair',225,1.773,.50,3.2,60000,True),('coldfine',225,1.773,.50,3.2,30000,True),('under',225,1.827,.50,3.10,60000,True),('reserve',225,1.827,.50,3.2,60000,False)]:
  s,ev,end=supply(k,dt=dt,ocv=[rating,4.35,rating,4.35],tr=.1)
  s=re.sub('Vcontact([RL])R ctrl.R 0 PWL[^\n]+',r'Vcontact\1R ctrl\1R 0 0',s)
  s=s.replace('min(1.8,max',f'min({vreg},max').replace('17.5043900121',f'{math.log(1e9/on):.12g}').replace('v(raw)>2.5','v(raw)>2.5375').replace('2.51-v(raw)','2.5375-v(raw)')
  s=s.replace(pas('C5',.65),pas('C5',c5/2.2)).replace('69u*min','78u*min')
  # PG qualification occurs only after the independent reset interval. Arm only with proof.
  if not request:s=re.sub(r'Vcmd req 0 PULSE.*','Vcmd req 0 0',s)
  s=s.replace('Vready ready 0 PWL(0 0 359m 0 359.01m 1)','Vready ready 0 PWL(0 0 559m 0 559.01m 1)')
  s=s.replace('360m 10u','560m 10u')
  ev=[(0,'bases_boot'),(559000,'arm_trial'),(560000,'probe_or_quiet'),(1250000,'steady')]
  c,m=run('power',k,s,end);d=stats(c,m,ev);t=c['time'];i=bisect_left(t,.559);j=bisect_left(t,1.3099);l=bisect_left(t,1.2599)
  m.update(rating=rating,post_arm_v18_min=min(c['v(v18)'][i:]),raw_min=min(c['v(raw)'][i:]),first_pg_ms=next((t[j]*1000 for j,h in enumerate(c['v(pg)'])if h>.5),None),peak_probe=max(c['v(probe)']),late_50ms_delta_uV=1e6*(c['v(raw)'][j]-c['v(raw)'][l]),switch_ohm_each=on,ldo_test=vreg,c5_eff_uF=c5)
  print(k,m['raw_min'],m['post_arm_v18_min'],m['first_pg_ms'],m['peak_probe'],m['late_50ms_delta_uV'])
  w+=d;r[k]=m
 tab('power/start.csv',w);record('power/start.json',r)
if __name__=='__main__':test()
