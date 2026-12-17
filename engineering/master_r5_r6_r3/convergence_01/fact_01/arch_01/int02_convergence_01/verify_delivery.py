"""Offline checker. Run with -B against the single transport ZIP. No extraction or network."""
from pathlib import Path
from guards import ensure,strict,check_contents,unzip,digest,canon,M,S,unique
import sys,hashlib,base64,re
TASK='HALO-INT02-CONVERGENCE-01'
INNER='HALO_INT02_CONVERGENCE_01_ENGINEERING.zip'
SIDE=INNER+'.sha256'
OUTER='HALO_INT02_CONVERGENCE_01_DELIVERY.zip'
RECEIPT='DELIVERY_RECEIPT.json'
SCOPE='engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_convergence_01'
BRANCH='agent/master-r5-r6-r3'
PARENT='14478d6e5f73535b280206c7b9297110ed45e1ca'
PTREE='3309cc7ea7b8719077dc3d34edd9f61324da7bed'
REPO='yfei7131-source/aiar-'
CENTRAL='d4685a3cfa43650ed197d48c686c12bdbbcae3e1'
CONTRACT='14411c4560a2215748acd109bd100fd9de36fdf4'
BASE=set("""COST_EVIDENCE_DELTA.json DIGITAL_FEASIBILITY.json FACT_DELTA.json GATE_PRESERVATION_MATRIX.json
HANDOFF.md INTERFACE_BUDGET.json JOINT_VALIDATION.json MISSING_PARENT_CONTROL.json NATIVE_READBACK.json
PUBLIC_READS.json REMAINING_ROOT_CAUSES.json REPRODUCE.md SAFETY_AND_INTERFACE_DELTA.json SIGNOFF.json
SOURCE_INDEX.json STAGE_TASK_LEDGER.json T0.json VALIDATION_RESULTS.json
cost.py digital.py facts.py guards.py interfaces.py ledger.py native.py pages.py public_reads.py read_pdf.ps1
regression.py review_pages.py safety.py stage.py t0.py trace.py validate_stage.py seal.py verify_delivery.py""".split())
BASE.update('RUN_'+k+'.json' for k in 'A12 A34 A5 BCD DEP F1 LEDGER PAGES PUB S1 S2 TRACE V VIS'.split())
def ghblob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def sidefile(b):return (digest(b)+'  '+INNER+'\n').encode('ascii')
def innercheck(fs):
 ensure(set(fs)==BASE|{M,S} and all(fs.values()),'required set/empty')
 ensure(not check_contents(fs),'integrity')
 for k,v in fs.items():
  if k.endswith('.json'):canon(strict(v))
  if k.endswith('.py'):compile(v,k,'exec')
 x=strict(fs[M]);sg=strict(fs['SIGNOFF.json']);t=strict(fs['T0.json'])
 ensure(x['task']==sg['task']==TASK and x['parent']==sg['parent']==t['parent']==PARENT,'fixed parent')
 ensure((x['scope'],sg['scope'],t['scope'],sg['branch'],t['repo'])==(SCOPE,SCOPE,SCOPE,BRANCH,REPO),'fixed scope')
 ensure(t['fixed']['contract']['commit']==CENTRAL and t['fixed']['contract']['blob']==CONTRACT,'contract')
 ensure(t['remoteTrees'][0]['tree']=='c3769d4c9b5cdf69f47e8cd8bfa6a8c51b409aaf' and t['remoteTrees'][2]['tree']==PTREE,'tree')
 ensure(all(ghblob(fs[y['path']])==y['git_blob'] for y in x['files']),'member blob')
 ensure(len(x['files'])==len(BASE) and x['total_bytes']==sum(len(fs[k]) for k in BASE),'manifest totals')
 groups=strict(fs['STAGE_TASK_LEDGER.json'])['groups']
 ensure([r['id']for r in groups]==['T0','S1','S2','A1','A2','A3','A4','A5','B1','C1','D1','F1','V'],'task registry')
 for row in groups:
  ensure(set(row['logs']+row['artifacts'])<=BASE and set(row['fixed_keys'])<=set(t['fixed']),'ledger link')
 for k in sorted(n for n in fs if n.startswith('RUN_')):
  z=strict(fs[k])
  ensure(z['rc']=={'RUN_PAGES.json':1,'RUN_DEP.json':3}.get(k,0),'run status '+k)
  fn=next(p for p in z['argv'] if p.endswith('.py'))
  ensure(z['source_sha256']==digest(fs[fn]),'source drift '+k)
 v=strict(fs['JOINT_VALIDATION.json']);r=strict(fs['VALIDATION_RESULTS.json']);dep=strict(fs['MISSING_PARENT_CONTROL.json'])
 ensure(v['count']==len({row['id'] for row in v['checks']})==42 and all(row['status']=='PASS'for row in v['checks']) and v['release'] is False,'V')
 ensure(r['all_pass'] is True and len(r['original'])==18 and len(r['controls'])==55 and dep['all_pass'] is False and sum(row['status']=='NOT_RUN'for row in dep['original'])==1,'S1')
 ensure(sg['tests']['local_invariants']==v['count'] and not sg['tests']['release'] and sg['SNAP_1']=='BLOCKED' and sg['stage_exit']=='REWORK_SCOPED','signoff')
 return {SCOPE+'/'+n:ghblob(b) for n,b in fs.items()}
def parse_index(s):
 items=[a.split('\t',1) for a in s.splitlines()];unique(row[1] for row in items)
 ensure(all(info.startswith('100644 blob ') for info,path in items),'local modes')
 return {n:i.split()[2] for i,n in items}
def readback(g,log,fs,blobs):
 def output(k):
  t=log[k];ensure(t['rc']==0,'failed command '+k)
  return t['stdout'].strip()
 sha=g['commit'];tree=g['tree']
 ensure(g['repository']==REPO and g['branch']==BRANCH and g['parent']==PARENT and g['base_tree']==PTREE,'Git target')
 if g['local_verified']:
  ensure(bool(re.fullmatch('[0-9a-f]{40}',sha)) and bool(re.fullmatch('[0-9a-f]{40}',tree)),'IDs')
  ensure(output('local_head').split()==[sha,tree,PARENT] and parse_index(output('local_blobs'))==blobs,'local Git readback')
  changed=output('local_compare').splitlines()
  ensure(len(changed)==len(blobs) and set(changed)=={'A\t'+p for p in blobs},'local boundary')
 if g['status']=='REMOTE_VERIFIED':
  ensure(g['local_verified'] and g['remote_verified'] and g['remote_files']==len(blobs),'local/remote receipts')
  ensure(output('remote_ref').split()==[sha,'refs/heads/'+BRANCH],'head mismatch')
  c=strict(output('remote_commit'))
  ensure(c==dict(sha=sha,tree=tree,parents=[PARENT]),'GitHub commit or parent')
  t=strict(output('remote_tree'))
  ensure(t['sha']==tree and t['truncated'] is False and len(t['files'])==len(blobs),'GitHub tree')
  ensure(all(x['type']=='blob' and x['mode']=='100644' and x['path'] in blobs and len(fs[x['path'][len(SCOPE)+1:]])==x['size'] for x in t['files']),'GitHub file kind or bytes')
  ensure({r['path']:r['sha'] for r in t['files']}==blobs,'GitHub blobs')
  diff=strict(output('remote_compare'))
  ensure((diff['base'],diff['merge_base'],diff['head'],diff['status'],diff['ahead_by'],diff['behind_by'],diff['total_commits'])==(PARENT,PARENT,sha,'ahead',1,0,1),'GitHub compare')
  ensure(len(diff['files'])==len(blobs) and all(x['status']=='added'for x in diff['files']) and {x['filename']:x['sha'] for x in diff['files']}==blobs,'GitHub compare scope')
  for tag,name in [('manifest',M),('sums',S),('signoff','SIGNOFF.json')]:
   r=strict(output('blob_'+tag))
   ensure(r['sha']==ghblob(fs[name]) and r['size']==len(fs[name]) and r['encoding']=='base64' and base64.b64decode(r['content'])==fs[name],'GitHub byte read '+tag)
  ensure(output('post_status')=='','worktree changed')
 else:ensure(g['status'] in ('LOCAL_ONLY','REMOTE_UNVERIFIED','BLOCKED') and not g['remote_verified'] and g.get('blocker'),'inconsistent failure')
def validate(path,expected_files=None):
 raw=Path(path).read_bytes()
 out=unzip(raw)
 ensure(set(out)=={INNER,SIDE,RECEIPT},'outer exact members')
 data=out[INNER];ensure(out[SIDE]==sidefile(data),'sidecar')
 fs=unzip(data);blobs=innercheck(fs)
 if expected_files is not None:ensure(fs==expected_files,'archive/disk byte mismatch')
 r=strict(out[RECEIPT]);sg=strict(fs['SIGNOFF.json']);t=strict(fs['T0.json'])
 ensure(r['task']==TASK and r['scope']==SCOPE and r['contract']==t['fixed']['contract'] and r['trees']==t['remoteTrees'],'receipt source lock')
 ensure(r['fixed_input_sha256']==digest(fs['T0.json']) and r['source_index_sha256']==digest(fs['SOURCE_INDEX.json']),'receipt source digests')
 ensure(r['inner']==dict(name=INNER,bytes=len(data),sha256=digest(data),members=len(fs),sidecar=SIDE,manifest_sha256=digest(fs[M]),sums_sha256=digest(fs[S])),'inner receipt')
 ensure(r['tests']==sg['tests'] and r['verdict']==sg['stage_exit'] and r['release'] is False,'test receipt')
 ensure('outer_sha256' not in r and r['outer_members']==sorted(out),'noncircular')
 readback(r['git'],r['commands'],fs,blobs)
 return dict(file=str(Path(path).resolve()),bytes=len(raw),sha256=digest(raw),outer_members=len(out),inner=r['inner'],manifest_entries=len(BASE),checksum_entries=len(BASE)+1,verified=['both CRC','paths','uniqueness','member sets','manifest bytes and Git blobs','all sums','independent sidecar','receipt consistency'],git=r['git'],stage=r['verdict'],release=False)
if __name__=='__main__':
 import json
 ensure(len(sys.argv)==2,'Give outer ZIP path')
 print(json.dumps(validate(sys.argv[1]),ensure_ascii=False,indent=2))
