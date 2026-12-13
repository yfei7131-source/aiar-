"""Replay pinned local CONV04 functions on a new candidate. Self-test. No product authorization."""
from stage import *
from guards import *
import ast,contextlib,shutil,types,argparse
from copy import deepcopy
src='s4/scripts/test_safety_icd_01_candidates.py'
required_src='cb16f1e10b97c62a7ea46be4d962c5cdbd3277fc'
assert pins[src]['blob']==required_src
baseline=doc('s4/VALIDATION_RESULTS.json')['tests']
IDS=tuple(t['id']for t in baseline)
assert len(IDS)==18 and len(set(IDS))==18 and pins['s4/VALIDATION_RESULTS.json']['blob']=='eadddcb6251f175c813eb09f42d132d49ee74832'
args=argparse.ArgumentParser()
args.add_argument('--out',type=Path,required=True)
args.add_argument('--history',type=Path,default=D.parent)
args.add_argument('--without-parent',action='store_true')
opt=args.parse_args()
H=opt.history.resolve();ROOT=H/'safety_icd_01';PAR=H/'req_conv_01'
work=opt.out.resolve()
assert not any(_d==work or _d in work.parents for _d in (ROOT,PAR)) and work.is_relative_to(D/'delivery')
work.mkdir(parents=True,exist_ok=False)
def anchored(folder,k):
 expected={n[3:]:p['sha256'] for n,p in pins.items() if n.startswith(k+'/')}
 return folder.is_dir() and snapshot_directory_hashes(folder)==expected and verify_archive_readonly(folder)['pass']
def dependency(path):
 try:return anchored(path,'s3')
 except Exception:return False
before4=snapshot_directory_hashes(ROOT)
assert anchored(ROOT,'s4') and len(before4)==17
available=dependency(PAR) and not opt.without_parent
before3=snapshot_directory_hashes(PAR) if available else {}
@contextlib.contextmanager
def ephemeral(prefix):
 sub=work/prefix
 sub.mkdir();yield str(sub)
# Fixed local test functions only. The original predicates, mutations, and expected values are unchanged.
env=dict(globals());env['ROOT']=ROOT if available else work/'absent'/'safety_icd_01'
env.update(tempfile=types.SimpleNamespace(TemporaryDirectory=ephemeral),
 eval_tb6_candidate=lambda *a,**kw:tb6(*a,**kw,evidence=synthetic_trace(),fixture=True),
 eval_pogo_mating_candidate=lambda d:pogo(d,witness=synthetic_witness()),
 retrieve_and_evaluate_halo_safe=lambda r,*a,**kw:evaluate(r,synthetic=True))
old={'__name__':'frozen_validators','__file__':str(ROOT/'candidate_validators.py')}
legacy_bytes=raw('s4/candidate_validators.py')
assert blob(legacy_bytes)=='a997ce49917f98dbf2082c2d11b007f505010114'
exec(compile(legacy_bytes,'legacy_pinned','exec'),old)
env['retrieve_rules_naive_single_scene_topk']=old['retrieve_rules_naive_single_scene_topk']
ast0=ast.parse(raw(src))
defs=[x for x in ast0.body if isinstance(x,ast.FunctionDef) and x.name in ('run_all_tests','_make_valid_synthetic_pogo_spec','_create_synthetic_archive')]
assert len(defs)==3
exec(compile(ast.Module(body=defs,type_ignores=[]),'fixed_local_test_functions','exec'),env)
rawtests=env['run_all_tests']()['tests']
out=work/'TEST_RECORDS.json'
tests=json.loads(enc(rawtests))
def finalize(rows,unavailable):
 for t in rows:
  ref,=[v for v in baseline if v['id']==t['id']]
  ok=t['pass'] is True and canon(t['expected'])==canon(ref['expected'])==canon(t['actual'])
  t['pass']=ok;t['status']='PASS' if ok else 'FAIL'
 if unavailable:
  rows.append(dict(id=IDS[4],status='NOT_RUN',reason='Missing or non-pinned sibling req_conv_01',expected=baseline[4]['expected'],actual=None,**{'pass':False}))
 return suite_status(rows,IDS)
complete=finalize(tests,not available)
if not available:
 assert not complete
 out.write_bytes(enc(dict(required=IDS,original=tests,all_pass=False)))
 print('INCOMPLETE G01_05 NOT_RUN, dependency unavailable or explicitly withheld. No aggregate pass.')
 sys.exit(3)
# Each mutation is identical for the frozen control and the candidate.
controls=[]
def challenge(n,mut,fn,prior=None,code=None):
 def observe(func):
  try:
   r=func()
   return {k:v for k,v in r.items() if k in ('pass','verdict','standing_verdict','reason','errors','unknown_mandatory_ids','release')}
  except Exception as exc:return dict(exception=type(exc).__name__,message=str(exc)[:150])
 z=observe(fn);ok=z.get('pass') is False and 'exception' not in z
 if code:ok=ok and z.get('standing_verdict',z.get('verdict'))==code
 p=observe(prior) if prior else None
 rec=dict(id=n,mutation=mut,expected=code or 'REJECT_OR_BLOCK',prior=p,candidate=z,status='PASS' if ok else 'FAIL')
 controls.append(rec);print(n,p and (p.get('exception') or p.get('pass')),z.get('standing_verdict',z.get('verdict',z.get('pass'))),rec['status'])
def archive_case(name,mutation):
 sub=work/name;env['_create_synthetic_archive'](sub)
 p=sub/'SAMPLE_DATA.json';m=strict((sub/M).read_bytes())
 if mutation=='duplicate_manifest':m['files']*=2
 if mutation=='duplicate_sum':
  lines=(sub/S).read_bytes().splitlines(True)
  (sub/S).write_bytes(lines[0]*2)
 else:
  (sub/M).write_bytes(enc(m))
  (sub/S).write_bytes((sha256_file(sub/M)+'  '+M+'\n'+sha256_file(p)+'  '+p.name+'\n').encode())
 challenge(name,mutation,lambda:verify_archive_readonly(sub),lambda:old['verify_archive_readonly'](sub))
archive_case('C01','duplicate_manifest');archive_case('C02','duplicate_sum')
node='cell_terminal';window='0.295..0.900ms'
for n,a in [('C03',(15,-1,node,window,20)),('C04',(1,-1,'bogus_meter','invented_window')),('C05',(10**1000,-1,node,window))]:
 challenge(n,a,lambda:tb6(*a,fixture=True,evidence=synthetic_trace()),lambda:old['eval_tb6_candidate'](*a),'UNKNOWN_REJECT_PASS' if n=='C04' else 'REJECT_INVALID_INPUT')
def sample():return env['_make_valid_synthetic_pogo_spec']()
def pc(n,change,w=None,central=False):
 d=sample();change(d['sides']['left'])
 challenge(n,{'change':n,'fixture_sha256':digest(canon(d))},lambda:pogo(d,witness=w or synthetic_witness()),(lambda:old['eval_pogo_mating_candidate'](d)) if central else None)
pc('C06',lambda x:x['board_to_vendor_contact_map'].update({1:1.9}),central=True)
pc('C07',lambda x:x.update(contact_sequence={'make_order':['GND','DET'],'break_order':['DET','GND']}),central=True)
rules=[dict(id=k,scene=v,tier='MANDATORY_SAFETY',tags=['thermal'],priority_weight=1,applicability_status='PASS')for k,v in TEST_RULES.items()]
absent=deepcopy(rules);del absent[1]['applicability_status']
for n,r in [('C08',[]),('C09',absent)]:
 challenge(n,r,lambda:evaluate(r,synthetic=True),lambda:old['retrieve_and_evaluate_halo_safe'](r,{'usb','power','mcu'},{'thermal'}))
def negative(n,y):
 controls.append(dict(id=n,expected='must reject',actual_rejection=bool(y),status='PASS' if y else 'FAIL'))
def unsafe(f):
 try:f()
 except (ValueError,TypeError,KeyError):return True
 return False
for j,q in enumerate([['../x'],['/x'],['X:/test'],['a\\b'],['a//b'],['a/./b'],['nul.TXT'],['a','A'],['a','a/b'],['a.'],['x:ads'],['%2e%2e/y']]):
 negative('PATH'+str(j),unsafe(lambda:unique(q)))
negative('JSON_DUP',unsafe(lambda:strict(b'{"x":0,"x":1}')))
negative('MISSING_ID',not suite_status(tests[:-1],IDS))
negative('DUPLICATE_ID',not suite_status(tests[:-1]+tests[:1],IDS))
for n,r in [('missing_domain',rules[:-1]),('duplicate',rules+rules[:1]),('downgrade',[dict(rules[0],tier='ADVISORY'),*rules[1:]]),('bool_status',[dict(rules[0],applicability_status=True),*rules[1:]])]:
 challenge('EDA_'+n,r,lambda:evaluate(r,synthetic=True))
for k in synthetic_trace():
 t=synthetic_trace();t[k]='unbound'
 challenge('TB6_'+k,t,lambda:tb6(9.9999,-2.817775,node,window,fixture=True,evidence=t))
challenge('TB6_NO_EVIDENCE','no approved record',lambda:tb6(9.9999,-2.817775,node,window))
challenge('TB6_SIGN','reversed directions',lambda:tb6(-1,2,node,window))
challenge('TB6_RANGE','huge negative',lambda:tb6(0,-10**1000,node,window))
challenge('POGO_UNBOUND','old synthetic document alone',lambda:pogo(sample()))
pc('POGO_BOOL',lambda x:x['board_to_vendor_contact_map'].update({1:True}))
pc('POGO_ZERO_MARGIN',lambda x:x['tolerance_stack_mm'].update(worst_case_skew_coplanarity_mm=.13))
pc('POGO_REORDER',lambda x:x['contact_sequence'].update(make_order=['GND','POWER_SIG','BAT_N','DET']))
for side in ['left','right']:
 for n in range(4):
  w=synthetic_witness();w['sides'][side]['planes'][n]['pins'][0]=0
  pc('BAD_PLANE_'+side+str(n),lambda x:None,w=w)
stable=before3==snapshot_directory_hashes(PAR) and before4==snapshot_directory_hashes(ROOT)
ok=complete and stable and len({q['id']for q in controls})==len(controls) and all(q['status']=='PASS'for q in controls)
result=dict(required=IDS,source=required_src,source_scope='Exact archived function bodies. Candidate callbacks supply separate typed synthetic evidence for the two positive controls. Physical acceptance disabled.',original=tests,original_complete=complete,controls=controls,first_nine='C01-C09 use new reconstructions of DEC-189 mutations. Not claimed to be central input bytes.',unchanged=stable,pre_s3=before3,pre_s4=before4,all_pass=ok,central_closure=False)
out.write_bytes(enc(result))
print('18 fixed IDs',sum(t['pass']for t in tests),'of',len(tests),'controls',len(controls),'unchanged',stable,'overall',ok)
sys.exit(0 if ok else 2)
