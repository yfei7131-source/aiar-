# FreeCAD OCC, geometry-only counterexample, no on-board entities or routes created.
import FreeCAD as App, Part, json, pathlib, math
def read(n):return json.loads(pathlib.Path(n).read_bytes())
k=read('KICAD_WITNESS.json')
o=k['objects']
def solid(box,z,h):return Part.makeBox(box[2]-box[0],box[3]-box[1],h,App.Vector(box[0],box[1],z))
def dist(a,b):return round(a.distToShape(b)[0],6)
def center(b):return ((b[0]+b[2])/2,(b[1]+b[3])/2)
def body(x,y,w,d,h):return solid([x-w/2,y-d/2,x+w/2,y+d/2],0,h)
therm=o['TH_SKIN_R'];tx,ty=therm['center'];pairs={}
for n in ['J_FPC_R1','J_FPC_R2']:
 j=o[n]
 a=solid(j['B.Fab_centerlines'],0,.90)
 pairs[n]=dict(courtyard_mm=dist(solid(j['B.CrtYd'],0,.90),solid(therm['B.CrtYd'],0,.55)),fab_centerline_mm=dist(a,solid(therm['B.Fab_centerlines'],0,.55)),max_NTC_against_nominal_connector_mm=dist(a,body(tx,ty,.55,1.05,.55)))
assert all(x['courtyard_mm']==.04 and x['max_NTC_against_nominal_connector_mm']==.225 for x in pairs.values())
# Through-board disc envelope vs historical rectangular courtyards on BOTH layers.
rows=read('OD_PCB1_LOCAL.json')
solids={r['ref']:solid(r['box'],.8 if r['layer']=='F.Cu' else -.1,.1) for r in rows}
witness=[]
for n in ('U_CMP_R','U_SRV_R','U41_OPA2333'):
 item=next(r for r in rows if r['ref']==n)
 assert item['rot']==90 and item['layer']=='B.Cu'
 x,y=center(item['box'])
 for sign in [-1,1]:
  # The 90-degree DSG end escape lies on X. Test first point outside own courtyard plus 0.05 guard.
  u=(item['box'][0] if sign<0 else item['box'][2])+sign*(.25+.05)
  cyl=Part.makeCylinder(.25,1.0,App.Vector(u,y,-.1))
  hits=[]
  for r in rows:
   b=r['box']
   if u<b[0]-.31 or u>b[2]+.31 or y<b[1]-.31 or y>b[3]+.31:continue
   d=dist(cyl,solids[r['ref']])
   if d<.05:hits.append(dict(ref=r['ref'],side=r['layer'],distance_mm=d))
  witness.append(dict(reference=n,end_sign=sign,trial_xy_mm=[round(u,3),round(y,3)],blocked_by_projected_courtyards=hits))
res=dict(version=App.Version()[:3],OCC=Part.OCC_VERSION,pairs=pairs,trial=witness,meaning='Conservative two-face courtyard exclusion, first axial station only. Neither proof of routability nor exhaustive impossibility. Nominal connector Fab body; max NTC is not a joint tolerance stack.')
pathlib.Path('OCC_WITNESS.json').write_text(json.dumps(res,indent=2)+'\n')
print(pairs,[(x['reference'],len(x['blocked_by_projected_courtyards'])) for x in witness])
