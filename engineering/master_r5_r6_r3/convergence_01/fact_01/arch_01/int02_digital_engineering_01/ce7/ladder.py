"""Explicit series-stage countertest, single short vs direct stray bypass."""
from edge import *
def test(k,h):
 a='Vbus raw 0 .05\n';ev=set()
 for j,s in enumerate(slots):
  E=[4.2,4.35,4.2,4.35][j]
  r=[.4,.55,.8,1.5][j];delay=0 if j<3 else 350
  edges=[10000,10200,10700,10900,11400] if j in [1,3]else [10000]
  x=''
  for p,f0 in enumerate(edges):
   f=f0+delay;ev.add(f);x+=f'{f}n {p%2} {f+100}n {1-p%2} '
  a+=f"""V{s} plus{s} 0 {E}
R{s} plus{s} src{s} {r}
Ve{s} e{s} 0 pwl(0 0 {x}30u 1)
Bopen{s} src{s} pad{s} V=(1-v(e{s}))*({E}-v(raw))
"""
  n=['pad'+s,'m1'+s,'m2'+s,'raw']
  for l in range(3):
   b,c=n[l:l+2];lim=[.0075,.0085,.0085][l]
   name=s+str(l)
   if k=='short'and s=='RR'and not l:a+=f'Rfail {b} {c} .01\n'
   else:a+=f'B{name} {b} {c} I=min({lim},max(0,(v({b})-v({c})-.040)/3))\n'
   a+=f'C{name} {b} {c} 100p\nRleak{name} {b} {c} 1e9\n'
  if k=='bridge'and s=='RR':a+='Ccross padRR raw 30p\n'
 label='stack'+k+str(h)
 t,v,*i=solve(label,a+mesh(ev,h),'v(raw) '+' '.join('i(V'+s+')'for s in slots),.003,200e-9,model='Power')
 return metric(k,h,t,i,ev,label)
if __name__=='__main__':
 z=[]
 for case in ['three','short','bridge']:
  for h in (2,1):
   q=test(case,h);z+=q;print(case,[float(x['abs_mA'])for x in q],flush=True);tab('ladder.csv',z)
