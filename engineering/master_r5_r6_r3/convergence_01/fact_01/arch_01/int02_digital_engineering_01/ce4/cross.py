"""Independent read-only numerical review. Never calls stimulus, power, KiCad or archive builders."""
from ea import *
import numpy as np
import tarfile
from guards import strict,unique
from itertools import product
def raw(path,proof):
 buf=lzma.decompress(path.read_bytes());h,b=buf.split(b'Binary:\n',1)
 lines=h.splitlines()
 n,m=[int(next(z.split(b':')[1] for z in lines if z.startswith(s))) for s in (b'No. Variables:',b'No. Points:')]
 assert n*m*8==len(b)
 names=[s.split()[1].decode('ascii') for s in lines if len(s.split())>2 and s.split()[0].isdigit()]
 assert len(set(names))==n and names[0]=='time'
 w=np.frombuffer(b,dtype='u1').reshape(n*8,m).T.copy()
 assert info(h+b'Binary:\n'+w.tobytes())==proof
 a=w.view('<f8');assert np.isfinite(a).all() and np.diff(a[:,0]).min()>0 and a[0,0]==0
 return {k:a[:,i]for i,k in enumerate(names)}
def deck_test(s,mode):
 cc=mode=='charge';lines=[x.split()for x in s.splitlines()[1:]if x.strip()]
 positive=[x[1].lower() for x in lines if x[0].lower().startswith('v')]
 assert len(set(positive))==len(positive)
 g={x[0]:x for x in lines}
 for j,t in enumerate(['RB','RR','LB','LR'],1):
  key=str(100*j);src='chem_'+t if cc else 'oc'+t
  assert g['V'+t][1:3]==[src,'N_'+t if cc else '0']
  assert g['Rcell'+t][1:3]==[src,('P_'if cc else'B_')+t]
  if cc:
   assert g['C'+str(100*j+3)][1:3]==['BAT_'+t,'0']
   assert g['Bcc'+t][1:3]==['DC_'+t,'BAT_'+t]
   assert float(g['R'+str(j*100+7)][3])==554.4
  else:
   assert g['C'+str(j*100+1)][1:3]==['TIP_'+t,'0']
   assert g['BS'+str(100*j+1)][2]=='TIP_'+t
   if 'R'+str(j*100+1) in g:
    assert g['R'+str(j*100+1)][2]=='MID_'+t
    assert 494<=float(g['R'+str(j*100+2)][3])<=504
   assert float(g['C5'][3])>=.5e-6 and float(g['C1'][3])>4.6e-6
def reject(fn):
 try:fn()
 except (AssertionError,KeyError,ValueError):return 1
 raise ValueError('missed negative control')
def window(c,z):
 assert abs(c['time'][-1]-z)<1e-11
def evaluate():
 logs=obj('ce4/log/ngspice.json')|{k:obj('ce4/log/'+k+'.json')for k in ('trip','tripfine','held')};a={};samples=0;bounds={};total=0;events=0;rev=[];fault=[];measure={}
 for directory,f in [('power','results'),('power','pack'),('power','start'),('power','proof'),('power','cut'),('charge','results'),('charge','veto'),('charge','fine')]:
  f0='ce4/'+directory+'/'
  table=rows(f0+('peaks' if f=='results' else f)+'.csv')
  for name,v0 in obj(f0+f+'.json').items():
   assert name not in a
   s=(B/v0['deck']).read_text('utf8');assert sha(s.encode())==v0['deck_sha256']
   deck_test(s,directory)
   q=logs[name];assert q['rc']==0 and not re.search('aborted|fatal|error:|timestep too small',q['stdout']+q['stderr'],re.I)
   c=raw(B/v0['raw'],v0['uncompressed']);t=c['time'];samples+=len(t);total+=v0['uncompressed']['bytes']
   target=float(re.search(r'^\.tran .*? ([\d.eE+]+)u ',s,re.M)[1])*1e-6
   window(c,target);assert target-v0['events'][-1][0]/1e6>=.001 and len(t)==v0['samples']
   ck=[];peak=0;sign0=1 if directory=='charge'else -1
   for u0 in ('RB','RR','LB','LR'):
    u=u0.lower()
    data=c['i(v'+u+')']*1e3*sign0
    cond=[o for o in table if o['slot']==u0 and o['case']==name]
    assert len(cond)==1+len(v0['events'])
    events+=len(cond)-1
    assert [(float(h['start_us']),h['edge'])for h in cond[1:]]==[tuple(y)for y in v0['events']]
    for i,h in enumerate(cond):
     l=np.searchsorted(t,float(h['start_us'])*1e-6)
     b=len(t)if i==0 or i+1==len(cond)else np.searchsorted(t,float(cond[i+1]['start_us'])*1e-6)
     sub=data[l:b];j=l+int(abs(sub).argmax())
     tip='v('+('tip' if sign0<0 else 'dc')+'_'+u+')';bus='v(raw)'if sign0<0 else 'v(bat_'+u+')'
     true=[sub.min(),sub.max(),data[j],t[j]*1e6,c[tip][j],c[bus][j],data[b-1],c[bus][b-1],c[tip][b-1]]
     assert np.allclose(true,[float(h[y])for y in ('min_mA','max_mA','peak_mA_signed','at_us','tip_or_dc_V','raw_or_bat_V','end_mA','end_bus_V','end_tip_or_dc_V')],rtol=1e-12,atol=1e-12)
     assert bool(abs(data[j])<10)==(h['strict']=='True')
    peak=max(peak,float(abs(data).max()))
    ck.append(float(data[abs(data).argmax()]))
   assert abs(peak-v0['worst_mA'])<1e-8 and bool(peak<10)==v0['strict_sampled']
   a[name]=dict(peak_mA=peak,signed_mA=ck,n=len(t),passed_sampled=peak<10)
   if name in ('qual','qualfine','coldpair','coldfine','railmin','under','reserve'):
    j=t>.559;w=c['v(raw)'][j];l=c['v(v18)'][j]
    measure[name]=dict(Vraw_min=float(w.min()),V18_min=float(l.min()),V18_max=float(l.max()),ever_2p6=bool(w.max()>2.60),probe_V=float(c['v(probe)'].max()))
    if name.startswith('qual'):
     assert w.min()>2.65 and l.min()>1.75 and l.max()<1.85
     I=-(c['i(vrb)']+c['i(vlb)']);u=c['v(raw)'];V=c['v(v18)'];probe=c['v(probe)']
     m=(t>.9599)&(t<1.3099);times=np.r_[.9599,t[m],1.3099]
     # Integrated cell and storage balance over seven cycles. Includes cell DCIR, contact and diodes as losses.
     trap=lambda z:float(np.trapezoid(np.interp(times,t,z),times))*1e6
     def stored(i):return .5*sum(cap*np.interp(i,t,rail)**2 for cap,rail in [(34,u),(.7,V),(.1,probe)])
     wt=trap(3.3*I);drop=trap((3.30-u)*I);ds=stored(1.3099)-stored(.9599);consumed=trap(u*50e-6+V*(78e-6+V*(1/465000+1/500000+2/34900))+probe**2*(1/8200+1/10000))
     measure[name].update(cell_uJ=wt,to_RAW_loss_uJ=drop,delta_uJ=float(ds),resistive_and_monitors_uJ=consumed,residual_LDO_switch_and_numeric_uJ=float(wt-drop-consumed-ds),window_s=float(times[-1]-times[0]))
     assert 0<consumed<wt-drop-ds
   if name in ('trip','tripfine','held','latched','timeout','weld','common','thermal','lost','ground','moist','packwd'):
    probe=c['v(probe)']
    last=t[(t>=.68)&(probe>.05)]
    measure[name]=dict(last_gt_50mV_ms=float(last[-1]*1000)if len(last)else None,after920_V=float(probe[t>.920].max()))
   if name in ('hw_primary','fine_primary','hw_veto_weld','hw_bootshort','v_cts_short'):
    m=t>=.052
    measure[name]=dict(tail_uC_RB=float(np.trapezoid(np.maximum(c['i(vrb)'][m],0),t[m])*1e6),residual_mA=float(c['i(vrb)'][-1]*1e3))
 assert set(logs)==set(a)|{'stall'} and logs['stall']['rc']!=0 and len(a)==63
 assert measure['common']['after920_V']>1 and measure['timeout']['after920_V']<.001
 # Case-insensitivity and electrical negative controls independent of exporter.
 s=(B/'power/pack.cir').read_text('utf8')
 mutants=[s.replace('VRR ocRR 0','VRR 0 ocRR'),s.replace('MID_LR','MID_RR'),s.replace('R102 MID_RB LAND_RB 503.99','R102 MID_RB LAND_RB 5039.9'),s.replace('503.99','50399'),s.replace('C5 V18','C0 V18'),s.replace('1.43e-06','1.43e-09')]
 neg=sum(reject(lambda:deck_test(z,'power')) for z in mutants)
 with tarfile.open(B/'rejected.tar.xz')as z:
  names=z.getnames();unique(names);assert len(names)==51 and all(t.isfile()for t in z)
  for fn in names:
   if fn.endswith('.cir'):neg+=reject(lambda:deck_test(z.extractfile(fn).read().decode(),'charge'))
 partial=raw(D/'ce3/native/balanced.partial.raw.bp.xz',obj('ce3/native/balanced.partial.json')['raw'])
 neg+=reject(lambda:window(partial,.001601))
 assert abs(partial['time'][-1]-.00055)<1e-11
 old={};names0={'contact':163.071,'cold':181.273,'warm':122.015,'warmfine':107.918,'reverse':114.705,'halfstep':115.661,'stuck':78.54,'smooth':59.65,'smoothfine':59.65,'shortgate':239.079}
 for k,m in obj('ce3/native/results.json').items():
  path=D/'ce3'/m['raw']
  if not path.is_file():
   old[k]='REFERENCE ONLY at probe. Historical raw not embedded.';continue
  c=raw(path,m['uncompressed']);window(c,m['stop_s'])
  pk=max(float(abs(c['i(vcell'+slot+')']).max())for slot in ('rb','rr','lb','lr'))*1000
  assert abs(pk-names0[k])<=.00051 and pk>10;old[k]=pk
 assert names0.keys()==old.keys()
 # Exact solution of the 2-branch trial over two constant current intervals, independent of the original grid.
 def pair(v0,dt,il):
  g=2/(2*499*1.01+2+1.1323);eq=2.70-il/g
  return eq+(v0-eq)*math.exp(-g*dt/.0000342)
 lo=pair(2.55,.002,.00063);hi=pair(lo,.048,.00023)
 gain=17.1*(hi**2-2.55**2);svc=obj('ce4/service.json')
 assert abs(gain-svc['refcase']['delta_storage_uJ'])<1e-9
 baseline=74-.2*1.1323;listen=next(float(z['terminal_proxy_mW'])for z in rows('ce3/modes.csv')if z['mode']=='listen40'and z['n']=='2' and z['OCV']=='3.7')
 assert math.isclose(baseline,73.77354)and abs(listen-88.74817)<.00001
 # Physical nets at every board endpoint, pin roles, specimen sign and slot key.
 boards=[];count=0
 for i in (1,2,3):
  s=load(board(i,'kicad_sch'));n=netdict(load(board(i,'net')));p=load(board(i));pp=pads(p)
  assert n=={k:v0 for k,v0 in pp.items()if v0}
  count+=len(many(p,'segment'))
  r=obj('ce4/drc%d.json'%i)
  e=obj('ce4/erc%d.json'%i)
  boards.append([len(many(s,'symbol')),len(many(p,'footprint')),len(r['violations']),len(r['unconnected_items']),sum(len(v0['violations'])for v0 in e['sheets']),len(r['schematic_parity'])])
 assert np.array(boards).sum(axis=0).tolist()==[336,338,67,812,25,0] and count==98
 for key in ('Rig','Veto','Ahead'):
  d=obj('ce4/'+key.lower()+'.json')
  nn=netdict(load(B/(key+'.net')))
  for j,slot in enumerate(slots,1):
   if key!='Ahead':
    assert nn.get(('U'+str(j*100+3),'4'))==('/BAT_'+slot if j%2==0 else'/Z')
   if key!='Veto':assert nn['R'+str(j*100+1),'1']==('/B_' if key=='Ahead'else '/TIP_')+slot
  for part,h in d.items():
   for pin,net in enumerate(h['pins'],1):
    if net:assert nn[part,str(pin)]=='/'+net
 assert len(rows('ce4/BOM.csv'))==383 and obj('ce4/CAD.json')['assembly']==info((D/'mechanical/HALO.FCStd').read_bytes())
 pairs=[('trip','tripfine'),('watch','half'),('active','active2'),('edge','edge2'),('fast','fast2'),('pack','packhalf'),('aperture','aperture2'),('coldpair','coldfine'),('qual','qualfine'),('v_dc','v_dcstep'),('v_skip','v_skip2'),('hw_primary','fine_primary')]
 dt={x+' '+y:abs(a[x]['peak_mA']-a[y]['peak_mA'])for x,y in pairs}
 assert all(a[x]['passed_sampled']==a[y]['passed_sampled']for x,y in pairs)
 # Lower comparison solution for the assumed 3.30V proving trial only.
 # Continuous control plus sensing <=240uA, 400uA*2.02ms and a complete 100nF probe recharge by 2.20ms.
 # Permit another 70nC anywhere in the cycle for a .7uF rail displaced across the full 100mV window.
 # The monotone RAW comparison circuit ignores reverse leakage only to the extent budgeted inside 240uA.
 G=2/(2*499*1.01+.05+.15+4+1.1323);v0=2.65;C0=34e-6;tau=C0/G
 eq=3.30-.50-240e-6/G
 dQ=.0004*.00202+.1e-6*1.85
 floor=v0-(dQ+.7e-6*.1)/C0
 end=eq+(v0-eq)*math.exp(-.05/tau)-dQ/C0*math.exp(-.0478/tau)-.7e-6*.1/C0
 # The map is order preserving. At a higher initial voltage the lower solution cannot cross this floor.
 assert eq>v0 and end>v0 and floor>2.5375
 invariant=dict(start_V=v0,conservative_min_V=floor,conservative_end_V=end,at_boundary_min_delta_uJ=0.5*C0*1e6*(end*end-v0*v0),period_ms=50)
 return dict(invariant=invariant,version=version,numpy=np.__version__,task=task,parent=obj("ce4/T0.json")["parent"],native=boards,segments=count,complete_raw=len(a),raw_samples=samples,unpacked_bytes=total,event_slot_windows=events,absolute_over_or_equal=[k for k,m in a.items()if not m['passed_sampled']],peak_delta_mA=dt,reference_mW=[baseline,listen],exact_trial_gain_uJ=gain,measured=measure,records=a,EA03=old,partial_rejected_us=float(partial['time'][-1])*1e6,negative_controls=neg,formal_defects_closed=0,formal_routing_authorized=False,verdict='FAIL / REWORK_SCOPED / NOT FOR FAB',resource_s=sum(x['elapsed_s']for x in logs.values())+sum(obj(rel(z))['elapsed_s']for z in (B/'log').glob('*.json')if z.stem not in set(logs)|{'ngspice'}))
if __name__=='__main__':
 check0=evaluate()
 if sys.argv[1:]==['--record']:
  check();assert all(type(x)is float for x in check0['EA03'].values());record('V.json',check0)
 else:
  assert sys.argv[1:]==[]
  original=obj('ce4/V.json')
  for k in ['records','event_slot_windows','complete_raw','native','negative_controls','absolute_over_or_equal','segments']:assert original[k]==check0[k]
 print({k:v for k,v in check0.items()if k not in ['records','measured','EA03']})
 print(check0['measured']['qualfine'])
