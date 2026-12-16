"""DEC250 per-object transformation. No routing, fill, position or project edits."""
from base8 import *
import copy,difflib
from inspect8 import Q,NST
from schematic import libfile
qlib=D/'ecad/footprints/HALO_R6R3_REAL.pretty/SOT563_NST3946DXV6_IPC.kicad_mod'
def desc(h):
 return [dict(uuid=v(p,'uuid'),number=p[1],shape=p[3],at=one(p,'at'),size=one(p,'size'),layers=one(p,'layers'),net=one(p,'net'))for p in many(parse(h),'pad')]
def convert(h,islib=False):
 f=parse(h);sg=-1 if v(f,'layer')=='B.Cu'else 1
 assert f[1].endswith('SOT563_NST3946DXV6_IPC')
 assert len(many(f,'pad'))==6 and not many(f,'fp_arc')
 # Transform courtyard-relative pin view, not footprint reference or orientation.
 for b in blocks(h,'pad'):
  p=parse(b);n=int(p[1]);m=n if islib else (n+2)%6+1
  assert p[3]=='roundrect' and pos(p,'size')==[.3,.6]
  x,y=Q[m-1];k=one(p,'at')
  a=replaceone(b,f'(pad "{n}" smd roundrect',f'(pad "{m}" smd rect')
  a=replaceone(a,extract(a,a.index('(at ')),'(at '+' '.join([str(x),str(y*sg),*k[2:]])+')')
  a=replaceone(a,extract(a,a.index('(size ')),'(size 0.30 0.45)')
  a=re.sub(r'\s*\(roundrect_rratio [^)]*\)','',a)
  h=replaceone(h,b,a)
 dot,=blocks(h,'fp_circle');d=parse(dot);assert pos(d,'center')==[-.66,-.1*sg]
 # Integral local pin-one indicator must follow the same top/bottom view.
 dot2=replaceone(dot,extract(dot,dot.index('(center ')),f'(center -0.66 {sg*.10})')
 dot2=replaceone(dot2,extract(dot2,dot2.index('(end ')),f'(end -0.6 {sg*.10})')
 h=replaceone(h,dot,dot2)
 return h
def plan():
 scope8()
 assert not(B/'allowlist.json').exists() and read('schematic_validation.json')['erc']==[11,11,3]
 ok=rows('ce8/families.csv');cand=[]
 for i in [1,2]:
  b=board(i);k=pre(b);assert b.read_bytes()==k.encode()
  fs=pbparts(k);t=net(load(B/f'check/sch{i}.net'))
  for e in ok:
   if e['board']!=str(i)or e['action']!='TRIAL_ONLY':continue
   r=e['ref'];orig=fs[r];a=parse(orig);pos1=convert(orig);z=parse(pos1)
   assert v(a,'uuid')==e['fp']and sha(orig.encode())==e['pre_sha256'] and e['copper_contacts']=='0'
   assert all(one(p,'net')[1]==t[r,p[1]] for p in many(z,'pad'))
   cand.append(dict(board=i,path=rel(b),ref=r,mpn=NST,uuid=v(a,'uuid'),pre=sha(orig.encode()),post=sha(pos1.encode()),pose=one(a,'at'),layer=v(a,'layer'),before=desc(orig),after=desc(pos1),pin1_marker=[one(a,'fp_circle'),one(z,'fp_circle')],evidence='pins.csv > families.csv, manuals.json nst p1 & 13, check/sch%d.net'%i,expected='only isolated pad # and geometry, local pin-1 dot. Net ID and name fixed per pad UUID. No conductor or placement change.',rollback='require exact post fingerprint, use reverse.patch against C, verify P byte identity; no reset'))
 assert len(cand)==7
 put('allowlist.json',dict(authority='DEC250',parent=P,when=now(),boards={rel(board(i)):info(board(i).read_bytes())for i in [1,2,3]},objects=cand,library=dict(path=rel(qlib),pre=sha(qlib.read_bytes()),post=sha(convert(pre(qlib),True).encode()),in_scope='exact seven occupants only'),denied='MK1/MK2, all 13 RB and every other object',guard='Reject changed UUID, stale preimage, or any extra byte. Reject additional contact or disconnect.'))
def prepare(i,spec,raw):
 b=board(i);fm=pbparts(raw);xx=raw
 for x in spec['objects']:
  if x['board']!=i:continue
  q=fm[x['ref']];a=parse(q)
  if x['uuid']!=v(a,'uuid'):raise ValueError('UUID')
  if x['pre']!=sha(q.encode()):raise ValueError('PREIMAGE')
  assert x['path']==rel(b) and x['pose']==one(a,'at') and x['mpn']==props(a)['Value']==NST and x['before']==json.loads(json.dumps(desc(q)))
  r=convert(q)
  if 'isolated_library' in spec:r=replaceone(r,'(footprint "' + a[1] + '"','(footprint "'+spec['isolated_library']['name']+'"')
  assert sha(r.encode())==x['post'] and desc(r)==x['after']
  assert {k['uuid']:k['net']for k in x['before']}=={k['uuid']:k['net']for k in x['after']}
  xx=replaceone(xx,q,r)
 assert info(raw.encode())==spec['boards'][rel(b)]
 return xx
def gate(i,spec,raw,attempt):
 if prepare(i,spec,raw)!=attempt:raise ValueError('EXTRA_BYTE')
def controls(spec,tag=''):
 z=[];orig=pre(board(1));t=prepare(1,spec,orig)
 for name,msg in [('incorrect fingerprint','PREIMAGE'),('wrong UUID','UUID'),('extra copper delta','EXTRA_BYTE')]:
  spec1=copy.deepcopy(spec);a=spec1['objects'][0];trial=t
  if msg=='PREIMAGE':a['pre']='0'*64
  if msg=='UUID':a['uuid']=uid8('invalid')
  if msg=='EXTRA_BYTE':
   # Negative byte fixture only: append a copy of an EXISTING segment record in memory. No board output.
   trial=t+blocks(orig,'segment')[0]
  try:gate(1,spec1,orig,trial)
  except ValueError as e:
   assert str(e)==msg;z.append(dict(control=name,observed=str(e),response='REJECT',original_sha256=sha(orig.encode()),in_memory_only=True))
  else:raise AssertionError(msg)
 assert len(z)==3
 put('reject'+tag+'.json',z)
def lab():
 spec=read('allowlist.json');controls(spec)
 r=temp/'schematic'
 assert sha(pre(qlib).encode())==spec['library']['pre']
 writecopy(r,qlib,convert(pre(qlib),True))
 for i in [1,2]:
  b=board(i);s=pre(b)
  a=prepare(i,spec,s);gate(i,spec,s,a);writecopy(r,b,a)
  execute8('trial'+str(i)+'drc',[K,'pcb','drc','--schematic-parity','--all-track-errors','--format','json','--severity-all','--exit-code-violations','-o',f'ce8/check/trial{i}drc.json',rel(r/rel(b))],rc=(0,5))
  j=read(f'check/trial{i}drc.json')
  print(i,len(j['unconnected_items']),len(j['schematic_parity']),Counter(k['type']for k in j['violations']),flush=True)
  oldj=obj(f'ce7/check/post{i}drc.json')
  def vk(z):return z['type'],tuple(sorted(x['uuid']for x in z['items']))
  print('new',[j0['items'][0]['description']for j0 in j['violations']if vk(j0)not in map(vk,oldj['violations'])])
if __name__=='__main__':
 if sys.argv[1:] == ['first-trial']:plan();lab()

