from sp8 import *
slots='RB RR LB LR'.split()
def trace():
 a=rows('ce7/trace.csv')
 for q in a:
  w=git('show',q['commit']+':'+q['path']);assert blob(w)==q['blob'] and q['source_line'] in w.decode('utf-8-sig').splitlines()[int(q['line'])-1]
  q['proof']='Git bytes/line compared'
 path='research/INT-02/CR01-R5-R6-R3/HALO-INT02-JOINT-08/EXECUTION.md'
 w=git('show',Z+':'+path)
 for j,s in enumerate(w.decode().splitlines(),1):
  if '10mA'in s or '峰值'in s and '监听'in s:a.append(dict(event='J08-'+str(j),commit=Z,path=path,line=j,blob=blob(w),source_line=s,scope='Current, all states and faults. No peak filtering.',review='physical probe, bandwidth, signed original safety case UNKNOWN',proof='Git'))
 tab('trace.csv',a)
def historic():
 a=[]
 for name in ['gridstray','stackshort','stackbridge','chg']:
  for h in [2,1]:
   k=name+str(h);f=D/f'ce7/lab/{k}.xz'
   b=lzma.decompress(f.read_bytes());assert b.splitlines()[0].split()[-4:]==[('i(V'+s+')').encode()for s in slots]
   t,v,*ii=np.loadtxt(io.BytesIO(b),skiprows=1).T
   end=.004 if name=='chg'else .003
   assert t[-1]>=end-1e-12 and t[len(t)//3]<end-1e-12 and np.isfinite(ii).all()
   for s,i in zip(slots,ii):
    p=-1000*i;pk=max(abs(p));equal=name=='chg' and s in ('LB','LR')
    a.append(dict(file=rel(f),digest=sha(f.read_bytes()),slot=s,step_ns=h/2,max_mA=max(p),min_mA=min(p),abs_mA=pk,tail_s=t[-1],status='FAIL_EQ' if equal else 'FAIL' if pk>=10 else 'NO_CLEARANCE',truncation='DROP @1/3'))
  print(name,max(x['abs_mA']for x in a[-4:]))
 tab('historic.csv',a)
if __name__=='__main__':trace();historic()
