"""Read-only consistency checks for the unapproved EVIDENCE-05 self-test."""
from fixed import *
from itertools import product
from decimal import Decimal
assert not master
reg=obj('EVIDENCE_01_REGISTER.json');idx=obj('EVIDENCE_01_SOURCE_INDEX.json')
q=obj('RFQ_01_05_READINESS.json');cash=obj('CASH_EVIDENCE_DELTA.json')
assert reg['task']==idx['task']==q['task']==cash['task']==task
variants=['OD-367','PP-363'];key=lambda r:(r['variant'],r['uid'])
a=rows(src(11));m=rows(src(10));links={key(r):r for r in a};me={key(r):r for r in m}
assert set(links)==set(me) and len(a)==len(m)==len(me)==730 and Counter(r['variant']for r in m)==dict(zip(variants,[367,363]))
assert len(idx['fixed'])==len(pins)==14
for i,triple in pins.items():
 t=idx['fixed']['I%02d'%i]
 assert tuple(t[k] for k in ('commit','path','blob'))==tuple(triple)
for h,t in idx['objects'].items():
 assert h==t['blob'] and t['rc']==0 and re.fullmatch('[0-9a-f]{40}',t['commit'])
 assert t['commit'] in {c for c,_,_ in pins.values()}
 assert t['cmd'][-1]==t['commit']+':'+t['path']
assert all(t['matches'] for t in idx['manifest_checks'])
assert {r['object_blob'] for r in idx['manifest_checks']}=={h for h,v in idx['objects'].items() if not v['path'].endswith('/MANIFEST.json')}
print('PASS pinned objects and manifest binding',len(idx['objects']),len(links),'unique variant+uid keys')
raw=obj('PUBLIC_ACCESS_LOG.json')
for k,p in idx['public'].items():
 assert p['url'].startswith('https://')
 if p['raw_sha256']==U:continue
 t=raw[k]
 assert t['sha256']==p['raw_sha256'] and t['http']==200 and re.fullmatch('[0-9a-f]{64}',t['sha256'])
 assert t.get('pages',0)>0 or (t['hits'] and all(t['hits'].values()))
ti=idx['public']['ESD-TI']
assert ti['raw_sha256']==idx['objects'][ti['fixed_raw_blob']]['sha256']
def check_keys(link):
 assert set(link)==set(variants) and any(link.values())
 for v,ids in link.items():
  assert len(set(ids))==len(ids) and all((v,i) in links for i in ids)
def check_src(x):
 assert x['sources'] and set(x['sources']) <= set(idx['public'])|set(idx['fixed'])
assert len(reg['items'])==len({t['id'] for t in reg['items']})==7
for item in reg['items']:
 check_keys(item['uid_links']);check_src(item)
 assert item['gate']=='WAIT_EVIDENCE' and item['guarantee_for_HALO']==U and item['blocking']
 if item['id'].startswith('TLV') or item['id']=='C_LOC':
  assert {(v,i) for v,ids in item['uid_links'].items() for i in ids}=={k for k,t in links.items() if t['candidate'] in item['MPNs']}
g={it['MPN']:it for it in reg['manufacturer_drawings']};pts=reg['dimension_links']
assert len(g)==5 and len(pts)==len({key(t) for t in pts})==32
assert {key(t) for t in pts}=={k for k,t in links.items() if t['candidate'] in g}
for t in pts:
 v,u=key(t);spec=g[t['MPN']];check_src(spec)
 assert spec['MPN']==links[v,u]['candidate'] and u in spec['applies'][v]
 assert spec['max_XYZ_mm']==[x[1] for x in spec['body_XYZ_mm']]
 old=me[v,u]['X1_z_mm'];d=t['delta_component_minus_old_mm']
 if old in (U,'NA',''):assert d==U and t['result']=='NO_COMPARABLE_BOUND'
 else:
  assert Decimal(str(spec['max_XYZ_mm'][2]))-Decimal(old)==Decimal(str(d))
  assert (d>0)==(t['result']=='RECHECK_HEIGHT')
assert sum(p['result']=='RECHECK_HEIGHT' for p in pts)==10
print('PASS UID, source and XYZ limits',Counter((p['variant'],p['result']) for p in pts))
gap=reg['stress_gap'];seq=gap['Z_records']
orig={(s['id'],r['cell']):r for s in doc(8)['surges'] for r in s['branch']}
assert set(orig)=={(r['fixed_id'],r['cell_tag'])for r in seq} and len(orig)==len(seq)==16
for f,k in [('peak_positive_mA','fwd_mA'),('peak_reverse_abs_mA','reverse_mA'),('positive_integral_uC','positive_uC'),('positive_A2s','positive_A2s')]:
 for r in seq:
  prev=orig[r['fixed_id'],r['cell_tag']]
  assert r['variant'].startswith(r['fixed_id'][:2]) and abs(prev[k]-r[f])<1e-6 and r['absolute_lt_10mA']==prev['absolute_all_direction_lt10']
 w=gap['maxima_with_provenance'][f]
 assert w in seq and w[f]==max(r[f] for r in seq)
assert reg['physical']==reg['independent']=='NOT_RUN'
print('PASS 16 archived model records with matching branch and case. No model execution or safety approval.')
channel=obj('CHANNEL_CHECK.json');assert channel['sent']==channel['private_upload']==0 and channel['project_sender']=='UNVERIFIED'
assert len([op for op in channel['operations'] if op.get('result')==0])==3
assert len(q['groups'])==len(cash['rfq_terms'])==5 and q['status']=='WAIT_SEND'
sections=re.split(br'(?m)(?=^## <a id="rfq-\d\d">)',src(13))[1:]
for i,(r,t,old) in enumerate(zip(q['groups'],cash['rfq_terms'],doc(12)['rfq']['groups'])):
 assert r['id']==old['rfq_id']==t['rfq']=='RFQ-%02d'%(i+1)
 assert r['raw_section_sha256']==sha(sections[i]) and r['bom_ids']==t['bom_ids']==old['bom_ids']
 assert r['status']=='WAIT_SEND' and not r['sent_in_this_run'] and not r['private_files']
 assert r['sender_authorization']==r['lawful_outbound_account']=='UNVERIFIED' and r['receipt']==r['reply']==r['firm_quote']==U
 assert idx['public'][r['public_source']]['url']==r['page']
 check_keys(r['uid_context'])
 assert r['review_text_only'] and not re.search(r'https?://|@|HALO|\.kicad|\.zip|\.step|1742|93\.198|PP_bounce|OD_bounce|mA²|I²t|8\.054',str(r['review_text_only']),re.I)
 assert t['orders_this_run']==0 and all(t[k]==U for k in ('quote_id','order_receipt','MOQ','order_quantity_for_cash','unit_price','currency','vat_rate','freight','valid_until','payable_CNY'))
print('PASS five text-only review groups, zero messages sent, no terms converted into a purchase')
assert cash['policy']['fixed_consumables']==240 and cash['policy']['reserve']==150
assert cash['cash_CNY']==cash['reprice_delta_CNY']==U and not cash['binding_changes'] and not cash['orders_placed'] and not cash['payments']
assert (cash['hard_CNY'],cash['goal_CNY'])==(2000,1500)
cases=cash['same_version_cases']
assert len(cases)==8 and {(t['board'],t['pack'],t['mode'])for t in cases}==set(product(variants,['PACK-142','PACK-149'],['Lab','AXI']))
assert all(t['gate']=='BLOCKED' and t['verified_payable_CNY']==U for t in cases)
assert all(not x['admitted_to_cash'] and x['price_at_5']==x['price_at_3']==x['MOQ']==U for x in cash['new_price_evidence'])
assert {t['variant_index']:t['model_Lab'] for t in cash['conditional_reference_only']}=={'OD-367':'2636.89','PP-363':'2660.19'}
print('PASS exclusion of unquoted volume pricing and preservation of 8 blocked cash cases. Self-check only.')
