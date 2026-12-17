"""Consistency checks of exported research records, not central acceptance."""
from fixed_arch import *
from decimal import Decimal
review=obj('ARCH_01_REVIEW.json');plan=obj('MVP_VALIDATION_PLAN.json')
idx=obj('SOURCE_INDEX.json');tests=obj('VALIDATION_RESULTS.json')
assert review['task']==plan['task']==idx['task']=='HALO-ARCH-01'
for p in ad['fixed']:
 assert p['blob']==idx['fixed']['I%02d'%p['id']]['blob']
for i in range(1,6):
 p=pins[i];name=Path(p['path']).name
 assert sha((D.parent/name).read_bytes())==p['sha256']
assert tests['candidate_sha256']==sha((D/'validate_fact_ledger_candidate.py').read_bytes())
t=tests['tests'];cand=[z for z in t if z['executable']=='candidate']
assert tests['all_expected'] and tests['candidate_passed']==tests['candidate_total']==len(cand)==78
assert len({x['input_sha256']for x in cand})==len(cand)
assert all(x['ok'] and x['rc']==x['expected_rc']for x in t)
assert [x['rc']for x in cand]==[0]+[2]*77
orig=doc(5)['tests']
assert len(orig)==16 and all((x['input_sha256'],x['rc'],x['stderr'].strip())==(y['input_sha256'],y['rc'],y['stderr'].strip())for x,y in zip(cand,orig))
assert {x['input_sha256']for x in t if x['group']=='legacy_observed' and x['rc']==0}=={x['input_sha256']for x in t if x['group']=='central3' and x['rc']==2}
print('A0-A1: 15 pins. Original 5 local FACT files unchanged. 16 exact prior input digests and exit semantics. 3 identical-input reversals. 78 distinct candidate checks.')
ledger=doc(1)['records'];valid={(r['variant'],r['uid']):r for r in ledger}
f=review['function_map'];blocks=f['blocks']
for k,b in blocks.items():
 for row in b['bindings']:
  for v in V:
   assert valid[v,row['uid']]['exact_MPN']==row['MPN_'+v[:2]]
assert len(valid)==730
assert [t['id']for t in f['functions']]==[v['id']for v in doc(10)['functions']]
assert [r['study'] for r in review['comparison_matrix']if r['existing_candidate']]==V
assert len(review['comparison_matrix'])==8
assert all(not r['release'] and set(r['actual_same_version'].values())=={U} for r in review['comparison_matrix'])
for v in V:
 stat=review['inventory']['by_variant'][v]
 assert stat['mounts']==sum(int(t['design_qty'])for t in ledger if t['variant']==v)
 assert sum(stat['scope_counts'].values())==int(v.split('-')[1])
assert len(review['charge']['channels'])==4 and sorted(x['policy_V']for x in review['charge']['channels'])==[4.2,4.2,4.35,4.35]
assert all(r['5'].startswith('DET_') and r['7']=='GND' for r in review['ports']['pogo'].values())
for r in review['power']['TB6']['terminal_necessary_condition']:
 assert r['TB6_strict_upper_mW']==10*r['n']*r['OCV_V']<r['archived_terminal_mW']
assert len(review['power']['voltage']['fixed_points'])==8
print('A2: 14/14 Z0 entries. 2 variant bindings per mapped UID. 4 charging channels. 4 conditional bounds. 8 options, no new active candidate.')
assert {q['id'] for q in review['evidence_queue']}=={r['id']for r in doc(6)['items']}|{'OD_Z10','NRND'}
assert len(review['mechanical']['OD_X1_height_reviews'])==10 and len(review['mechanical']['NRND_shared'])==4
assert len(plan['suites'])==6
seen=set();covers=set()
for s in plan['suites']:
 assert set(s['depends'])<=seen and set(s['blocks'])<=set(blocks)
 assert len(s['accept'])>=2 and s['input'] and s['output'] and s['stop'] and s['result']=='NOT_RUN'
 assert len(s['stages'])==3 and all(s['stages'].values())
 seen.add(s['key']);covers.update(s['covers'])
assert covers=={f['id'] for f in f['functions']}
for name,ref in idx['new_primary'].items():
 if name=='eda':assert ref['native']=='NOT_RUN'
 else:assert ref['sha256']==obj('DOCUMENT_PROBES.json')[name]['raw_sha256']!=U
assert len(idx['additional'])==10
assert not review['limitations']['formal_routing_authorized'] and not review['power']['new_simulation']
assert all(g['status']=='WAIT_SEND' for g in doc(9)['groups'])
assert not doc(8)['binding_changes'] and doc(8)['cash_CNY']==U
print('A3-A4: 6 planned suites cover 14 function references. 7 primary gaps plus NRND and Z reviews. 6 public/archived source hashes, CLI digest unavailable. RFQ remains WAIT_SEND, actual cash UNKNOWN.')
print('SELF-CHECK ONLY. Central P1 stays OPEN. No physical or independent testing.')
