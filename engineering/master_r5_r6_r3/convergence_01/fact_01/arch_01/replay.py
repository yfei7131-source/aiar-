"""Offline replay of frozen inputs with single changes in memory. No modified ledger saved."""
import json,hashlib,sys,subprocess as sp,time,collections,argparse
from pathlib import Path
from copy import deepcopy
D=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--facts',type=Path,default=D.parent)
F=p.parse_args().facts.resolve()
assert not sys.flags.optimize
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf8')
A=json.loads((D/'ADMISSION.json').read_bytes())
def pin(i):
 info=A['fixed'][i-1]
 b=(F/Path(info['path']).name).read_bytes()
 assert sha(b)==info['sha256']
 return b
raw=pin(1);pin(2);pin(3);pin(4)
old=json.loads(pin(5));base=json.loads(raw)
assert old['base_sha256']==sha(raw) and len(old['tests'])==16
ticks=time.monotonic()
tests=[]
def run(group,buf,change,expect,legacy=False,ref=None,file=False):
 wd=F if legacy else D
 argv=['python','-I','-B','validate_fact_ledger.py' if legacy else 'validate_fact_ledger_candidate.py']
 if not file:argv+=['-']
 if not legacy and F!=D.parent:argv+=['--facts',str(F)]
 res=sp.run(argv,cwd=wd,input=None if file else buf,capture_output=True,timeout=40)
 out=res.stdout.decode();err=res.stderr.decode()
 rc=0 if expect=='PASS' else 2
 ok=res.returncode==rc and (out.strip()==old['tests'][0]['stdout'].strip() and not err if rc==0 else not out and err.strip()=='REJECT '+expect)
 if ref is not None:ok=ok and sha(buf)==ref['input_sha256'] and rc==ref['rc'] and expect==ref['expected']
 tests.append(dict(id=len(tests)+1,group=group,executable='legacy' if legacy else 'candidate',cwd='fixed facts' if legacy else 'arch_01',argv=argv,mutation=change,input_sha256=sha(buf),expected=expect,expected_rc=rc,rc=res.returncode,stdout=out,stderr=err,ok=ok))
 if not ok:print('MISMATCH',tests[-1],flush=True)

def modify(tree,path,op,value):
 for k in path[:-1]:tree=tree[k]
 if op=='delete':del tree[path[-1]]
 else:tree[path[-1]]=value

for ref in old['tests']:
 change=ref['mutation']
 if change is None:buf=raw
 else:
  d=json.loads(raw);r=d['records'];i=change['index']
  if change['path']==['COPY']:r.append(r[i])
  else:modify(r[i],change['path'],'set',change['value'])
  buf=enc(d)
 assert sha(buf)==ref['input_sha256']
 run('original16',buf,change,ref['expected'],ref=ref,file=change is None)

def probe(path,value,expected,group='boundary',op='set'):
 d=json.loads(raw)
 modify(d,path,op,value)
 buf=enc(d)
 ch={'op':op,'path':path,'value':value}
 if group=='central3':run('legacy_observed',buf,ch,'PASS',legacy=True)
 run(group,buf,ch,expected)

for v,n in [('OD-367',357),('PP-363',353)]:
 root=['summary',v];s=base['summary'][v];prefix='summary.'+v
 group='central3' if v=='OD-367' else 'symmetric'
 probe(root+['order_releases'],1,'VALUE '+prefix+'.order_releases',group)
 probe(root+['audit','three_axis_body_limits'],n,'VALUE '+prefix+'.audit.three_axis_body_limits',group)
 for k,a in s['audit'].items():
  if k!='three_axis_body_limits':probe(root+['audit',k],a+1,'MISSING_MPN_COUNT' if k=='current_missing_name' else 'VALUE '+prefix+'.audit.'+k)
 for bucket,counts in s['counts'].items():
  for pcb,a in counts.items():probe(root+['counts',bucket,pcb],a-1,'VALUE '+prefix+'.counts.'+bucket+'.'+pcb)
 cls='historical_missing_breakdown'
 probe(root+[cls,'FAMILY_ONLY'],2,'HISTORY_CLASSES')
 probe(root+[cls,'FAMILY_ONLY'],True,'TYPE '+prefix+'.'+cls+'.FAMILY_ONLY')
 probe(root+['order_releases'],False,'TYPE '+prefix+'.order_releases')
 probe(root+['order_releases'],0.0,'TYPE '+prefix+'.order_releases')
 probe(root+['audit','historical_missing'],'221','TYPE '+prefix+'.audit.historical_missing')
 probe(root+['counts','non_component','PCB3'],0,'KEYS '+prefix+'.counts.non_component')
 probe(root+['audit','three_axis_body_limits'],None,'KEYS '+prefix+'.audit',op='delete')
 probe(root+['audit','unverified'],0,'KEYS '+prefix+'.audit')
 probe(root+['order_releases'],None,'KEYS '+prefix,op='delete')
 probe(root+[cls,'EXTRA'],0,'KEYS '+prefix+'.'+cls)
 i=next(i for i,r in enumerate(base['records']) if r['variant']==v and r['refdes']=='U19')
 for path in [['order_approval'],['procurement','approved']]:
  for x in [True,0]:probe(['records',i]+path,x,'PRODUCTION_SELECTION')
 probe(['records',i,'history_unconfirmed'],0,'HISTORY_TYPE')
probe(['scope'],'PRODUCTION_APPROVED','SCOPE','central3')
probe(['scope'],base['scope']+' ','SCOPE')
probe(['task'],'HALO-CONV-02-ARCH-00','TASK')
probe(['task'],None,'TOP_KEYS',op='delete')
probe(['summary','PP-363'],None,'SUMMARY_VARIANTS',op='delete')
probe(['summary','NEW'],{},'SUMMARY_VARIANTS')
probe(['summary','PP-363','counts'],base['summary']['OD-367']['counts'],'VALUE summary.PP-363.counts.mounted.PCB1')
probe(['approved'],True,'TOP_KEYS')
run('boundary',b'{"scope":"PRODUCTION_APPROVED",'+raw.lstrip()[1:],{'op':'duplicate leading scope'},'DUPLICATE_JSON_KEY')
run('boundary',raw.replace(b'"order_releases": 0',b'"order_releases": NaN',1),{'op':'first order_releases as NaN'},'NONFINITE_JSON')
assert all(pin(i) for i in (1,2,3,4,5))
counts=collections.Counter(t['group'] for t in tests)
assert counts['central3']==counts['legacy_observed']==3 and counts['original16']==16 and counts['symmetric']==2
passed=sum(t['ok'] for t in tests if t['executable']=='candidate')
ok=all(t['ok'] for t in tests)
result=dict(scope='Self-test only. Legacy PASS on 3 invalid payloads reproduces the open P1. These observations are excluded from candidate passes.',base_sha256=sha(raw),original_suite_sha256=sha(pin(5)),candidate_sha256=sha((D/'validate_fact_ledger_candidate.py').read_bytes()),reconstruction='python -I -B replay.py [--facts fixed_fact_01_folder]. Original16 use exact frozen byte hashes and mutations from prior VALIDATION_RESULTS. Other edits are single path updates on original JSON. Serialize indent=2, Unicode, LF. Duplicate and NaN use raw byte edits.',groups=counts,candidate_passed=passed,candidate_total=len(tests)-3,wall_seconds=round(time.monotonic()-ticks,4),all_expected=ok,decision='CANDIDATE_ONLY' if ok else 'REWORK',tests=tests)
(D/'VALIDATION_RESULTS.json').write_bytes(enc(result))
print(counts,passed,'of',len(tests)-3,'candidate checks, all expected',ok,flush=True)
sys.exit(0 if ok else 1)
