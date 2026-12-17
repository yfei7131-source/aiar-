"""Run ngspice, preserve lossless native binary with byte planes in XZ. No sample removal."""
from base3 import *
def planes(b,reverse=False):
 h,data=b.split(b'Binary:\n',1);n=int(re.search(rb'No. Variables:\s+(\d+)',h)[1]);N=int(re.search(rb'No. Points:\s+(\d+)',h)[1])
 assert len(data)==N*8*n
 if reverse:
  d=bytearray(len(data))
  for i in range(8*n):d[i::8*n]=data[i*N:(i+1)*N]
 else:d=b''.join(data[i::8*n] for i in range(n*8))
 return h+b'Binary:\n'+d
def unpack(p):return planes(lzma.decompress(p.read_bytes()),True)
def cols(b):
 h,d=b.split(b'Binary:\n',1);names=[s.split()[1].decode() for s in h.split(b'Variables:\n')[-1].splitlines() if s.strip()]
 assert names[0]=='time'
 vs=list(zip(*struct.iter_unpack('<'+'d'*len(names),d)))
 assert len(vs[0])>2 and all(x<y for x,y in zip(vs[0],vs[0][1:])) and all(math.isfinite(x) for v in vs for x in v)
 return dict(zip(names,vs))
def control(tag,dt,stop,probes):
 return f'''.tran {dt:g}n {stop:g}u 0 {dt:g}n
.control
set filetype=binary
run
write ce3/_run/{tag}.raw {' '.join(probes)}
quit
.endc
.end
'''
def run(folder,tag,s,stop):
 deck=f'{folder}/{tag}.cir';emit(deck,s)
 r=native(tag,linux('ngspice','-n','-b','ce3/'+deck),None,360)
 f=tmp/(tag+'.raw');ok=f.exists()
 if not ok or re.search('aborted|timestep too small|fatal|error:',r['stdout']+r['stderr'],re.I) or r['rc']!=0:
  print(r['stderr'][-500:],r['stdout'][-400:]);raise RuntimeError(tag)
 b=f.read_bytes();z=lzma.compress(planes(b),preset=1)
 w=folder+'/'+tag+'.raw.bp.xz';emit(w,z);assert unpack(B/w)==b
 c=cols(b);t=c['time'];assert abs(t[-1]*1e6-stop)<1e-6
 return c,dict(deck=deck,deck_sha256=sha(s.encode()),raw=w,uncompressed=info(b),variables=list(c),samples=len(t),start=t[0],stop_s=t[-1],maxstep_s=max(b-a for a,b in zip(t,t[1:])),rc=r['rc'])
def integral(t,x):
 return sum((b-a)*(u+v)/2 for a,b,u,v in zip(t,t[1:],x,x[1:]))
def sign(v):
 return dict(min_mA=min(v)*1e3,max_mA=max(v)*1e3,abs_peak_mA=max(map(abs,v))*1e3,last_mA=v[-1]*1e3)
def summary(c,keys,ev):
 t=c['time'];edges=[];series=[c[p] for p in keys]
 from bisect import bisect_left
 for i,(a,b,name) in enumerate(ev):
  l=bisect_left(t,a*1e-6);h=bisect_left(t,ev[i+1][0]*1e-6) if i+1<len(ev) else len(t)
  assert h>l
  edges.append(dict(edge=[a,b,name],through_us=t[h-1]*1e6,peak_mA=[max(map(abs,v[l:h]))*1000 for v in series]))
 def first_stays(j):
  start=bisect_left(t,ev[-1][1]*1e-6)
  for i in range(len(t)-1,start-1,-1):
   if not j(i):return None if i==len(t)-1 else (t[i+1]*1e6-ev[-1][1])
  return t[start]*1e6-ev[-1][1]
 return dict(events=edges,branches=[sign(x)for x in series],strict_sampled=all(max(map(abs,x))<.010 for x in series),stable_below_after_last_us=first_stays(lambda i:all(abs(x[i])<.010 for x in series)),reverse_uC=[-1e6*integral(t,[min(0,i)for i in v])for v in series])
