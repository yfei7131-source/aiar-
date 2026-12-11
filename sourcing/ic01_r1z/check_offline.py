"""Record the offline chain, verification runs and exit status. No suppliers or other branches are contacted."""
from preflight import *
assert not (here/'delivery').exists()
docs=obj('PRIMARY_DOCUMENT_PROBES.json')
assert len(docs)==16 and not [k for k,v in docs.items() if v.get('error')]
assert len([v for v in docs.values() if 'commit' in v])==4
assert len([v for v in docs.values() if v.get('status')==200])==12
def inputs():
 fp=obj('FIXED_INPUT_INDEX.json')
 ref=obj('QUANTITY_AUDIT.json')['raw95']
 assert (ref['commit'],ref['blob'])==('6d60306845c8e6fa84b16c3ff779da9f82477dc3','532159c9402b8e9b477eb0b48aa1724713f9e440')
 assert ref==checked(3,ref['commit'],ref['path'],ref['blob'])
 if ref not in fp['files']:fp['files'].append(ref)
 dump('FIXED_INPUT_INDEX.json',fp)
logs=[]
for f in ['ledger.py','evidence.py','cash.py','quote_gate.py']:
 l=cmd(['python','-B',f]);logs.append(l);dump('OFFLINE_RUN.json',logs);assert l['rc']==0,l
inputs()
z=csvread(Path('Z0_MPN_AND_VENDOR_EVIDENCE_LEDGER.csv').read_bytes())
a,b=[{t['uid']:t for t in z if t['variant']==name} for name in ['OD-367','PP-363']]
assert len(a)==367 and len(b)==363 and set(a)-set(b)=={'PCB1:R_PU_RB','PCB1:R_PU_RR','PCB2:R_PU_LB','PCB2:R_PU_LR'}
assert set(b)<=set(a) and {k for k in b if a[k]['candidate']!=b[k]['candidate']}=={'PCB1:U_CMP_R','PCB2:U_CMP_L'}
assert all(t['manufacturer_MPN']=='UNKNOWN' for t in z if t['design_qty']=='1' and t['evidence']!='PRIMARY_MPN')
assert all(t['order_cash_CNY']=='0' for t in z if t['design_qty']=='0')
assert all(t['order_cash_CNY']==t['verified_order_qty']=='UNKNOWN' for t in z if t['design_qty']=='1')
assert all(sum(row['candidate']=='RB521CM-30T2R' for row in data.values())==11 for data in [a,b])
assert all(sum(row['Y0_part']=='4.7k_1pct' for row in data.values())==2 for data in [a,b])
assert all(t['gate']=='BLOCKED' for t in obj('SAME_VERSION_CASH_GATE.json')['cases'])
s=csvread(Path('CONDITIONAL_SCENARIOS.csv').read_bytes())
for t in s:
 from decimal import Decimal as d
 assert sum(d(t[k]) for k in ('raw95','X0_delta','overseas_before','lever_delta','rebalance'))==d(t['model_Lab'])
 assert d(t['model_Lab'])>2000 and d(t['model_AXI_instead'])==d(t['model_Lab'])+d('77.70') and t['true_cash']=='UNKNOWN'
print('PASS scope & arithmetic checks only',len(a),len(b),len(s),len(logs),'No supplier gate passed.')
