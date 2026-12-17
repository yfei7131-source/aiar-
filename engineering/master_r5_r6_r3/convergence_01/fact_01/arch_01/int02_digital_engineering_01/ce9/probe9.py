from sp9 import *
def study():
 t=rows('ce8/trace.csv')
 for q in t:
  w=git('show',q['commit']+':'+q['path'])
  assert blob(w)==q['blob']
  src=w.decode('utf-8-sig').splitlines()[int(q['line'])-1]
  assert q['source_line'] in src,(q['event'],src[:40],q['source_line'][:45])
 for name in ['EXECUTION','REVIEW','PROMPT_QA_V3']:
  path='research/INT-02/CR01-R5-R6-R3/HALO-INT02-JOINT-09/'+name+'.md'
  w=git('show',Z+':'+path)
  for i,l in enumerate(w.decode('utf-8-sig').splitlines(),1):
   if 'TB6' in l or '12.129' in l:t.append(dict(event='J09-'+name+'-'+str(i),commit=Z,path=path,line=i,blob=blob(w),source_line=l,scope='DEC253-260',review='Strict abs BOTH directions before any branch tap. No bandwidth or physical setup supplied.',proof='Git source'))
 tab('trace.csv',t)
 a=[];b=[]
 for j,(s,i,J,p,n)in enumerate(zip(slots,[1,3,2,2],['J_BAT_RB','J_POGO_R','J_BAT_LB','J_POGO_L'],'1212','2323'),1):
  d=net(load(board(i,'net')));k=1 if j<3 else 2;sr='R_S'+str(j)
  u=net(load(board(k,'net')));assert d[J,p]==u[sr,'1'] and d[J,n]=='BAT_'+s+'_N'
  link='PCB3.J_TAIL_3[6/10] <-> PCB1.J_TAIL_1[6/10]'if j==2 else 'local'
  a.append(dict(slot=s,probe='-I(V'+s+') positive discharge. abs on full array incl negative recharge',terminal=f'PCB{i}.{J}.{p} -> {d[J,p]} before shunt/taps',return_path=f'PCB{i}.{J}.{n} <- {d[J,n]}',link=link,sense=f'PCB{k}.{sr}.1 -> .2 '+u[sr,'2']+' (downstream, not equivalent)',front='cell +/- -> guards +/- incl displacement -> isolated store; no common minus permitted',scope='normal charge hot detach bounce reverse fault t0..last including edge',physical_probe_BW_signed_origin='UNKNOWN'))
 tab('probe.csv',a)
 for e in ['stray','short']:
  for h in [1,2]:
   fn='F2'+e+str(h);p='ce8/lab/'+fn+'.xz'
   w=lzma.decompress((D/p).read_bytes());assert w.splitlines()[0].split()[2:]==[('i(V'+s+')').encode()for s in slots]
   r=np.loadtxt(io.BytesIO(w),skiprows=1).T;assert r[0,-1]>.00299
   for s,t0 in zip(slots,-1000*r[-4:]):
    prev=next(float(z['abs_mA'])for z in rows('ce8/tb6.csv')if z['case']==fn and z['slot']==s)
    pk=max(abs(t0));assert abs(pk-prev)<1e-7
    b.append(dict(raw=p,blob=blob((D/p).read_bytes()),slot=s,min_mA=min(t0),max_mA=max(t0),abs_mA=pk,at_ns=r[0,np.argmax(abs(t0))]*1e9,end_ms=r[0,-1]*1e3,points=len(t0),prev_mA=prev,verdict='FAIL'if pk>=10 else 'SAMPLE'))
 tab('E2.csv',b);print(len(t),max(v['abs_mA']for v in b))
if __name__=='__main__':study()
