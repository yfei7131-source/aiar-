from base9 import *
import pcbnew as pcb
def trial():
 a=[];b=[]
 for i in [1,2]:
  r='MK'+str(i);name='DMM_09_'+r+'_ECN_ONLY'
  n=net(load(board(i,'net')))
  ac=next(v for v in rows('ce8/families.csv')if v['ref']==r)
  fm=pbparts(board(i).read_text())[r]
  assert sha(fm.encode())==ac['pre_sha256']
  p=(D/'ce8/iso/Preview.pretty/DMM4026_T05_HOLD.kicad_mod').read_text().replace('DMM4026_T05_HOLD',name).replace('TOP land only. Optical center is not original aperture.',r+' pin1 '+n[r,'1']+'. NPTH -1 nominal. Trial mask only.')
  p=p.replace('(layers "F.Cu" "F.Mask" "F.Paste")(options','(layers "F.Cu" "F.Mask")(solder_mask_margin 0.025)(options').replace('"F.Paste"))','"F.Paste")(solder_mask_margin 0.025))')
  # 8 tangential 0.34 x 0.18 paste windows. Unapproved process. Margin to annulus checked separately.
  p=p.strip()[:-1]+'(pad "" np_thru_hole circle (at -1 0)(size 0.7 0.7)(drill 0.7)(layers "*.Cu" "*.Mask"))\n(fp_circle (center 1.58 -1.60)(end 1.68 -1.60)(stroke(width 0.04)(type default))(fill solid)(layer "F.Fab"))\n'
  for j in range(8):
   u=j*math.pi/4;x=-1+.67*math.cos(u);y=.67*math.sin(u)
   p+=f'(pad "" smd roundrect (at {x:.6f} {y:.6f} {-45*j})(size 0.18 0.34)(layers "F.Paste")(roundrect_rratio 0.15))\n'
  emit('iso/Mic.pretty/'+name+'.kicad_mod',p+')\n')
  fp=pcb.FootprintLoad(str(B/'iso/Mic.pretty'),name)
  pads=list(fp.Pads());assert len(pads)==16
  ring=next(p for p in pads if p.GetNumber()=='4')
  hole=next(p for p in pads if p.GetDrillSize().x>0)
  assert hole.GetDrillSize().x==700000 and hole.GetPosition().x==-1000000 and hole.GetPosition().y==0
  assert ring.GetLocalSolderMaskMargin()==25000
  for d in range(0,360,5):
   for radius in [0,.35,.50,.54,.67,.81,.85]:
    pt=pcb.VECTOR2I(round((-1+radius*math.cos(math.radians(d)))*1e6),round(radius*math.sin(math.radians(d))*1e6))
    assert ring.HitTest(pt)==(.525<radius<.825)
  for j in range(1,8):
   q=next(p for p in pads if p.GetNumber()==str(j));x,y=q.GetPosition().x/1e6,q.GetPosition().y/1e6
   oldp=[v(t,'net') if v(t,'net') else '' for t in many(parse(fm),'pad')if t[1]==str(j)]
   b.append(dict(ref=r,pin=j,sch=n[r,str(j)],local_xy=[x,y],axis='top x right y down; pin4 anchor, circle center -1,0',old_board_netID=oldp,contacts=ac['copper_contacts'],segment=ac['segments'],status='ECN ONLY no board application'))
  for case,x,holeD,move,dx in [('parent',-.75,.90,0,0),('new',-1,.70,0,0),('mirrored',1,.70,0,0),('limits',-1,.70,.05,.15*2**.5),('tight_supplier',-1,.70,.05,.06)]:
   tol=.025 if move else 0;et=.015 if move else 0;off=abs(x+1)
   copper=.525-holeD/2-off-move-tol-et;mask=copper-.025-move
   aperture=holeD/2-tol-off-.15-move*2-dx
   a.append(dict(ref=r,case=case,hole_x=x,holeD=holeD,ap_max_D=.30,drill_radius_tol=tol,etch=et,drill_reg=move,placement=move,port_radial=dx,mask_reg=move,copper=copper,mask=mask,acoustic=aperture,mask_web=.65-.40-.05-2*et,paste_inner=.67-.09-.525-move-et,paste_outer=.825-math.hypot(.67+.09,.17)-move-et,port_screen='REJECT'if min(aperture,copper,mask)<=0 else 'GEOMETRY_ONLY',release='NO'))
 tab('port.csv',a);tab('lands.csv',b)
 print(pcb.GetBuildVersion(),len(b),[round(z['acoustic'],4)for z in a[:5]])
if __name__=='__main__':trial()
