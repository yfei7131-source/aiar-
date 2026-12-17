from base7 import *
import numpy as np
def um(k):return float(k)
def survey():
 areas=[];result=[];mic=[]
 for i,(W,H,n0) in enumerate([(42,7.8,24.9),(30,7.4,11.4),(17,7.4,2.9)],1):
  f=mapf(load(board(i)));u=net(load(board(i,'net')))
  s=load(board(i,'kicad_sch'));refs={props(x)['Reference']:props(x)['Value']for x in many(s,'symbol')}
  boxes=[];pads7={};undef=[]
  for ref,x in f.items():
   a=[]
   for p in many(x,'pad'):
    xy=np.array(world(x,pos(p,'at')));dd=np.array(pos(p,'size'))/2
    if len(pos(p,'at'))==3 and int(pos(p,'at')[2])%180==90:dd=dd[::-1]
    a.extend([xy-dd,xy+dd]);pads7.setdefault((ref,p[1]),[]).append(xy)
   ct=[k for k in x[1:] if type(k)==list and 'CrtYd'in v(k,'layer')]
   if not ct:undef.append(ref)
   for p in ct:
    if p[0]=='fp_circle':
     t=np.array(world(x,pos(p,'center')));rad=math.dist(pos(p,'center'),pos(p,'end'));a.extend([t-rad,t+rad])
    else:a.extend(world(x,pos(p,key))for key in ['start','end'])
   if a:boxes.append((v(x,'layer'),ref,np.min(a,axis=0),np.max(a,axis=0)))
  def fit(side,w,h,step):
   x,y=np.meshgrid(np.arange(step/2,W,step),np.arange(step/2,H,step))
   ok=(x>=w/2)&(x<=W-w/2)&(y>=h/2)&(y<=H-h/2)
   ok&=~((x>n0-w/2)&(x<n0+1.2+w/2)&(y<.45+h/2))
   if i==3:ok&=~((x>4.73-w/2)&(x<13.97+w/2)&(y>2.75-h/2))
   if i==1:ok&=x>=5+w/2
   for layer,r,lo,hi in boxes:
    if layer==side:ok&=~((x>lo[0]-w/2)&(x<hi[0]+w/2)&(y>lo[1]-h/2)&(y<hi[1]+h/2))
   return np.c_[x[ok],y[ok]]
  for side in ['F.Cu','B.Cu']:
   areas.append(dict(board=i,side=side,length_mm=W,width_mm=H,thick_mm=.8,approx_area_mm2=W*H-.54-(9.24*4.65 if i==3 else 0),free05_mm2=len(fit(side,0,0,.05))*.0025,free10_mm2=len(fit(side,0,0,.1))*.01,missing_courtyard=undef,free_rule='body/pad AABB and CrtYd union, P1 first 5mm reserved both faces, P3 slot arcs boxed. Unverified.'))
  if i==3:continue
  mr='MK'+str(i)
  assert any(np.linalg.norm(c-pads7[mr,'6'][0])<1e-6 for c in pads7[mr,'2'])
  mic.append(dict(board=i,ref=mr,p2_xy=[x.tolist()for x in pads7[mr,'2']],p6_xy=pads7[mr,'6'][0].tolist(),physical='coincident 2 & 6, both PCB GND. ECO requires CONFIG GND vs SCK. Actual solder short risk if copied. No PCB sync.',pin4='GND acoustic ring expected. Board point 0.45 square, net I2S_BCLK.',sound_port='0.25+/-0.05, height 1.0+/-0.10 vs assumed 1.05 limit',status='FAIL'))
  choices={}
  def choose(tag,xy,w,h):
   all0=[]
   for ww,hh in [(w,h),(h,w)]:
    cand=choices.setdefault((ww,hh),None)
    if cand is None:choices[ww,hh]=cand=fit('F.Cu',ww+.2,hh+.2,.05)
    if len(cand):
     d=np.linalg.norm(cand-xy,axis=1);j=d.argmin();all0.append([float(d[j]),*map(float,cand[j]),ww,hh])
   return min(all0)if all0 else []
  for q in rows('ce6/caps.csv'):
   if int(q['board'])!=i:continue
   r=q['function'];n=q['net'];pin=q['pad'];k=q['id']
   assert n==u[r,pin]
   oldc=[x for x in refs if x.startswith('C') and {u.get((x,'1')),u.get((x,'2'))}=={n,'GND'}]
   assert not oldc
   before=net(load(B/f'check/pre{i}.net'));assert before[r,pin]==n
   en=read('iso/nodes.json')
   assert en[k+'.1']==en[r+'.'+pin]==f'P{i}_'+n and en[k+'.2']==f'P{i}_GND'
   big=k=='C101';w,h,z=(2.6,1.65,1.45)if big else(1.45,.85,.65)
   here=pads7[r,pin][0];best=choose(k,here,w,h)
   others=[o for o in rows('ce6/caps.csv')if o['net']==n and o['board']==str(i)and o['id']!=k]
   sep=np.linalg.norm(here-pads7[others[0]['function'],others[0]['pad']][0])if others else ''
   spec='TPS62A01 p12 T8-3. L1 2R2M unresolved vs 1uH pair. 22u ±bias [-50,+20] study.'if big else 'LP5907 pp6,15 min .7u both, 5..500mOhm, OUT <=10u'if r=='U5'else 'BQ25170 p3 locally >=1u effective. Protect cell against empty cap.'
   ev='cap_step out1..4 LC'if big else 'cap_step ld0..2 OUT droop; input shares 3V3, no PSRR proof'if r=='U5'else 'hf chg isolated precharge counterexample, IN source dynamics UNKNOWN'if pin=='1'else 'hf chg 2.2u test, inrush FAIL at unmatched voltage'
   result.append(dict(id=k,board=i,target=r+'.'+pin,net=n,local_return='GND',old_shunts=oldc,post_main_shunts=oldc,study='iso/Study.kicad_sch + check/iso1.net',owner='U4 after L1'if big else r,spec=spec,study_uF=22 if big else 2.2,at_50pct_uF=11 if big else 1.1,esr='20mOhm scenario only',pin_xy=here.tolist(),same_net_other_pad_mm=sep,reduced_envelope_1p05x0p60=choose(k,here,1.05,.60),no_extra_margin_1p45x0p85=choose(k,here,1.25,.65),area_mm2=w*h,height_mm=z,trial_nearest_distance_xy_width_height=best,model=ev,extra_mass_g='UNKNOWN',cost_CNY='UNKNOWN',release='HOLD: require Ceff including tolerance, bias, cold and age, ESR/ESL and return path, all-site simultaneous fit, startup, source current and independent fault cut'))
 tab('space.csv',areas);tab('caps.csv',result);tab('mic_land.csv',mic)
 assert len(result)==11 and len(set((z['board'],z['net'])for z in result))==8
if __name__=='__main__':survey()
