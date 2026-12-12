"""ARCH-01 research-only candidate. Retains ordered row checks from fixed
validator 92f9b6c94a13d31c36e34a5ac545dab51de1bf1d. No import of the old executable.
Usage: python -I -B validate_fact_ledger_candidate.py [-] [--facts DIR]
DIR holds the frozen CONV-01 ledger, conflicts and source index. With '-' JSON comes
from stdin. The default facts root is the parent (or this script's folder for an
isolated replay with the three files). No network, checkout, or mutation.
"""
import sys,json,re,math,hashlib,argparse
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent
FACTS=D if (D/'FACT_01_SOURCE_INDEX.json').is_file() else D.parent
PINS={
  "FACT_01_LEDGER.json": "f22c08a7cc6cddff1408362e5ce4bf50d35ddefb966200fe09d99488740af8a0",
  "FACT_01_CONFLICTS.json": "506866bae793bf45ffd095cf7476dc266da40aaccb81dc31db4cc9c403073a06",
  "FACT_01_SOURCE_INDEX.json": "ea4ec1499dcafa6b4b7b8097ccbc2c540e8e2a27523f90fa45582c176e9a2a3e"
}
TASK='HALO-CONV-01-FACT-00'
SCOPE="K2 exchange candidates only. Inherited part evidence scoped to name; NRND four positions now identified from manufacturer listing, no order release. Historical engineering flags never authorize purchase. UNKNOWN is not zero. Electrical pin/net references and deduplicated drawings resolve through FACT_01_SOURCE_INDEX."
def no_dups(pairs):
 out={}
 for k,v in pairs:
  require(k not in out,'DUPLICATE_JSON_KEY')
  out[k]=v
 return out

def invalid_constant(_):
 raise ValueError('NONFINITE_JSON')

def parse(b):
 return json.loads(b,object_pairs_hook=no_dups,parse_constant=invalid_constant)

def read(n):
 body=(FACTS/n).read_bytes()
 require(hashlib.sha256(body).hexdigest()==PINS[n],'ANCHOR_DIGEST '+n)
 return parse(body)

def compare(got,expected,path):
 # Type identity matters: Python treats False, 0 and 0.0 as equal.
 require(type(got) is type(expected),'TYPE '+path)
 if isinstance(expected,dict):
  require(got.keys()==expected.keys(),'KEYS '+path)
  for key in expected:compare(got[key],expected[key],path+'.'+key)
 else:
  code='VALUE '+path
  if '.historical_missing_breakdown.' in path:code='HISTORY_CLASSES'
  if path.endswith('.audit.current_missing_name'):code='MISSING_MPN_COUNT'
  require(got==expected,code)

def recount(rows,refs):
 # Mirror fixed build.py. Non-component board counts intentionally omit empty bins.
 hist=[x for x in rows if x['history_unconfirmed']]
 by_board={label:dict(Counter(x['board'] for x in rows if x['design_qty']==q))
           for label,q in [('mounted',1),('non_component',0)]}
 audit=dict(historical_missing=len(hist),
            current_missing_name=sum(x['design_qty']==1 and x['exact_MPN']=='UNKNOWN' for x in rows),
            symbol_net_provenance=sum(refs.get(x['uid'],{}).get('crosscheck')=='MATCH' for x in rows),
            three_axis_body_limits=sum(x['design_qty']==1 and all(a!='UNKNOWN' for a in x['geometry']['body_max_XYZ']) for x in rows),
            source_value_changed=sum(x['electrical']['scope']=='EXCHANGE_PARAMETER_DELTA' for x in rows))
 a=sum(x['order_approval'] for x in rows)
 b=sum(x['procurement']['approved'] for x in rows)
 require(a==b==0,'PRODUCTION_SELECTION')
 return dict(counts=by_board,audit=audit,
             historical_missing_breakdown=dict(Counter(x['classification'] for x in hist)),order_releases=a)

def require(ok,code):
 if not ok:raise ValueError(code)
def stamp(row):
 return hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def validate(data):
 require(type(data) is dict and set(data)=={'task','scope','summary','records'},'TOP_KEYS')
 require(data['task']==TASK,'TASK')
 require(data['scope']==SCOPE,'SCOPE')
 require(type(data['records']) is list,'RECORD_LIST')
 I=read('FACT_01_SOURCE_INDEX.json');C=read('FACT_01_CONFLICTS.json')
 require(I['task']==C['task']==TASK,'ANCHOR_TASK')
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
  require(type(row['history_unconfirmed']) is bool,'HISTORY_TYPE')
  if ref.startswith('U_CMP_'):
   require(m==('TLV9022DSGR' if v=='OD-367' else 'TLV9032DSGR'),'CROSS_VARIANT')
  require(not ref.startswith(('C_SM_B','C_SP_B','R_LOC_')) and 'VIRTUAL' not in row['entity'],'VIRTUAL_BUY')
  require(type(q) is int and q in [0,1] and pr['design_qty']==q and type(pr['design_qty']) is int,'BAD_QTY')
  require(row['unit']=='pcs' and g['unit']=='mm','BAD_UNIT')
  require(q==int(row['entity']=='PHYSICAL_MOUNTED_SMT'),'BAD_QTY')
  if not q:require(pr['order_qty']==0 and pr['cash_CNY']==0 and m=='NA' and pr['group']=='NA','VIRTUAL_BUY')
  else: require(pr['order_qty']=='UNKNOWN' and pr['cash_CNY']=='UNKNOWN' and pr['MOQ']=='UNKNOWN','UNSUPPORTED_BUY')
  require(pr['approved'] is False and row['order_approval'] is False and e['decision']=='NO_PRODUCTION_SELECTION','PRODUCTION_SELECTION')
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
 require(type(data['summary']) is dict and data['summary'].keys()==V.keys(),'SUMMARY_VARIANTS')
 for v,(ns,qs) in V.items():
  r=[x for x in records if x['variant']==v]
  require({t['uid'] for t in r}==set(expected[v]),'MEMBERSHIP')
  require([sum(x['board']=='PCB'+str(i) for x in r) for i in [1,2,3]]==ns,'BOARD')
  require([sum(x['design_qty'] for x in r if x['board']=='PCB'+str(i)) for i in [1,2,3]]==qs,'MOUNTS')
  prior=[t for t in r if t['history_unconfirmed']]
  require(len(prior)==221 and all(t['design_qty']==1 for t in prior),'HISTORY')
  compare(data['summary'][v],recount(r,refs),'summary.'+v)
  require(sum(x['electrical']['scope']=='CONFLICT' for x in r)==5,'CONFLICT_SET')
  require(sum(x['refdes'].startswith(('C_COMP_','R_COMP_')) for x in r)==8 and sum(x['refdes']=='C_U41_VDD' for x in r)==1,'RETAIN')
 require(set(expected['OD-367'])-set(expected['PP-363'])=={'PCB1:R_PU_RB','PCB1:R_PU_RR','PCB2:R_PU_LB','PCB2:R_PU_LR'},'PP_DELTA')
 return 'PASS 730 keys, 710 mounts, 20 noncomponents, 221/221 historical positions, 5 conflict groups, source bindings'
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('stdin',nargs='?',choices=['-'])
 parser.add_argument('--facts',type=Path,default=FACTS)
 opt=parser.parse_args()
 FACTS=opt.facts
 try:
  value=parse(sys.stdin.buffer.read()) if opt.stdin else read('FACT_01_LEDGER.json')
  print(validate(value))
 except (ValueError,KeyError,TypeError,IndexError,AttributeError,OverflowError,RecursionError,OSError) as exc:
  print('REJECT',str(exc),file=sys.stderr)
  sys.exit(2)
