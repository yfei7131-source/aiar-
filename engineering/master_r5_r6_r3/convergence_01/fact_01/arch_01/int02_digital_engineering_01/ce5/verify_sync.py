from transfer import *

def api(s):
 assert s.startswith(('git/commits/','git/trees/','compare/'))
 a=sp.run(['gh','api','repos/'+repo+'/'+s],stdout=sp.PIPE,stderr=sp.PIPE,cwd=root,timeout=180)
 assert a.returncode==0,a.stderr[:400]
 return json.loads(a.stdout)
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
 assert len(tree(P))==885 and len(tr)==len(prior)+actions['added']
 assert len(delta)==sum(loc['changes'].values()) and (loc['changes'].get('M',0)==11 if k=='C'else len(delta)==5)
 rp=api('git/commits/'+p);assert rp['sha']==p and rp['tree']['sha']==git('rev-parse',p+'^{tree}').decode().strip()
 send=read(k+'-push'+tag)
 assert send['commit']==c
 outp=dict(task=task,kind=k,repo=repo,branch=branch,commit=c,tree=ct,parent=p,commit_url=web+'/commit/'+c,compare_url=web+'/compare/'+compare,base_tree=git('rev-parse',p+'^{tree}').decode().strip(),candidate_tree=q,descent=chain,candidate_file_count=len(got),compared=len(delta),changes=actions,branch_head_at_read=c,all_delta_paths_and_blobs_match=True,recursive_candidate_tree_exact=True,delta=delta,transport=send,metadata_utc=now())
 put(k+'-meta',outp);print('Metadata OK',k,len(delta),len(got),now(),flush=True)
 return outp
def fetch_objects(k,requested,label='delta',protocol='HTTP/1.1'):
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
  w=sp.run(cmd,cwd=root,env=env,stdout=f,stderr=f,timeout=520)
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
from concurrent.futures import ThreadPoolExecutor
def ranges(r,n,t):
 # Immutable raw reads. Do not accept an HTML page, redirects, prefix hashes, LFS pointer or a synthetic length.
 name=t['git_blob'];cache=tmp/(name+'-bytes');cache.mkdir(exist_ok=True)
 dest='https://raw.githubusercontent.com/'+repo+'/'+r['commit']+'/'+scope+'/'+up.quote(n,safe='/')
 size=t['bytes'];unit=1572864
 def piece(start):
  stop=min(size,start+unit);target=cache/(str(start)+'.dat');rec=cache/(str(start)+'.json')
  if rec.is_file():
   q=strict(rec.read_bytes());assert q['sha256']==sha(target.read_bytes()) and q['start']==start and q['end']==stop-1;return q
  req=rq.Request(dest,headers={'Accept-Encoding':'identity','Range':f'bytes={start}-{stop-1}','User-Agent':'ZYD-HALO-EA05-Readback'})
  with rq.urlopen(req,timeout=210)as conn:
   assert conn.geturl()==dest and conn.status==206
   assert conn.headers['Content-Range']==f'bytes {start}-{stop-1}/{size}'
   b=conn.read()
   assert len(b)==stop-start
   with (D/n).open('rb')as w:w.seek(start);assert b==w.read(len(b))
   q=dict(start=start,end=stop-1,status=conn.status,sha256=sha(b),content_range=conn.headers['Content-Range'],date=conn.headers.get('Date'),ETag=conn.headers.get('ETag'),at=now())
   with target.open('xb')as z:z.write(b)
   with rec.open('xb')as z:z.write(enc(q))
   print('Read',n[-18:],start,stop,now(),flush=True)
   return q
 with ThreadPoolExecutor(max_workers=4)as ex:records=list(ex.map(piece,range(0,size,unit)))
 buf=b''.join((cache/(str(q['start'])+'.dat')).read_bytes()for q in records)
 assert len(buf)==size and info(buf)==t and buf==(D/n).read_bytes()
 return dict(url=dest,method='verified contiguous HTTP 206 bytes and full stream, Git SHA1 and SHA256',segments=records,actual=info(buf))
def readback(k):
 safe();r=read(k+'-meta') if path(k+'-meta').exists() else audit(k)
 assert remote()==he()==r['commit']
 small={n:t for n,t in r['delta'].items()if not n.endswith('.zip')}
 batches=[{}];sz=0
 for n,o in sorted(small.items()):
  if sz+o['bytes']>4000000 or len(batches[-1])>=85:
   batches.append({});sz=0
  batches[-1][n]=o;sz+=o['bytes']
 def batch(pair):
  i,req=pair;l='set'+str(i)
  if not path(k+l+'-verified').exists():fetch_objects(k,req,l)
  a=read(k+l+'-verified');assert a['actual']==req and a['rc']==0
  return a
 actual={};auditdata=[]
 with ThreadPoolExecutor(max_workers=3) as pool:
  for b in pool.map(batch,enumerate(batches)):
   actual.update(b.pop('actual'));auditdata.append(b)
 counts={'git_refetch':len(actual),'range':0}
 for n,t in r['delta'].items():
  if not n.endswith('.zip'):continue
  z=ranges(r,n,t);counts['range']+=1;actual[n]=z['actual'];auditdata.append(z)
 assert r['delta']==actual and remote()==r['commit']
 a=dict(actual=actual,details=auditdata,rc=0)
 q=dict(**r,status='REMOTE_VERIFIED',verified_full_bytes=sum(z['bytes']for z in actual.values()),verified_files=len(actual),verified_by=counts,verification=a,finish=now())
 put(k+'-readback',q)
 print(k,q['status'],q['tree'],now(),flush=True)
def receipt05():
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
 if not path('ARCHIVE_RECEIPT').exists():receipt05()
if __name__=='__main__' and sys.argv[1:]==['chain']:

 assert path('C-push').exists()
 nextstep()
