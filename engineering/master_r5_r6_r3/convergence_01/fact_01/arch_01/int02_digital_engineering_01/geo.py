from ed import *
import itertools,uuid
def parse(s):
 stack=[[]]
 for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+',s):
  t=m[0]
  if t=='(':stack.append([])
  elif t==')':
   x=stack.pop()
   assert stack and x
   stack[-1].append(x)
  else:stack[-1].append(json.loads(t) if t.startswith('"') else t)
 assert len(stack)==len(stack[0])==1
 return stack[0][0]
def many(e,k):return [q for q in e[1:] if type(q)==list and q[0]==k]
def one(e,k,default=()):
 z=many(e,k);assert len(z)<=1
 return z[0][1:] if z else default
def v(e,k,d=''):return one(e,k,[d])[0]
def pos(e,k):return [float(z) for z in one(e,k)]
def world(f,p):
 x,y,a=(pos(f,'at')+[0])[:3];u,w=p[:2];t=math.radians(a)
 return [round(z,6) for z in (x+math.cos(t)*u+math.sin(t)*w,y-math.sin(t)*u+math.cos(t)*w)]
def props(f):return {r[1]:r[2] for r in many(f,'property')}
def mapf(e):return {props(f)['Reference']:f for f in many(e,'footprint')}
def load(p):return parse(p.read_text(encoding='utf-8-sig'))
def blocks(s,key,func,depth=2):
 stack=[];last=0;outp=[]
 for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]',s):
  if m[0]=='(':stack.append(m.start())
  elif m[0]==')':
   i=stack.pop()
   if len(stack)==depth-1 and re.match(r'\('+key+r'\s',s[i:i+48]):
    outp.extend((s[last:i],func(s[i:m.end()])));last=m.end()
 assert not stack
 return ''.join(outp)+s[last:]
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,task+'/'+s))
def rect(f):
 a=[q for q in many(f,'fp_rect') if v(q,'layer').endswith('CrtYd')]
 if len(a)!=1:return None
 r=[world(f,pos(a[0],k)) for k in ('start','end')]
 return tuple(min(b) for b in zip(*r))+tuple(max(b) for b in zip(*r))
def gap(a,b):
 dx=max(a[0]-b[2],b[0]-a[2]);dy=max(a[1]-b[3],b[1]-a[3])
 return round(math.hypot(dx,dy) if min(dx,dy)>0 else max(dx,dy),6)
