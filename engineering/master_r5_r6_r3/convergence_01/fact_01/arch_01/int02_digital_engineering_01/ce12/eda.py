"""Generate bounded native equivalence studies, not a board translation. Needs official local eprj3 tooling."""
from layout import *
EP=P(os.environ.get('J12_EPRJ3',P(os.environ['TEMP'])/'halo_joint12_probe/eprj3'))
FS=EP.parent/'format/easyeda-format'
assert sp.check_output(['git','-C',str(EP),'rev-parse','HEAD']).strip()==b'93c2598e19ca433f833a32ad727aaaf3543c37ac'
def mil(x):return round(float(x)/.0254,6)
def named(p):return p and not p.startswith('unconnected-')
def designs(i):
 # Explicit schematic placement. Macro grouping left to right. Board poses from allowed CAD objects.
 alt=i==5
 b=i<4
 places={1:{'U1':[1160,890],'U4':[250,1180],'L1':[580,1180],'MK1':[1940,900],'J_FPC_R1':[520,710],'J_FPC_R2':[1650,710],'J_TAIL_1':[250,370]},2:{'MK2':[900,680],'J_FPC_L1':[380,680]},3:{'J_USB':[440,750],'J_TAIL_3':[1100,750]},4:{
 'U1154':[270,1260],'U1156':[640,1260],'U1203':[990,1260],'U1204':[1350,1260],
 'U1148':[270,950],'U1149':[640,950],'U1150':[990,950],'U69':[1350,950],'U90':[2060,870],
 'MK1':[650,550],'MK2':[650,260],'R1201':[1000,550],'R1202':[1000,260],'R1203':[1330,510],'R1204':[1330,260],
 'C51':[260,550],'C52':[260,260],'C69':[1640,540],'J19':[1640,280],
 'R1207':[260,720],'R1208':[650,720],'R1212':[990,720],'R1213':[1340,720],
 'J8':[1640,1260],'J18':[1640,950]}}[4 if alt else i]
 if alt:
  for r in 'U1148 U1149 U1150 U1203 R1212'.split():del places[r]
  places.update(U91=[740,990],R1214=[1020,720],C1205=[1020,1260])
 n=netlist(J/('raw/K%dS.net'%i if b else ('raw/S3.net' if alt else 'raw/M12.net')))
 if b:
  f=fptexts(read(L/bd(i)));w,h,ly={1:(42,7.8,6),2:(30,7.4,6),3:(17,7.4,4)}[i]
 else:f={};w,h,ly=1,1,2
 mb={z['ref']:z for z in rows(I/('s3/BOM.csv' if alt else 'mobile/BOM.csv'))};out=dict(name='HALO12_'+str(i),board=dict(width=mil(w),height=mil(h),layers=ly),parts=[],sch=dict(place={},wires=[]),pcb=dict(place={},tracks=[],vias=[]) if b else False)
 mapping={}
 for r,(cx,cy) in places.items():
  des={'J_FPC_R1':'J101','J_FPC_R2':'J102','J_FPC_L1':'J201','J_TAIL_1':'J103','J_TAIL_3':'J303','J_USB':'J301'}.get(r,r)
  code=re.sub('[0-9]+$','',des);label=props(parse(f[r]))['Value'] if b else mb[r]['value']
  keys=[p for (rp,p) in n if rp==r];keys.sort(key=lambda x:(0,int(x)) if x.isdigit() else (1,x))
  spec=[];links={};maps=[]
  for ix,p in enumerate(keys):
   net,kind,pn=n[r,p];net=net.removeprefix('/')
   if named(net):links[p]=net
   else:
    assert 'no_connect' in kind
    links[p]='NC'
   pin=re.sub('[^a-zA-Z0-9_+-]','_',re.sub('_'+p+'$','',pn)) or p
   direction={'input':'I','output':'O','power_in':'W','open_collector':'C','bidirectional':'B'}.get(kind.split('+')[0],'P')
   if r.startswith('MK'):direction={'1':'I','2':'I','3':'W','4':'W','5':'I','6':'I','7':'T'}[p]
   side=('L' if p in ['1','2','3','4'] else 'R') if r.startswith('MK') else ('L' if ix%2==0 else 'R')
   spec.append(f'{p}:{pin}:{direction}:{side}')
  part=dict(id=des,symbol=dict(name='J12_'+des,designator=code,pins=spec,pitch=30),value=label,pins=links)
  out['sch']['place'][des]=[cx,cy,0]
  if b:
   t=parse(f[r]);pads=[];bot=v(t,'layer')=='B.Cu'
   for p in many(t,'pad'):
    if not p[1]:continue
    x,y=map(float,one(p,'at')[1:3]);a,c=map(float,one(p,'size')[1:])
    if p[3]=='custom':a=c=.165
    # bottom mounted parts reflected around local X; the native component layer is set before loading
    pads.append([p[1],mil(x),mil(y if bot else -y),mil(a),mil(c)])
    maps.append(dict(pad=p[1],uuid=v(p,'uuid'),shape=p[3],pad_net=one(p,'net')[2] if many(p,'net') else '',map='witness only: ring omitted' if p[3]=='custom' else 'XY envelope, drill/rounding excluded'))
   assert {q[0] for q in pads}==set(keys),(r,{q[0] for q in pads}-set(keys),set(keys)-{q[0] for q in pads})
   part['footprint']=dict(name='J12_'+des+'_XY',designator=code,pads=pads)
   a=one(t,'at');x,y=map(float,a[1:3]);rot=int(a[3]) if len(a)>3 else 0
   out['pcb']['place'][des]=[mil(x-.25 if r.startswith('MK') else x),mil(h-y),rot]
  out['parts'].append(part)
  mapping[des]=dict(kicad=r,value=label,mpn=props(t).get('MPN',label) if b else mb[r]['mpn'],pins={k:z for k,z in links.items() if z!='NC'},mapping=maps,uuid=v(t,'uuid') if b else '',layer=v(t,'layer') if b else '',target=[mil(x),mil(h-y),rot] if b else [])
 return out,mapping
def build(i,phase):
 d,m=designs(i);spec=W/f'eda{i}.json';dest=I/'_stage'/f'NC{i}';a=['node',EP/'scripts/build.js','--dir',dest,'--design',spec]
 if phase==1:
  dump(spec,d);dump(J/f'native{i}.json',m)
  z=sp.run([*a,'--geometry'],capture_output=True)
  assert not z.returncode,tidy(z.stderr)[:430]
  info=json.loads(z.stdout);dump(W/f'geom{i}.json',info);print(str(info)[:245]);return
 geo=get(W/f'geom{i}.json')['parts']
 for t in geo:
  for p in t['pins']:
   if not p['net'] or p['net']=='NC':continue
   x,y=p['sheetAt'];end=x+(-60 if p['rotation']==0 else 60)
   assert m[t['ref']]['pins'][p['num']]==p['net']
   d['sch']['wires'].append(dict(net=p['net'],points=[[x,y],[end,y]]))
 dump(spec,d)
 if i>=4:a+=['--schematic-only']
 for tag,args in ([('plan',['--plan'])] if phase!=3 else [])+[('build',['--report',str(W/f'nc{i}.json')])]:
  z=sp.run([*a,*args],capture_output=True,timeout=90);m0=tidy(z.stderr+z.stdout).replace(str(EP),'$EP')
  print(i,tag,z.returncode,m0[:220] if z.returncode else m0[-94:])
  put(J/'log'/f'nc{i}_{tag}.txt',m0)
  # retain the failing ERC report; next phase materializes the partial project with all checks enabled
if __name__=='__main__':
 for i in [1,2,3,4]:build(i,1);build(i,2)

