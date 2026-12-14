from core import *
from decimal import Decimal as V
def assess(uid):
 k=uid.split(':')[1]
 if k in ('U10','U25'):return '00 excluded at 4.35V. 03 only voltage separation. UVP/OCD timing and pack PCM unsigned.'
 if k.startswith('R_SHED_'):return 'NTC string rejected. VSYS to tap / tap to GND require linked ratio, hysteresis, thermal drift and threshold decision.'
 if k.startswith('C_FG'):return 'NTC cannot bypass gauge. Require 4.7u effective at bias, 10V, X5R, transient tolerance and land.'
 if k.startswith('Q_HP'):return 'Dual PNP requested. Complementary device excluded. PMBT3906VS 1E1 2B1 3C2 4E2 5B2 6C1 matches intended functions only. SOT666 land differs, gain and dynamics unproven.'
 if k in ('U14','U17','U30','U33'):return 'TLV9041 DCK pin numbering fits error amp 1 IN+, 2 V-, 3 IN-, 4 OUT, 5 V+. Comparator output on pin 1 incompatible. Confirm loop stability, net assignment and land.'
 if k in ('U27','U36'):return 'Wet logic. Verify polarity, hysteresis, output stage versus open-drain, pull domain and fail-off unpowered behavior.'
 if k in ('D3_WET','D3_DET'):return 'TVS not an NTC. Need DPY pad and return path, dynamic clamp vs IO limit, operating leakage and IEC test.'
 if k=='J_TAIL_3':return 'Plug property at a socket value, separate footprints and signed stack required. DP mates DS only after drawings and key orientation.'
 raise ValueError(k)
def qty(Q,M,S,a):return S*math.ceil(max(M,Q+a)/S)
def build():
 check()
 a=obj('FACT_COST.json');base={x['uid']:x for x in doc('FACT')['records'] if x['variant']=='OD-367'}
 bom=list(csv.DictReader(open('BOM_OD367.csv',encoding='utf8')))
 N=obj('ce2/native.json')['parts']
 assert len(base)==len(bom)==367 and len(N)==338 and set(N)-set(base)==set(a['native_legacy_only_keep_out_of_BOM'])
 assert set(base)-set(N)==set(a['not_yet_native'])
 groups=defaultdict(list);ledger=[];disputed=[]
 for r in bom:
  r['version']=version;uid=r['uid'];o=base[uid];n=N.get(uid);status=r['scope']
  if n:assert n['part']==r['native_value'] and n['land']==r['native_land']
  if uid in a['identity_quarantine']:
   row=a['identity_quarantine'][uid]
   assert n['property_mpn']=='UNKNOWN'
   disputed.append(dict(uid=uid,value=row['value'],disputed=row['mpn'],land=row['pkg'],assessment=assess(uid),release=False))
  if uid in a['not_yet_native']:action='HOLD exact pin/net and land. Trial only after C1-C3 approval'
  elif status=='IDENTITY_HOLD':action=assess(uid)
  elif status=='EXCHANGE_PARAMETER_DELTA':action='OD parameter/land differs. Retain copper until network, tolerances and model decision.'
  elif status=='BOARD_FEATURE':action='Board geometry, not purchasable'
  else:action='Inherited. Verify explicit value, rating, drawings, availability and quote.'
  key=r['ledger_exact_MPN'];group=key if key not in ('UNKNOWN','NA') and status!='IDENTITY_HOLD' else uid
  if r['assembly'].startswith('MOUNTED_'):groups[group].append(uid)
  r.update(verified_sku='UNKNOWN' if key!='NA' else 'NA',hold_reason=action,study_group=group)
  ledger.append(dict(uid=uid,od_target=r['target'],intent=o['original']['parameters'],pkg_target=o['original']['pkg_verbatim'],why=o['original']['exchange_reason'],state=status,pin_authority=o['electrical']['candidate_symbol_net'],native_land=r['native_land'],native_value=r['native_value'],native_xy_mm=n['at'][:2] if n else [],release=False,action=action))
 for uid in a['native_legacy_only_keep_out_of_BOM']:
  n=N[uid];k=n['ref'];why='Review old B_EN timing and startup devices separately. No verified replacement netlist.'
  if k.startswith('U'):why='Proposed dual comparator shares supply. Isolated comparator rails and open drain bias cannot be joined without a decision.'
  ledger.append(dict(uid=uid,od_target='EXCLUDED',intent=str(n['nets']),pkg_target='-',why=why,state='LEGACY_KEEP',pin_authority='native only',native_land=n['land'],native_value=n['part'],native_xy_mm=n['at'][:2],release=False,action='Preserve, no deletion or addition to OD cost.'))
 assert len(disputed)==19 and len(ledger)==383 and len({l['uid']for l in ledger})==383
 table('ce2/BOM.csv',bom);table('ce2/identity.csv',disputed);table('ce2/UID.csv',ledger)
 facts=[dict(key=k,quantity=len(v),uids='|'.join(v),pack_step=U,MOQ=U,tier_CNY=U,tax_included=U,freight=U,payment=U,verified=False) for k,v in sorted(groups.items())]
 assert sum(r['quantity']for r in facts)==357
 table('ce2/quote_input.csv',facts)
 sensitivities=[]
 for minimum,step,extras in [(1,1,0),(1,1,1),(5,1,0),(10,10,0)]:
  joint=sum(qty(len(g),minimum,step,extras) for g in groups.values())
  sep=sum(qty(q,minimum,step,extras) for g in groups.values() for q in Counter(u.split(':')[0]for u in g).values())
  sensitivities.append(dict(MOQ=minimum,pack_step=step,extra_each_group=extras,board_separate=sep,merged_if_same_signed_SKU=joint,units_avoided=sep-joint))
 qty0=sum(r['ledger_exact_MPN']=='UNKNOWN' for r in bom)
 assert qty0==217
 combos=[]
 for high in [20,11.5]:
  for low in [13.7,49.9]:
   combos.append(dict(top_k=high,bottom_k=low,V_tap_ratio=low/(high+low),ideal_VSYS_at_1p25=1.25*(1+high/low),native=(high,low)==(20,13.7),fit=False))
 cost=[]
 for r in a['cost_prior']:
  quote=V(r['model_Lab']);var=quote-390
  for cap in (2000,1500):
   cost.append(dict(case=r['variant_index'],reference_only=str(quote),cash_cap=cap,other_lines_max=cap-390,gap=str(quote-cap),cut_if_390_already_included_pct=round(float((quote-cap)/var)*100,3),min_cut_each_if_all_357_equal=str(((quote-cap)/357).quantize(V('0.0001'))) if r['variant_index']=='OD-367' else 'NA'))
 merged=Counter((r['target'],r['native_land']) for r in bom if r['ledger_exact_MPN']=='UNKNOWN')
 record('FACT.json',dict(version=version,scope='383 distinct UID = 322 shared + 45 absent + 16 kept legacy. BOM only 367 OD, no PP order lines. No fixture or proposal in BOM.',quantities=dict(Counter(r['scope']for r in bom)),unknown_exact=qty0,disputed=19,alternate_roles=a['five_conflicts'],divider_study=combos,body_height_delta=doc('ARCH')['mechanical']['OD_X1_height_reviews'],grouping='Known ledger strings only, identity holds per UID even where one historical SKU exists. No cross-channel pooling. Distinct from earlier 243 estimating groups. quote_input is an unsent worksheet.',study_groups=len(groups),unit_sensitivities=sensitivities,unknowns_ranked=[dict(label=k[0],land=k[1],count=v) for k,v in merged.most_common()],policy=a['policy'],historical_quotes=a['same_version_missing'],thresholds=cost,reserved=dict(consumables_including_validation=240,contingency=150),actual_cash=U,confirmed_new_quotes=0,RFQ_sent=0,order_released=False,disposition='BLOCKED',thermal=obj('ce2/DFM.json')['thermal'],credential_or_third_party_documents='not included'))
 print(len(groups),sensitivities,cost[:2])
if __name__=='__main__':build()
