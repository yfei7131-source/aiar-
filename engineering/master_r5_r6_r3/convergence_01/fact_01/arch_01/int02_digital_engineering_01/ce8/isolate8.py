"""Separate the mixed MMDT/NST library references. Old definition and all four non-NST instances immutable."""
from footprint8 import *
from schematic import inner
import pcbnew as pcb
stem='SOT563_NST3946_CASE463A_J08';fl='HALO_R6R3_REAL:'
orig=fl+qlib.stem;local=fl+stem
target=qlib.with_name(stem+'.kicad_mod')
def revise():
 scope8();spec=read('allowlist.json')
 assert 'isolated_library' not in spec and not target.exists()
 r=temp/'schematic'
 misses=[]
 for i in [1,2]:
  a=read(f'check/trial{i}drc.json')
  misses.extend(q['items'][0]['description'].split()[-1] for q in a['violations'] if q['type']=='lib_footprint_mismatch' and 'Q_HP' in str(q))
 assert len(misses)==4
 assert (r/rel(qlib)).read_bytes()!=qlib.read_bytes()
 emit('allowlist_trial1.json',(B/'allowlist.json').read_bytes())
 put('first_trial.json',dict(hold=misses,decision='REJECT mixed library. No candidate change. Regenerate from P. All four are MMDT3906V-7, outside T06.',library=info((r/rel(qlib)).read_bytes()),parent_lib=info(qlib.read_bytes()),preserved=['check/trial1drc.json','check/trial2drc.json','allowlist_trial1.json','reject.json']))
 lib=replaceone(convert(pre(qlib),True),'(footprint "'+qlib.stem+'"','(footprint "'+stem+'"')
 lib=lib.replace('SOT563 land study. Check both transistor pin maps and package drawing by UID.','onsemi NST3946DXV6 only. CASE 463A J. TOP pin 1 lower left. 0.50 pitch. Candidate only.')
 spec['library']=dict(path=rel(qlib),pre=sha(qlib.read_bytes()),post=sha(qlib.read_bytes()),scope='MMDT3906V-7 shared, MUST NOT CHANGE')
 spec['isolated_library']=dict(name=local,path=rel(target),pre='ABSENT',post=sha(lib.encode()),scope='7 NST only. New local definition. Identical component value.')
 spec['supersedes']=sha((B/'allowlist_trial1.json').read_bytes());spec['when']=now()
 for i in [1,2]:
  b=board(i);q=pbparts(pre(b))
  for o in spec['objects']:
   if o['board']!=i:continue
   name=o['ref'];nxt=replaceone(convert(q[name]),'(footprint "'+orig+'"','(footprint "'+local+'"')
   o['post']=sha(nxt.encode());o['from']=orig;o['to']=local;o['expected']+=' Dedicated library link to isolate MMDT.'
 put('allowlist.json',spec)
 controls(read('allowlist.json'),'2')
 # Stage fresh test copies. The invalid mixed library remains only in the rejected trial.
 p=sibling('trial2')
 writecopy(p,target,lib)
 sym=(r/rel(libfile)).read_text()
 for i in (1,2,3):
  sc=board(i,'kicad_sch');sch=(r/rel(sc)).read_text()
  b=board(i);raw=pre(b);new=prepare(i,spec,raw);gate(i,spec,raw,new);writecopy(p,b,new)
  for o in spec['objects']:
   if o['board']!=i:continue
   ref=o['ref'];key=f'IC01R1C_PCB{i}_'+ref
   for t in ['(symbol "HALO_IC01:'+key+'"','(symbol (lib_id "HALO_IC01:'+key+'"']:
    a=inner(sch,t);sch=replaceone(sch,a,replaceone(a,orig,local))
   a=inner(sym,'(symbol "'+key+'"');sym=replaceone(sym,a,replaceone(a,orig,local))
  writecopy(p,sc,sch)
 writecopy(p,libfile,sym)
 for i in [1,2]:
  runnative('split',i,p/rel(board(i,'kicad_sch')))
  netcheck(i,'split')
def key(q):return q['type'],q['severity'],tuple(sorted(t['uuid'] for t in q['items']))
def verify_board(i,p,tag):
 spec=read('allowlist.json');b=board(i);raw=pre(b);new=(p/rel(b)).read_bytes().decode()
 gate(i,spec,raw,new)
 assert (p/rel(qlib)).read_bytes()==old(rel(qlib))
 assert sha((p/rel(target)).read_bytes())==spec['isolated_library']['post']
 original=parse(raw);new0=parse(new)
 assert {k:v(a,'uuid') for k,a in mapf(original).items()}=={k:v(a,'uuid')for k,a in mapf(new0).items()}
 for attr in ('net','segment','via','zone','setup','gr_arc','gr_line','layers','general'):assert many(original,attr)==many(new0,attr)
 a=pcb.LoadBoard(str(p/rel(b)));c=a.GetConnectivity()
 fu=pbparts(new)
 checks=[]
 for x in spec['objects']:
  if x['board']!=i:continue
  r=x['ref'];fp=a.FindFootprintByReference(r);f=mapf(original)[r]
  assert fp.m_Uuid.AsString()==x['uuid'] and fp.GetFPIDAsString()==local
  assert sha(fu[r].encode())==x['post']
  assert one(parse(fu[r]),'at')==one(f,'at') and v(parse(fu[r]),'layer')==v(f,'layer')
  sgn=-1 if fp.IsFlipped()else 1
  for pad in fp.Pads():
   num=pad.GetNumber();j=int(num)-1
   oldp=next(q for q in x['before']if q['uuid']==pad.m_Uuid.AsString())
   xx,yy=[(-.5,.675),(0,.675),(.5,.675),(.5,-.675),(0,-.675),(-.5,-.675)][j]
   xx1,yy1=world(f,(xx,sgn*yy))
   assert math.dist([xx1,yy1],[pad.GetPosition().x*1e-6,pad.GetPosition().y*1e-6])<.000003
   assert (pad.GetSize().x,pad.GetSize().y)==(300000,450000)
   assert pad.GetNetname()==oldp['net'][1]==net(load(B/f'check/{tag}{i}.net'))[r,num]
   assert not list(c.GetConnectedTracks(pad))and not list(c.GetConnectedPads(pad))
   assert pad.GetLayerSet().Contains(pcb.B_Cu if sgn<0 else pcb.F_Cu)
   checks.append(dict(board=i,reference=r,fp=x['uuid'],pad=pad.m_Uuid.AsString(),old_pin=oldp['number'],new_pin=num,net_unchanged=pad.GetNetname(),at_mm=[xx1,yy1],dimensions_mm=[.30,.45],angle=fp.GetOrientationDegrees(),side=x['layer'],mask_paste=oldp['layers'],external_touch=0,pad_gap_mm=.2,metal='P pad UUID/Net invariant. No return proof.'))
 pre0=obj(f'ce7/check/post{i}drc.json');post=read(f'check/{tag}{i}drc.json')
 assert pre0['ignored_checks']==post['ignored_checks'] and post['kicad_version']=='10.0.8'
 assert not Counter(map(key,post['violations']))-Counter(map(key,pre0['violations']))
 assert len(post['unconnected_items'])==len(pre0['unconnected_items'])
 newp=Counter(map(key,post['schematic_parity']));oldp=Counter(map(key,pre0['schematic_parity']))
 assert not newp-oldp
 removed=[t[2][0] for t in (oldp-newp).elements()]
 # P conflicts are indexed by pre-change physical pad UUID.
 assert set(removed)=={z['uuid']for o in spec['objects'] if o['board']==i for z in o['before']if o['ref']+'.'+z['number']in obj('ce7/net_delta.json')[str(i)]}
 assert len(removed)==[22,18,0][i-1]
 assert len(read(f'check/{tag}{i}erc.json')['sheets'][0]['violations'])==[11,11,3][i-1]
 print(tag,i,'net conflict removed',len(removed),'unchanged opens',len(post['unconnected_items']),flush=True)
 return checks
def report():
 p=temp/'trial2';tab('trial2.csv',sum([verify_board(i,p,'split')for i in (1,2)],[]))
def adopt():
 scope8()
 assert len(rows('ce8/trial2.csv'))==42
 p=temp/'trial2';spec=read('allowlist.json')
 for i in [1,2]:
  gate(i,spec,board(i).read_bytes().decode(),(p/rel(board(i))).read_bytes().decode())
 todo=[libfile,target,*[board(i,'kicad_sch')for i in (1,2,3)],board(1),board(2)]
 assert all((not q.exists())if q==target else(q.read_bytes()==old(rel(q)))for q in todo)
 assert all(len(read('reject'+suffix+'.json'))==3 for suffix in ['', '2'])
 assert not target.exists()
 for q in todo:out(rel(q),(p/rel(q)).read_bytes(),'xb'if q==target else'wb')
 put('adoption.json',dict(when=now(),adopted={rel(q):info(q.read_bytes())for q in todo},allowlist=sha((B/'allowlist.json').read_bytes()),contacts=0))
if __name__=='__main__':
 if sys.argv[1]=='trial':revise();report()
 if sys.argv[1]=='check':report()
 if sys.argv[1]=='adopt':adopt()

