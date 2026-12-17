"""Gate current is -i(Vslot) before all bypass. Behavioral isolation, not a safety certificate."""
from j import *
import numpy as np,lzma
slots=['RB','RR','LB','LR']
def simulate(key,body,vectors,stop,dt,uic=False):
 raw=W/(key+'.dat');cir=I/'spice'/(key+'.cir');wave=J/'wave'/(key+'.xz')
 if any(x.exists() for x in (raw,cir,wave)):raise FileExistsError('NO OVERWRITE '+key)
 assert not re.search(r'^\s*\.(?:control|include|lib|shell|end|option)',body,re.I|re.M)
 put(cir,f"""JOINT12 {key}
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

# F5: constrain the area before the second barrier, move harness to its far side.
# Do not remove either bypass capacitance. Keep two adversarial geometry controls.
def deck(case,h):
 base={'hot':'hot_minL','cold':'cold_maxL','detach':'isolate','both':'isolate','loss':'reverse_off','stuck':'reverse_stuck','bounce':'sync','reverse':'reverse_off','common':'common'}.get(case,'p_short')
 p=P(f'ce11/iso/spice/B_F4_{base}_h{h}_FULL3ms.cir')
 b=read(p).split('\n',1)[1].split('.options')[0].strip()
 total=120 if case in ('120','front120') else 240
 pre=total if case.startswith('front') else (20 if case=='hot' else 8)
 if case=='weld':b=b.replace('Lpos1RR tapposRR ypos1RR 68u','Rsh1RR tapposRR ypos1RR 0.05')
 if case in ('detach','both','loss'):
  for s in slots:
   active=s=='RR' or (case=='both' and s=='LR') or case=='loss'
   if not active:b=re.sub('^Vpermit'+s+' .*$',f'Vpermit{s} permit{s} 0 1',b,flags=re.M)
   # Externally commanded inhibit proxy; remove conductance, leave C at the port.
   if active:
    b+=f'\nVcut{s} cut{s} 0 pwl(0 1 12.2u 1 12.25u 0)'
    b=re.sub(f'^Bload{s} out{s} 0 V=(.+)$',lambda m:f'Bload{s} out{s} 0 V=({m[1]})*v(cut{s})',b,flags=re.M)
 for s in slots:
  for pol,front,post,end in [('P','cpos','mon','out'+s),('N','cneg','neg','0')]:
   b+=f'\nChead{pol}{s} {front}{s} {end} {pre}p'
   if total>pre:b+=f'\nCflex{pol}{s} {post}{s} {end} {total-pre}p'
 # nonuniform mesh, including the new loss edges. avoid relying on SPICE print interval
 edges=[10000,10200,10700,10900,11400,10350,10550,11050,11250,11750,12000,12200]
 mesh=sorted({2*e+x for e in edges for x in range(-30,221,h)})
 b=re.sub('^Vsample .*$', 'Vsample mesh 0 pwl(0 0 '+' '.join(f'{x/2}n {j%2}' for j,x in enumerate(mesh))+')',b,flags=re.M)
 return b,edges,pre,total,blob(p.read_bytes())
def suite(version):
 W.mkdir(exist_ok=True);out=[]
 for case in '120 240 reverse detach both loss hot cold stuck bounce common weld front120 front240'.split():
  pairs={}
  for h in [2,1]:
   b,edges,pre,total,oid=deck(case,h)
   if version=='F6':
    # Matched damping sensitivity. 68 uH SRF 13 MHz -> 2.204 pF. SRF not a guaranteed bound.
    L,C,R={'hot':('54.4','4.4','1.24'),'cold':('81.6','1.1','.76')}.get(case,('68','2.204','.95'))
    for prefix,val in [('L',L+'u'),('Cd',C+'p'),('R',R),('Rd',{'hot':'686.8','cold':'673.2'}.get(case,'680'))]:
     b=re.sub('^('+prefix+r'(?:pos|neg)\d\w+ \S+ \S+ )\S+$',lambda m:m[1]+val,b,flags=re.M)
   key=f'{version}_{case}_{h}'
   a=simulate(key,b,'v(outRR) v(detRR) v(monRR) v(negRR) '+' '.join('i(V'+s+')' for s in slots),.003,2e-6)
   t=a[0]
   dt=max(max(np.diff(t)[(t[1:]>(e-5)*1e-9)&(t[:-1]<(e+90)*1e-9)]) for e in edges)*1e9
   assert dt<=h/2+.002 and t[-1]>.00299
   for slot,x in zip(slots,-1000*a[-4:]):
    idx=np.argmax(abs(x));peak=float(abs(x[idx]));stable=float(np.ptp(x[t>=.002]))
    q=dict(case=case,slot=slot,key=key,source_blob=oid,pF_per_leg=total,pre_pF=pre,post_pF=total-pre,mesh_ns=h/2,max_edge_ns=dt,lo_mA=min(x),hi_mA=max(x),peak_mA=peak,t_us=t[idx]*1e6,margin_mA=10-peak,end_ms=t[-1]*1000,tail_ms=t[-1]*1000-.01225,last_ms_pp_mA=stable,half_diff_mA=None,verdict='PENDING')
    if h==2:pairs[slot]=q
    else:
     old=pairs[slot];diff=abs(old['peak_mA']-peak)
     for z in (old,q):
      z.update(half_diff_mA=diff,verdict='FAIL' if max(old['peak_mA'],peak)>=10 else 'UNSETTLED' if max(old['last_ms_pp_mA'],stable)>.001 or diff>.01 else 'PASS_SCOPED')
    out.append(q)
  print(case,round(max(q['peak_mA'] for q in out[-8:]),6),set(q['verdict'] for q in out[-8:]),flush=True)
  tab(J/f'A_{version}.csv',out)
if __name__=='__main__':
 for version in sys.argv[1:] or ['F5','F6']:
  assert version in ('F5','F6')
  suite(version)
