"""Build literal four-branch analogue netlist from KiCad nodes. No OD-target fallback."""
from facts import *
from decimal import Decimal
scale={'R':1,'k':1e3,'M':1e6,'pF':1e-12,'nF':1e-9,'uF':1e-6}
def quantity(name,x):
 m=re.fullmatch(r'([0-9]+(?:\.[0-9]+)?)(R|M|k|pF|nF|uF)(?:_\S+)?',x)
 if not m or (name[0]=='R')==m[2].endswith('F'):raise ValueError((name,x))
 return float(Decimal(m[1])*Decimal(str(scale[m[2]])))
# Stimulus, sensor uncertainty and pin adapter are independent of native facts.
param={'GAIN':[100,'V/V','SGM8199A2 p3 at 25C'],'TRIP':[1.25,'V','U12/26 DBZ nominal. Bypassing, loading and headroom UNKNOWN'],'GBW':[68000,'Hz','SGM p4 typical 5V, 10k and 10p. Legacy 2.34k x 1n gives 68.015 kHz'],'DLY':[80,'ns','MCP6566 DS20002143G table p4 100mV H-L. Used only as sensitivity. Actual low-overdrive and L-H UNKNOWN'],'VOS':[0,'V','hypothesis; see corner'],'OFSC':[0,'V','hypothesis'],'VCM':['2..26','V','offset screen ±250uV A2 at stated conditions not rail clipping guarantee'],'FET':['DMG2301L_R6R1, NTS4101P_IC01R1','macro','inherited spice/od.lib, PMOS charge, body diode, reverse gate, SOA and temperature unqualified'],'bias':['0.33/0.215','ohm','R_S1..4 generic only. Conditional values solely CE02 stagger, not extracted shunt values'],'PCM':['collapsed','port','effective source resistance from fixed CE02 scenarios; 0 V for common negative, PCM short and drop not proven'],'BJT':['cross collectors E1 B1 C2 E2 B2 C1','trial','generic paired transistor pin adapter, C/B/E and semiconductor polarity unverified. No manufacture authority.'],'diodes':['K1 or common K3','trial','assumed as drawn. BAT54CT via A1 A2 K3, single Schottky K1, board/library differences remain HOLD'],'source_meter':['-I(Vcell)','A','discharge positive, recharge negative, input terminal before switch all current including support circuits. Four independent probes. No analogue clipping applied to reference probes.']}
target={'R_CSA':('RC0201FR-0747KL',47000,'ohm',4700),'C_FILT':('GRM033R71E472KA12D',4.7e-9,'F',470e-12),'R_G':('RC0201FR-074K7L',4700,'ohm',470),'C_FB':('GRM033R71E472KA12D',4.7e-9,'F',470e-12)}
def make():
 a,boards=design()
 models={};rc=[]
 src=(D/'ce2/waves/stagger.cir').read_text()
 for j,t in enumerate(tags):
  g=t[0];base='PCB%d:'%(1+j//2);head=[13,16,29,32][j]
  init={k:r for k,r in a.items() if k.startswith(base) and k.endswith('_'+t) and k.split(':')[1].startswith(('R_','C_','Q_','D_')) and k.split(':')[1].split('_')[1] not in ('ISET','VSET','BP','VM')}
  sk='R_S'+str(j+1)
  for k in [sk,'Q'+str([3,4,7,8][j])]+['U'+str(head+h)for h in range(3)]:init[base+k]=a[base+k]
  rs=float(re.search(r'(?im)^X_br_'+t+r' .*?RSENSE=([\d.]+)',src)[1])
  trace={}
  for uid,e in sorted(init.items()):
   r=e['ref'];n=e['nets'];b=r.rsplit('_',1)[0]
   item=dict(uid=uid,port_map=n,tag=t,raw=e['value'],pcb_mpn=e['pcb_MPN'],land=e['land'])
   if r[0] in 'RC':
    assert len(n)==2
    if r==sk:
     assert e['value']=='ERJ-2BQFRxxxX'
     item.update(SI=rs,unit='ohm',basis='hypothesis from fixed stagger, HOLD')
    else:item.update(SI=quantity(r,e['value']),unit='ohm' if r[0]=='R' else 'F',basis='native nominal')
    if b in target:
     mp,x,unit,legacy=target[b];assert (item['SI'],e['pcb_MPN'])==(x,mp)
     rc.append(dict(uid=uid,p1=n['1'],p2=n['2'],native=e['value'],MPN=mp,OD=e['od_target'],unit=unit,SI=x,historic=legacy,ratio=round(x/legacy,5),freeze=False))
   trace[r]=item
  assert len(trace)==42,(t,len(trace),trace.keys())
  models[t]=dict(tag=t,branch_index=j,source='Vcell'+t,sign=-1,power_net='VBAT_SW_'+t,output='VSYS_SRC_'+g,device_chain=trace,shunt=sk,sensor='U'+str(head),error='U'+str(head+1),reverse='U'+str(head+2),tau_s=trace['R_CSA_'+t]['SI']*trace['C_FILT_'+t]['SI'])
 return dict(task=task,version=version,boards=boards,physical=a,branches=models,parameters=param,rc=rc)
def match(v0,truth):
 def diff(x,y,p):
  if type(x)!=type(y):raise ValueError(p+' type')
  if isinstance(x,dict):
   if set(x)!=set(y):raise ValueError(p+' missing/extra '+str(set(x)^set(y)))
   for k in x:diff(x[k],y[k],p+'/'+k)
  elif x!=y:raise ValueError(p+' mismatch')
 diff(v0,truth,'')
def build_lib(o):
 ls=['* EA03 native protection subset. Read ce3/FACT.json and sources.md. Not signed semiconductor models.','.include spice/od.lib','.model SHOT D(Is=8e-8 N=1.06 Rs=1.8 Cjo=6p Tt=2n)','.model PA PNP(Is=1.41f Bf=180 Br=4 Vaf=18.7 Ikf=0.08 Rb=10 Rc=2.5 Re=.5 Cje=8p Cjc=4.5p Tf=.6n Tr=50n)','.model NA NPN(Is=5f Bf=130 Vaf=30 Ikf=.06 Rb=10 Rc=1 Re=.5 Cje=8p Cjc=4p Tf=1n)']
 for t,b in o['branches'].items():
  g=t[0]
  def line(s):ls.append(s)
  for r,q in b['device_chain'].items():
   p={int(i):{'GND':'0','VSYS':'BUS'+g}.get(n,n) for i,n in q['port_map'].items()}
   line('* '+q['uid']+' '+q['raw'])
   def pins(order):return ' '.join(p[int(i)] for i in order)
   if r[0] in 'RC':
    z={'R_CSA':'kr','C_FILT':'kc','R_G':'kr','C_FB':'kc'}.get(r.rsplit('_',1)[0],'ks' if r==b['shunt'] else '1')
    line(r+' '+pins('12')+' {'+str(q['SI'])+'*'+z+'}')
   elif r==b['sensor']:
    assert (p[1],p[2],p[3])==('0','0',p[4])
    line('X'+r+' '+pins('45632')+' SGM8199A2_V0_TOL PARAMS: GAIN_CSA={ga} VOS={os}')
   elif r==b['error']:line('X'+r+' '+pins('13452')+' TLV9041_R6R1')
   elif r==b['reverse']:line('X'+r+' '+pins('34152')+' OD_CMP_EXACT_TPD_P02 PARAMS: TPD_NS={td} VOS_CMP={oc} IQ_UA=16 V_UVLO=1.8')
   elif r.startswith('D_SUP'):line(r+'a '+pins('13')+' SHOT\n'+r+'b '+pins('23')+' SHOT')
   elif r.startswith('D'):line(r+' '+pins('21')+' SHOT')
   elif r.startswith(('Q_OFF','Q_HP')):
    line(r+'a '+pins('621')+' PA')
    line(r+'b '+pins('354')+(' NA' if r.startswith('Q_OFF') else ' PA'))
   elif r[0]=='Q':line('X'+r+' '+pins('312')+(' NTS4101P_IC01R1' if r.startswith('Q_REV') else ' DMG2301L_R6R1'))
   else:raise ValueError(r)
 return '\n'.join(ls)+'\n'
def reject(o):
 res=[]
 for t in tags:
  for nm in ('x10','x100','units','swap','direction','absent','MPN','wire','milli_as_mega'):
   x=json.loads(enc(o));z=x['branches'][t];w=z['device_chain'];r=w['R_CSA_'+t];c=w['C_FILT_'+t]
   if nm=='x10':r['SI']/=10
   if nm=='x100':r['SI']/=10;c['SI']/=10
   if nm=='units':c['unit']='nF'
   if nm=='swap':x['branches'][t]=o['branches'][tags[(tags.index(t)+1)%4]]
   if nm=='direction':z['sign']=1
   if nm=='absent':del w['C_FB_'+t]
   if nm=='MPN':r['pcb_mpn']='RC0201FR-074K7L'
   if nm=='wire':w[z['sensor']]['port_map']['5']=r['port_map']['1']
   if nm=='milli_as_mega':w['R_FB_'+t]['raw']='10m'
   try:match(x,o)
   except ValueError as e:res.append(dict(tag=t,mutation=nm,refusal=str(e)))
   else:raise RuntimeError(nm)
 return res
def checked():
 truth=make();fx=obj('ce3/FACT.json');match(fx,json.loads(enc(truth)))
 assert (B/'native.lib').read_bytes()==build_lib(fx).encode()
 return fx
if __name__=='__main__':
 o=make()
 if '--write' in sys.argv:
  check();record('FACT.json',o);tab('RC.csv',o['rc']);tab('rejections.csv',reject(o));emit('native.lib',build_lib(o))
 print('binding',[(t,z['tau_s'])for t,z in checked()['branches'].items()])
