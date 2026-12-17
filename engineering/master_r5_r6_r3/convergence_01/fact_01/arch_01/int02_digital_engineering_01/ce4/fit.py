"""FreeCAD. Existing document, internal dimensional trials only. Preserve historical envelope objects."""
from ea import *
from cad_ref import App,Part,bbox
V=App.Vector
file=D/'mechanical/HALO.FCStd'
work=tmp/'Fit04.FCStd'
old=obj('ce3/section.json')
def elbow(hand,R=3,th=.20,width=3.8):
 # Neutral line from lateral brow datum lying at y=1.85 to a trial straight tail. Axis Z.
 s=1 if hand=='R' else -1;cx=(68.20 if hand=='R' else 68.05)-R-.55;cy=1.85-R
 def v(x,y):return V(s*x,y,-width/2)
 def pts(r):return [v(64,cy+r),v(cx,cy+r),v(cx+r/math.sqrt(2),cy+r/math.sqrt(2)),v(cx+r,cy),v(cx+r,-19.5)]
 a=pts(R+th/2);b=pts(R-th/2)
 line=Part.makeLine
 edges=[line(a[0],a[1]),Part.Arc(*a[1:4]).toShape(),line(a[3],a[4]),line(a[4],b[4]),line(b[4],b[3]),Part.Arc(*b[3:0:-1]).toShape(),line(b[1],b[0]),line(b[0],a[0])]
 f=Part.Face(Part.Wire(edges)).extrude(V(0,0,width))
 assert f.isValid() and len(f.Solids)==1 and abs(f.Volume-(cx-64+math.pi*R/2+cy+19.5)*th*width)<1e-6
 return f

def inspect(d):return {o.CandidateUID:o for o in d.Objects if hasattr(o,'CandidateUID')}
def update():
 assert info(file.read_bytes())==old['assembly'] and not work.exists()
 d=App.openDocument(str(file));aa=inspect(d)
 assert len(aa)==108
 d.Label='HALO    /    A0     •     EA04  /  NOT FOR FAB'
 for k,o in aa.items():
  o.CandidateVersion=version
  if k in ['PCB1','PCB2','PCB3']:o.BoardSHA256=sha(board(int(k[-1])).read_bytes())
 p=d.VentDims;p.Depth=.47;p.ExitRadius=.25
 p.addProperty('App::PropertyLength','OffsetZ','Trial');p.OffsetZ=.18
 d.EA03Outlet.setExpression('Placement.Base.z','1.8 mm + VentDims.OffsetZ')
 g=d.addObject('App::DocumentObjectGroup','Fold04');g.Label='EA04    /    alternative sweep gauges    /   not installed'
 for h in ('R','L'):
  o=d.addObject('Part::Feature','EA04Fold'+h);g.addObject(o);o.Label='R3   •   '+h+'   •   inboard 0.55 mm'
  o.Shape=elbow(h)
  for name,val in [('CandidateUID','EA04_FOLD_'+h),('CandidateVersion',version),('Status','Static shape. Alternative to CE02 gauge only. Not signed.')]:
   o.addProperty('App::PropertyString',name,'Trace');setattr(o,name,val)
  o.Visibility=False
 d.recompute();d.saveAs(str(work));App.closeDocument(d.Name)
def prove():
 d=App.openDocument(str(work));d.recompute();aa=inspect(d)
 assert len(aa)==110 and all(o.Shape.isValid()for o in aa.values())
 s={k:o.Shape for k,o in aa.items()};scene={k:s[k] for k in obj('checks/assembly.json')['CAD']}
 assert all(bbox(t)==obj('checks/assembly.json')['CAD'][k]['box'] for k,t in scene.items())
 for i in (1,2,3):assert aa['PCB'+str(i)].BoardSHA256==sha(board(i).read_bytes())
 fpc=s['REF_TAIL_FPC_10P_R'];duct=s['EA03_VENT_TRIAL'];x,y,z=old['exit_xyz']
 assert abs(duct.Volume-(.47*1.50*5.1-.33*1.10*4.70-.14*math.pi*.25**2))<1e-6
 def test(q,t):
  v0=q.common(t).Volume if q.BoundBox.intersect(t.BoundBox)else 0
  return [round(q.distToShape(t)[0],8),round(v0,8)]
 vent=[]
 for dz in (-.10,0,.10,.15):
  f=fpc.copy();f.translate(V(.15,0,dz))
  for name,r,c in [('previous',.45,0),('EA04',.25,.18)]:
   path=Part.makeCylinder(r,2.4,V(65.6,y,z+c),V(1,0,0))
   vent.append(dict(path=name,shift_z=dz,area=math.pi*r*r,projection_gap_and_hit=test(path,f),duct_gap_and_hit=test(duct,f)))
 assert vent[4]['projection_gap_and_hit'][1]>0 and vent[5]['projection_gap_and_hit'][0]>.02
 ant=s['PCB1:ANT1'];wall=s['REF_A0_Temple_R_Outer_Body'];rf=[]
 for dx in [0,-.1,-.2,-.3]:
  q=ant.copy();q.translate(V(dx,0,0));rf.append([dx,test(q,wall),test(q,s['PCB1'])])
 results=[];folds=[]
 for h,sg,pcb,ax in [('R',1,'PCB1',68.2),('L',-1,'PCB2',68.05)]:
  axis=V(sg*ax,-13.4,0);part=s['EA04_FOLD_'+h];folds.append(part)
  for name,g in [('earlier',s['CE02_'+h+'_HINGE']),('inside',part)]:
   for step in (range(-10,11) if name=='inside' else [-10,0,10]):
    for offset in ([-.1,0,.1]if name=='inside' else [0]):
     q=g.copy();q.rotate(axis,V(0,0,1),sg*step/2);q.translate(V(offset*sg,0,0))
     hits={k:round(q.common(t).Volume,7)for k,t in scene.items() if q.BoundBox.intersect(t.BoundBox)}
     results.append(dict(hand=h,test=name,axis=list(axis),angle_deg=sg*step/2,outward_dx=offset,board_gap_and_hit=test(q,s[pcb]),wall_gap_and_hit=test(q,s['REF_A0_Temple_'+h+'_Outer_Body']),brow_gap_and_hit=test(q,s['REF_BROW_FPC_2L']),other_positive_volume={k:v0 for k,v0 in hits.items() if v0>1e-7}))
 trial=[x for x in results if x['test']=='inside']
 stepfile=B/'Clearance.step';sh=Part.makeCompound(folds+[duct]);sh.exportStep(str(stepfile))
 rd=Part.read(str(stepfile));assert rd.isValid() and len(rd.Solids)==3 and abs(sh.Volume-rd.Volume)<1e-5
 outp=dict(assembly=info(work.read_bytes()),shapes=len(s),fixed_boxes=len(scene),guide_nominal=test(duct,fpc),duct_cross_mm2=.33*1.1,within_bore_radial_allowance_mm=.45-.25-.18,projection=vent,antenna_dx_wall_pcb=rf,angles=results,min_board_gap=min(u['board_gap_and_hit'][0] for u in trial),max_board_hit=max(u['board_gap_and_hit'][1]for u in trial),max_brow_gap=max(u['brow_gap_and_hit'][0]for u in trial),other_intersections=sorted(set(k for u in trial for k in u['other_positive_volume'])),step=info(stepfile.read_bytes()),qualification='Rigid axis assumption. No continuity or flex life proof. Bore frozen. Reduced outlet area, registration allowance, mic response and seal unqualified. Earlier solid hits and antenna remain.')
 print([(u['board_gap_and_hit'],u['angle_deg']) for u in results if u['test']=='earlier'],outp['min_board_gap'],outp['max_brow_gap'],outp['other_intersections'],vent[5],flush=True)
 record('CAD.json',outp);App.closeDocument(d.Name)
if __name__=='__main__':update();prove()
