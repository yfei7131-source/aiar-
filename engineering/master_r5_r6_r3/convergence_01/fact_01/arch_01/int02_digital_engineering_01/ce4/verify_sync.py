from transfer import *

def api(s):
 u='https://api.github.com/repos/'+repo+'/'+s
 r=rq.Request(u,headers={'Accept':'application/vnd.github+json','User-Agent':'HALO-EA04-readback','X-GitHub-Api-Version':'2022-11-28'})
 with rq.urlopen(r,timeout=90)as a:
  assert a.status==200 and a.geturl()==u
  return json.load(a)
def audit(k,tag=''):
 safe();loc=read(k+'-local');p=loc['parent'];c=loc['commit'];ct=loc['tree']
 assert he()==c==remote()
 a=api('git/commits/'+c)
 assert c==a['sha'] and ct==a['tree']['sha'] and [p]==[o['sha']for o in a['parents']]
 q=ct;chain={};print('Remote commit and parent matched',c,ct,now(),flush=True)
 for name in scope.split('/'):
  z=api('git/trees/'+q)
  assert z['sha']==q and not z['truncated']
  ss=[w['sha']for w in z['tree']if w['type']=='tree' and w['path']==name]
  assert len(ss)==1
  q=ss[0];chain[name]=q
 assert q==git('rev-parse',c+':'+scope).decode().strip()
 dt=api('git/trees/'+q+'?recursive=1')
 assert dt['sha']==q and not dt['truncated']
 tr=tree(c);prior=tree(p)
 got={e['path']:e['sha']for e in dt['tree']if e['type']=='blob'}
 assert got==tr
 sizes={e['path']:e['size']for e in dt['tree'] if e['type']=='blob'}
 delta={n:info((D/n).read_bytes())for n in sorted(tr)if tr[n]!=prior.get(n)}
 assert set(prior)<=set(tr) and all(o['git_blob']==tr[n] and sizes[n]==o['bytes']for n,o in delta.items())
 assert {scope+'/'+n for n in delta}==set(git('diff','--no-renames','--name-only',p,c).decode().splitlines())
 compare=p+'...'+c
 h=api('compare/'+compare)
 assert h['base_commit']['sha']==p and h['merge_base_commit']['sha']==p and h['status']=='ahead'and h['ahead_by']==1 and h['behind_by']==0
 assert len(h['commits'])==1 and h['commits'][0]['sha']==c and len(h['files'])==len(delta)
 assert {x['filename']:x['sha']for x in h['files']}=={scope+'/'+n:v0['git_blob']for n,v0 in delta.items()}
 actions=Counter(x['status'] for x in h['files'])
 assert actions['added']==loc['changes'].get('A',0) and actions['modified']==loc['changes'].get('M',0)
 assert len(tree(P))==635 and len(tr)==len(prior)+actions['added']
 assert len(delta)==sum(loc['changes'].values()) and (loc['changes'].get('M',0)==11 if k=='C'else len(delta)==5)
 rp=api('git/commits/'+p);assert rp['sha']==p and rp['tree']['sha']==git('rev-parse',p+'^{tree}').decode().strip()
 send=read(k+'-push'+tag)
 assert send['commit']==c
 outp=dict(task=task,kind=k,repo=repo,branch=branch,commit=c,tree=ct,parent=p,commit_url=web+'/commit/'+c,compare_url=web+'/compare/'+compare,base_tree=git('rev-parse',p+'^{tree}').decode().strip(),candidate_tree=q,descent=chain,candidate_file_count=len(got),compared=len(delta),changes=actions,branch_head_at_read=c,all_delta_paths_and_blobs_match=True,recursive_candidate_tree_exact=True,delta=delta,transport=send,metadata_utc=now())
 put(k+'-meta',outp);print('Metadata OK',k,len(delta),len(got),now(),flush=True)
 return outp
def fetch_objects(k,requested,label='delta',protocol='HTTP/2'):
 # Separate object storage with a read-only local alternate for the existing ref table during negotiation only.
 # Verify only objects physically received into the initially empty, unshared object storage.
 name=k+label
 cache=tmp/(name+'obj')
 assert not path(name+'-verified').exists()
 cache.mkdir(exist_ok=False)
 assert not list(cache.iterdir())
 env=os.environ.copy();env['GIT_OBJECT_DIRECTORY']=str(cache)
 alt=git('rev-parse','--path-format=absolute','--git-path','objects').decode().strip()
 assert Path(alt).is_dir()
 env['GIT_ALTERNATE_OBJECT_DIRECTORIES']=alt
 ids=list(dict.fromkeys(x['git_blob']for x in requested.values()))
 assert all(re.fullmatch('[0-9a-f]{40}',x)for x in ids)
 cmd=['git','-c','protocol.version=2','-c','fetch.writeCommitGraph=false','-c','fetch.unpackLimit=1','-c','http.version='+protocol,'-c','http.lowSpeedTime=300','-c','http.lowSpeedLimit=128','fetch','--refetch','--no-write-fetch-head','--no-tags','--no-prune','--no-auto-maintenance','--no-recurse-submodules','--refmap=','--keep','--progress','origin',*ids]
 print('Remote read',k,len(ids),now(),flush=True);start=now();log=tmp/(name+'-fetch.log')
 with log.open('xb')as f:
  w=sp.run(cmd,cwd=root,env=env,stdout=f,stderr=f,timeout=4500)
 verify_cache(name,requested,start,cmd,w.returncode)
def verify_cache(name,requested,start,cmd,rc):
 log=tmp/(name+'-fetch.log');cache=tmp/(name+'obj')
 env=os.environ.copy();env['GIT_OBJECT_DIRECTORY']=str(cache);env.pop('GIT_ALTERNATE_OBJECT_DIRECTORIES',None);env['GIT_NO_REPLACE_OBJECTS']='1'
 assert not (cache/'info/alternates').exists() and not cache.is_symlink()
 assert rc==0,log.read_bytes()[-370:]
 actual={};ids={x['git_blob'] for x in requested.values()}
 def get(q):
  a=sp.run(['git','cat-file','blob',q],cwd=root,env=env,timeout=90,stdout=sp.PIPE,stderr=sp.PIPE)
  assert a.returncode==0,(q,a.stderr[:220]);return a.stdout
 for n,t in requested.items():
  b=get(t['git_blob'])
  assert b==(D/n).read_bytes() and info(b)==t,n
  actual[n]=info(b)
 files={q.relative_to(cache).as_posix():q.stat().st_size for q in cache.rglob('*') if q.is_file()}
 r=dict(start=start,end=now(),cmd=cmd,rc=rc,files=files,method='Git v2 --refetch pinned blob IDs into fresh empty object directory. No destination refs. All alternates and replace objects disabled for byte verification. Each blob compared to full file, SHA256 and Git SHA1.',actual=actual,log_sha256=sha(log.read_bytes()),unique_oids=len(ids))
 put(name+'-verified',r)
 print('Byte readback OK',name,len(actual),sum(t['bytes']for t in actual.values()),now(),flush=True)
def readback(k):
 safe();r=read(k+'-meta') if path(k+'-meta').exists() else audit(k)
 assert remote()==he()==r['commit']
 if not path(k+'delta-verified').exists():fetch_objects(k,r['delta'])
 a=read(k+'delta-verified')
 assert a['actual']==r['delta'] and a['rc']==0 and remote()==r['commit']
 q=dict(**r,status='REMOTE_VERIFIED',verified_full_bytes=sum(z['bytes']for z in a['actual'].values()),verified_files=len(a['actual']),verified_by={'Git refetch isolated pack':len(a['actual'])},verification=a,finish=now())
 put(k+'-readback',q)
 print(k,q['status'],q['tree'],now(),flush=True)
def receipt04():
 safe();c=read('C-readback');a=read('A-readback')
 assert a['commit']==remote()==he()and a['parent']==c['commit']and c['parent']==P
 assert all(x['status']=='REMOTE_VERIFIED' and x['verification']['actual']==x['delta'] for x in [c,a])
 assert not git('status','--porcelain','-uall')
 verify()
 ix=strict((arc/index).read_bytes());assert ix['readback']==c
 for n,v0 in ix['sealed'].items():assert v0==a['delta'][folder+n]
 assert git('rev-parse','HEAD^{tree}').decode().strip()==a['tree']
 outp=dict(task=task,version=version,repo=repo,branch=branch,scope=scope,central=central,base=P,payload_at_seal=c,payload_status=c['status'],archive=a,status='REMOTE_VERIFIED',remote_head=a['commit'],remote_tree=a['tree'],verified_utc=now(),archive_tasks='normal FF C then A, matching GitHub commits, descent, recursive tree, compare and all changed objects including both archives',pending_upload_or_verification=[],archive_subdirectory=folder,outer=dict(name=outer,**a['delta'][folder+outer]),inner=dict(name=inner,**a['delta'][folder+inner]),zip_tests='CRC, safe unique paths, MANIFEST, SHA256SUMS, HANDOFF, all originals, both independent digests, outer three members, C readback and receipt matched locally and in the two complete GitHub byte streams',engineering=state,formal_defects_closed=0,central_acceptance='PENDING',formal_routing_authorized=False,gate='TB6 FAIL / M09 FAIL / T02 OPEN / WBS 38/100 / 2 of 11 / SNAP-1 BLOCKED / FINAL NOT_GENERATED / NOT FOR FAB')
 put('ARCHIVE_RECEIPT',outp)
 print('External receipt',info(path('ARCHIVE_RECEIPT').read_bytes()),now(),flush=True)
def nextstep():
 safe()
 if not path('C-readback').exists():readback('C')
 if not arc.exists():build()
 if not path('A-local').exists():stage('A')
 if not path('A-push').exists():push('A')
 if not path('A-readback').exists():readback('A')
 if not path('ARCHIVE_RECEIPT').exists():receipt04()
if __name__=='__main__' and sys.argv[1:]==['chain']:
 start=time.monotonic()
 while not path('C-push').is_file() and time.monotonic()-start<4600:time.sleep(4)
 assert path('C-push').exists()
 nextstep()
