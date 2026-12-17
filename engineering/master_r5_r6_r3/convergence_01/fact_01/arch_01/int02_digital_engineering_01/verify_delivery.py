"""Offline checker. Run with -B against the single transport ZIP. No extraction or network."""
from pathlib import Path
from guards import ensure,strict,check_contents,unzip,digest,canon,M,S,unique
import sys,hashlib,base64,re
TASK='HALO-INT02-DIGITAL-ENGINEERING-01'
INNER='HALO_INT02_DIGITAL_ENGINEERING_01_ENGINEERING.zip'
SIDE=INNER+'.sha256'
OUTER='HALO_INT02_DIGITAL_ENGINEERING_01_DELIVERY.zip'
RECEIPT='DELIVERY_RECEIPT.json'
SCOPE='engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01'
BRANCH='agent/master-r5-r6-r3'
PARENT='44335f47532618ae3ec6d2f1f2b09656720e0c93'
PTREE='84103786ba02473ab178a04e7a71d479ce65b278'
REPO='yfei7131-source/aiar-'
CENTRAL='79e7cb6001596d641ad804a1daf587e9d3413e7f'
CONTRACT='8dc76bbb88df3a136577c887ca442ca0bcf64207'
SPEC='4b000c84cf69b6f4d61588fd815a6acb7dc2d266'
CTREE='142c97cdb571d26b0b09df1d7b04f5fc1c019eeb'
VERSION='OD367-DG01-r1'
INDEX='VERSION_INDEX.json'
def base(fs):
 info=strict(fs[INDEX]);ensure(info['version']==VERSION and not info['formal_routing_authorized'],'index authority')
 return set(info['assets'])|{INDEX}
def ghblob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def sidefile(b):return (digest(b)+'  '+INNER+'\n').encode('ascii')
def innercheck(fs):
 BASE=base(fs)
 ensure(set(fs)==BASE|{M,S} and all(fs.values()),'required set/empty')
 ensure(not check_contents(fs),'integrity')
 for k,v in fs.items():
  if k.endswith('.json'):canon(strict(v))
  if k.endswith('.py'):compile(v,k,'exec')
 x=strict(fs[M]);sg=strict(fs['SIGNOFF.json']);t=strict(fs['T0.json'])
 ensure(x['task']==sg['task']==TASK and x['parent']==sg['parent']==t['config']['parent']==PARENT,'fixed parent')
 ensure((x['scope'],sg['scope'],t['config']['scope'],sg['branch'],t['config']['repo'])==(SCOPE,SCOPE,SCOPE,BRANCH,REPO),'fixed scope')
 ensure(t['inputs']['contract']['rev']==CENTRAL and t['inputs']['contract']['blob']==CONTRACT and t['inputs']['unified']['blob']==SPEC,'contract')
 ensure(t['source_locks'][CENTRAL]==CTREE and t['source_locks'][PARENT]==PTREE,'tree')
 ensure(all(ghblob(fs[y['path']])==y['git_blob'] for y in x['files']),'member blob')
 ensure(len(x['files'])==len(BASE) and x['total_bytes']==sum(len(fs[k]) for k in BASE),'manifest totals')
 groups=strict(fs['STAGE_TASK_LEDGER.json'])['groups']
 ensure([r['id']for r in groups]==['T0','D0','E1','I1','P1','F1','V'],'task registry')
 for row in groups:
  ensure(set(row['logs']+row['artifacts'])<=BASE and set(row['fixed_keys'])<=set(t['inputs']),'ledger link')
  ensure(row['version']==VERSION,'version')
 idx=strict(fs[INDEX])
 ensure(all(digest(fs[n])==v['sha256'] and ghblob(fs[n])==v['git_blob'] for n,v in idx['assets'].items()),'asset identity')
 ensure(set(idx['assets'])==BASE-{INDEX},'index cycle')
 for ext in ['kicad_sch','kicad_pcb','net','kicad_pro','kicad_dru']:
  ensure(len([q for q in BASE if q.startswith('ecad/kicad_project/') and q.endswith('.'+ext)])==3,'missing ECAD')
 ensure({'mechanical/HALO.FCStd','mechanical/HALO_screen.step','ICD.json','BOM_OD367.csv','FACT_COST.json','DFM.json','POWER.json','ECAD_DELTA.json','NATIVE.json','spice/charger.dat','spice/shed.dat','INT02_EXIT_ASSESSMENT.json','HANDOFF.md','SAFETY_REQUIREMENTS_MATRIX.json','ARCH_DECISION_DELTA.json','GATE_PRESERVATION_MATRIX.json','BOUNDARY_CHECKS.json','REPRICE_OD.csv','PACKAGE_IDENTITY.json','LAND_FRAME_DELTA.json','CONTACT_ORDER.csv','checks/frame_invariance.json','checks/assembly.json','checks/netlist_baseline.json'}<=BASE,'required outputs')
 import gzip
 results=strict(fs['spice/results.json'])
 ensure(len(results)==8,'wave coverage')
 for key,x in results.items():
  ensure(digest(gzip.decompress(fs['spice/'+key+'.dat.gz']))==x['wave_sha256'] and digest(fs['spice/'+key+'.cir'])==x['deck_sha256'],'transient identity')
  ensure(x['rc']==0 and x['status']=='FAIL_MODEL' and strict(fs['log/ng_'+key+'.json'])['rc']==0,'results')
 v=strict(fs['JOINT_VALIDATION.json'])
 ensure(v['tests']==sg['tests'] and sg['SNAP_1']=='BLOCKED' and sg['stage_exit']=='REWORK_SCOPED' and not sg['release'],'signoff')
 ensure(sg['tests']['drc_unconnected']>0 and sg['tests']['erc_errors']>0 and sg['tests']['tb6_fail_cases']==8,'missing failures')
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
  for tag,name in [('manifest',M),('sums',S),('signoff','SIGNOFF.json'),('candidate_land','ecad/footprints/HALO_R6R3_REAL.pretty/WSON6_CSD85301Q2_IPC.kicad_mod'),('transient','spice/stagger.cir')]:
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
 ensure(r['task']==TASK and r['scope']==SCOPE and r['contract']==t['inputs']['contract'] and r['trees']==t['source_locks'] and r['candidate']==VERSION and r['unified']==t['inputs']['unified'],'receipt source lock')
 ensure(r['fixed_input_sha256']==digest(fs['T0.json']) and r['source_index_sha256']==digest(fs[INDEX]),'receipt source digests')
 ensure(r['inner']==dict(name=INNER,bytes=len(data),sha256=digest(data),members=len(fs),sidecar=SIDE,manifest_sha256=digest(fs[M]),sums_sha256=digest(fs[S])),'inner receipt')
 ensure(r['tests']==sg['tests'] and r['verdict']==sg['stage_exit'] and r['release'] is False,'test receipt')
 ensure('outer_sha256' not in r and r['outer_members']==sorted(out),'noncircular')
 readback(r['git'],r['commands'],fs,blobs)
 return dict(file=str(Path(path).resolve()),bytes=len(raw),sha256=digest(raw),outer_members=len(out),inner=r['inner'],manifest_entries=len(fs)-2,checksum_entries=len(fs)-1,verified=['both CRC','paths','uniqueness','member sets','manifest bytes and Git blobs','all sums','independent sidecar','receipt consistency'],git=r['git'],stage=r['verdict'],release=False)
if __name__=='__main__':
 import json
 ensure(len(sys.argv)==2,'Give outer ZIP path')
 print(json.dumps(validate(sys.argv[1]),ensure_ascii=False,indent=2))
