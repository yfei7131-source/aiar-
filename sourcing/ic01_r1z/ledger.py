from vendor import *
from collections import Counter,defaultdict
from decimal import Decimal as D
assert window==3
y=oldjson(0,'Y0_UNIFIED_REFDES_LEDGER.json')['rows']
assert len(y)==405 and len({a['uid'] for a in y})==405
Y1=oldjson(0,'Y1_PREFAULT_POWER_BOUNDARY.json')
q=oldjson(3,'X2_RFQ_EVIDENCE.json')
x0=oldjson(3,'X0_K2_BOM_AND_SUPPLY_LEDGER.json')
x1=oldjson(3,'X1_K2_CASH_COST_SCENARIOS.json')
c=oldjson(3,'FIXED_INPUT_INDEX.json')['fixed_raw_95_bom_commit']
path='sourcing/ic01_r1q/ROUTE_B_OPTION1_BOM_LEDGER.csv'
anchor=checked(3,c,path)
legacy=csvread(raw(3,path,c));assert len(legacy)==95
def candidate(a,var):
 r=a['refdes'];s=a['exact_mpn_or_unknown']
 if a['entity_type']!='PHYSICAL_MOUNTED_SMT':return 'NA','NON_COMPONENT'
 if r.startswith('U_CMP_'):return ('TLV9022DSGR' if var=='OD' else 'TLV9032DSGR'),'PINNED_VARIANT'
 if r in ['U38','U39','U40_G12','R_SHED_V1','R_SHED_V2']:return UNKNOWN,'CONFLICT'
 if re.match(r'^[0-9]',s) and s not in ('2450AT18A100E','7D040000E01'):return UNKNOWN,'PARAMETER_OR_GENERIC'
 if 'xxx' in s or s in ('CN-8PIN-MAG-QR-SET','Yageo RC0201 1%'):return UNKNOWN,'GENERIC_OR_PLACEHOLDER'
 return re.sub(r'^(Yageo |Murata |TI |ROHM |Toshiba )','',s).split(' (')[0],'INPUT_STRING'
ledger=[];groups=[];buy=[];stats={}
for var,n,placed,board in [('OD',367,357,[208,143,16]),('PP',363,353,[206,141,16])]:
 rows=[t for t in y if t['in_k2_'+var.lower()+'_unified']]
 assert len(rows)==n and [sum(t['board']=='PCB'+str(i) for t in rows) for i in range(1,4)]==board
 assert not any(t['refdes'].startswith(('C_SM_B','C_SP_B')) for t in rows)
 assert sum(t['refdes'].startswith(('C_COMP_','R_COMP_')) for t in rows)==8
 assert sum(t['refdes']=='C_U41_VDD' for t in rows)==1
 assert Counter(t['precision_0402_flag'] for t in rows if t['precision_0402_flag'].startswith('YES_'))=={'YES_DELTA_STAGE2':16,'YES_DELTA_SUPERVISOR':4,'YES_FORMAL_U19':2}
 refs=defaultdict(list);partrows=[]
 for t in rows:
  part,category=candidate(t,var)
  grade=sources.get(part,{}).get('grade','UNKNOWN')
  key=part if part not in (UNKNOWN,'NA') else t['uid']
  if category!='NON_COMPONENT':refs[key].append(t['uid'])
  partrows.append(dict(variant=var+'-'+str(n),uid=t['uid'],board=t['board'],ref=t['refdes'],design_qty=int(category!='NON_COMPONENT'),type=t['entity_type'],Y0_part=t['exact_mpn_or_unknown'],net_or_params=t['net_or_params'],package_input_only=t['native_pkg_xyz_mm_or_unknown'],candidate=part,classification=category,manufacturer_MPN=part if grade=='PRIMARY_MPN' else ('NA' if part=='NA' else UNKNOWN),evidence=grade if part!='NA' else 'NA',source=sources.get(part,{}).get('source',UNKNOWN),limits=sources.get(part,{}).get('detail',UNKNOWN),xyz_or_unknown=sources.get(part,{}).get('XYZ_mm',UNKNOWN),order_group=key,firm_MOQ='NA' if part=='NA' else UNKNOWN,verified_order_qty='NA' if part=='NA' else UNKNOWN,actual_purchased=0,order_cash_CNY=0 if part=='NA' else UNKNOWN))
 assert sum(len(l) for l in refs.values())==placed
 assert len(refs['TLV9022DSGR'])==(3 if var=='OD' else 1)
 assert len(refs.get('TLV9032DSGR',[]))==(0 if var=='OD' else 2)
 assert len(refs['TLV9002IDSGR'])==len(refs['GRM155R61A106ME44D'])==2
 for k,ls in sorted(refs.items()):
  def token_match(row):return re.search(r'(?<![A-Za-z0-9])'+re.escape(k)+r'(?![A-Za-z0-9])',row['mpn']) and 'REMOVED' not in row['mpn']
  hit=[r for r in legacy if token_match(r)]
  public=offers.get(k)
  # Grouping on the string does not confer substitutability or MOQ.
  tier=max(len(ls),public[1]) if public else UNKNOWN
  groups.append(dict(variant=var,group=k,design_pcs=len(ls),refs=' '.join(ls),Y0_legacy_token_matches_only=' | '.join(f"{r['bom_id']} design {r['qty_design']} opt_buy {r['buy_qty_opt']} old_CNY {r['line_cash_opt_cny']}" for r in hit) or UNKNOWN,published_lowest_tier=public[1] if public else UNKNOWN,example_buy_pcs=tier,example_excess=tier-len(ls) if public else UNKNOWN,public_unit_USD=public[2] if public else UNKNOWN,extension_USD=str(D(str(public[2]))*tier) if public else UNKNOWN,public_source=public[0] if public else UNKNOWN,actual_MOQ=UNKNOWN,order_total_CNY_tax_freight=UNKNOWN,purchased=0))
  if public:buy.append(groups[-1])
 stats[var]=dict(design=placed,non_component=n-placed,boards=board,evidence=dict(Counter(i['evidence'] for i in partrows)),classification=dict(Counter(i['classification'] for i in partrows)),partial_tier_USD=str(sum(D(r['extension_USD']) for r in buy if r['variant']==var)))
 ledger+=partrows
assert len(ledger)==730 and sum(r['design_qty'] for r in ledger)==710
table('Z0_MPN_AND_VENDOR_EVIDENCE_LEDGER.csv',ledger)
table('ORDER_GROUPS.csv',groups)
table('QUANTITY_BREAKS_NOT_QUOTES.csv',buy)
table('MANUFACTURER_DIMENSION_INDEX.csv',[dict(MPN_or_family=m,**d) for m,d in sorted(sources.items())])
dump('QUANTITY_AUDIT.json',dict(stats=stats,raw95=anchor,trace='Y0 exact_UID membership. Zero means no purchases made in this task. Unknown singletons are deliberately not pooled. USD subtotals neither full carts nor landed offers, variants mutually exclusive. Fixed legacy token matches only, no quantities adopted for unmatched or split strings.'))
print(stats)
