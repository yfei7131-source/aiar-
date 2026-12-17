"""Single-file V1.1 release. No Git staging, commit, push or checkout. Run under the fixed engineering root."""
from j import *
from pathlib import PurePosixPath
D=P('deliveries/JOINT-12');name='HALO_INT02_JOINT_12_DELIVERY.zip'
prefix=T['root'];URL='https://github.com/yfei7131-source/aiar-.git'
loc=['git'];remote=['git','-C',str(W/'remote.git')]
def enc(d):return (json.dumps(d,indent=2,ensure_ascii=False)+'\n').encode()
def detail(b):return dict(bytes=len(b),sha256=sha(b),blob=blob(b))
def safe(keys):
 names=list(keys)
 assert names and len(names)==len({s.casefold() for s in names})
 for k in names:
  p=PurePosixPath(k)
  assert p.as_posix()==k and not p.is_absolute() and all(x not in ('','..','.') and not x.endswith((' ','.')) for x in p.parts)
  assert re.fullmatch('[A-Za-z0-9_./+ -]+',k) and not any(re.fullmatch(r'(?i)(AUX|NUL|COM[0-9]|LPT[0-9]|CON|PRN)',x.split('.')[0]) for x in p.parts),k
def public(a):
 safe(a)
 for k,b in a.items():
  assert not k.lower().endswith(('.zip','.fcstd','.7z','.tar','.rar','.gz','.exe','.kicad_prl')) and not zipfile.is_zipfile(io.BytesIO(b)),k
  if k.endswith('.xz'):
   assert k.startswith('ce12/wave/') and b.startswith(b'\xfd7zXZ\x00');continue
  if k.endswith('.json'):json.loads(b.decode('utf-8-sig'))
  m=re.search(rb'(?i)[A-Z]:[\\/]+Users[\\/]+|AI[-]AR|ADMIN[~]1|github_pat_\w{12}|gh[pous]_\w{30}|Bearer [A-Za-z0-9]{22}|-----BEGIN [A-Z ]*PRIVATE KEY|0185979[1]171e000b|"(windowId|sessionId)"\s*:\s*"[^"]+"',b)
  if m:raise ValueError((k,m.start()))
def scoped():
 paths=[]
 for p in J.rglob('*'):
  if not p.is_file() or p.suffix in ('.kicad_prl','.lck','.pyc') or p.name.startswith('~') or set(p.parts)&{'_run','_stage','__pycache__'}:continue
  if any(p.is_relative_to(I/'native'/q) for q in ('HALO12','S3RX12')):continue
  assert not p.is_symlink()
  paths.append(p.as_posix())
 return sorted(paths)
def dependencies():
 s={p for p in T['inputs'] if p.startswith('ce11/')}
 s.update(['ce7/battery.csv','ce10/t06_mass_cost_thermal.csv','ce11/C_sources.csv','ce11/raw/C11b.json','ce11/raw/C11b.net','ce11/iso/rev2/Mobile11.kicad_sym','ce11/iso/rev2/Mobile11.kicad_pro','ce11/iso/rev2/sym-lib-table'])
 for i in (1,2,3):
  s.update('ce11/raw/F%d%s'%(i,t) for t in ['P.json','S.net','S.json'])
 for base in 'hot_minL cold_maxL isolate reverse_off reverse_stuck sync common p_short'.split():
  s.update(f'ce11/iso/spice/B_F4_{base}_h{h}_FULL3ms.cir' for h in (1,2))
 return sorted(s)
def objects(cmd,rev,paths):
 req=b''.join((rev+':'+prefix+path+'\n').encode() for path in paths)
 z=sp.run(cmd+['cat-file','--batch'],input=req,capture_output=True,check=True)
 f=io.BytesIO(z.stdout);d={}
 for path in paths:
  h=f.readline().split();assert len(h)==3 and h[1]==b'blob',(path,h)
  b=f.read(int(h[2]));assert f.read(1)==b'\n' and blob(b)==h[0].decode()
  d[path]=b
 assert not f.read(1);return d
def listdiff(g,a,b):
 raw=sp.check_output(g+['diff-tree','--no-commit-id','--no-renames','--name-only','-r','-z',a,b])
 x=[q.decode() for q in raw.split(b'\0') if q]
 assert all(p.startswith(prefix) for p in x)
 return sorted(p[len(prefix):] for p in x)

def inputs():
 a=objects(loc,parent,dependencies())
 for k,b in a.items():assert P(k).read_bytes()==b and blob(b)==T['inputs'].get(k,blob(b))
 for p in (W/'contract').iterdir():a['contract/'+p.name]=p.read_bytes()
 assert sorted(blob(v) for k,v in a.items() if k.startswith('contract/'))==sorted(T['contract']['blobs'].values())
 return a
def check0():
 assert git('rev-parse','--show-prefix').decode().strip()==prefix
 assert git('branch','--show-current').decode().strip()==T['branch']
 assert git('rev-parse','HEAD').decode().strip()==parent
 assert not git('diff','--name-only') and not (W/'headless.id').exists()
 x={p:P(p).read_bytes() for p in scoped()};y=inputs()
 print('payload',len(x),sum(map(len,x.values())),'support',len(y),sum(map(len,y.values())))
 public(x|y)
 for k,v in T['inputs'].items():assert blob(P(k).read_bytes())==v
 for k,b in x.items():
  if k.startswith('ce12/iso/parent/'):assert b==P(k.removeprefix('ce12/iso/parent/')).read_bytes()
 assert all(sha(P(k).read_bytes())==v for k,v in get(J/'N5_release.json')['derivative'].items())
 print('scope checked')
def stage():
 check0()
 a={p:P(p).read_bytes() for p in scoped()}
 paths=listdiff(loc,parent,git('write-tree').strip().decode())
 print('missing',sorted(set(a)-set(paths))[:20],'extra',sorted(set(paths)-set(a))[:5])
 assert paths==list(a) and objects(loc,'',paths)==a
 print('INDEX_OK',len(paths))
def output(g,*a):return sp.check_output(g+list(a)).decode().strip()
def point():
 h=output(loc,'ls-remote','--exit-code',URL,'refs/heads/'+T['branch']).split()[0]
 api=json.loads(sp.check_output(['gh','api','repos/yfei7131-source/aiar-/branches/agent%2Fmaster-r5-r6-r3','--jq','{commit:.commit.sha,tree:.commit.commit.tree.sha}']))
 assert h==api['commit']==output(loc,'rev-parse','HEAD') and api['tree']==output(loc,'rev-parse','HEAD^{tree}')
 return h,api
def receipt(letter):
 os.environ['GIT_NO_LAZY_FETCH']='1'
 z=remote
 h,api=point()
 expected=parent if letter=='C' else get(D/'INDEX.json')['C']
 assert output(z,'rev-parse','P' if letter=='C' else 'C')==expected
 assert output(loc,'show','-s','--format=%P',h)==expected
 a=listdiff(loc,expected,h)
 assert a==(scoped() if letter=='C' else sorted((D/k).as_posix() for k in ('INDEX.json',name)))
 print('remote head',h,api,'delta',len(a))
 sp.run(z+['-c','maintenance.auto=false','fetch','--filter=blob:none','--no-tags','--no-recurse-submodules',URL,h+':refs/heads/'+letter],check=True)
 assert output(z,'rev-parse',letter)==h and output(z,'show','-s','--format=%P',h)==expected
 assert output(z,'rev-parse',h+'^{tree}')==api['tree'] and listdiff(z,expected,h)==a
 def missing():
  return [q[1:] for q in sp.check_output(z+['rev-list','--objects','--missing=print',h,'^'+expected]).splitlines() if re.fullmatch(rb'\?[0-9a-f]{40}',q)]
 o=missing()
 print('fetch delta blob count',len(o))
 if o:
  assert len(o)<=len(a)
  sp.run(z+['-c','maintenance.auto=false','fetch','--refetch','--no-filter','--no-write-fetch-head','--no-auto-maintenance','--no-tags','--no-recurse-submodules','--stdin',URL],input=b'\n'.join(o)+b'\n',check=True)
 assert not missing()
 b=objects(z,h,a);assert b==objects(loc,h,a)
 assert all(P(k).read_bytes()==v for k,v in b.items())
 assert point()==(h,api)
 r=dict(stage=letter,repo=URL,branch=T['branch'],parent=expected,commit=h,tree=api['tree'],status='REMOTE_VERIFIED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),method='GitHub branches API + ls-remote before and after. Dedicated bare fetch from GitHub without local alternates. Compare parent, tree and exact changed paths. Read every changed blob from fetched objects via cat-file --batch with lazy fetch disabled. Check raw bytes against local commit and working files.',files=len(a),bytes=sum(map(len,b.values())),members={k:detail(v) for k,v in b.items()})
 dump(W/('receipt'+letter+'.json'),r);print({k:v for k,v in r.items() if k not in ['members','method']})
 return r,b
def verify(raw,extract=False):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  safe(z.namelist());assert z.testzip() is None
  assert all(not i.is_dir() and i.external_attr>>16==0o100644 and not i.flag_bits&1 for i in z.infolist())
  if extract:
   w=W/('extract_'+uuid.uuid4().hex[:6]);w.mkdir()
   z.extractall(w)
   a={p.relative_to(w).as_posix():p.read_bytes() for p in w.rglob('*') if p.is_file()}
   assert set(a)==set(z.namelist())
  else:a={k:z.read(k) for k in z.namelist()}
  public(a)
  s=a.pop('SHA256SUMS').decode().splitlines()
  assert sorted(s)==sorted(sha(v)+'  '+k for k,v in a.items())
  m=json.loads(a.pop('MANIFEST.json'))['files']
  assert len(m)==len(a) and {x['path']:(x['bytes'],x['sha256']) for x in m}=={k:(len(v),sha(v)) for k,v in a.items()}
  g=json.loads(a['GITHUB_RECEIPT.json']);t=json.loads(a['VERSION_INDEX.json'])
  assert t['C']==g['commit'] and t['C_tree']==g['tree'] and t['P']==g['parent']==parent
  assert all(detail(a[k])==v for k,v in g['members'].items()) and all(detail(a[k])==v for k,v in t['support'].items())
  assert a['HANDOFF.md']==a['ce12/HANDOFF.md']
  print('CRC and manifest verified',len(z.namelist()),len(m),len(s),extract)
  return dict(files=len(z.namelist()),manifest=len(m),sums=len(s),nested=0,CRC='PASS',C=t['C'])
def pack():
 assert not D.exists()
 c=get(W/'receiptC.json');assert point()[0]==c['commit']
 a=objects(remote,c['commit'],list(c['members']));y=inputs()
 a.update(y);a.update({'GITHUB_RECEIPT.json':enc(c),'HANDOFF.md':a['ce12/HANDOFF.md']})
 a['VERSION_INDEX.json']=enc(dict(task=T['task'],execution='PARTIAL',signoff='CENTRAL PENDING | NOT FROZEN | NOT FOR FAB',P=parent,P_tree=T['tree'],C=c['commit'],C_tree=c['tree'],engineering_root=prefix,scope='Extract at a short path. Commands run at package root. ce12/iso/parent/ecad holds P KiCad input. FCStd containers are XML and original streams under ce12/iso/cad. Rebuild via restore.py. Contracts include archived metadata only.',contract=T['contract'],support={k:detail(v) for k,v in y.items()}))
 a['MANIFEST.json']=enc(dict(task=T['task'],files=[dict(path=k,bytes=len(v),sha256=sha(v)) for k,v in sorted(a.items())]))
 a['SHA256SUMS']=''.join(sha(v)+'  '+k+'\n' for k,v in sorted(a.items())).encode()
 public(a)
 f=io.BytesIO()
 with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for k,b in sorted(a.items()):
   i=zipfile.ZipInfo(k,(2026,12,18,0,0,0));i.create_system=3;i.external_attr=0o100644<<16
   z.writestr(i,b,compress_type=zipfile.ZIP_STORED if k.endswith('.xz') else zipfile.ZIP_DEFLATED)
 raw=f.getvalue();assert len(raw)<100*1024**2
 check=verify(raw,True)
 assert point()[0]==c['commit']
 idx=dict(task=T['task'],P=parent,C=c['commit'],C_tree=c['tree'],name=name,**detail(raw),checks=check,scope='PARTIAL / NOT FOR FAB / central review pending')
 D.mkdir()
 with (D/name).open('xb') as f:f.write(raw)
 assert (D/name).read_bytes()==raw
 with (D/'INDEX.json').open('xb') as f:f.write(enc(idx))
 print(idx)
def finish():
 r,b=receipt('A');idx=json.loads(b[(D/'INDEX.json').as_posix()]);payload=b[(D/name).as_posix()]
 assert all(idx[k]==v for k,v in detail(payload).items()) and verify(payload)==idx['checks'] and idx['C']==r['parent']
 print('REMOTE_VERIFIED',idx)
if __name__=='__main__':
 {'check':check0,'stage':stage,'readC':lambda:receipt('C'),'pack':pack,'readA':finish}[sys.argv[1]]()
