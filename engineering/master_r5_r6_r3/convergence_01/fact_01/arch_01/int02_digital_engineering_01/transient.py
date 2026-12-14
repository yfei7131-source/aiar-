"""E1. Generate only incremental cases from reachable fixed cell-path subcircuits. No USB connection to hot-plug cases."""
from ed import *
import gzip
base='engineering/master_r5_r6_r3/ic01_r1z_closure/native/'
sources={}
def get(p):
 b=git('cat-file','blob',parent+':'+base+p)
 assert git('rev-parse',parent+':'+base+p).decode().strip()==blob(b)
 sources[p]=dict(commit=parent,path=base+p,sha256=sha(b),blob=blob(b))
 return b.decode()
def models():
 select={'r1_ext':['NTS4101P_IC01R1'],'r1o_portable':['OPAMP_SERVO_O01'],'r1p_portable':['OD_CMP_EXACT_TPD_P02'],'r1v_eval':['SGM8199A2_V0_TOL'],'real':['DMG2301L_R6R1','TLV9041_R6R1'],'r1y_eval':['P02_Y0_K2_OD_CSMB','HALO_BRANCH_Y0_K2_OD']}
 txt='* OD367 local sensitivity only. Unqualified models from fixed parent. No PCM or cell SOA.\n'
 for k,names in select.items():
  b=get('lib/'+('halo_ic01_'+k if k!='real' else 'halo_real_devices_r6r3')+'.lib')
  for name in names:
   t=re.findall(r'(?ims)^\.subckt '+name+r'\s.*?^\.ends[^\n]*',b);assert len(t)==1,name
   txt+=t[0]+'\n'
 assert all(s.split()[0].lower() in ['.model','.subckt','.ends','.param'] for s in txt.splitlines() if s.startswith('.'))
 out('spice/od.lib',txt)
 return get('decks/OD_bounce_1p0.cir')
cases=[
 ('stagger',25,1,600,10,1,0,False,False),
 ('refine',25,1,600,5,1,0,False,False),
 ('aged_cold',0,1.3,600,10,1,0,False,False),
 ('fast_hyp',25,1,40,5,1,0,False,False),
 ('cap_loss',60,1.3,600,10,.5,0,False,False),
 ('reverse',25,1,600,10,1,1,False,False),
 ('stuck_open',25,1,600,10,1,0,True,False),
 ('early_shed',25,1,600,10,1,0,False,True)]
tags='rb rr lb lr'.split()
def wave(base_deck,row):
 key,temp,mult,delay,step,cscale,swap,fault,shed=row
 b=base_deck.split('.tran ')[0]
 b='* DG01 '+key+' | research sensitivity only\n'+b[b.index('.include'):].replace('../lib/halo_ic01_r1y_eval.lib','spice/od.lib')
 b=b.replace('.temp 60.0','.temp '+str(temp)).replace('TPD_NS=600.0','TPD_NS='+str(delay))
 volts=[3.2,3.35,3.8,4.35] if not swap else [3.8,4.35,3.2,3.35]
 for tag,E,R in zip(tags,volts,[.44,.55,.4,.48]):
  b=re.sub('(?m)^V_'+tag+' .*$',f'V_{tag} n_{tag}0 0 DC {E}',b)
  b=re.sub('(?m)^R_'+tag+' .*$',f'R_{tag} n_{tag}0 n_{tag} {R*mult:.5f}',b)
 b=b.replace('R_pogo_r n_r_out n_rp 0.050','V_ctrl_r ctrl_r 0 PWL(0 3.3 346u 3.3 347u 0 408u 0 409u 3.3)\nS_pogo_r n_r_out n_rp ctrl_r 0 SW_Y1B')
 if fault:b=re.sub('(?m)^V_hp_ctrl .*$', 'V_hp_ctrl n_hp 0 DC 0',b)
 if shed:b=b.replace('R_sys_idle vbus_r 0 82.0','R_safe vbus_r 0 328\nV_permit permit 0 PWL(0 3.3 298u 3.3 299u 0)\nS_payload vbus_r payload permit 0 SW_Y1B\nR_payload payload 0 109.3333333')
 b=b.replace('131.0u',str(131*cscale)+'u').replace(' 0 1.0u',' 0 '+str(cscale)+'u')
 assert b.count('HALO_BRANCH_Y0_K2_OD')==4 and 'S_pogo_r' in b and b.count('.include')==1
 b+=f'.tran {step}n 462u 290u {step}n\n.control\nset numdgt=12\nset wr_vecnames\nset wr_singlescale\nrun\n'
 b+=''.join(f'let i_{t} = -i(V_{t})\n' for t in tags)
 b+='meas tran low_bus min v(vbus_r) from=290u to=462u\n'
 for t in tags:b+=f'meas tran min_{t} min i_{t}\nmeas tran max_{t} max i_{t}\n'
 b+='wrdata delivery/'+key+'.dat i_rb i_rr i_lb i_lr v(vbus_r) v(vbus_l) v(n_hp) v(ctrl_r) v(n_rb) v(n_rr) v(n_lb) v(n_lr)\nquit\n.endc\n.end\n'
 out('spice/'+key+'.cir',b)
 return dict(zip('case temp_C DCIR_multiple delay_ns maxstep_ns capacitance_multiple swapped_OCV left_stuck_open assumed_early_shed'.split(),row),OCV=volts)
def runwave(spec):
 key=spec['case'];p='spice/'+key+'.cir';n='delivery/'+key+'.dat'
 r=run('ng_'+key,linux('ngspice','-n','-b',p),None,180)
 result=dict(spec=spec,rc=r['rc'],status='BLOCKED',deck_sha256=sha((D/p).read_bytes()))
 if not (D/n).exists():return result
 raw=(D/n).read_bytes()
 out('spice/'+key+'.dat.gz',gzip.compress(raw,compresslevel=3,mtime=0))
 result.update(wave_sha256=sha(raw))
 if r['rc']!=0 or re.search('(?i)aborted|timestep too small|fatal|error:',r['stdout']+r['stderr']):return result
 z=[list(map(float,l.split())) for l in raw.splitlines()[1:]]
 if len(z)<3 or len(z[0])!=13 or not all(len(x)==13 and all(map(math.isfinite,x)) for x in z) or z[-1][0]<.00046199 or not all(y[0]>x[0] for x,y in zip(z,z[1:])):return result
 def integral(f):return sum(.5*(y[0]-x[0])*(f(y)+f(x)) for x,y in zip(z,z[1:]))
 err=[];peaks={}
 for i,t in enumerate(tags,1):
  mx=max(z,key=lambda a:a[i]);mn=min(z,key=lambda a:a[i])
  for name,q in [('min',mn),('max',mx)]:
   m=re.search(r'(?im)^'+name+'_'+t+r'\s*=\s*(\S+)',r['stdout'])
   assert m,(t,r['stdout'][-150:])
   err.append(abs(float(m[1])-q[i]))
  pk=max(mx[i],-mn[i])
  peaks[t]=dict(max_mA=mx[i]*1000,min_mA=mn[i]*1000,at_us=[1e6*mx[0],1e6*mn[0]],absolute_mA=pk*1000,TB6='FAIL_MODEL' if pk>=.01 else 'BELOW_IN_WINDOW_ONLY',forward_uC=1e6*integral(lambda x:max(x[i],0)),reverse_uC=1e6*integral(lambda x:max(-x[i],0)),abs_I2t_A2s=integral(lambda x:x[i]**2),net_terminal_uJ=1e6*integral(lambda x:x[i]*x[8+i]))
 result.update(samples=len(z),window_s=[z[0][0],z[-1][0]],min_bus_V=[min(x[j] for x in z)for j in (5,6)],peaks=peaks,meas_vs_wave_abs_A=max(err),status=('FAIL_MODEL' if any(t['absolute_mA']>=10 for t in peaks.values()) else 'WINDOW_ONLY') if max(err)<1e-5 else 'INVALID_MEAS')
 print(key,result['status'],len(z),[round(q['absolute_mA'],4)for q in peaks.values()],flush=True)
 return result
if __name__=='__main__':
 if 'stage' in sys.argv:
  a=models()
  dump('spice/inputs.json',dict(sources=sources,cases=[wave(a,x) for x in cases]))
 cfg=obj('spice/inputs.json')
 result=obj('spice/results.json') if (D/'spice/results.json').exists() else {}
 for c in cfg['cases']:
  if c['case'] in result:continue
  r=runwave(c);result[c['case']]=r;dump('spice/results.json',result)
  if r['status']=='BLOCKED' or 'first' in sys.argv:break
