"""Numeric experiments. No hardware, routes, model or component releases."""
from base8 import *
import numpy as np,lzma
def solve(label,text0,vectors,tend,step,start=0,extra='',method='gear',model='ECAD'):
 path='ce8/lab/'+label;target='ce8/_run/'+label+'.dat'
 cir=f"""J08 {label} conditional reduced order test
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
 z=execute8(label,['wsl.exe','-e','ngspice','-n','-b',path+'.cir'],mod=model)
 f=D/target;assert f.exists()
 b=f.read_bytes();out(path+'.xz',lzma.compress(b,preset=2))
 a=np.loadtxt(io.BytesIO(b),skiprows=1).T
 assert np.all(np.isfinite(a)) and a[0,-1]>=tend-1e-12 and np.all(np.diff(a[0])>=0) and 'aborted'not in z['stdout'].lower()
 return a
