"""One in-place engineering ECO from the fixed parent. Never replace an unrelated edit."""
import core
from geo import *
from core import *
# Library-space marks; front-view Y is reflected on bottom. Preserve the cathode/pin-1 side.
marks={'SOT563_NST3946DXV6_IPC':('fp_circle',(-.885,-.29),(-.825,-.29)),
'SOD923_VMN2M_ROHM_IPC':('fp_line',(-.82,-.14),(-.82,.14)),
'CAP_1206I_T527_IPC':('fp_line',(-1.48,.99),(-.94,.99)),
'X2QFN12_TUSB320LAI_IPC':('fp_circle',(-.83,-.71),(-.78,-.71))}
def change(s,tag,x,y):return re.sub(r'\('+tag+r'\s+[^)]+\)',f'({tag} {x:g} {y:g})',s,count=1)
def silk(s,key,sy):
 what,a,b=marks[key]
 def mod(z):
  if not v(parse(z),'layer').endswith('SilkS'):return z
  return change(change(z,'start' if what=='fp_line' else 'center',a[0],a[1]*sy),'end',b[0],b[1]*sy)
 return blocks(s,what,mod)
def angle(s,X,Y,t):return re.sub(r'\(at\s+[^)]+\)',f'(at {X:.6f} {Y:.6f} {t:g})',s,count=1)
def orient(z,k,sy):
 f=parse(z);lib=load(D/'ecad/footprints/HALO_R6R2.pretty/PASSIVE_0201.kicad_mod')
 a=many(f,'pad');b=many(lib,'pad')
 assert [p[1] for p in a]==['1','2'] and not v(f,'locked') and k not in obj('FACT_COST.json')['bodies']
 x,y,t=(pos(f,'at')+[0])[:3]
 flip=1 if pos(a[0],'at')[1]==sy*pos(b[0],'at')[1] else -1
 to=t if flip==1 else t-180
 def fix(s):
  q=parse(s);X,Y,A=(pos(q,'at')+[0])[:3]
  if q[0]=='pad':
   u=b[int(q[1])-1];assert q[3]==u[3]=='roundrect' and pos(q,'size')==pos(u,'size') and (A-t)%180==90
   assert (X*flip,Y*flip)==(0,sy*pos(u,'at')[1]);A=to
  return angle(s,X*flip,Y*flip,A)
 z=blocks(blocks(z,'pad',fix),'property',fix)
 def box(s):
  for tag in ('start','end'):
   u,w=pos(many(lib,'fp_rect')[0],tag);s=change(s,tag,u,w*sy)
  return s
 z=angle(blocks(z,'fp_rect',box),x,y,to);g=parse(z)
 assert rect(f)==rect(g) and props(f)==props(g)
 for tag in ['pad','property']:
  for u,w in zip(many(f,tag),many(g,tag)):
   assert v(u,'uuid')==v(w,'uuid') and world(f,pos(u,'at'))==world(g,pos(w,'at'))
 edits['axis'][k]=[t,to]
 return z
def design(i,path,src,trial):
 s=src.replace('OD367-DG01-r1',version)
 def edit(z):
  f=parse(z);r=props(f)['Reference'];k=f'PCB{i}:'+r;key=f[1].split(':')[-1];sy=1 if v(f,'layer')=='F.Cu' else -1
  if key in marks:
   z=silk(z,key,sy);edits['marks'][k]=key
  if key=='PASSIVE_0201' and k in held and k not in reject.get('axis',[]):
   z=orient(z,k,sy)
  if k in ('PCB1:J_FPC_R1','PCB1:J_FPC_R2'):
   x,y=pos(f,'at')[:2];delta=-.020 if r.endswith('1') else .020
   assert not v(f,'locked') and abs(y-2.5)<1e-8
   z=angle(z,x+delta,y,0);edits['shift'][k]=[delta,0]
  if trial=='local' and k in reject['moves']:
   f=parse(z);x,y,t=(pos(f,'at')+[0])[:3];u,w=reject['moves'][k]
   z=angle(z,x+u,y+w,t);edits['shift'][k]=[u,w]
  return z
 def widen(z):
  x=parse(z);u=v(x,'uuid')
  if u in widths and u not in reject.get('width',[]):
   assert v(x,'layer')=='B.Cu' and float(v(x,'width'))<.18
   edits['width'][u]=float(v(x,'width'))
   z=re.sub(r'\(width\s+[^)]+\)','(width 0.18)',z,count=1)
  return z
 s=blocks(blocks(s,'footprint',edit),'segment',widen)
 return s
def source(path):
 n=rel(path)
 b=git('cat-file','blob',P+':'+scope+'/'+n)
 assert info(b)==obj('ce2/T0.json')['inputs'][n]
 return b.decode('utf8')
def drc(stage,i):
 n=f'ce2/ki/{stage}{i}.json'
 native(stage+str(i),linux('kicad-cli','pcb','drc','--format','json','--severity-all','--schematic-parity','--all-track-errors','--exit-code-violations','-o',n,rel(board(i))),ok=(0,5))
 a=obj(n);print(i,Counter((r['severity'],r['type']) for r in a['violations']),len(a['unconnected_items']),len(a['schematic_parity']))
 for r in a['violations']:
  if r['severity']=='error':print(r['description'],[t['description'] for t in r['items']])
if __name__=='__main__':
 check();trial=sys.argv[1];assert trial in ('fit','local')
 reject={} if trial=='fit' else obj('ce2/reject.json')
 if trial=='local':
  for key,(aa,bb) in reject['marks'].items():marks[key]=(marks[key][0],aa,bb)
 held=obj('LAND_FRAME_DELTA.json')['held']
 widths={r['items'][0]['uuid'] for r in obj('checks/persist2_drc.json')['violations'] if r['type']=='track_width'}
 edits=dict(marks={},shift={},axis={},width={},after={});todo={}
 (B/'ki').mkdir(exist_ok=True)
 for i in (1,2,3):
  path=board(i);todo[path]=design(i,path,source(path),trial)
 for key in marks:
  path=next((D/'ecad/footprints').rglob(key+'.kicad_mod'));todo[path]=silk(source(path),key,1)
 for path,s in todo.items():
  n=rel(path);old=sha(path.read_bytes())
  assert old==(obj('ce2/T0.json')['inputs'][n]['sha256'] if trial=='fit' else obj('ce2/fit.json')['after'][n])
  edits['after'][n]=sha(s.encode())
 record(trial+'.json',edits)
 for path,s in todo.items():out(rel(path),s)
 for i in (1,2,3):drc(trial,i)
