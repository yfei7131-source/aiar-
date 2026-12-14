"""Read-only assertions except the report when explicitly requested. Use -B without optimization."""
from joint import *
from interface import check_fpc,monitor
from guards import unique,strict,check_contents
import gzip,copy
def test():
 neg=[]
 def reject(tag,fn):
  try:fn()
  except (AssertionError,ValueError,KeyError):neg.append(tag);return
  raise AssertionError('mutant accepted '+tag)
 def require(x):
  if not x:raise ValueError('invalid')
 ver=['NATIVE','FACT_COST','POWER','ICD','DFM','ECAD_DELTA','SAFETY_REQUIREMENTS_MATRIX','ARCH_DECISION_DELTA','checks/assembly']
 for k in ver:require(obj(k+'.json')['version']==version)
 n=obj('NATIVE.json');ec=obj('ECAD_DELTA.json');parts=n['parts'];ledger=obj('FACT_COST.json')
 base=(D/'BOM_OD367.csv').read_text(encoding='utf8');rows=list(csv.DictReader(io.StringIO(base)))
 def identity(rows):
  keys={t['uid']for t in rows}
  require(len(rows)==len(keys)==367 and all(t['version']==version and t['procurement']=='HOLD' for t in rows))
  require(keys=={x['uid']for x in doc('FACT')['records'] if x['variant']=='OD-367'})
  require(set(ledger['native_legacy_only_keep_out_of_BOM'])==set(parts)-keys and keys-set(parts)==set(ledger['not_yet_native']))
  require(sum(t['assembly'].startswith('MOUNTED') for t in rows)==357)
  for t in rows:
   k=t['uid']
   if k in parts:require((t['native_land'],t['native_MPN'],t['native_value'],t['native_model_port'])==tuple(parts[k][j]for j in ('land','property_mpn','part','model')))
   if k in ec['identity_hold']:require(t['native_MPN']==U and t['scope']=='IDENTITY_HOLD')
 identity(rows)
 reject('PP_in_OD',lambda:identity([dict(rows[0],version='PP-363')]+rows[1:]))
 reject('duplicate_uid',lambda:identity(rows[:-1]+[rows[0]]))
 reject('old_MPN_return',lambda:identity([dict(x,native_MPN='BQ29700DSER') if x['uid']=='PCB1:U10' else x for x in rows]))
 require(len(ec['identity_hold'])==19 and len(ledger['five_conflicts'])==5)
 sums=Counter();er=Counter();dr=Counter();obs=[]
 for i in range(1,4):
  pre='PCB'+str(i);stats=n['statistics'][pre];q=stats['reports']['post']
  for k in ('footprints','symbols','logical_pins','netlist_nodes','old_segments','segments','vias','numbered_pad_instances','total_nets'):sums[k]+=stats[k]
  er.update(q['erc']);dr.update(q['drc']);sums['unc']+=q['unconnected']
  require(q['drc_rc']==5 and q['erc_rc']==(5 if i<3 else 0) and q['parity']==q['drc_errors_excluding_unconnected']==0)
  e=load(board(i));assert sha(board(i).read_bytes())==n['mechanical'][pre]['native_sha256']
  nm=netdict(load(board(i,'net')))
  def assignment(b):require({k:z for k,z in pads(b).items()if z}==nm and sha(enc(sorted(graph(b).items())))==stats['graph_SHA256'])
  assignment(e)
  p=next(y for x in many(e,'footprint') for y in many(x,'pad')if v(y,'net'))
  p.remove(many(p,'net')[0]);reject(pre+'_dropped_pad_net',lambda:assignment(e))
  obs.extend(obj('checks/pcbnew.json')[str(i)]['connected_new'])
 assert len(obs)==len(ec['tracks'])==3 and all(z[-1] is True for z in obs)
 assert sums['netlist_nodes']==1051 and sums['logical_pins']==1125 and sums['segments']==98 and sums['old_segments']==86 and sums['vias']==0
 assert sum(er.values())==13 and sums['unc']==812
 if (D/'LAND_FRAME_DELTA.json').is_file():
  h=obj('LAND_FRAME_DELTA.json')
  require(len(h['changes'])==36 and len(h['held'])==dr['lib_footprint_mismatch']==54 and sum(dr.values())==153)
  require(obj('checks/frame_invariance.json')['current_native']==sha((D/'checks/pcbnew.json').read_bytes()))
 else:require(sum(dr.values())==189)
 pins={x['ref']:x['nets']for x in parts.values()if x['ref'].startswith(('J_FPC','J_TAIL'))};check_fpc(pins)
 swaps=Counter()
 for k in list(pins):
  if not k.startswith('J_FPC'):continue
  for a,b in itertools.combinations(pins[k],2):
   if pins[k][a]==pins[k][b]:continue
   mut=copy.deepcopy(pins);mut[k][a],mut[k][b]=mut[k][b],mut[k][a]
   try:check_fpc(mut)
   except AssertionError:swaps[k]+=1
   else:raise AssertionError([k,a,b])
  mut=copy.deepcopy(pins);mut[k].pop('25');reject('missing_'+k,lambda:check_fpc(mut))
 assert sum(swaps.values())==786
 for bit_idx in (0,1,3,4,5,6,7):
  z=[True]*7+[False];z[bit_idx]=not z[bit_idx];require(monitor('PERMITTED',*z)!='PERMITTED')
 require(obj('ICD.json')['privacy']['checks']==1280)
 def classify(v):
  require(len(v)==4 and all(type(x)in (int,float) and math.isfinite(x)for x in v))
  return all(abs(x)<10 for x in v)
 for z in [None,float('nan'),float('inf'),True]:reject('malformed_current_'+str(z),lambda:classify([0,0,z,0]))
 for j in range(4):
  for sign in [-1,1]:
   a=[0]*4;a[j]=sign*10;require(not classify(a));a[j]=sign*9.9999;require(classify(a))
 reject('missing_branch',lambda:classify([0,0,0]))
 cfg=obj('spice/inputs.json')['cases'];rv=obj('spice/results.json')
 def coverage(rv):
  require(set(rv)=={x['case'] for x in cfg} and len(rv)==8)
  for key,r in rv.items():require(r['rc']==0 and r['status']=='FAIL_MODEL' and r['samples']>0 and 'peaks'in r)
 coverage(rv);reject('empty',lambda:coverage({}));reject('missing_wave_case',lambda:coverage({k:x for k,x in rv.items()if k!='cap_loss'}))
 reject('aborted_zero_rc',lambda:coverage(dict(rv,refine=dict(rv['refine'],status='BLOCKED'))))
 reject('ng_error_rc',lambda:coverage(dict(rv,refine=dict(rv['refine'],rc=1))))
 wave=[]
 for key,r in rv.items():
  data=gzip.decompress((D/f'spice/{key}.dat.gz').read_bytes())
  require(sha(data)==r['wave_sha256'] and sha((D/f'spice/{key}.cir').read_bytes())==r['deck_sha256'])
  require(obj('log/ng_'+key+'.json')['rc']==0)
  lines=data.splitlines();require(len(lines)==r['samples']+1 and lines[0].split()[1:5]==[b'i_rb',b'i_rr',b'i_lb',b'i_lr'])
  vals=[[float(y)*1000 for y in row.split()[1:5]] for row in lines[1:]]
  pk=[max(z,key=abs) for z in zip(*vals)];require(not classify(pk))
  for j,t in enumerate(['rb','rr','lb','lr']):require(abs(abs(pk[j])-r['peaks'][t]['absolute_mA'])<1e-7)
  wave.append([key,*pk])
 def intact(w,expected):require(sha(w)==expected)
 reject('truncated_wave',lambda:intact(data[:-1],r['wave_sha256']))
 for j,t in enumerate(['RB','RR','LB','LR'],1):
  p='PCB'+('1'if j<3 else'2')+':';s=parts[p+'R_S'+str(j)]
  require(s['nets']=={'1':'VBAT_SW_'+t,'2':'CSA_IN_'+t})
  require(obj('POWER.json')['charge']['links'][t]['identity_hold']==(t in ('RR','LR')))
 require(len(obj('POWER.json')['charge']['cc'])==12 and max(z['grid_error_V']for z in obj('POWER.json')['comparator']['results'].values())<.000051)
 cad=obj('checks/assembly.json');require(len(cad['files'])==2 and cad['step_count']==25)
 for k,vv in cad['files'].items():intact((D/'mechanical'/k).read_bytes(),vv)
 require(set(cad['CAD'])&set(parts)==set(ledger['bodies']))
 for k,z in ledger['bodies'].items():
  b=cad['CAD'][k]['box'];d=sorted([b[j+3]-b[j]for j in range(3)])
  require(math.dist(d,sorted(z['mm']))<1e-5 and z['mpn']==parts[k]['part'])
 require(len(obj('DFM.json')['measurements'])==10)
 dfm=sum(len(x['after']['violations']) for x in ec['courtyard'].values())
 require(dfm==23 and ledger['actual_cash_CNY']==U and len(ledger['review'])==5 and all(not x['sent']for x in ledger['review']))
 for path in ['../a','a\\b','D:/p','/r','con.txt','a/.','abc ']:reject('path_'+path,lambda:unique([path]))
 reject('alias',lambda:unique(['X','x']));reject('duplicate_key',lambda:strict('{"x":1,"x":2}'))
 return dict(version=version,tests=dict(totals=sums,erc_errors=sum(er.values()),erc=er,drc_warnings=sum(dr.values()),warnings=dr,drc_unconnected=sums['unc'],parity_issues=0,courtyard_below_050=dfm,tb6_fail_cases=len(wave),history_TB6_fail='16/16',contact_permutations_not_validated=True,fpc_different_swaps_rejected=sum(swaps.values()),privacy_requirements=1280,additional_negatives_rejected=len(neg),release=False),fpc_negative=swaps,negative=neg,waves_signed_peak_mA=['case RB RR LB LR',*wave],safety_limit_symmetry='±10.0 rejected and ±9.9999 below limit on each of four channels, test of comparison only',status='Local consistency and fail-closed controls only. Native ERC DRC and TB6 fail. 73 previous tests not replayed. Prior 42/786 not central certification. Rechecked dependent FPC assignments and all unequal swaps.',release=False)
if __name__=='__main__':
 x=test();print(x['tests'])
 if '--record' in sys.argv:dump('JOINT_VALIDATION.json',x)
 else:assert x==obj('JOINT_VALIDATION.json')
