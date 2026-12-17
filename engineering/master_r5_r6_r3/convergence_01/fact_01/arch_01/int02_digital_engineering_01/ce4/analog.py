"""Isolated behavioral substitutions at actual Rig.net nodes. No vendor silicon transient claims."""
from waves import *
from rig import readnet
from bisect import bisect_left
a=readnet()
assert a==obj('ce4/rig.json')
def port(k):return ['0' if u in ('Z','G') else u for u in a[k]['pins']]
def pair(k):return ' '.join(port(k)[:2])
def val(k):return a[k]['value']
def unit(k):
 u=val(k);return float(u.rstrip('pnukMeg'))*next((s for t,s in zip(('p','n','u','k','Meg'),(1e-12,1e-9,1e-6,1e3,1e6)) if u.endswith(t)),1)
def pas(k,fac=1):return f'{k} {pair(k)} {unit(k)*fac:.12g}\n'
def pw(p):return 'PWL('+' '.join(f'{x:.10g}u {y:.10g}'for x,y in p)+')'
def sw(k,ctrl,on,span=1e9):
 p,q=port(k)[:2]
 return f'B{k} {p} {q} I=V({p},{q})/{span}*exp({math.log(span/on):.12g}*({ctrl}))\n'
def start(tag):return 'EA04 / '+tag+' / NOT FOR FAB\n.options method=gear reltol=2e-5 abstol=1e-12 vntol=1e-7 itl4=150\n'
def stats(c,m,ev,chg=False):
 t=c['time'];ds=[];assert ev[0][0]==0
 for k in slots:
  v=[(1 if chg else -1)*i*1e3 for i in c['i(v'+k.lower()+')']]
  r=c['v(bat_'+k.lower()+')' if chg else 'v(raw)'];u=c['v(dc_'+k.lower()+')'if chg else 'v(tip_'+k.lower()+')']
  for i,(start,name)in enumerate([(0,'FULL')]+ev):
   lo=bisect_left(t,start*1e-6);hi=bisect_left(t,ev[i][0]*1e-6) if 0<i<len(ev)else len(t)
   assert lo<hi
   j=max(range(lo,hi),key=lambda j:abs(v[j]))
   ds.append(dict(case=m['deck'].split('/')[-1][:-4],slot=k,edge=name,start_us=start,to_us=t[hi-1]*1e6,points=hi-lo,min_mA=min(v[lo:hi]),max_mA=max(v[lo:hi]),peak_mA_signed=v[j],at_us=t[j]*1e6,tip_or_dc_V=u[j],raw_or_bat_V=r[j],end_mA=v[hi-1],end_bus_V=r[hi-1],end_tip_or_dc_V=u[hi-1],strict=abs(v[j])<10))
 m.update(events=ev,polarity='positive into cell' if chg else 'positive out of cell',worst_mA=max(abs(row['peak_mA_signed'])for row in ds),strict_sampled=all(row['strict']for row in ds),tail_ms=(t[-1]*1e6-ev[-1][0])/1e3)
 return ds
def supply(tag,dt=80000,style='P',fault='',vf=.25,ocv=(3.2,4.35,3.2,4.35),dcir=(1.1323,.55,1.1323,.48),cf=.35,par=1,tr=20,err=.01,short=False):
 ev=[(0,'bias'),(300,'R+L_make')] if short else [(0,'bias'),(300,'R+L_make'),(370000,'L_drop'),(405000,'L_make'),(425000,'R_drop'),(446000,'R_make'),(462000,'both_drop'),(462090,'both_make'),(462142,'both_drop'),(462230,'L_make'),(462276,'R_make'),(462345,'R_drop'),(462400,'L_drop'),(680000,'challenge'),(910000,'WD_limit'),(1080000,'R_make'),(1090000,'L_make'),(1290000,'settle')]
 end=2400 if short else 1350000
 s=start(tag)
 for j,t in enumerate(slots):
  n=100*(j+1);key=lambda p,i:p+str(n+i)
  b=port(key('J',1))[0];tip=port(key('C',1))[0]
  s+=f'V{t} oc{t} 0 PWL(0 0 100u {ocv[j]})\nRcell{t} oc{t} {b} {dcir[j]}\n'
  curve=[(0,int(j%2==0))]
  if j%2:
   for x,e in ev[1:]:
    if e.startswith(('both','R+L',t[0]+'_')):
     curve.extend([(x,curve[-1][1]),(x+tr,int('make'in e))])
  s+=f'Vcontact{t} ctrl{t} 0 '+(pw(curve) if j%2 else '1')+'\n'+sw(key('S',1),f'v(ctrl{t})',.05)
  s+=pas(key('C',1),par)+pas(key('R',4))
  if style=='P':
   s+=pas(key('R',1),1e-6 if fault=='Rshort' and j==1 else 1+err)+pas(key('R',2),1+err)
  else:
   p,u,z,_=port(key('U',1));r=key('R',3)
   lim=.450/unit(r)
   s+=pas(r)+f'Bwant{t} want{t} 0 V=max(0,v({p},{z})/{lim}-{unit(r)})\nRservo{t} want{t} g{t} 1k\nCservo{t} g{t} 0 5n\nBpass{t} {u} {z} I=v({u},{z})/(0.5+max(0,v(g{t})))\n'
  s+=sw(key('S',2),'0' if fault=='open'and j==0 else '1',.15)
  for i in (1,2):
   k=key('D',i);p,q=port(k)
   s+=f'R{k} {p} {q} .05\n' if fault=='reverse' and j==0 and i==1 else f'B{k} {p} {q} I=max(0,v({p},{q})-{vf})/2+v({p},{q})*1e-8\n'
 for j in range(1,9):s+=pas('C'+str(j),cf if j<3 else .65 if j==5 else 1)
 for j in (4,5,6,7,8,10,12,13):s+=pas('R'+str(j))
 for j in (9,11):
  k='R'+str(j);p,q=port(k)
  r=({'hot':4000,'shortNT':1,'openNT':1e9}.get(fault,unit(k))if j==9 else unit(k))
  s+=f'B{k} {p} {q} I=v({p})/({unit(k)}+({r}-{unit(k)})*v(bad))\n'
 pull=unit('R2')
 s+=f"""Vbad bad 0 PWL(0 0 680m 0 680.01m 1)
Bcontrol RAW 0 I=50u*min(1,max(0,V(raw)))+v(raw)*(1-v(wd))/{pull}
Bldo RAW V18 I=min(5m,max(0,(min(1.8,max(0,v(raw)-.15))-v(v18))/.8))
Bmisc V18 0 I=69u*min(1,max(0,V(v18)))
Bpg PG 0 V=(v(raw)>2.5)
Bvalid ok 0 V=(v(skr)>v(hot))*(v(skl)>v(hot))*(v(skr)<v(open))*(v(skl)<v(open))
Vready ready 0 PWL(0 0 359m 0 359.01m 1)
Vcmd req 0 PULSE(0 1 360m 10u 10u 2m 50m)
Vwd wd 0 """+('PWL(0 1 910m 1 910.01m 0)' if fault in ('hang','weld','doubleweld')else'1')+'\n'
 stuck=int(fault in ('hang','weld','doubleweld','hot','openNT','shortNT','wet'))
 s+=f'Brequest go 0 V=max(v(req),v(bad)*{stuck})\n'
 s+='Bena aen 0 V='+('1' if fault in ('weld','doubleweld')else 'v(go)*v(ready)')+'\n'
 s+='Benb ben 0 V='+('1' if fault=='doubleweld'else 'v(go)*v(wd)*v(pg)*v(ok)*v(ready)'+('*(1-v(bad))' if fault=='wet'else''))+'\n'
 if tag not in ('watch','half','stall'):
  s=s.replace('v(go)*v(wd)*v(pg)*','v(go)*v(wd)*max(0,1-5*v(trip))*')
  s+='Bset 0 trip I=min(1,max(0,(2.51-v(raw))*100))*v(ready)*max(0,1-v(trip))*.001\nCmemory trip 0 10n\nRmemory trip 0 1T\n'
 s+=sw('S1','v(aen)',25)+sw('S2','v(ben)',25)
 return s+control(tag,dt,end,['i(v'+k.lower()+')'for k in slots]+['v(tip_'+k.lower()+')'for k in slots]+['v(raw)','v(v18)','v(probe)','v(ben)','v(pg)']),ev,end
def e2(tag,**kw):
 s,e,z=supply(tag,**kw)
 c,m=run('power',tag,s,z);d=stats(c,m,e)
 t=c['time'];m.update(parameters=kw)
 if z>1e6:
  at=lambda ms:bisect_left(t,ms/1e3)
  w=c['v(raw)'];l=c['v(v18)'];x=c['v(probe)'];q=lambda p,b,h:p[at(b):at(h)]
  gap=[q(w,i,i+50) for i in (560,610,960,1010,1249,1299)]
  cp=94*kw.get('cf',.35)+1.1
  m.update(min_raw_detach_V=min(q(w,462.4,1080)),min_v18_detach_V=min(q(l,462.4,1080)),first_pg_ms=next((1000*t[j]for j,v in enumerate(c['v(pg)'])if v>.5),None),last_raw_V=w[-1],probe_V_800ms=max(q(x,800,810)),probe_V_920ms=max(q(x,920,960)),probe_pre_V=max(q(x,660,662)),uJ_960_1010=.5*cp*(w[at(1010)]**2-w[at(960)]**2),tail_50ms_delta_V=w[at(1349)]-w[at(1299)],cycles_min_V=list(map(min,gap)),last_probe_V=x[-1])
 print(tag,round(m['worst_mA'],5),*[round(m.get(k,0),6) for k in ['min_raw_detach_V','probe_V_920ms','tail_50ms_delta_V']])
 record('_run/'+tag+'.json',[m,d]);return m,d
cases={'watch':{},'half':dict(dt=40000),'latched':dict(fault='hang'),'timeout':dict(fault='hang',ocv=[3.7]*4),'weld':dict(fault='weld'),'common':dict(fault='doubleweld'),'thermal':dict(fault='hot'),'lost':dict(fault='openNT'),'ground':dict(fault='shortNT'),'moist':dict(fault='wet'),'imbalance':dict(ocv=[3.05,3.85,3.44,3.6],dcir=[1.1323,.4,.44,1.0478],fault='reverse'),'brown':dict(ocv=[2.8,4.2,2.8,4.35],cf=.10,vf=.35),'one':dict(fault='open'),'limit':dict(ocv=[4.2,4.35,4.2,4.35],vf=.18,err=-.01,fault='Rshort',cf=.8),'active':dict(style='A',short=True,dt=50),'active2':dict(style='A',short=True,dt=25),'edge':dict(short=True,dt=50),'edge2':dict(short=True,dt=25),'fast':dict(short=True,dt=20,par=10,tr=.1),'fast2':dict(short=True,dt=10,par=10,tr=.1)}
def batch():
 r={};w=[]
 for k,p in cases.items():
  m,d=obj('ce4/_run/'+k+'.json') if (tmp/(k+'.json')).exists() else e2(k,**p)
  assert emit_match(k,p,m)
  r[k]=m;w+=d
 tab('power/peaks.csv',w);record('power/results.json',r)
def emit_match(k,p,m):
 s,e,z=supply(k,**p)
 return sha(s.encode())==m['deck_sha256'] and abs(m['stop_s']*1e6-z)<1e-6
if __name__=='__main__':batch()
