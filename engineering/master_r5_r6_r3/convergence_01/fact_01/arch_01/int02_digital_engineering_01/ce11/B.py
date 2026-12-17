"""Gate current is -i(Vslot) before all bypass. Behavioral isolation, not a safety certificate."""
from j import *
import numpy as np,lzma
slots=['RB','RR','LB','LR']
def simulate(key,body,vectors,stop,dt,uic=False):
 raw=W/(key+'.dat');cir=I/'spice'/(key+'.cir');wave=J/'wave'/(key+'.xz')
 if any(x.exists() for x in (raw,cir,wave)):raise FileExistsError('NO OVERWRITE '+key)
 assert not re.search(r'^\s*\.(?:control|include|lib|shell|end|option)',body,re.I|re.M)
 put(cir,f"""JOINT11 {key}
{body}
.options reltol=1e-6 abstol=1e-12 vntol=1e-8 method=gear maxord=2
.control
set wr_vecnames
set wr_singlescale
set numdgt=12
tran {dt:.12g} {stop:.12g} 0 {dt:.12g} {'uic' if uic else ''}
wrdata {raw.as_posix()} {vectors}
quit
.endc
.end
""")
 z=run(key,['wsl.exe','-d','Ubuntu-24.04','--exec','ngspice','-n','-b',cir.as_posix()])
 b=raw.read_bytes();put(wave,lzma.compress(b,preset=1))
 a=np.loadtxt(io.BytesIO(b),skiprows=1).T
 assert not re.search('aborted|timestep too small|fatal error',tidy(z.stderr)+tidy(z.stdout),re.I) and np.isfinite(a).all() and np.all(np.diff(a[0])>=0) and abs(a[0,-1]-stop)<1e-10,key
 return a
def high(des,case,h,truncate=False):
 variant=des=='F4'
 base='F3' if variant else des
 srcid={'p_short':'choke_short','n_short':'choke_short','hot_minL':'choke_short','cold_maxL':'choke_short','bypass':'choke_short','isolate':'common','stuck':'common','reverse_off':'reverse','reverse_stuck':'reverse','sync':'common'}.get(case,case)
 # ce10 full STRAY h2 deck was overwritten. Its circuit body is intact, replace time directive explicitly.
 body=read(f'ce10/iso/lab/{base}_{srcid}_h{h}.cir').split('\n',1)[1].split('.options')[0].strip()
 ev={10000,10200,10700,10900,11400,10350,10550,11050,11250,11750}
 if variant:
  # Physical proxy: split each winding into two series sections. Each has a separate R,C path.
  # No assumed benefit from software. Optional hardware disconnect triggered externally after 2 us.
  L,R,C,Rd={'hot_minL':(54.4,3.51,5,1980),'cold_maxL':(81.6,2.16,1,1620)}.get(case,(68,2.7,3,1800))
  if case=='sync':
   body=re.sub(r'^VeLR .*$',re.search(r'^VeRR .*$',body,re.M)[0].replace('RR','LR'),body,flags=re.M)
  if case=='hot_minL':body=body.replace(' 100p',' 130p').replace(' 240p',' 312p')
  body=re.sub(r'^(Lchk_|Rdcr_|Rdmp_|Cwnd_|Rchk_).*\n','',body,flags=re.M)
  for s in slots:
   for pol in ['pos','neg']:
    for k in [0,1]:
     id=pol+str(k)+s;lo=('c'+pol if k==0 else 'tap'+pol)+s;hi=('tap'+pol if k==0 else ('mon' if pol=='pos' else 'neg'))+s
     if s=='RR' and ((case in ['p_short','hot_minL','cold_maxL','bypass'] and pol=='pos' and k==0) or (case=='n_short' and pol=='neg' and k==0)):
      body+=f'\nRfault{id} {lo} {hi} 0.05';continue
     body+=f'\nL{id} {lo} y{id} {L}u\nR{id} y{id} {hi} {R}\nCd{id} {lo} {hi} {C}p\nRd{id} {lo} {hi} {Rd}'
   # Isolated veto independent of tanh barriers. Measured/reverse comparator + injected stuck command.
   permit='pwl(0 1 12u 1 12.05u 0)' if case in ['isolate','reverse_off'] else '1'
   if case in ['isolate','reverse_off']:ev.add(12000)
   body+=f"""
Vpermit{s} permit{s} 0 {permit}
Bdetect{s} sense{s} 0 V=abs(i(V{s}))*100
Rfilter{s} sense{s} det{s} 2k
Cfilter{s} det{s} 0 1n
Bveto{s} mon{s} pos{s} I=v(mon{s},pos{s})*(2.5e-8+v(permit{s})*{('1' if case in ['stuck','reverse_stuck'] else '(0.5-0.5*tanh((v(det'+s+')-0.85)/0.01))')}/0.5)
Cveto{s} mon{s} pos{s} 8p
"""
  if case=='bypass':body+='\nCfeed srcRR outRR 120p'
  ticks=sorted({2*e+x for e in ev for x in range(-24,215,h)})
  body=re.sub('^Vsample .*$', 'Vsample mesh 0 pwl(0 0 '+' '.join(f'{x/2}n {j%2}' for j,x in enumerate(ticks))+')',body,flags=re.M)
 key=f'B_{des}_{case}_h{h}_'+('CUT15us' if truncate else 'FULL3ms')
 vec='v(outRR) v(negRR) '+('v(detRR) v(permitRR) v(monRR) ' if variant else '')+' '.join('i(V'+s+')' for s in slots)
 a=simulate(key,body,vec,15e-6 if truncate else .003,2e-6)
 t=a[0];tail=(t[-1]-(max(ev)+50)*1e-9)*1e3;obs=max(max(np.diff(t)[(t[1:]>(j-5)*1e-9)&(t[:-1]<(j+80)*1e-9)]) for j in ev)*1e9
 out=[]
 for s,current in zip(slots,-1000*a[-4:]):
  idx=np.argmax(abs(current));pk=float(abs(current[idx]))
  out.append(dict(key=key,slot=s,step_ns=h/2,dtmax_edge_ns=round(obs,7),lo_mA=min(current),hi_mA=max(current),peak_mA=pk,at_us=t[idx]*1e6,tail_ms=tail,end_ms=t[-1]*1e3,final_mA=current[-1],last1ms_pp_mA=float(np.ptp(current[t>=.002])) if tail>=1 else -1,margin_mA=10-pk,step_diff_mA=-1,verdict='TRUNCATED_REJECT'))
 return out
def main():
 data=[]
 for d,c in [('F1','return'),('F2','bothcaps'),('F2','common'),('F3','choke_short'),('F3','common'),('F3','stray')]+[('F4',s) for s in 'common p_short n_short hot_minL cold_maxL reverse reverse_off reverse_stuck isolate stuck positive return second dual_weld match sync bypass'.split()]:
  a=high(d,c,2);b=high(d,c,1)
  for x,y in zip(a,b):
   delta=abs(x['peak_mA']-y['peak_mA'])
   for z in [x,y]:
    z['step_diff_mA']=delta
    good=delta<.01 and all(w['tail_ms']>=1 and w['dtmax_edge_ns']<=1.04*w['step_ns'] and 0<=w['last1ms_pp_mA']<=.001 for w in [x,y])
    z['verdict']='FAIL' if max(x['peak_mA'],y['peak_mA'])>=10 else ('PASS_SCOPED' if good and delta<min(x['margin_mA'],y['margin_mA']) else 'UNRESOLVED')
  data+=a+b
  print(d,c,b[1]['peak_mA'],b[1]['step_diff_mA'],b[1]['verdict'],flush=True)
  tab(W/'B_checkpoint.csv',data)
 cut=high('F3','stray',2,True);assert all(r['tail_ms']<1 and r['verdict']=='TRUNCATED_REJECT' for r in cut)
 data+=cut;tab(J/'B_hf.csv',data)
 for x,expected in zip(data[5:40:8],[15.740107,10.006702,13.282916,10.907426,9.960264]):assert abs(x['peak_mA']-expected)<.001
 try:high('F3','stray',2)
 except FileExistsError as e:put(J/'log/B_no_overwrite.txt',str(e))
 else:raise AssertionError('Overwrite')
if __name__=='__main__':main()
