"""DG-RC06. Resolve front/back library transform ambiguity without changing any land in board space."""
from geo import *
from ktools import ki
guard()
def turn(q):
 # Y sign in the front view is reversed for a bottom-side package.
 x=parse(q);r=props(x)['Reference'];lib=load(next((D/'ecad').rglob(x[1].split(':')[1]+'.kicad_mod')))
 t=(pos(x,'at')+[0])[2]
 layer=v(x,'layer');sy=1 if layer=='F.Cu' else -1
 a=many(x,'pad');b=many(lib,'pad')
 assert len(a)==len(b) and [p[1]for p in a]==[p[1]for p in b]
 name='PCB%d:'%i+r
 if len(a)!=2:
  pending[name]='POLARITY_OR_CONNECTOR_FLIP_UNRESOLVED';return q
 if any(((pos(p,'at')+[0])[2]-t)%180 != 0 for p in a):
  pending[name]='RECTANGULAR_LAND_AXIS_DIFFERS_BY_90_DEG';return q
 assert x[1].split(':')[1] in ['PASSIVE_0201','MLCC_0603','RSENSE_0402']
 assert not set(z[0] for z in x if type(z)==list)-set('layer uuid at property fp_rect pad embedded_fonts'.split())
 assert len(many(x,'fp_rect'))==1 and not v(x,'locked')
 for p,u in zip(a,b):
  assert p[3]==u[3]=='roundrect' and v(p,'roundrect_rratio')==v(u,'roundrect_rratio')
  u1,v1=pos(u,'at')[:2]
  assert pos(p,'at')[:2]==[-u1,-sy*v1] and pos(p,'size')==pos(u,'size')
 assert name not in obj('FACT_COST.json')['bodies']
 x0,y0=pos(x,'at')[:2];angle=(t+360)%360-180
 def invert(s):
  p=parse(s);a,b,c=(pos(p,'at')+[0])[:3]
  if p[0]=='pad':c=angle
  return re.sub(r'\(at [^)]+\)',f'(at {-a:g} {-b:g} {c:g})',s,1)
 for tag in ['property','pad']:q=blocks(q,tag,invert)
 q=re.sub(r'\(at [^)]+\)',f'(at {x0:.6f} {y0:.6f} {angle:g})',q,1)
 def court(s):
  z=many(lib,'fp_rect')[0]
  for k in ['start','end']:
   a,b=pos(z,k);s=re.sub(r'\('+k+r' [^)]+\)',f'({k} {a:g} {sy*b:g})',s,1)
  return s
 q=blocks(q,'fp_rect',court);y=parse(q)
 assert props(x)==props(y) and rect(x)==rect(y)
 for k in ['property','pad']:
  for p,u in zip(many(x,k),many(y,k)):
   assert v(p,'uuid')==v(u,'uuid') and world(x,pos(p,'at'))==world(y,pos(u,'at'))
   assert ((pos(p,'at')+[0])[2]-(pos(u,'at')+[0])[2])%180==0
   assert [r for r in p if not(type(r)==list and r[0]=='at')]==[r for r in u if not(type(r)==list and r[0]=='at')]
 updates[name]=dict(before=t,after=angle,origin=[x0,y0],side=layer)
 return q
pending={};updates={};proposed={};data={}
for i in [1,2]:
 p=board(i);s=p.read_text()
 ids={z['items'][0]['description'].removeprefix('Footprint ')for z in obj(f'checks/final{i}_drc.json')['violations']if z['type']=='lib_footprint_mismatch'}
 old=obj('checks/pcbnew.json')[str(i)]
 assert sha(p.read_bytes())==old['source_sha256']
 t=blocks(s,'footprint',lambda q:turn(q) if props(parse(q))['Reference']in ids else q)
 assert len(many(parse(t),'footprint'))==len(old['parts'])
 proposed[p]=t;data[str(i)]={'before':sha(p.read_bytes()),'after':sha(t.encode())}
assert len(updates)==36 and len(pending)==54
dump('LAND_FRAME_DELTA.json',dict(version=version,changes=updates,held=pending,files=data,method='For two terminal symmetric roundrects only. Restore library signs and orientation. Points and pad angles modulo 180, layers, apertures, UUID, nets, bounds and other geometry must remain invariant. No 90 degree substitutions.',old_assembly=obj('checks/assembly.json')['files'],previous_local=obj('JOINT_VALIDATION.json')['tests']))
for p,t in proposed.items():out(rel(p),t)
for i in [1,2]:
 name=f'orient{i}_drc';n='checks/'+name+'.json'
 run(name,ki('pcb','drc','--format','json','--severity-all','--schematic-parity','--all-track-errors','--exit-code-violations','-o',n,rel(board(i))),ok=(0,5))
 a=obj(n);rem={f'PCB{i}:'+z['items'][0]['description'].removeprefix('Footprint ')for z in a['violations'] if z['type']=='lib_footprint_mismatch'}
 print(i,Counter(q['type']for q in a['violations']),len(a['unconnected_items']),len(a['schematic_parity']),rem.symmetric_difference(k for k in pending if k.startswith(f'PCB{i}:')))
