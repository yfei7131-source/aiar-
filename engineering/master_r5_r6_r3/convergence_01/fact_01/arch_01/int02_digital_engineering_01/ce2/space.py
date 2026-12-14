"""Necessary packing tests. Fixed centers and board face. No copper generation."""
from fitcheck import *
def sweep(w,h,W,H,obstacles,rad=.0):
 # Open forbidden rectangles in center space. If a feasible point exists it can slide
 # in -X to domain edge or an obstacle boundary; similarly -Y at that X.
 low=w/2;high=W-low;loy=h/2;hiy=H-loy;blocked=[]
 for (x,y,X,Y),cl in obstacles:
  d=cl+rad
  blocked.append((x-low-d,y-loy-d,X+low+d,Y+loy+d))
 for x in sorted({low,high}|{x2 for x1,y1,x2,y2 in blocked if low<=x2<=high}):
  y=loy
  for a,b in sorted((y1,y2)for x1,y1,x2,y2 in blocked if x1+1e-8<x<x2-1e-8):
   if a>=y-1e-8:break
   y=max(y,b)
  if y<=hiy+1e-8:return [x,y]
 return None
def calc():
 check();outp=[];checks=[];boardmeta={}
 for i in [1,2]:
  b=load(board(i));f=mapf(b)
  W,H=doc('ARCH')['mechanical']['stage_mm']['PCB'+str(i)]['XY_sample_span_mm']
  for side in ['F.Cu','B.Cu']:
   boxes=[(rect(q),stroke(q)/2)for q in f.values() if rect(q) and v(q,'layer')==side]
   # Euclidean separation >= d implies non-overlap after adding d/sqrt(2) to the axis-aligned forbidden box.
   # Also evaluate exact rectangular courtyard-only non-overlap, ignoring stroke, cutouts and routing.
   for w,h in [(2.56,2.10),(2.10,2.56),(2.1,2.1),(.52,.88),(.88,.52)]:
    obs=[(r,0)for r,s in boxes]
    optimistic=sweep(w,h,W,H,obs)
    relaxed=sweep(w,h,W,H,[(r,(s+.02+.05)/math.sqrt(2))for r,s in boxes])
    conservative=sweep(w,h,W,H,[(r,s+.02+.05)for r,s in boxes])
    outp.append(dict(board=i,layer=side,count=len(boxes),width=w,height=h,ignore_stroke_and_gap=optimistic,necessary_gap_test=relaxed,rectangular_margin_trial=conservative))
  for r,g in f.items():
   uid=f'PCB{i}:'+r
   if uid not in obj('DFM.json')['measurements']:continue
   base=load(next((D/'ecad').rglob(g[1].split(':')[-1]+'.kicad_mod')))
   def pads(q):return sorted((a[1],a[3],pos(a,'at')[:2],pos(a,'size'),sorted(one(a,'layers')))for a in many(q,'pad'))
   assert pads(base)==pads(g)
   metal=[z for z in many(g,'pad') if z[1]];win=[z for z in many(g,'pad')if not z[1]]
   def area(p):return math.prod(pos(p,'size'))
   ep=[z for z in metal if 'F.Paste' not in one(z,'layers')]
   qr=min(gap(pad(g,p),pad(g,q))for p,q in itertools.combinations(metal,2) if v(p,'net')!=v(q,'net') or not v(p,'net'))
   ar=lambda t:min(area(p)/(2*t*sum(pos(p,'size')))for p in metal+win if 'F.Paste' in one(p,'layers'))
   checks.append(dict(uid=uid,EP_pads=[t[1]for t in ep],windows=len(win),paste_fraction_rect=sum(map(area,win))/sum(map(area,ep)),copper_gap=qr,web_at_50um=qr-.10,web_at_70um=qr-.14,area_ratio100=ar(.10),area_ratio125=ar(.125),approval='HOLD'))
 assert len(checks)==10
 table('ce2/apertures.csv',checks)
 old=obj('DFM.json')
 dt=obj('ce2/native.json')['statistics']
 record('DFM.json',dict(stack={k:[v['layers'],v['thickness'],v['stackup_explicit']] for k,v in dt.items()},fixed_position_trials=outp,rule='Full rectangular board span, ignore obstacles without a single courtyard rectangle. One extra part at a time. Null at necessary_gap_test excludes axis-aligned sites even in that relaxation. Coordinates are not placements. No simultaneous packing, via/escape, board cutout, keepout, height or reflow credit. 2.56 x 2.10 copies comparator library envelope; 2.1 square maximum body sensitivity only.',u1=old['drawings']['S3_edge_test'],width_mm=.18,ordinary_through='0.20 drill / 0.40 land proposal implies 0.10 radial before drill wander. No HDI or POFV. Exposed pad vias unassigned. No return evidence. PCB3 4 vs inherited 6 requires physical stack approval.',apertures='apertures.csv compares actual pads to library, nominal rectangle areas only. Original 50um mask expansion and 50um web rule. U1 peripheral land currently narrower than full reference. No release.',general='Same 0.05 stroked courtyard screen. FPC seat moves require new matching flex drawings before any connection.',G26_C=41,actual_skin_C=U,measured_mass_g=U,od_reference_mass_g=39.1037,source='ARCH/comparison_matrix. Legacy mass model only, not necessarily additive with optical reserve.',A0_no_display=True,conditional_mass_if_optics_additive_g=[45.1037,47.1037],mass_budget_for_nonoptical_if_8g_g=dict(hard=42,goal_strict=32),thermal=dict(charger_total_linear_mW=obj('ce2/slots.json')['total_5V3V_linear_mW'],max_K_per_W_single_lump_if_35C_and_only_chargers=6000/obj('ce2/slots.json')['total_5V3V_linear_mW'],limit='Illustrative effective path, four linear regulators concurrently at worst CC screen, other losses and coupling excluded; ambient, load and assembly unmeasured. G26 remains open.')))
 print([(r['board'],r['layer'],r['width'],r['height'],r['necessary_gap_test'])for r in outp if r['width']>=2])
if __name__=='__main__':calc()
