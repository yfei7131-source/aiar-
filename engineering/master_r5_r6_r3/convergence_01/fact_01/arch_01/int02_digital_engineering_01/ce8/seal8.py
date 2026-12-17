"""Create archives once at payload C. Verify can run separately on any local delivery directory."""
from base8 import *
from pathlib import PurePosixPath,PureWindowsPath
task='HALO-INT02-JOINT-08'
deliver='deliveries/JOINT-08';dest=D/deliver
stem=task.replace('-','_')
inn=stem+'_ENGINEERING.zip';outer=stem+'_DELIVERY.zip'
names=['MANIFEST.json','SHA256SUMS.txt','VERSION_INDEX.json','HANDOFF.md']
def safe(a):
 assert a and not a.startswith('/')and not PureWindowsPath(a).drive and '\\'not in a and ':'not in a
 assert all(w not in ('','.','..') and not w.endswith((' ','.')) and not PureWindowsPath(w).is_reserved()for w in a.split('/'))
def inventory(z):
 n=z.namelist()
 for w in n:safe(w)
 assert len(n)==len(set(v0.casefold()for v0 in n))and z.testzip()is None
 assert all(not t.is_dir() and (t.external_attr>>16)&0o170000!=0o120000 and not t.flag_bits&1 for t in z.infolist())
 return set(n)
def sums(k,b):return (sha(b)+'  '+k+'\n').encode()
def zip8(fn,entries):
 with zipfile.ZipFile(fn,'x',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
  for k,b in entries.items():
   safe(k);z.writestr(k,b,compress_type=zipfile.ZIP_STORED if k.endswith(('.xz','.zip','.FCStd')) else zipfile.ZIP_DEFLATED)
def verify8(dd):
 b=(dd/inn).read_bytes();o=(dd/outer).read_bytes()
 for k,w in [(inn,b),(outer,o)]:assert (dd/(k+'.sha256')).read_bytes()==sums(k,w)
 with zipfile.ZipFile(io.BytesIO(o))as z:
  assert inventory(z)=={inn,inn+'.sha256','DELIVERY_RECEIPT.json'}
  assert z.read(inn)==b and z.read(inn+'.sha256')==sums(inn,b)
  r=json.loads(z.read('DELIVERY_RECEIPT.json'));assert r['inner']==info(b)
 with zipfile.ZipFile(io.BytesIO(b))as z:
  n=inventory(z);idx=json.loads(z.read(names[2]));m=json.loads(z.read(names[0]))['members'];assert set(m)==n-set(names[:2])
  assert r['payload']==idx['C']and idx['P']==P and r['parent']==P and idx['task']==task
  assert z.read('HANDOFF.md')==z.read('ce8/HANDOFF.md')
  assert all(info(z.read(k))==f for k,f in m.items())
  assert z.read(names[1])==b''.join(sums(k,z.read(k))for k in sorted(n-{names[1]}))
 return dict(task=task,P=P,C=r['payload'],outer_members=3,inner_members=len(n),manifest=len(m),sha_entries=len(n)-1,crc=True,paths=True,exact=True,outer=info(o),inner=info(b))
def seal(c):
 assert git('rev-parse','HEAD').decode().strip()==c and git('rev-parse',c+'^').decode().strip()==P
 assert git('branch','--show-current').decode().strip()==branch and not git('status','--porcelain','-uall')
 assert not dest.exists()
 # Read only tracked C bytes from exact working files, backed by verified Git blob IDs
 extras='ed.py geo.py joint.py T0.json cad_ref.py mechanical/HALO.FCStd ce7/battery.csv ce7/budgets.csv ce7/curves.csv ce7/slots.csv ce7/routes.csv ce7/sources.md ce7/caps.csv ce7/bom.csv ce7/trade.csv ce7/faults.csv ce7/net_hold.csv'.split()
 files={}
 for e in git('ls-tree','-r',c+':'+scope).decode().splitlines():
  head,k=e.split('\t')
  if k.startswith(('ecad/','ce8/')) or k in extras:
   assert head.startswith('100644 blob ') and not k.startswith('ce8/_run/')
   b=(D/k).read_bytes();assert blob(b)==head.split()[2];files[k]=b
 assert set(extras)<=files.keys()
 deps=['ce6/cost.json', 'ce6/FACT.json', 'ce6/partitions.json', 'ce6/energy.json', 'ce6/pairs7.json', 'ce6/reconciliation.csv', 'ce4/V.json', 'ce5/V.json', 'ce7/trace.csv', 'ce7/HANDOFF.md', 'ce7/ERC25.csv', 'ce7/net_delta.json', 'ce7/acceptance.csv', 'ce7/literature.json', 'ce7/D_joint.csv', 'ce7/transport.csv', 'ce7/load7.py', 'ce7/applicability.csv', 'ce7/edge.py', 'ce7/spice7.py', 'ce7/iso7.py', 'ce7/six.csv', 'ce7/remote_bytes.py', 'ce7/check/post1drc.json', 'ce7/check/post1erc.json', 'ce7/check/post2drc.json', 'ce7/check/post2erc.json', 'ce7/check/post3drc.json', 'ce7/check/post3erc.json', 'ce7/lab/gridstray1.xz', 'ce7/lab/gridstray2.xz', 'ce7/lab/stackshort1.xz', 'ce7/lab/stackshort2.xz', 'ce7/lab/stackbridge1.xz', 'ce7/lab/stackbridge2.xz', 'ce7/lab/chg1.xz', 'ce7/lab/chg2.xz']
 fixed={}
 for k in deps:
  p=(D/k).resolve().relative_to(root).as_posix();bb=(D/k).read_bytes();assert git('rev-parse',P+':'+p).decode().strip()==blob(bb)
  fixed[p]=info(bb)
 v=dict(task=task,repo='yfei7131-source/aiar-',branch=branch,P=P,C=c,C_tree=git('rev-parse',c+'^{tree}').decode().strip(),central=Z,scope=scope,relative_base='extract in a new directory; do not overwrite any checkout',requirements=read('T0.json')[0]['bindings'],immutable_P_dependencies=fixed,retained_history='Full P tree. Earlier failures referenced, no previous archives repackaged.',technical='FAIL / REWORK_SCOPED',acceptance='PENDING_CENTRAL')
 files[names[2]]=enc(v);files[names[3]]=files['ce8/HANDOFF.md']
 files[names[0]]=enc(dict(exclude=names[:2],members={k:info(b)for k,b in files.items()}))
 files[names[1]]=b''.join(sums(k,files[k])for k in sorted(files))
 dest.mkdir()
 zip8(dest/inn,files);inner=(dest/inn).read_bytes()
 (dest/(inn+'.sha256')).write_bytes(sums(inn,inner))
 with zipfile.ZipFile(dest/inn)as z:
  assert inventory(z)==set(files) and all(z.read(k)==b for k,b in files.items())
 assert sums(inn,(dest/inn).read_bytes())==(dest/(inn+'.sha256')).read_bytes()
 atC=read('_run/C_remote.json')
 assert atC['commit']==c
 r=dict(task=task,parent=P,payload=c,payload_tree=v['C_tree'],payload_remote_verified=atC['verified'],branch=branch,scope=scope,inner_name=inn,inner=info(inner),technical=v['technical'],seal_utc=now(),state_at_seal='PARTIAL'if atC['verified']else'LOCAL_ONLY',archive_at_seal='not committed yet',acceptance='PENDING_CENTRAL',route_authorized='NO')
 zip8(dest/outer,{inn:inner,inn+'.sha256':sums(inn,inner),'DELIVERY_RECEIPT.json':enc(r)})
 (dest/(outer+'.sha256')).write_bytes(sums(outer,(dest/outer).read_bytes()))
 audit=verify8(dest)
 q=dict(receipt=r,validation=audit,payload_delta=atC['files'],payload_file_count=len(atC['files']),artifact_fingerprints={k:info((dest/k).read_bytes()) for k in [inn,outer,inn+'.sha256',outer+'.sha256']},resume=scope+'/ce8/_run/',limits='no archive self-reference; final SHA and actual remote state in external receipt. NOT FOR FAB')
 (dest/'ENGINEERING_INDEX.json').write_bytes(enc(q))
 print(audit)
if __name__=='__main__':
 if sys.argv[1]=='check':print(verify8(Path(sys.argv[2])if len(sys.argv)>2 else dest))
 elif sys.argv[1]=='seal':seal(sys.argv[2])
