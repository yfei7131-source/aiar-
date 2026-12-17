from base9 import *
from concurrent.futures import ThreadPoolExecutor
def fetch(n):
 src=D/n;raw=src.read_bytes();f=temp/src.name
 part=f.read_bytes()if f.exists()else b''
 assert raw.startswith(part)
 r=[];size=3145728;url='https://raw.githubusercontent.com/yfei7131-source/aiar-/'+P+'/'+scope+'/'+n
 def get(a):
  end=min(a+size,len(raw))-1
  q=temp/(src.stem+str(a)+'.part')
  if not q.exists()or q.read_bytes()!=raw[a:end+1]:
   v0=sp.run(['curl.exe','-fsSL','--http1.1','--max-time','180','-r',f'{a}-{end}','-o',q,'-w','%{http_code}',url],capture_output=True)
   print(a,v0.returncode,v0.stdout,flush=True)
  w=q.read_bytes()if q.exists()else b''
  return w
 with ThreadPoolExecutor(2)as ex:r=list(ex.map(get,range(len(part),len(raw),size)))
 comb=part+b''.join(r)
 if raw in r:comb=raw
 return dict(url=url,base=len(part),actual=info(comb),expected=info(raw),verified=comb==raw and sha(raw)==Path(n+'.sha256').read_text().split()[0])
if __name__=='__main__':
 n=sorted(k.as_posix() for k in Path('deliveries/JOINT-08').glob('*.zip'))[int(sys.argv[1])]
 q=fetch(n);put('_run/retry'+sys.argv[1]+'.json',q);print(q)
