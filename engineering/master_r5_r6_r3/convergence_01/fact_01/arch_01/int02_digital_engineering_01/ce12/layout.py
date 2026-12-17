"""NO ROUTING. Two footprint substitutions and two coaxial NPTH on isolated copies only."""
from isolate import *
import pcbnew
L=I/'k12'; R=P('ecad/footprints/HALO_R6R3_REAL.pretty');X='LGA7_DMM4026_B_I2S_IPC'
def mk():
 q=['(fp_rect (start -2 -1.5)(end 2 1.5)(stroke(width 0.05)(type default))(fill none)(layer "F.Fab"))','(fp_circle(center -1 0)(end -0.875 0)(stroke(width 0.04)(type default))(fill none)(layer "F.Fab"))']
 for n,x,y in [(1,1.58,-1.075),(2,.93,-1.075),(3,.28,-1.075),(5,.28,1.075),(6,.93,1.075),(7,1.58,1.075)]:
  q.append(f'(pad "{n}" smd rect (at {x} {y})(size 0.4 0.6)(layers "F.Cu" "F.Mask" "F.Paste")(solder_mask_margin 0.025))')
 # insulated opening with reduced wettable annulus; no claim of stencil coverage
 q.append('(pad "4" smd custom (at -1 0.7425)(size 0.165 0.165)(layers "F.Cu" "F.Mask")(solder_mask_margin 0.025)(options(clearance outline)(anchor circle))(primitives(gr_circle(center 0 -0.7425)(end 0.7425 -0.7425)(width 0.165)(fill no))))')
 return q
def hole(q):
 return re.sub(r'0\.90?', '0.60',q.replace('0P90','0P60').replace('(end 0.45 0)','(end 0.30 0)'))
def maps(s):
 return [dict(uuid=v(t,'uuid'),pin=t[1],net=one(t,'net')[2] if many(t,'net') else '',at=one(t,'at')[1:],size=one(t,'size')[1:],drill=v(t,'drill')) for t in many(parse(s),'pad')]
def qualify():
 prior=get(J/'parent.json');alln=rows('ce11/F_nets.csv');assert len(alln)==234
 out=[]
 for q in alln:
  i=int(q['board']);net=q['net'];f=prior[str(i)]['footprints']
  pts=['%s.%s@%s'%(z['ref'],p['pin'],p['uuid']) for z in f.values() for p in z['pads'] if p['expected']==net or p['net']==net]
  assert q['route_authorized']=='NO'
  out.append(dict(board=i,net=net,grade=q['grade'],parent_points=' '.join(pts),prior=q['open_reason'],erc=q['erc'],source_load=q['endpoints'],base_ledger='parent.json',trial_eligible='NO',route_authorized='NO',block=('no qualified FPC return, shared tri-state, mic seal and timing' if net.startswith('I2S') else 'no verified layer reference/return path or same-revision safety closure; '+q['recovery']),new_copper=0))
 tab(J/'C_gate.csv',out)
def lock(i):
 s=read(E0/bd(i));f=fptexts(s);k=f'MK{i}';h=f'H_{k}_ACOUSTIC'
 m=parse(f[k]);o=parse(f[h]);x,y=map(float,one(o,'at')[1:3])
 n=netlist(f'ce11/raw/F{i}S.net');ns={q[2]:q[1] for q in many(parse(s),'net')}
 assign={str(p):n[k,str(p)][0] for p in range(1,8)}
 assert list(assign.values())==['3V3' if i==1 else 'GND','GND','3V3','GND','I2S_LRCLK','I2S_BCLK','I2S_DIN']
 a=[f'(footprint "{m[1]}" (layer "F.Cu") (uuid "{v(m,"uuid")}") (at {x+1} {y})','(descr "J12 ISO PUI reduced seal annulus ID1.32 OD1.65. NOT FOR FAB")',*blocks(f[k],'property'),'(attr smd)']
 for j,r in enumerate(mk()):
  p=parse(r)
  if p[0]=='pad':
   net=assign[p[1]];r=r[:-1]+f'(net {ns[net]} "{net}")(uuid "{uid(k+"land"+p[1])}"))'
  else:r=r[:-1]+f'(uuid "{uid(k+"fab"+str(j))}"))'
  a.append(r)
 d={h:hole(f[h]),k:'\n'.join(a)+'\n)'}
 allow=[dict(board=i,ref=r,uuid=v(parse(f[r]),'uuid'),parent=sha(s),old_hash=sha(f[r]),new_hash=sha(t),before=maps(f[r]),after=maps(t),translation_mm=[.25 if r==k else 0,0],permission='PUI7 land replacement only' if r==k else 'coaxial NPTH drill and legend only 0.9 to 0.6') for r,t in d.items()]
 return allow,d
def verify(s,allow,d):
 f=fptexts(s)
 for a in allow:
  r=a['ref'];assert sha(s)==a['parent'] and v(parse(f[r]),'uuid')==a['uuid'] and sha(f[r])==a['old_hash'] and sha(d[r])==a['new_hash'] and maps(d[r])==a['after']
def study():
 qualify();payload=[lock(i) for i in [1,2]];dump(J/'C_lock.json',[q for a,d in payload for q in a])
 for p in (E0/'ecad').rglob('*'):
  if p.is_file() and p.suffix not in ['.kicad_pcb','.kicad_prl'] and p.name!=X+'.kicad_mod' and '0P90MM.kicad_mod' not in p.name:cp(p,L/p.relative_to(E0))
 put(L/R/(X+'.kicad_mod'),f'(footprint "{X}" (version 20241229) (generator "J12") (layer "F.Cu") (descr "J12 ONLY revised annulus, no paste release") (attr smd)\n'+'\n'.join(mk())+'\n)\n')
 put(L/R/'NPTH_ACOUSTIC_0P60MM.kicad_mod',hole(read(E0/R/'NPTH_ACOUSTIC_0P90MM.kicad_mod')))
 checks=[]
 for i in range(1,4):
  s=read(E0/bd(i));b=get(J/'parent.json')[str(i)];assert sha(s)==b['board'];new=s
  if i!=3:
   allow=[q for q in get(J/'C_lock.json') if q['board']==i];d=payload[i-1][1];f=fptexts(s);verify(s,allow,d)
   for fault in ['uuid','sha','short']:
    a=[dict(t) for t in allow];e=dict(d)
    if fault=='uuid':a[0]['uuid']=uid('stale')
    if fault=='sha':a[0]['parent']=sha('stale')
    if fault=='short':e[f'MK{i}']=e[f'MK{i}'].replace('"I2S_DIN"','"GND"')
    try:verify(s,a,e)
    except AssertionError:checks.append(dict(board=i,fault=fault,blocked=True))
    else:raise ValueError('gate')
   for r,t in d.items():assert new.count(f[r])==1;new=new.replace(f[r],t,1)
   reverse=new
   for r,t in d.items():reverse=reverse.replace(t,f[r],1)
   assert reverse==s
  assert copper(new)==copper(s)
  put(L/bd(i),new);reopen=pcbnew.LoadBoard(str(L/bd(i)));assert len(reopen.GetTracks())==len(b['copper']) and len(reopen.Zones())==0
  if i<3:
   m,=[t for t in reopen.GetFootprints() if t.GetReference()==f'MK{i}'];pn={p.GetNumber():p.GetNetname() for p in m.Pads()}
   assert pn=={q['pin']:q['net'] for q in allow[1]['after']}
  erc=ktest(f'K{i}S',L/bd(i,'kicad_sch'));r=ktest(f'K{i}P',L/bd(i),True)
  print(i,len(erc),len(r['unconnected_items']),len(r['schematic_parity']),Counter(t['type'] for t in r['violations']))
  print([q['description'] for q in r['violations'] if q['type'] not in ('silk_overlap','silk_over_copper')][:6])
  checks.append(dict(board=i,changed=list(d) if i<3 else [],pcb=sha(new),segments=len(copper(s)),copper_digest=sha(str(copper(new))),protected_identical=True))
 dump(J/'C_verify.json',checks)
if __name__=='__main__':study()
