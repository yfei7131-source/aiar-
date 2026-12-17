"""Actual native branch interfaces, with conditional analogue cores and terminal model."""
from bind import *
from trace import *
cases={
 'contact':{},
 'halfstep':dict(dt=20),
 'cold':dict(temp=0,dc=[1.1323,1.0478]*2,kr=1.01,kc=1.1,ks=.99,ga=99.6,os=.00025,oc=.002,td=600,ret=.16,cp=80),
 'reverse':dict(temp=60,volts=[4.2,3.2,4.15,3.1],kr=.99,kc=.9,ks=1.01,os=-.00025,ga=100.4,oc=-.002,td=300),
 'stuck':dict(fault='LR open',temp=25),
 'shortgate':dict(fault='RR gate short to ground'),
 'warm':dict(initial=3.6),
 'warmfine':dict(initial=3.6,dt=20),
 'smooth':dict(initial=3.6,soft=True),
 'smoothfine':dict(initial=3.6,dt=20,soft=True),
 'balanced':dict(volts=[3.2]*4,load=470,soft=True,initial=3.10,dt=80),
 'equal':dict(volts=[3.2]*4,load=470,temp=25)}
def contact(tag,fx,dt=40,volts=(3.2,3.35,3.8,4.35),dc=(.44,.55,.4,.48),temp=25,kr=1,kc=1,ks=1,ga=100,os=0,oc=0,td=80,ret=.33,cp=100,load=82,fault='none',initial=None,soft=False):
 spec={k:v for k,v in locals().items() if k!='fx'}
 s=f'''* EA03 {tag} actual removable positive ports. PCM return ideal. Not for energization.
.option method=gear reltol=0.001 abstol=1e-10 vntol=1e-5 gmin=1e-11 cshunt=1e-12 itl1=500 itl4=240
.temp {temp}
.param kr={kr} kc={kc} ks={ks} ga={ga} os={os} oc={oc} td={td}
.include ce3/native.lib
.model CONTACT SW(Ron=0.05 Roff=100Meg Vt=1.65 Vh=-0.5)
'''
 ev=[];old=(D/'ce2/waves/stagger.cir').read_text()
 for j,t in enumerate(tags):
  q=fx['branches'][t];m=q['source'];vin=q['power_net'];a='a'+t
  s+=f'{m} v{t} 0 {volts[j]}\nRcell{t} v{t} {a if t.endswith("R") else vin} {dc[j]}\n'
  if t.endswith('R'):
   src='V_ctrl_r' if t=='RR' else 'V_hp_ctrl'
   pwl=re.search('(?m)^'+src+r'.*PWL\((.*?)\)',old)[1].split()
   tr=[float(v[:-1])*(1000 if v[-1]=='m' else 1) if v!='0' else 0 for v in pwl[::2]]
   val=pwl[1::2]
   if t=='LR' and fault=='LR open':s+='VctlLR ctlLR 0 0\n'
   else:
    s+='Vctl'+t+' ctl'+t+' 0 PWL('+' '.join(pwl)+')\n'
    ev.extend([tr[i-1],tr[i],t+(' make' if float(z)>0 else ' break')]for i,z in enumerate(val) if i and z!=val[i-1])
   s+=f'Splug{t} {a} b{t} ctl{t} 0 CONTACT\nLplug{t} b{t} {vin} 10n\n'
  if t=='RR' and 'short' in fault:s+='Rfailure GATE_RR 0 1\n'
 ev.sort()
 if initial:
  s+=f'.ic v(BUSR)={initial} v(BUSL)={initial} v(cpR)={initial} v(cpL)={initial} v(cmR)={initial} v(cmL)={initial}\n'
 for side,ref in [('R','VREF_1V25'),('L','VREF_L')]:
  s+=f'''BREF{side} {ref} 0 V=min(1.25,max(0,v(BUS{side})-.1))
Rmeter{side} VSYS_SRC_{side} BUS{side} 0.01
Cd{side} cp{side} 0 {cp}u
Rd{side} BUS{side} cp{side} .1
Cm{side} cm{side} 0 {94*ret:.5f}u
Rm{side} BUS{side} cm{side} .01
'''
 s+=f'Rflex BUSR link .18\nLflex link BUSL 15n\nRload BUSR 0 {load}\n'
 stop=ev[-1][1]+1000
 inputs=['i('+fx['branches'][k]['source']+')' for k in tags]
 nodes=['busr','busl']+[p+'_'+k for p in ('ERR_INP','GATE','GATE_REV','VBAT_SW','CSA_IN') for k in tags]
 if soft:
  # Log-conductance transitions over finite 1us PWL contact ramps. Same ON/OFF conductances.
  for k in ('RR','LR'):
   s=s.replace(f'Splug{k} a{k} b{k} ctl{k} 0 CONTACT',f'Bplug{k} a{k} b{k} I=v(a{k},b{k})*1e-8*exp(21.4164130175*V(ctl{k})/3.3)')
  nodes=['busr','busl','err_inp_lr','gate_lr','gate_rev_lr','vbat_sw_lr','csa_in_lr']
  s+='.save '+ ' '.join(inputs+['v('+v+')'for v in nodes])+'\n'
 return s+control(tag,dt,stop,inputs+['v('+k+')'for k in nodes]),spec,ev,stop
def execute_one(tag,fx):
 s,z,ev,stop=contact(tag,fx,**cases[tag])
 c,meta=run('native',tag,s,stop)
 t=c['time'];sel=[]
 for k in tags:
  key='i(vcell'+k.lower()+')';c[key]=[-i for i in c[key]];sel.append(key)
 y=summary(c,sel,ev);y.update(meta);y['input']=z
 y['sides']={i:dict(min=min(c['v(bus'+i+')']),last=c['v(bus'+i+')'][-1])for i in 'rl'}
 y['probe_detail']={}
 last=ev[-1][1]
 for tag1,key in zip(tags,sel):
  k=tag1.lower();j=tags.index(tag1);cur=c[key];v0=z['volts'][j];r=z['dc'][j]
  u=lambda p:c['v('+p+'_'+k+')']
  if 'v(csa_in_'+k+')' not in c:continue
  sh=fx['branches'][tag1];rs=sh['device_chain'][sh['shunt']]['SI']*z['ks']
  isen=[(x-y)/rs for x,y in zip(u('vbat_sw'),u('csa_in'))]
  def edge(l):return next((a*1e6 for a,b in zip(t,l)if b>=1.25),None)
  before=[v for a,v in zip(t,cur)if 290<=a*1e6<300]
  energy=integral(t,[v0*i for i in cur]);heat=integral(t,[i*i*r for i in cur]);load=integral(t,[(v0-r*i)*i for i in cur])
  y['probe_detail'][tag1]=dict(shunt=sign(isen),pre_mA=[min(before)*1e3,max(before)*1e3],first_err_1p25us=edge(u('err_inp')),max_err=max(u('err_inp')),gate_V=[min(u('gate')),max(u('gate'))],reverse_gate_V=[min(u('gate_rev')),max(u('gate_rev'))],ocv_uJ=1e6*energy,dcir_uJ=1e6*heat,after_R_uJ=1e6*load,source_balance_nJ=(energy-load-heat)*1e9)
 print(tag,[round(i['abs_peak_mA'],4) for i in y['branches']],y['sides'],flush=True)
 return y
if __name__=='__main__':
 check();o=checked()
 for arg in sys.argv[1:]:
  path='ce3/native/results.json'
  r=obj(path) if (D/path).exists() else {}
  r[arg]=execute_one(arg,o);dump(path,r)

