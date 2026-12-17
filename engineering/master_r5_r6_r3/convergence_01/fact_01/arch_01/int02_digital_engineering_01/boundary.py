"""Residuals from immutable native waveform rows and reconciliation of actual OD price groups."""
from ed import *
import gzip
from decimal import Decimal as Dec
def rollout():
 fields=defaultdict(list)
 for t in csv.DictReader((D/'BOM_OD367.csv').open(encoding='utf8')):
  if t['assembly'].startswith('MOUNTED'):fields[t['group']].append(t)
 assert len(fields)==243
 rows=[]
 for name,group in sorted(fields.items()):
  names={r['ledger_exact_MPN'] for r in group};names.discard(U)
  hold=[r['uid']for r in group if r['scope']!='FORMAL_SOURCE_MATCH' or r['ledger_exact_MPN']==U]
  rows.append(dict(group_key=name,uid='|'.join(sorted(t['uid']for t in group)),design_units=sum(int(t['design_qty']) for t in group),ledger_MPN_candidates='|'.join(sorted(names)) or U,unresolved_uid='|'.join(sorted(hold)) or '-',history_unknown_count=sum(t['history_unconfirmed']=='True'for t in group),change_or_identity_review=len(hold),quote_status='WAIT_EVIDENCE',authorized_order=False))
 assert sum(t['design_units'] for t in rows)==357 and sum(t['history_unknown_count']for t in rows)==221
 table('REPRICE_OD.csv',rows)
 p=obj('FACT_COST.json');policy=p['policy']
 fixed=policy['fixed_consumables']+policy['reserve'];assert fixed==390
 historical={}
 for r in p['cost_prior']:
  subtotal=Dec(r['model_Lab'])-fixed
  historical[r['variant_index']]=dict(variable_proxy_only_CNY=str(subtotal),required_legacy_delta_to_hard_CNY=str(subtotal-(2000-fixed)),fraction_reduction_of_variable_pct=str(((1-Dec(2000-fixed)/subtotal)*100).quantize(Dec('.01'))),required_legacy_delta_to_goal_CNY=str(subtotal-(1500-fixed)))
 return dict(group_count=len(rows),groups_with_missing_position_or_identity=sum(q['change_or_identity_review']>0 for q in rows),units_requiring_resolution=sum(q['change_or_identity_review']for q in rows),pricing='Group key from ledger is not exact MPN. No aggregation for ordering. Signed quantity breaks, remaining resolved identifiers, PCB assembly, test, shipping and tax still required even for other lines. Do not net spares or assume equivalent packages.',historical_only=historical,additional_delta='Normalize split-paste NRE per quote only once. Compare combined approved channels for 4 board + 2 dock chargers to separate MOQ and freight. No dock units in this table. Require same reel, terms and approval. Keep 2+2 protections, no threshold substitution. Reprice all 260 PACK142 Lab groups including non-board items. AXI alternate only.',actual_cash_CNY=U,released=False)
def wire():
 outp={}
 for key,g in obj('spice/results.json').items():
  wave=gzip.decompress((D/'spice'/(key+'.dat.gz')).read_bytes())
  assert sha(wave)==g['wave_sha256']
  deck=(D/'spice'/(key+'.cir')).read_text()
  z=[tuple(map(float,r.split()))for r in wave.splitlines()[1:]]
  def integrate(y):return sum((y[j]+y[j+1])*.5*(q[0]-p[0])for j,(p,q) in enumerate(zip(z,z[1:])))
  q={}
  for i,k in enumerate(['rb','rr','lb','lr'],1):
   ohm=float(re.search(r'(?m)^R_'+k+' .*? ([0-9.]+)$',deck)[1]);E=g['spec']['OCV'][i-1]
   cur=[x[i]for x in z]
   err=max(abs(E-t[8+i]-t[i]*ohm) for t in z)
   src=1e6*integrate([E*y for y in cur]);loss=1e6*ohm*integrate([y*y for y in cur]);sample=max(z,key=lambda t:abs(t[i]))
   delta=src-loss-g['peaks'][k]['net_terminal_uJ']
   q[k]=dict(cell_proxy_ohm=ohm,source_uJ=src,cell_ohmic_loss_uJ=loss,unaccounted_uJ=delta,KVL_max_abs_V=err,signed_worst_mA=sample[i]*1000,at_us=sample[0]*1e6,positive_peak_after_first_left_make_mA=1000*max(t[i]for t in z if t[0]>=.0003),positive_peak_pre_event_mA=1000*max(t[i]for t in z if t[0]<.000298))
   if g['spec']['left_stuck_open']:q[k]['positive_peak_after_first_left_make_mA']='NO_LEFT_MAKE'
  outp[key]=dict(branch=q,max_abs_KVL_V=max(v['KVL_max_abs_V']for v in q.values()),proxy_resistive_uJ=sum(t['cell_ohmic_loss_uJ'] for t in q.values()),worst_uJ_residual=max(abs(v['unaccounted_uJ'])for v in q.values()),interval_us=(z[-1][0]-z[0][0])*1e6)
 assert len(outp)==8
 return outp
if __name__=='__main__':
 c=rollout();w=wire()
 print(c['groups_with_missing_position_or_identity'],c['units_requiring_resolution'],c['historical_only'])
 print(max(t['max_abs_KVL_V'] for t in w.values()),max(t['worst_uJ_residual'] for t in w.values()),w['stagger']['proxy_resistive_uJ'])
 dump('BOUNDARY_CHECKS.json',dict(version=version,source_model='Same four Thevenin test sources as decks. KVL residual E - Vterminal - I*R. Source energy minus resistor heat minus net terminal energy. Pre-event interval is 290 to 298 us exclusive of early shed. After left control ramp starts at 300 us unless stuck open. These currents are branch fixture proxies only. No SOA, PCB current, actual DCIR, thermal steady state, trip time or temperature guarantee.',energy=w,procurement=c))
