"""Pin views are reconstructed from the respective drawings, not copied from a previous routing decision."""
from base8 import *
import pcbnew as pcb
NST='NST3946DXV6T1G';MIC='DMM-4026-B-I2S-R';RB='RB521CM-30T2R'
families={NST:('nst','Rev4 p1, CASE 463A Issue J p13','E_N B_N C_P E_P B_P C_N'),MIC:('mic','2019 PDF 6-7 bottom to board','LR CONFIG VDD GND WS SCK SD'),RB:('rb','Rev006 pp1,4','K A')}
Q=[(-.5,.675),(0,.675),(.5,.675),(.5,-.675),(0,-.675),(-.5,-.675)]
M=[(1.58,-1.075),(.93,-1.075),(.28,-1.075),(-1,0),(.28,1.075),(.93,1.075),(1.58,1.075)]
Dio=[(-.475,0),(.475,0)]
def shadow():
 a=['(footprint "DMM4026_T05_HOLD" (version 20240108) (generator "ZYD") (layer "F.Cu") (descr "TOP land only. Optical center is not original aperture. DO NOT TRANSFER TO PCB.")','(fp_rect (start -2 -1.5) (end 2 1.5) (stroke (width 0.05)(type default))(layer "F.Fab"))','(fp_circle (center -1 0)(end -0.875 0)(stroke(width 0.03)(type default))(fill none)(layer "F.Fab"))']
 for n,(x,y)in enumerate(M,1):
  if n==4:a.append('(pad "4" smd custom (at -1 0.675)(size 0.3 0.3)(layers "F.Cu" "F.Mask" "F.Paste")(options(clearance outline)(anchor circle))(primitives(gr_circle(center 0 -0.675)(end 0.675 -0.675)(width 0.3)(fill no))))')
  else:a.append(f'(pad "{n}" smd rect (at {x} {y})(size 0.40 0.60)(layers "F.Cu" "F.Mask" "F.Paste"))')
 emit('iso/Preview.pretty/DMM4026_T05_HOLD.kicad_mod','\n'.join(a+[')'])+'\n')
 m=pcb.FootprintLoad(str(B/'iso/Preview.pretty'),'DMM4026_T05_HOLD')
 assert m and len(list(m.Pads()))==7
 p=next(p for p in m.Pads()if p.GetNumber()=='4')
 assert not p.HitTest(pcb.VECTOR2I(-1000000,0))
 assert p.HitTest(pcb.VECTOR2I(-1000000,675000)) and p.HitTest(pcb.VECTOR2I(-300000,0))
 return dict(standalone='KiCad 10 footprint import, ring center open, two points in metal',center_mm=[-1,0],diameters=[1.05,1.65])
def inspect(folder):
 scope8();defs=obj('ce7/literature.json');ev={};rs=[];ts=[];prod={q['uid']:q for q in rows('ce7/bom.csv')}
 for key in ('nst','rb','mic','bq25170','lp5907','tps62a01','tps63900','esp','bq25180','audio','tps22919','tlv7031','ref33','bq2970'):
  b=(folder/(key+'.pdf')).read_bytes()
  assert sha(b)==defs[key]['sha256'],key
  ev[key]=dict(**defs[key],bytes=len(b))
 put('manuals.json',ev)
 for i in [1,2,3]:
  p=board(i);x=load(p);fm=mapf(x);native=pcb.LoadBoard(str(p));cn=native.GetConnectivity()
  raw0=pbparts(p.read_text());assert len(raw0)==len(fm)
  ns=net(load(board(i,'net')));s=load(board(i,'kicad_sch'));lib={z[1]:pinsym(z) for z in many(many(s,'lib_symbols')[0],'symbol')};sym={props(z)['Reference']:lib[v(z,'lib_id')]for z in many(s,'symbol')}
  for r,f in fm.items():
   mpn=props(f)['Value']
   if mpn not in families:continue
   pn=families[mpn];code=pn[0];key=f'PCB{i}:'+r;oo=prod[key]
   assert oo['pcb_MPN']==mpn==oo['native_value'] and oo['pcb_uuid']==v(f,'uuid')
   fp=native.FindFootprintByReference(r);sg=-1 if fp.IsFlipped()else 1
   assert fp.m_Uuid.AsString()==v(f,'uuid') and (sg==1)==(v(f,'layer')=='F.Cu')
   pins={t.m_Uuid.AsString():t for t in fp.Pads()};hits=0;starts=[];nc=[]
   for pad in many(f,'pad'):
    pin=pad[1];j=int(pin)-1;name=pn[2].split()[j]
    assert sym[r][pin][0]==name,(key,pin,sym[r][pin])
    n=ns[r,pin];old0=one(pad,'net')[1];id0=v(pad,'uuid');pp=pins[id0];cons=list(cn.GetConnectedTracks(pp));other=list(cn.GetConnectedPads(pp))
    hits+=len(cons)+len(other);starts.extend([z.m_Uuid.AsString() for z in cons])
    assert old0==pp.GetNetname()
    pts={NST:Q,MIC:M,RB:Dio}[mpn];xy=pts[j];target=(xy[0],xy[1]*sg)
    width,height={NST:(.30,.45),MIC:(1.65,1.65) if pin=='4'else(.4,.6),RB:(.45,.55)}[mpn]
    a,b=coords(pad);w,h=pos(pad,'size');da=one(f,'at')
    xy1=world(f,pos(pad,'at'));u=pp.GetPosition();assert math.dist(xy1,[u.x/1e6,u.y/1e6])<.000003
    rs.append(dict(board=i,ref=r,MPN=mpn,OD=oo['OD_ledger_MPN'],view=pn[1],front_or_back=v(f,'layer'),pose=da,fp=v(f,'uuid'),pad=id0,pin=pin,function=name,old_net=old0,sch_net=n,change_net_by_pin=old0!=n,local_before=[a,b,w,h],target_local=[*target,width,height],delta_mm=[round(y,6)for y in [target[0]-a,target[1]-b,width-w,height-h]],target_xy=world(f,target),mask_paste=one(pad,'layers'),attached_tracks=[z.m_Uuid.AsString() for z in cons],joined_pads=[z.m_Uuid.AsString()for z in other],source=code,interpretation='ring bbox on #4, inherited #2 repeated'if mpn==MIC else 'XY after layer flip, before instance angle'))
   reason='island isolated. Match top view, preserve every pad UUID and its net. Correct orientation, land and pin-one indicator.'if mpn==NST else 'K1/A2 already aligned. Outline / IPC variation, no proven functional reversal. Shared library includes four excluded references. No change.'
   if mpn==NST:
    assert hits==0 and oo['OD_ledger_MPN']==mpn
    assert all(ns[r,str((int(t[1])+2)%6+1)]==one(t,'net')[1] for t in many(f,'pad'))
   if mpn==MIC:
    hole=fm['H_'+r+'_ACOUSTIC'];holepad=many(hole,'pad')[0]
    dist=math.dist(coords(hole),world(f,(-1,0)));radius=float(v(holepad,'drill'))/2
    assert abs(dist-.25)<1e-6 and radius==.45
    reason=f'NPTH UUID {v(hole,"uuid")}, offset {dist:.3f}mm, radial margin {0.525-dist-radius:.3f}mm. Existing pad 6 lies inside pad 2. Do not change hole, ring or tracks.'
   ts.append(dict(board=i,ref=r,part=mpn,fp=v(f,'uuid'),pre_sha256=sha(raw0[r].encode()),code=code,copper_contacts=hits,segments=sorted(set(starts)),action='TRIAL_ONLY'if mpn==NST else'HOLD',evidence=reason))
 assert len(ts)==22 and len(rs)==88 and sum(q['change_net_by_pin'] for q in rs)==50
 assert len({(q['board'],q['ref'],q['pin']) for q in rs})==82
 tab('pins.csv',rs);tab('families.csv',ts)
 put('mic_failure.json',dict(**shadow(),original_port_x=-.75,old_NPTH_D=.90,clearance=-.175,nominal_aperture_margin=.45-.25-.125,maximum_aperture_margin=.45-.25-.15,transfer='BLOCKED BOTH'))
 print(Counter(x['code']for x in ts),Counter(x['source']for x in rs if x['change_net_by_pin']))
if __name__=='__main__':inspect(Path(sys.argv[1]))

