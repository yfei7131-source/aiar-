"""XY assembly occupancy only. No board positions or footprints are written."""
from base8 import *
import numpy as np
def outline(i):
 f=mapf(load(board(i)));boxes=[];undef=[]
 for ref,x in f.items():
  a=[]
  for p in many(x,'pad'):
   xy=np.array(world(x,pos(p,'at')));dd=np.array(pos(p,'size'))/2
   if len(pos(p,'at'))==3 and int(pos(p,'at')[2])%180==90:dd=dd[::-1]
   a.extend([xy-dd,xy+dd])
  ct=[k for k in x[1:] if type(k)==list and 'CrtYd'in v(k,'layer')]
  if not ct:undef.append(ref)
  for p in ct:
   if p[0]=='fp_circle':
    t=np.array(world(x,pos(p,'center')));rad=math.dist(pos(p,'center'),pos(p,'end'));a.extend([t-rad,t+rad])
   else:a.extend(world(x,pos(p,key))for key in ['start','end'])
  if a:boxes.append((v(x,'layer'),ref,np.min(a,axis=0),np.max(a,axis=0)))
 return boxes,undef
def new():
 keep={x['id']:x for x in rows('ce7/caps.csv')};g={}
 for x in rows('ce8/iso/parts.csv'):
  n=x['ref'];s=x['section']
  if n.startswith(('U','J','R_','L')):continue
  if n in keep:t=keep[n];g[n]=(int(t['board']),ast.literal_eval(t['pin_xy']),'local')
  else:
   t=keep[{'RB':'C104','RR':'C106','LB':'C108','LR':'C110','AON':'C101','USB':'C102'}[s]]
   g[n]=(int(t['board']),ast.literal_eval(t['pin_xy']),'extra')
 return g
def dims(n,small):
 if n in ['C101','C60','C50']:return (1.45,.85,.65)if small else(2.6,1.65,1.45)
 if n.startswith('X'):return (1.8,1.8,.75)if small else(2.5,2.5,1)
 if n.startswith('D'):return (1.7,1,.75)
 return (1,.55,.45)if small else(1.45,.85,.65)
def main():
 data=[];facts=[];g=new()
 for i,(W,H,cut) in enumerate([(42,7.8,24.9),(30,7.4,11.4),(17,7.4,2.9)],1):
  boxes,undef=outline(i)
  for side in ['F.Cu','B.Cu']:
   b=[(r,*lo,*hi)for layer,r,lo,hi in boxes if layer==side]
   b.append(('board_notch',cut,0,cut+1.2,.45))
   if i==1:b.append(('ANT',0,0,5,H))
   if i==3:b.append(('cutout',4.73,2.75,13.97,H))
   def score(x,y,L,M):
    ox=np.minimum(x+L/2,t[:,2,None])-np.maximum(x-L/2,t[:,0,None])
    oy=np.minimum(y+M/2,t[:,3,None])-np.maximum(y-M/2,t[:,1,None])
    return np.maximum(0,ox)*np.maximum(0,oy)
   t=np.array([r[1:]for r in b])
   X,Y=np.meshgrid(np.arange(.05,W,.1),np.arange(.05,H,.1));A=X.flatten();C=Y.flatten()
   occ=np.zeros(len(A),bool)
   for lo,bot,hi,top in t:occ|=(A>=lo)&(A<=hi)&(C>=bot)&(C<=top)
   facts.append(dict(board=i,side=side,area=W*H,unoccupied_0p1mm_grid_mm2=.01*int(sum(~occ)),no_courtyard=undef,forbidden='ANT/edge, unmodelled acoustic, interconnect, rework. No copper access inferred'))
   if side!='F.Cu' or i==3:continue
   for small in [False,True]:
    prior=b.copy()
    for n,(board0,xy,purpose)in sorted(g.items(),key=lambda q:(q[1][2]!='local',-math.prod(dims(q[0],small)))):
     if board0!=i:continue
     L,M,h=dims(n,small);t=np.array([r[1:]for r in prior])
     limit=2.5 if purpose=='local'else 4.5
     f=(A-xy[0])**2+(C-xy[1])**2<=limit**2
     best=None
     for l,w in [(L,M),(M,L)]:
      m=f&(A>=l/2+.10)&(A<=W-l/2-.10)&(C>=w/2+.10)&(C<=H-w/2-.10)
      if i==1:m&=(A>=5.1+l/2)
      x,y=A[m],C[m];dist=np.hypot(x-xy[0],y-xy[1])
      s=score(x,y,l+.2,w+.2)
      loss=s.sum(axis=0);p=int(np.argmin(loss*10000+dist))
      test=(float(loss[p]),float(dist[p]),l,w,float(x[p]),float(y[p]),[prior[j][0]for j,z in enumerate(s[:,p])if z>1e-9])
      if best is None or test<best:best=test
     loss,d,l,w,x,y,hits=best;prior.append((n,x-l/2,y-w/2,x+l/2,y+w/2))
     data.append(dict(case='compact' if small else 'standard',board=i,tag=n,kind=purpose,pin=xy,x=x,y=y,L=l,W=w,H=h,volume=h*l*w,offset_mm=d,search_radius=limit,overlap_sum_mm2=loss,hits=hits,fit='HOLD'if not hits else 'COLLISION'))
 tab('envelopes.csv',data);tab('free.csv',facts)
 for c in ('compact','standard'):
  rr=[r for r in data if r['case']==c];assert len(rr)==len(g)
  print(c,len(rr),Counter((r['kind'],r['fit'])for r in rr),[r['tag']for r in rr if r['kind']=='local'and r['fit']=='HOLD'])
if __name__=='__main__':main()
