"""Numeric experiments. No hardware, routes, model or component releases."""
from base7 import *
import numpy as np,lzma
def solve(label,text0,vectors,tend,step,start=0,extra='',method='gear',model='ECAD'):
 path='ce7/lab/'+label;target='ce7/_run/'+label+'.dat'
 cir=f"""CR07 {label} conditional reduced order test
{text0}
.options reltol=1e-6 abstol=1e-12 vntol=1e-8 method={method} maxord=2
.control
set wr_vecnames
set wr_singlescale
set numdgt=15
tran {step:.13g} {tend:.13g} {start:.13g} {step:.13g} {extra}
wrdata {target} {vectors}
quit
.endc
.end
"""
 out(path+'.cir',cir)
 z=execute7(label,['wsl.exe','-e','ngspice','-n','-b',path+'.cir'],mod=model)
 f=D/target;assert f.exists()
 b=f.read_bytes();out(path+'.xz',lzma.compress(b,preset=2))
 a=np.loadtxt(io.BytesIO(b),skiprows=1).T
 assert np.all(np.isfinite(a)) and a[0,-1]>=tend-1e-12 and np.all(np.diff(a[0])>=0) and 'aborted'not in z['stdout'].lower()
 return a
def transistor():
 ans=[]
 for vtag in ['pre','post']:
  a=''
  for i,lr in [(1,'R'),(2,'L')]:
   t=net(load(B/f'check/{vtag}{i}.net'))
   tag='Q_SHED_'+lr
   for r in ([tag,'Q_SHED_DET','Q_OFF_RB']if i==1 else[tag]):
    ps=['0'if t[r,str(n)]=='GND'else t[r,str(n)]for n in range(1,7)]
    for n,pins0 in [('PN',(3,5,4)),('NP',(6,2,1))]:
     a+=r+n+' '+' '.join(ps[j-1]for j in pins0)+' '+n+'\n'
   for q in many(load(board(i,'kicad_sch')),'symbol'):
    r=props(q)['Reference']
    if r.startswith(('R_SHED_P','R_SHED_N','R_SDMODE_','R_DET_OR_B','R_DET_OR_PD')) or r in 'R_BEN_RB R_PCOL_RB R_EBP_RB R_CP_RB R_GREV_RB R_PU_RB R_GSREV_RB C_BN_RB'.split():
     a+=r+' '+' '.join('0'if t[r,str(j)]=='GND'else t[r,str(j)]for j in [1,2])+' '+props(q)['Value'].split('_')[0]+'\n'
  a+="""
V33 3V3 0 3.3
Vraw VSYS_SRC_R 0 3.8
Vbus VSYS 0 3.8
Vdet N_DET_OR 0 pwl(0 0 1m 0 1.001m 3.3 2m 3.3 2.001m 0)
Vcmp cmd 0 pwl(0 0 1.3m 0 1.3001m 3.8 2m 3.8 2.001m 0)
Rtest cmd CMP_OUT_RB 50
Dben 0 N_BN_RB DS
Dpd N_DPD_RB CMP_OUT_RB DS
Cgate GATE_REV_RB 0 300p
Cr SDMODE_R 0 100p
Cl SDMODE_L 0 100p
.model NP NPN(IS=5e-15 BF=120 BR=2 CJE=6p CJC=4p TF=1n)
.model PN PNP(IS=5e-15 BF=120 BR=2 CJE=6p CJC=4p TF=1n)
.model DS D(IS=100n N=1.1 RS=2 CJO=8p)"""
  for h in [500,250]:
   t,hw,r,l,g,ir,ib=solve(f'{vtag}Q{h}',a,'v(HW_SHED_N) v(SDMODE_R) v(SDMODE_L) v(GATE_REV_RB) i(V33) i(Vraw)',.004,h*1e-9)
   def at(q,t0):return float(np.interp(t0,t,q))
   def fall(v):
    k=np.where((t>=.001)&(t<.002)&(v<.16))[0]
    return (t[k[0]]-.001)*1e6 if k.size else 'NONE'
   ans.append(dict(case=vtag,h_ns=h,H_before_V=at(hw,.0009),H_event_V=at(hw,.0018),R_pre=at(r,.0009),L_pre=at(l,.0009),R_50us=at(r,.00105),L_50us=at(l,.00105),R_to_160mV_us=fall(r),L_to_160mV_us=fall(l),R_recover=at(r,.004),L_recover=at(l,.004),gate_start=at(g,.0012),gate_5us=at(g,.001305),gate_200us=at(g,.0015),peak_3V3_mA=max(abs(ir))*1e3,peak_SRC_mA=max(abs(ib))*1e3))
 tab('bjt.csv',ans)
def caps():
 # Step response with initial DC bias, passive droop/ringing ONLY. Feedback is held fixed.
 a='';vv=[]
 for n,(L,C,esr)in enumerate([(2.2,0.01,0.02),(2.2,22,.02),(1,22,.02),(1,11,.02),(1,26.4,.05)]):
  a+=f'V{n} in{n} 0 3.318\nL{n} in{n} rs{n} {L}u\nR{n} rs{n} out{n} .12\nRc{n} out{n} cap{n} {esr}\nC{n} cap{n} 0 {C}u\nI{n} out{n} 0 pulse(0 88m 50u 1u 1u 20u 5m)\n'
  vv+=['v(out%d)'%n]
 for n,(C,esr) in enumerate([(.60,.005),(.7,.5),(1.1,.02)]):
  a+=f'Vd{n} vd{n} 0 1.8\nRd{n} vd{n} ld{n} 10\nRs{n} ld{n} cd{n} {esr}\nCd{n} cd{n} 0 {C}u\nId{n} ld{n} 0 pulse(0 20m 50u 100n 100n 2u 5m)\n'
  vv+=['v(ld%d)'%n]
 z=[]
 for h in [20,10]:
  t,*ys=solve(f'cap{h}',a,' '.join(vv),.0012,h*1e-9,method='trap')
  for n,y in enumerate(ys):
   z.append(dict(channel=vv[n],dt_ns=h,min_V=min(y),max_V=max(y),min_time_us=t[np.argmin(y)]*1e6,end_V=y[-1],tail100us_Vpp=np.ptp(y[t>.0011])))
 tab('cap_step.csv',z)
if __name__=='__main__':transistor();caps()
