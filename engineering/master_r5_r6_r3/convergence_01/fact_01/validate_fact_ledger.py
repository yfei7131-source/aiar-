"""Offline validation. Run in the artifact root. No Git working tree or network required."""
import sys,json,re,math,hashlib
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent
def read(n):return json.loads((D/n).read_bytes())
def require(ok,code):
 if not ok:raise ValueError(code)
def stamp(row):
 return hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def validate(data):
 I=read('FACT_01_SOURCE_INDEX.json');C=read('FACT_01_CONFLICTS.json')
 parts=I['part_index'];refs=I['electrical_by_uid'];objects=I['objects']
 expected=I['source_binding']
 V={'OD-367':([208,143,16],[201,140,16]),'PP-363':([206,141,16],[199,138,16])}
 conflicts={'U38','U39','U40_G12','R_SHED_V1','R_SHED_V2'}
 require(len(C['groups'])==5 and {x['id'] for x in C['groups']}==conflicts and all(x['selected_MPN']==x['selected_value']=='UNKNOWN' for x in C['groups']),'CONFLICT_SET')
 seen=set();records=data['records'];n=0
 for row in records:
  v=row['variant'];u=row.get('uid');ref=row['refdes'];k=(v,u)
  require(u and u==row['board']+':'+ref,'MISSING_UID')
  require(k not in seen,'DUPLICATE_KEY');seen.add(k)
  require(v in V and u in expected[v],'CROSS_VARIANT')
  e=row['electrical'];m=row['exact_MPN'];g=row['geometry'];q=row['design_qty'];pr=row['procurement']
  if ref.startswith('U_CMP_'):
   require(m==('TLV9022DSGR' if v=='OD-367' else 'TLV9032DSGR'),'CROSS_VARIANT')
  require(not ref.startswith(('C_SM_B','C_SP_B','R_LOC_')) and 'VIRTUAL' not in row['entity'],'VIRTUAL_BUY')
  require(type(q) is int and q in [0,1] and pr['design_qty']==q and type(pr['design_qty']) is int,'BAD_QTY')
  require(row['unit']=='pcs' and g['unit']=='mm','BAD_UNIT')
  require(q==int(row['entity']=='PHYSICAL_MOUNTED_SMT'),'BAD_QTY')
  if not q:require(pr['order_qty']==0 and pr['cash_CNY']==0 and m=='NA' and pr['group']=='NA','VIRTUAL_BUY')
  else: require(pr['order_qty']=='UNKNOWN' and pr['cash_CNY']=='UNKNOWN' and pr['MOQ']=='UNKNOWN','UNSUPPORTED_BUY')
  require(not pr['approved'] and not row['order_approval'] and e['decision']=='NO_PRODUCTION_SELECTION','PRODUCTION_SELECTION')
  require(row.get('classification')!='CONFIRMED' and row.get('status')!='CONFIRMED','UNSUPPORTED_CONFIRMED')
  if m not in ('NA','UNKNOWN'):
   require(m in parts and parts[m]['level'] in ('PRIMARY_MPN','PRIMARY_LISTING_NRND') and row['drawing']['part_index']==m,'PARAM_AS_MPN')
   require(parts[m]['source'] in I['sources'] and row['manufacturer']==parts[m]['maker']!='UNKNOWN' and parts[m]['source']==row['drawing']['source_key'],'UNSUPPORTED_CONFIRMED')
  if ref in conflicts:require(m=='UNKNOWN' and e['conflict_group']==ref and e['scope']=='CONFLICT','CONFLICT_OVERRIDE')
  require(len(g['body_max_XYZ'])==len(g['tolerance_intervals_XYZ'])==3,'DIMENSION')
  for a,b in zip(g['body_max_XYZ'],g['tolerance_intervals_XYZ']):
   valid=lambda x:x=='UNKNOWN' or type(x) in (float,int) and math.isfinite(x) and x>0
   require(valid(a) and isinstance(b,list) and len(b)==2 and all(valid(x) for x in b) and b[1]==a and (b[0]=='UNKNOWN' or (a!='UNKNOWN' and b[0]<=a)),'LIBRARY_AS_XYZ')
  require(row['source_rows']['Y0_origin_blob'] in objects,'NO_TRACE')
  if e['symbol_pin_net_key']!='UNKNOWN':
   require(e['symbol_pin_net_key']==u and u in refs,'NO_TRACE')
   if q:require(refs[u]['crosscheck']=='MATCH' and refs[u]['sch_symbol']!='UNKNOWN','NO_TRACE')
  require(stamp(row)==expected[v][u],'SOURCE_BINDING')
  n+=q
 require(len(records)==730 and n==710,'TOTAL')
 for v,(ns,qs) in V.items():
  r=[x for x in records if x['variant']==v]
  require({t['uid'] for t in r}==set(expected[v]),'MEMBERSHIP')
  require([sum(x['board']=='PCB'+str(i) for x in r) for i in [1,2,3]]==ns,'BOARD')
  require([sum(x['design_qty'] for x in r if x['board']=='PCB'+str(i)) for i in [1,2,3]]==qs,'MOUNTS')
  prior=[t for t in r if t['history_unconfirmed']]
  require(len(prior)==221 and all(t['design_qty']==1 for t in prior),'HISTORY')
  require(dict(Counter(x['classification'] for x in prior))==data['summary'][v]['historical_missing_breakdown'],'HISTORY_CLASSES')
  require(sum(x['exact_MPN']=='UNKNOWN' for x in r)==data['summary'][v]['audit']['current_missing_name'],'MISSING_MPN_COUNT')
  require(sum(x['electrical']['scope']=='CONFLICT' for x in r)==5,'CONFLICT_SET')
  require(sum(x['refdes'].startswith(('C_COMP_','R_COMP_')) for x in r)==8 and sum(x['refdes']=='C_U41_VDD' for x in r)==1,'RETAIN')
 require(set(expected['OD-367'])-set(expected['PP-363'])=={'PCB1:R_PU_RB','PCB1:R_PU_RR','PCB2:R_PU_LB','PCB2:R_PU_LR'},'PP_DELTA')
 return 'PASS 730 keys, 710 mounts, 20 noncomponents, 221/221 historical positions, 5 conflict groups, source bindings'
if __name__=='__main__':
 try:
  d=json.loads(sys.stdin.buffer.read() if len(sys.argv)>1 and sys.argv[1]=='-' else (D/'FACT_01_LEDGER.json').read_bytes())
  print(validate(d))
 except (ValueError,KeyError,TypeError,IndexError) as e:
  print('REJECT',str(e),file=sys.stderr);sys.exit(2)
