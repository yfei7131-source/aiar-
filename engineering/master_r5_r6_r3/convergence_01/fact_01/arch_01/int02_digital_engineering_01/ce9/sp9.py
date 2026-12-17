"""Numeric experiments. No hardware, routes, model or component releases."""
from base9 import *
import numpy as np,lzma
def solve(label,text0,vectors,tend,step,start=0,extra='',method='gear',model='ECAD'):
 temp.mkdir(exist_ok=True)
 path='ce9/lab/'+label;target='ce9/_run/'+label+'.dat'
 cir=f"""J09 {label} conditional reduced order test
{text0}
.options reltol=1e-6 abstol=1e-12 vntol=1e-8 method={method} maxord=2
.control
set wr_vecnames
set wr_singlescale
set numdgt=12
tran {step:.13g} {tend:.13g} {start:.13g} {step:.13g} {extra}
wrdata {target} {vectors}
quit
.endc
.end
"""
 design='ce9/iso/lab/'+label+'.cir';out(design,cir)
 z=execute9(label,['wsl.exe','-e','ngspice','-n','-b',design],mod=model)
 f=D/target;assert f.exists()
 b=f.read_bytes();out(path+'.xz',lzma.compress(b,preset=2))
 a=np.loadtxt(io.BytesIO(b),skiprows=1).T
 assert np.all(np.isfinite(a)) and a[0,-1]>=tend-1e-12 and np.all(np.diff(a[0])>=0) and 'aborted'not in z['stdout'].lower()
 return a

slots='RB RR LB LR'.split()
def archived(label):
 raw=lzma.decompress((B/f'lab/{label}.xz').read_bytes())
 w=np.loadtxt(io.BytesIO(raw),skiprows=1).T
 assert np.isfinite(w).all()and np.all(np.diff(w[0])>=0)
 return w
