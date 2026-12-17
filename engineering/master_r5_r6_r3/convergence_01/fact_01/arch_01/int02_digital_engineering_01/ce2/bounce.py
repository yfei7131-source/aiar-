"""DG02-CEN-01. Full ngspice raw preserved byte-exact via reversible byte planes and XZ."""
from core import *
import lzma,struct
tags='rb rr lb lr'.split()
def events(s):
 e=[]
 for name,body in re.findall(r'(?m)^V_(\w+) \S+ 0 PWL\((.*?)\)',s):
  def us(x):return float(x[:-1])*{'m':1000,'u':1}[x[-1]] if x[-1] in 'mu' else float(x)*1e6
  vals=body.split()
  q=list(zip(map(us,vals[::2]),map(float,vals[1::2])))
  for (a,x),(b,y) in zip(q,q[1:]):
   if x!=y:e.append((a,b,name,'rise' if y>x else 'fall'))
 return sorted(e)
def split(raw):
 h,data=raw.split(b'Binary:\n',1)
 h+=b'Binary:\n'
 n=int(re.search(rb'No. Variables:\s+(\d+)',h)[1])
 N=int(re.search(rb'No. Points:\s+(\d+)',h)[1])
 assert len(data)==n*N*8
 return h,data,n,N
def freeze(raw):
 h,d,n,N=split(raw)
 return lzma.compress(h+b''.join(d[i::8*n] for i in range(8*n)),preset=2)
def thaw(b):
 h,d,n,N=split(lzma.decompress(b))
 raw=bytearray(len(d))
 for i in range(8*n):raw[i::8*n]=d[i*N:i*N+N]
 return h+raw
def run_case(c):
 k=c['case'];s=(D/f'spice/{k}.cir').read_text().split('.tran')[0];e=events(s)
 last=max(b for a,b,*_ in e)
 end=last+max(1000,5*0.20*262*c['capacitance_multiple'])
 dt=c['maxstep_ns']
 s=s.replace('DG01','CE02')+f'.tran {dt}n {end:g}u 0 {dt}n\n.control\nset filetype=binary\nrun\n'
 for t in tags:s+=f'let i_{t} = -i(V_{t})\nmeas tran max_{t} max i_{t}\nmeas tran min_{t} min i_{t}\n'
 s+='write delivery/ce2/'+k+'.raw i_rb i_rr i_lb i_lr v(vbus_r) v(vbus_l) v(n_hp) v(ctrl_r) v(n_rb) v(n_rr) v(n_lb) v(n_lr) v(n_esr_r) v(n_esr_l)\nquit\n.endc\n.end\n'
 deck='ce2/waves/'+k+'.cir';out(deck,s)
 r=native('od_'+k,linux('ngspice','-n','-b',deck),None,360)
 q=D/('delivery/ce2/'+k+'.raw')
 assert r['rc']==0 and q.is_file() and not re.search('(?i)aborted|timestep too small|fatal|error:',r['stdout']+r['stderr'])
 raw=q.read_bytes();z=freeze(raw)
 assert thaw(z)==raw
 out('ce2/waves/'+k+'.raw.bp.xz',z)
 print(k,len(raw),len(z),flush=True)
 return dict(spec=c,events_us=e,end_us=end,uncompressed=info(raw),deck=deck,rc=r['rc'])
if __name__=='__main__':
 check()
 a={}
 for c in obj('spice/inputs.json')['cases']:
  k=c['case']
  a[k]=run_case(c)
  record('waves/index.json',a)
