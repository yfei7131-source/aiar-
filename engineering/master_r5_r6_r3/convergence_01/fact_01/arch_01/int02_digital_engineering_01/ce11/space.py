from j import *
def box(f):
 x,y,a=([float(t) for t in one(f,'at')[1:]]+[0])[:3];out=[]
 for q in many(f,'fp_rect'):
  if v(q,'layer').endswith(('.CrtYd','.Fab')):
   for name in ['start','end']:
    u,w=map(float,one(q,name)[1:]);t=math.radians(a)
    out.append((x+math.cos(t)*u+math.sin(t)*w,y-math.sin(t)*u+math.cos(t)*w))
 if not out:return (x-.52,y-.52,x+.52,y+.52)
 return tuple(min(v) for v in zip(*out))+tuple(max(v) for v in zip(*out))
def gap(a,b):return max(a[0]-b[2],a[1]-b[3],b[0]-a[2],b[1]-a[3])
def plan(i):
 s=read(W/'test'/bd(i));b=parse(s);f={ref(q):q for q in many(b,'footprint')}
 L,H,x0,y0=[None,(42,7.8,28.5,2.1),(30,7.4,24.5,2.)][i]
 rects={r:box(q) for r,q in f.items() if v(q,'layer')=='B.Cu' or r.startswith('H_MK')}
 # Conservative exclusion on existing copper. No routing.
 for n,t in enumerate(many(b,'segment')):
  if v(t,'layer')!='B.Cu':continue
  a,d=[tuple(map(float,one(t,k)[1:])) for k in ('start','end')];w=float(v(t,'width'))/2+.15
  rects['track'+str(n)]=tuple(min(p)-w for p in zip(a,d))+tuple(max(p)+w for p in zip(a,d))
 def test(x,y,rot):
  a,d=(1.8,1.375) if rot else (1.375,1.8)
  z=(x-a,y-d,x+a,y+d)
  return [r for r,q in rects.items() if gap(q,z)<.1-1e-8]
 print('old collision',i,test(x0,y0,True))
 allcases=[]
 for rot in [True,False]:
  for xx in range(round((x0-9)*10),min(round((x0+10)*10),round(L*10))):
   for yy in range(16,int(10*H)-15):
    x,y=xx/10,yy/10;a,d=(1.8,1.375) if rot else (1.375,1.8)
    if x-a<.2 or x+a>L-.2 or y-d<.2 or y+d>H-.2:continue
    if (x0-4.0<x<x0-1 and y-d<.66):continue
    hit=test(x,y,rot)
    if any(not r.startswith(('R','C')) or '0201' not in f[r][1] for r in hit):continue
    allcases.append((len(hit),round(math.hypot(x-x0,y-y0),2),x,y,rot,hit))
 print('choices',i,len(allcases),sorted(allcases)[:3])
 return f,rects,sorted(allcases),test(x0,y0,True)
if __name__=='__main__':
 for i in (1,2):plan(i)
