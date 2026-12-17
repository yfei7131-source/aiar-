"""Read persisted board syntax. Neither CAD writer nor connectivity/DRC engine."""
from stage import *
def parse(s):
 stack=[[]]
 for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+',s):
  t=m[0]
  if t=='(':stack.append([])
  elif t==')':
   x=stack.pop()
   assert stack and x
   stack[-1].append(x)
  else:
   if '"' in t: t=json.loads(t)
   stack[-1].append(t)
 assert len(stack)==len(stack[0])==1 and stack[0][0][0]=='kicad_pcb'
 return stack[0][0]
def many(e,k):return [q for q in e[1:] if type(q)==list and q[0]==k]
def one(e,k,default=()):
 z=many(e,k);assert len(z)<=1
 return z[0][1:] if z else default
def v(e,k,d=''):return one(e,k,[d])[0]
def pos(e,k):return [float(z) for z in one(e,k)]
def world(f,p):
 x,y,a=(pos(f,'at')+[0])[:3];u,w=p[:2];t=math.radians(a)
 return [round(z,6) for z in (x+math.cos(t)*u+math.sin(t)*w,y-math.sin(t)*u+math.cos(t)*w)]
def read(b):
 e=parse(raw(b).decode('utf-8-sig'));nets={n[1]:n[2] for n in many(e,'net')};assert len(nets)==len(many(e,'net'))
 seg=Counter(nets[v(q,'net')] for q in many(e,'segment'))
 pts=[pos(q,k) for q in e[1:] if type(q)==list and q[0].startswith('gr_') and v(q,'layer')=='Edge.Cuts' for k in ('start','mid','end') if one(q,k)]
 rect=[[min(x),max(x)] for x in zip(*pts)]
 info=dict(sha256=sha(raw(b)),version=v(e,'version'),generator=v(e,'generator_version'),layers=[x[1] for x in one(e,'layers') if x[1].endswith('.Cu')],thickness_mm=float(v(one(e,'general') and many(e,'general')[0],'thickness')),edge_primitives=dict(Counter(q[0] for q in e[1:] if type(q)==list and q[0].startswith('gr_') and v(q,'layer')=='Edge.Cuts')),edge_point_extrema_mm=rect,counts={k:len(many(e,k)) for k in ('footprint','segment','via','zone','arc')},segment_width_range_mm=[fn(float(v(q,'width')) for q in many(e,'segment')) for fn in (min,max)])
 by={};on=defaultdict(list)
 for f in many(e,'footprint'):
  props={q[1]:q[2] for q in many(f,'property')}
  name=props['Reference'];assert name and name not in by
  pads=[];cr=[]
  for q in many(f,'fp_rect'):
   if v(q,'layer').endswith('.CrtYd'):
    cr.append(dict(xy=[sorted(z) for z in zip(*[world(f,pos(q,k)) for k in ('start','end')])],width=float(v(many(q,'stroke')[0],'width'))))
  for q in many(f,'pad'):
   n=one(q,'net'); assert not n or nets[n[0]]==n[1]
   signal=n[1] if n else ''
   pads.append(dict(id=q[1],net=signal,type=q[2],shape=q[3],at=pos(q,'at'),xy=world(f,pos(q,'at')),size=pos(q,'size'),layers=one(q,'layers')))
   if signal:on[signal].append(name+'.'+q[1])
  by[name]=dict(value=props['Value'],mpn=props.get('MPN',''),pkg=f[1],side=v(f,'layer'),at=pos(f,'at'),cr=cr,pads=pads)
 return info,by,on,seg
def pmap(f):
 d={}
 for p in f['pads']:
  if p['id']:assert d.setdefault(p['id'],p['net'])==p['net']
 return d
def collect():
 hw=doc('HW');sigs=hw['cross_board_connectors_live'];boards={};connector={};checks=[];u={};delta=[]
 for b in ('PCB1','PCB2','PCB3'):
  info,by,on,seg=read(b)
  assert info['sha256']==hw['live_pcb_inventory_r1h_h00a']['pcb_sha256'][b]
  boards[b]=info
  for r,t in hw['live_ic_and_active_pin_tables_auto_extracted'][b].items():
   f=by[r];q=pmap(f)
   checks.append((b,r))
   for i in set(q)|set(t['pins']):
    if q.get(i)!=t['pins'].get(i):delta.append([b,r,i,q.get(i),t['pins'].get(i)])
  for r,f in by.items():
   if r.startswith(('J_FPC_','J_TAIL_','J_POGO_')):
    mp=pmap(f)
    if r in sigs:assert sigs[r]==mp
    if r.startswith('J_TAIL'):assert mp=={t['pin']:t[b+'_'+r] for t in sigs['J_TAIL_1_and_3']}
    assert r not in connector
    connector[r]=dict(board=b,side=f['side'],part=f['value'],at=f['at'],pins=[dict(pad=int(p['id']),net=p['net'] or 'NO_NET',xy=p['xy'],same_board_peers=[a for a in on[p['net']] if a!=r+'.'+p['id']] if p['net'] not in ('','GND','VSYS','3V3','VBUS_5V','1V8') else [],board_segments_of_net=seg[p['net']]) for p in f['pads'] if p['id'].isdigit() and int(p['id'])>0])
   if b=='PCB1' and r in ('U1','U2','U5'):u[r]=dict(value=f['value'],pins=pmap(f))
 r2=connector['J_FPC_R2']['pins'];ns={p['pad']:p['net'] for p in r2}
 assert len(ns)==len(r2)==25 and set(ns)==set(range(1,26)) and ns[12]=='NO_NET' and ns[25]=='GND'
 assert [p['pad'] for p in r2 if p['net']=='NO_NET']==list(range(12,25))
 for i,ref in [(1,'U1.19'),(2,'U1.21'),(3,'U1.22'),(10,'U2.4')]:assert ref in r2[i-1]['same_board_peers']
 for x in ('J_POGO_L','J_POGO_R'): assert len(connector[x]['pins'])==8
 def netset(*rr):return {p['net'] for r in rr for p in connector[r]['pins'] if p['net']!='NO_NET'}
 right=netset('J_FPC_R1','J_FPC_R2');left=netset('J_FPC_L1')
 return dict(method='Pinned KiCad PCB S-expressions, no CAD execution. Units mm. Edge samples are start/mid/end, not arc-envelope certification. Net names and count of all same-net segments on that board never prove copper continuity. Omit peer lists of bulk supplies and ground. NO_NET = pad with no assigned net, not an approved spare.',boards=boards,connectors=connector,ic=u,HW_active_tables_checked=len(checks),active_pin_delta_native_then_HW=sorted(delta),brow=dict(shared=sorted(right&left),left_only=sorted(left-right),right_only=sorted(right-left),physical_FPC_pinout=U),central_05_delta={'J_FPC_R2.12':'NO_NET','J_FPC_R2.25':'GND','wrong_legacy_claim':'R2.12 ground rejected','recheck':'reparse native + HW connector comparison', 'closure':'CENTRAL_ONLY'})
if __name__=='__main__':
 c=collect()
 for b,i in c['boards'].items():print(b,i)
 print('HW',c['HW_active_tables_checked'],'deltas',len(c['active_pin_delta_native_then_HW']),c['active_pin_delta_native_then_HW'][:6])
 for r,t in c['connectors'].items():print(r,t['part'],t['side'],len(t['pins']),[p['net'] for p in t['pins']])
 print(c['brow'],c['ic']['U5'])
 dump('NATIVE_READBACK.json',c)
