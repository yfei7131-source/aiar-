from layout import *
def stroke(f):
 return float(v(many(next(r for r in many(f,'fp_rect') if v(r,'layer').endswith('CrtYd')),'stroke')[0],'width'))
def contacts(e):
 f=mapf(e);rs={k:rect(x) for k,x in f.items() if rect(x)};st={k:stroke(f[k])/2 for k in rs};side={k:v(f[k],'layer') for k in rs}
 def screen():
  a=[]
  for k,l in itertools.combinations(sorted(rs),2):
   if side[k]!=side[l]:continue
   d=round(gap(rs[k],rs[l])-st[k]-st[l],6)
   if d<.05:a.append([d,k,l])
  return sorted(a)
 return screen,rs,st,side
def walk(e,i):
 a=mapf(e);test,box,st,side=contacts(e);before=test()
 def allowed(k):
  f=a[k]
  if not re.fullmatch('[CR].+',k) or re.search('RF|^C_X|XTAL',k) or not ('PASSIVE' in f[1] or 'MLCC' in f[1]) or v(f,'locked'):return False
  if f'PCB{i}:'+k in obj('FACT_COST.json')['bodies']:return False
  for t in many(e,'segment'):
   u,w=pos(t,'start'),pos(t,'end')
   if side[k]==v(t,'layer') and gap(box[k],(*map(min,u,w),*map(max,u,w)))<.25:return False
  return True
 changes={}
 for _,x,y in before:
  if round(gap(box[x],box[y])-st[x]-st[y],6)>=.05:continue
  options=[]
  for k in [x,y]:
   if k in changes or not allowed(k):continue
   b=box[k];near=[j for j in box if k!=j and side[k]==side[j] and gap(box[j],b)<.42]
   for u,w in itertools.product(range(-11,12),repeat=2):
    dx=u*.01;dy=w*.01;r=(b[0]+dx,b[1]+dy,b[2]+dx,b[3]+dy)
    if min(r[:2])<.3 or r[3]>[None,7.5,7.1][i]:continue
    if any(gap(box[j],r)<st[j]+st[k]+.052-1e-8 for j in near):continue
    options.append((u*u+w*w,k,dx,dy,r))
  if options:
   _,k,u,w,r=min(options);changes[f'PCB{i}:'+k]=[u,w];box[k]=r
 return dict(before=before,after=test(),changes=changes)
def pad(f,p):
 x,y=world(f,pos(p,'at'));w,h=pos(p,'size')
 if (pos(p,'at')+[0])[2]%180:w,h=h,w
 return (x-w/2,y-h/2,x+w/2,y+h/2)
def solve_mark(boards,key,grid,radius):
 fields=[]
 for i,e in enumerate(boards,1):
  a=mapf(e)
  for k,f in a.items():
   if f[1].split(':')[-1]!=key:continue
   side=v(f,'layer')
   near=[(q,g) for q,g in a.items() if not rect(g) or gap(rect(g),rect(f))<1.1]
   copper=[pad(g,p) for q,g in near for p in many(g,'pad') if side in one(p,'layers') or '*.Cu' in one(p,'layers')]
   others=[rect(g) for q,g in near if q!=k and rect(g) and v(g,'layer')==side]
   fields.append((i,k,f,1 if side=='F.Cu' else -1,copper,others))
 ranking=[]
 for x,y,u,w in grid:
  bad=[];touch=[];debug=[]
  for i,k,f,sy,copper,others in fields:
   q=world(f,[x,y*sy]);r=world(f,[u,w*sy])
   bb=(*map(min,q,r),*map(max,q,r))
   d=min(gap(bb,z) for z in copper)-radius-.05
   if d<.102:bad.append(k)
   if d<0:touch.append(k)
   if any(gap(bb,z)<radius+.128 for z in others):debug.append(k)
  ranking.append((len(touch)*50+len(bad)*3+len(debug),x,y,u,w,bad,touch,debug))
 return sorted(ranking)[0]
if __name__=='__main__':
 check()
 b=[load(board(i)) for i in (1,2,3)]
 plan={str(i):walk(e,i) for i,e in enumerate(b[:2],1)}
 for i,e in enumerate(b[:2],1):
  for k,f in mapf(e).items():
   if (d:=plan[str(i)]['changes'].get(f'PCB{i}:'+k)):
    p=many(f,'at')[0]
    for j in (1,2):p[j]=str(float(p[j])+d[j-1])
  assert contacts(e)[0]()==plan[str(i)]['after']
 grids=[
 [(x/100,y/100,(x+6)/100,y/100) for x in range(-94,-64,2) for y in range(-49,-10,2)],
 [(x/100,(y-11)/100,x/100,(y+11)/100) for x in [-86,-88] for y in range(-22,23,2)]+[((x-11)/100,y/100,(x+11)/100,y/100) for x in range(-55,-30,2) for y in [-51,51,-54,54]],
 [(x/100,y/100,(x+38)/100,y/100) for x in range(-170,-116,4) for y in [-102,102,-106,106]]+[(-.48,-.45,-.48,.45)],
 [(x/100,y/100,(x+5)/100,y/100) for x in range(-103,-59,2) for y in range(-100,-58,2)]]
 for k,g,r in zip(marks,grids,[.09,.05,.04,.075]):
  best=solve_mark(b,k,g,r);print(k,best);plan[k]=best
 print([(k,len(v['changes']),v['after']) for k,v in plan.items() if k.isdigit()])
 record('search.json',plan)
