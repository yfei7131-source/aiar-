"""Cross-sections only. No land patterns or placement. Keep board and existing assembly entirely read-only."""
from cad7 import *
d=App.newDocument('CR07')
a=[]
V=App.Vector
for uid in ('PCB1','PCB2','PCB3','REF_Thermal_APG_Spreader_R','REF_Thermal_APG_Spreader_L','REF_A0_Temple_R_Outer_Body','REF_A0_Temple_L_Outer_Body','PCB1:ANT1'):
 t=d.addObject('Part::Feature','Ref');t.Label=uid;t.Shape=s[uid]
def intersect(q,o):
 return [round(q.distToShape(o)[0],7),round(q.common(o).Volume,7)]
for r in rows('ce7/caps.csv'):
 i=int(r['board']);hand='R'if i==1 else'L';sg=1 if i==1 else -1
 t=ast.literal_eval(r['pin_xy']);Y=-17-t[0];Z=sg*(t[1]-(3.9 if i==1 else 3.7));X=69.35 if i==1 else -69.2
 # Test at target cross-section. Only compare height to shell/film, not a placement.
 h=float(r['height_mm']);L,W=(2.6,1.65)if r['id']=='C101'else(1.45,.85)
 apg=s['REF_Thermal_APG_Spreader_'+hand];wall=s['REF_A0_Temple_'+hand+'_Outer_Body']
 f=d.addObject('Part::Box','Gauge'+r['id']);f.Label='Section only '+r['id'];f.Length=h;f.Width=L;f.Height=W
 f.Placement=App.Placement(V(X-(h if i==2 else 0),Y-L/2,Z-W/2),App.Rotation())
 f.addProperty('App::PropertyString','Purpose');f.Purpose='Vertical limit at target pad only, NOT PLACEMENT'
 d.recompute()
 q=f.Shape
 assert q.isValid() and abs(q.Volume-h*L*W)<1e-5
 a.append(dict(id=r['id'],xyz=[X,Y,Z],height=h,volume=q.Volume,APG_mm_mm3=intersect(q,apg),shell_mm_mm3=intersect(q,wall),APG_plus_0p15_mm_mm3=intersect(q.translated(V(sg*.15,0,0)),apg),shell_plus_0p15_mm_mm3=intersect(q.translated(V(sg*.15,0,0)),wall),status='SECTION_ONLY'))
d.recompute();d.saveAs(str(B/'Sections.FCStd'))
App.closeDocument(d.Name)
z=App.openDocument(str(B/'Sections.FCStd'))
assert len(z.Objects)==19 and all(q.Shape.isValid() for q in z.Objects)
tab('sections.csv',a)
result={'boardVolume_mm3':[s['PCB'+str(i)].Volume for i in (1,2,3)],'ANT_vs_wall':intersect(s['PCB1:ANT1'],s['REF_A0_Temple_R_Outer_Body']),'board_to_film':{k:intersect(s[k],s['REF_Thermal_APG_Spreader_'+h])for k,h in [('PCB1','R'),('PCB2','L'),('PCB3','R')]},'sectionVolume_mm3':sum(x['volume']for x in a),'scope':'No footprint changes. X outward normal, Y along arm, Z width. Probe envelope over device pin, NOT placement. Independent of 2D screen.'}
put('assembly.json',result)
print(result)
