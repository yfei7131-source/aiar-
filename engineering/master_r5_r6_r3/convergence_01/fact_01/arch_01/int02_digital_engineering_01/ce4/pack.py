"""Only the passive network ahead of the connector. Test identical dV/dt and tolerance."""
import analog as p
import ahead
a=ahead.readnet()
assert a==p.obj('ce4/ahead.json')
def measure():
 p.a=a
 try:
  r={};w=[]
  for k,u in [('pack',dict()),('packhalf',dict(dt=40000)),('packshort',dict(fault='Rshort',ocv=[4.2,4.35,4.2,4.35],err=-.01,cf=.8,vf=.18)),('packhot',dict(vf=.35,cf=.1)),('packwd',dict(fault='hang'))]:
   m,d=p.e2(k,tr=.1,**u);r[k]=m;w+=d
  p.tab('power/pack.csv',w);p.record('power/pack.json',r)
 finally:p.a=p.readnet()
if __name__=='__main__':measure()
