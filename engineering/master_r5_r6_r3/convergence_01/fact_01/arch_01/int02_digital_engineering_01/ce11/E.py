"""Only ISO PUI studies. Hard stop on M4 board conflicts."""
from space import *
import pcbnew
lib=I/'Study.pretty'
def pad(n,x,y,w,h):return f'(pad "{n}" smd rect (at {x} {y})(size {w} {h})(layers "F.Cu" "F.Mask" "F.Paste")(solder_mask_margin 0.025))'
def shape(w,h,xc,yc,r):
 return [f'(fp_rect (start {-w/2} {-h/2})(end {w/2} {h/2})(stroke(width 0.05)(type default))(fill none)(layer "F.Fab"))',f'(fp_circle (center {xc} {yc})(end {xc+r} {yc})(stroke(width 0.04)(type default))(fill none)(layer "F.Fab"))']
m4=shape(2.65,3.5,0,-.769,.25)+[pad(j+1,x,y,.5 if x==0 else .622,1.032) for j,(x,y) in enumerate([(.884,-1.104),(0,-1.104),(-.884,-1.104),(-.884,1.104),(0,1.104),(.884,1.104)])]
m0=shape(4,3,-1,0,.125)+[pad(n,x,y,.4,.6) for n,x,y in [(1,1.58,-1.075),(2,.93,-1.075),(3,.28,-1.075),(5,.28,1.075),(6,.93,1.075),(7,1.58,1.075)]]
m0+=['(pad "4" smd custom (at -1 0.675)(size 0.30 0.30)(layers "F.Cu" "F.Mask")(solder_mask_margin 0.025)(options(clearance outline)(anchor circle))(primitives(gr_circle(center 0 -0.675)(end 0.675 -0.675)(width 0.30)(fill no))))']
def study():
 allow=[];trial={};deny=[]
 for i in (1,2):
  f,rects,cands,hits=plan(i);assert hits and not cands
  deny.append(dict(board=i,location='28.5 2.1' if i==1 else '24.5 2.0',B_Cu_exclusions=hits,passives_only_solutions=len(cands),decision='STOP M4 board change; ECN only. No passive shift can clear these tested anchors.'))
  s=read(bd(i));assert sha(s)==get(J/'D_invariance.json')[i-1]['pcbs_sha256']
  k=f'MK{i}';old=fptexts(s)[k];fo=parse(old);p0=v(fo,'uuid')
  x,y=map(float,one(fo,'at')[1:3]);x=round(x+.25,4)
  assert (x-1,y)==tuple(map(float,one(f[f'H_MK{i}_ACOUSTIC'],'at')[1:3]))
  ns={q[2]:q[1] for q in many(parse(s),'net')};n=netlist(J/f'raw/F{i}S.net')
  assign={j:n[k,str(j)][0] for j in range(1,8)}
  assert [assign[j] for j in range(3,8)]==['3V3','GND','I2S_LRCLK','I2S_BCLK','I2S_DIN']
  lines=[f'(footprint "Study:PUI_LAND" (layer "F.Cu") (uuid "{p0}") (at {x} {y})',*blocks(old,'property'),'(attr smd)']
  for j,o in enumerate(m0):
   a=parse(o)
   if a[0]=='pad':
    pn=int(a[1]);net=assign[pn]
    o=o[:-1]+f'(net {ns[net]} "{net}")(uuid "{uid(k+"pad"+str(pn))}"))'
   else:o=o[:-1]+f'(uuid "{uid(k+"fab"+str(j))}"))'
   lines.append(o)
  replacement='\n'.join(lines)+'\n)'
  def listing(t):return [dict(uuid=v(a,'uuid'),pin=a[1],net=one(a,'net')[2],at=one(a,'at')[1:],size=one(a,'size')[1:]) for a in many(parse(t),'pad')]
  allow.append(dict(board=i,source=sha(s),ref=k,uuid=p0,old_hash=sha(old),before=listing(old),after=listing(replacement),translation_mm=[.25,0],permitted='Only MK footprint and 7 pads incl ground annulus. 1/2 unchanged nets. Fixed separate 0.90 NPTH. No stencil release.',replacement_sha256=sha(replacement)))
  trial[i]=s,k,old,p0,replacement,assign
 dump(J/'E_allow.json',allow);dump(J/'E_exclusions.json',deny)
 for tag,pads in [('PUI_LAND',m0),('M4_PDM',m4)]:
  put(lib/(tag+'.kicad_mod'),f'(footprint "{tag}" (version 20241229) (generator "J11") (layer "F.Cu") (descr "ISOLATED CLEARANCE STUDY ONLY, NO FAB") (attr smd)\n'+'\n'.join(pads)+'\n)\n')
  native=pcbnew.FootprintLoad(str(lib.absolute()),tag);assert native and len(list(native.Pads()))==len(pads)-2
 assert sum(r['mode'] in ['mirror','blocked'] and r['path_collisions']!='{}' for r in rows(J/'E_section.csv'))==4
 for i,(s,k,old,p0,replacement,assign) in trial.items():
  w=get(J/'E_allow.json')[i-1]
  assert sha(old)==w['old_hash'] and sha(s)==w['source'] and p0==w['uuid'] and sha(replacement)==w['replacement_sha256']
  assert s.count(old)==1;new=s.replace(old,replacement,1)
  assert copper(s)==copper(new) and new.replace(replacement,old,1)==s
  dst=I/f'PUI{i}'/bd(i).name
  put(dst,new)
  q=pcbnew.LoadBoard(str(dst));mic,=[t for t in q.GetFootprints() if t.GetReference()==k]
  assert {int(p.GetNumber()):p.GetNetname() for p in mic.Pads()}==assign
  for ext in ('kicad_sch','kicad_dru','kicad_pro'):cp(bd(i,ext),dst.with_suffix('.'+ext))
  for tbl in ('sym-lib-table','fp-lib-table'):
   tx=read(E/tbl).replace('}/../','}/../../../ecad/')
   if tbl=='fp-lib-table':tx=tx.rstrip()[:-1]+' (lib (name "Study")(type "KiCad")(uri "$'+'{KIPRJMOD}/../Study.pretty")(options "")(descr "ISO only"))\n)\n'
   put(dst.parent/tbl,tx)
  b=ktest(f'E{i}',dst,True);print(i,len(b['schematic_parity']),len(b['unconnected_items']),Counter(x['type'] for x in b['violations']))
  print([x['description'] for x in b['violations'] if x['type'] not in ('silk_overlap','silk_over_copper','lib_footprint_mismatch')][:6])
if __name__=='__main__':study()
