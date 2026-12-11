"""Read detached blob in ephemeral authorized directory via pcbnew. Do not modify the board."""
import pcbnew as k,sys,json,math,hashlib,pathlib
path=pathlib.Path(sys.argv[1]);b=k.LoadBoard(str(path))
def mm(i):return round(i/1e6,6)
def box(a):return [mm(x) for x in (a.GetX(),a.GetY(),a.GetRight(),a.GetBottom())]
def bbox(gg):
 return [min(x[j] for x in gg) if j<2 else max(x[j] for x in gg) for j in range(4)]
def gap(p,q):
 return round(math.hypot(max(0,p[0]-q[2],q[0]-p[2]),max(0,p[1]-q[3],q[1]-p[3])),6)
ds=b.GetDesignSettings()
res=dict(native=k.GetBuildVersion(),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),layers=b.GetCopperLayerCount(),thickness=mm(ds.GetBoardThickness()),via_drill_dia=[mm(ds.m_MinThroughDrill),mm(ds.m_ViasMinSize)],refs=len(b.GetFootprints()),objects={})
o=res['objects']
for f in b.GetFootprints():
 n=f.GetReference()
 if n not in ('J_FPC_R1','J_FPC_R2','TH_SKIN_R'):continue
 a=dict(value=f.GetValue(),side=b.GetLayerName(f.GetLayer()),center=[mm(f.GetX()),mm(f.GetY())],rot=f.GetOrientationDegrees(),pads=[box(p.GetBoundingBox()) for p in f.Pads()])
 for layer in ['B.CrtYd','B.Fab']:
  shapes=[g for g in f.GraphicalItems() if g.GetLayer()==(k.B_CrtYd if layer=='B.CrtYd' else k.B_Fab)]
  if shapes:
   a[layer]=bbox([box(g.GetBoundingBox()) for g in shapes])
   a[layer+'_centerlines']=bbox([[mm(min(g.GetStart().x,g.GetEnd().x)),mm(min(g.GetStart().y,g.GetEnd().y)),mm(max(g.GetStart().x,g.GetEnd().x)),mm(max(g.GetStart().y,g.GetEnd().y))] for g in shapes])
 o[n]=a
t=o['TH_SKIN_R'];res['pair_gap_mm']={}
for n in ['J_FPC_R1','J_FPC_R2']:
 a=o[n]
 res['pair_gap_mm'][n]=dict(stroked_crtyard=gap(a['B.CrtYd'],t['B.CrtYd']),centerline=gap(a['B.CrtYd_centerlines'],t['B.CrtYd_centerlines']),copper_bbox=min(gap(x,y) for x in a['pads'] for y in t['pads']))
print(json.dumps(res['pair_gap_mm']),res['via_drill_dia'],res['thickness'])
pathlib.Path('KICAD_WITNESS.json').write_text(json.dumps(res,indent=2)+'\n')
