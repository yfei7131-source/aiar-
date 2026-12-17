"""Serial JOINT-11 receipt builder. No commits, pushes or updates to previous packages."""
from j import *
from pathlib import PurePosixPath
D=P('deliveries/JOINT-11')
name='HALO_INT02_JOINT_11_'
inner=name+'ENGINEERING.zip';outer=name+'DELIVERY.zip';idx='VERSION_INDEX.json'
prefix='engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01/'
filesA=[inner,inner+'.sha256',outer,outer+'.sha256',idx]
def enc(x):return (json.dumps(x,indent=2,ensure_ascii=False)+'\n').encode()
def info(b):return dict(bytes=len(b),sha256=sha(b),blob=blob(b))
def checksum(name,b):return (sha(b)+'  '+name+'\n').encode()
def checkpaths(paths):
 assert paths and len(paths)==len({s.casefold() for s in paths})
 for s in paths:
  p=PurePosixPath(s)
  assert p.as_posix()==s and not p.is_absolute() and not (set(p.parts)&{'','..','.'}) and all(not x.endswith((' ','.')) for x in p.parts)
  assert re.fullmatch('[A-Za-z0-9_./+-]+',s),s
def pack(parts):
 checkpaths(list(parts));f=io.BytesIO()
 with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for k,b in sorted(parts.items()):
   zi=zipfile.ZipInfo(k,(2026,12,18,0,0,0));zi.create_system=3;zi.external_attr=0o100644<<16
   z.writestr(zi,b,compress_type=zipfile.ZIP_STORED if k.endswith(('.xz','.zip','.FCStd')) else zipfile.ZIP_DEFLATED)
 return f.getvalue()
def unpack(b):
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  checkpaths(z.namelist());assert z.testzip() is None
  assert all(not a.is_dir() and (a.external_attr>>16)&0o170000!=0o120000 for a in z.infolist())
  return {k:z.read(k) for k in z.namelist()}
def inspect_pair(a):
 assert set(a)==set(filesA)
 oi=json.loads(a[idx]);out=unpack(a[outer]);assert set(out)=={inner,inner+'.sha256','DELIVERY_RECEIPT.json'}
 assert out[inner]==a[inner] and out[inner+'.sha256']==a[inner+'.sha256']
 for k in [inner,outer]:assert checksum(k,a[k])==a[k+'.sha256']
 for k in filesA[:-1]:assert info(a[k])==oi['archives'][k]
 receipt=json.loads(out['DELIVERY_RECEIPT.json']);assert receipt['inner']==info(a[inner]) and receipt['P']==parent and receipt['C']==oi['C']
 data=unpack(a[inner]);sums=data.pop('SHA256SUMS')
 assert sums==b''.join(checksum(k,v) for k,v in sorted(data.items()))
 manifest=json.loads(data.pop('MANIFEST.json'));assert manifest=={k:info(b) for k,b in data.items()}
 ver=json.loads(data.pop(idx));assert ver['C']==oi['C'] and ver['C_tree']==oi['C_tree'] and ver['P']==parent and ver['P_tree']==T['P_tree']
 assert set(ver['objects'])==set(data)
 for k,b in data.items():
  assert all(ver['objects'][k][n]==h for n,h in info(b).items())
 assert [k for k in data if k.lower().endswith('t0.json')]==['ce11/T0.json']
 assert json.loads(data['ce11/T0.json'])==T and T['task']=='HALO-INT02-JOINT-11' and T['P']==parent
 assert {'HANDOFF.md','ce11/MATRIX.csv','ce11/REPRODUCE.md','ce11/iso/rev2/Mobile11.kicad_sch'}<=data.keys()
 assert ver['payload']==oi['payload'] and len(ver['payload'])==len([x for x in ver['objects'].values() if x['revision']==ver['C']])
 return dict(outer_crc=len(out),inner_crc=len(data)+3,sha_entries=len(data)+2,manifest_entries=len(data)+1,indexed=len(data),C_paths=len(oi['payload']))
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
def changed():
 return sorted([p.as_posix() for p in J.rglob('*') if p.is_file() and '_run' not in p.parts and '__pycache__' not in p.parts and p.suffix!='.kicad_prl']+[bd(i).as_posix() for i in (1,2,3)])
def deps():
 d=set(T['inputs'])-{'ce10/T0.json'}
 for p in ['ce10/t01_services.csv','ce10/t01_rails_timeline.csv','ce10/t02_hf.csv','ce10/t02_probe_trace.csv','ce10/t03_fault_matrix.csv','ce10/t04_delta_summary.json','ce10/t05_port_tolerance.csv','ce10/t05_cad_summary.json','ce10/t06_mass_cost_thermal.csv','ce10/sources.md','ce7/battery.csv','ce8/services.csv','mechanical/HALO.FCStd','ce10/iso/Mobile10.kicad_sym','ce10/iso/Mobile10_BOM.csv','ce10/iso/Mobile10_nodes.json','ce10/iso/sym-lib-table','ce10/check/m10_1erc.json','ce10/log/m10_1net.json']:d.add(p)
 for s in ['F1_return_h1','F2_bothcaps_h1','F2_common_h1','F3_common_h1','F3_choke_short_h1','F3_stray_h2']:d.add('ce10/lab/'+s+'.xz')
 for p in P('ce10/iso/lab').glob('F*.cir'):
  if not p.name.startswith(('F3_bothcaps',)):d.add(p.as_posix())
 for pat in ('symbols/*.kicad_sym','footprints/*/*.kicad_mod','kicad_project/*.kicad_dru','kicad_project/*.kicad_pro','kicad_project/*-lib-table'):
  d.update(p.as_posix() for p in P('ecad').glob(pat))
 return sorted(d)
def stage_c():
 assert not git('diff','--cached','--name-only') and not D.exists()
 assert git('rev-parse','HEAD').decode().strip()==parent
 assert git('branch','--show-current').decode().strip()==T['branch']
 assert git('ls-remote','origin','refs/heads/'+T['branch']).split()[0].decode()==parent
 assert git('rev-parse','--show-prefix').decode().strip()==prefix
 ps=changed();checkpaths(ps)
 assert len(ps)>300 and all(p.startswith('ce11/') or p in T['inputs'] for p in ps)
 for path in ps:
  p=P(path);b=p.read_bytes();assert len(b)>0 and not p.is_symlink() and len(b)<50*1024**2
  if p.suffix not in ('.xz','.FCStd'):
   for v0 in [str(P.home()),str(P.cwd())]:assert v0 not in b.decode() and v0.replace('\\','\\\\') not in b.decode()
 for p in deps():
  if p not in ps:assert P(p).read_bytes()==src(p),p
 assert all(sha(bd(i).read_bytes())==get(J/'D_invariance.json')[i-1]['pcbs_sha256'] for i in (1,2,3))
 print('validated',len(ps),'payload files and',len(deps()),'bindings')
 sp.run(['git','--literal-pathspecs','add','--pathspec-from-file=-','--pathspec-file-nul'],input=b'\0'.join(p.encode() for p in ps)+b'\0',check=True)
 assert sorted(git('diff','--cached','--name-only','--relative').decode().splitlines())==ps
 assert set(git('diff','--cached','--name-only').decode().splitlines())=={prefix+p for p in ps}
 assert all(P(k).read_bytes()==b for k,b in objects(['git'],'',ps).items())
def archive():
 assert not D.exists()
 c,prev,tree=git('log','-1','--format=%H %P %T').decode().split()
 assert prev==parent and git('ls-remote','origin','refs/heads/'+T['branch']).split()[0].decode()==c
 ps=listdiff(['git'],parent,c);assert ps==changed()
 payload=objects(['git'],c,ps);baseline=objects(['git'],parent,deps())
 return make(c,tree,payload,baseline)
def make(c,tree,payload,baseline):
 data={};version={};paths={}
 for rev,items in [(c,payload),(parent,baseline)]:
  for key,b in items.items():
   fn=('parent/' if rev==parent and key in payload else '')+key
   if fn=='ce11/HANDOFF.md':fn='HANDOFF.md'
   assert fn not in data
   if key in T['inputs'] and rev==parent:assert blob(b)==T['inputs'][key]
   data[fn]=b;version[fn]=dict(revision=rev,path=key,**info(b))
   if rev==c:paths[key]=info(b)
 binding=dict(task=T['task'],repo=T['repo'],branch=T['branch'],P=parent,P_tree=T['P_tree'],C=c,C_tree=tree,contract=T['contract_blob'],prefix=prefix,status='REWORK_SCOPED / NOT FOR FAB',route_authorized=False,central='PENDING',sync_at_seal='C_PUSHED_HEAD_CONFIRMED_A_PENDING')
 data[idx]=enc(dict(**binding,payload=paths,objects=version,history_T0_reference_only=T['inputs']['ce10/T0.json']))
 data['MANIFEST.json']=enc({k:info(b) for k,b in sorted(data.items())})
 data['SHA256SUMS']=b''.join(checksum(k,v) for k,v in sorted(data.items()))
 ib=pack(data);out={inner:ib,inner+'.sha256':checksum(inner,ib),'DELIVERY_RECEIPT.json':enc(dict(**binding,inner=info(ib),filename=inner,inner_members=len(data)))}
 ob=pack(out)
 a={inner:ib,inner+'.sha256':out[inner+'.sha256'],outer:ob,outer+'.sha256':checksum(outer,ob)}
 a[idx]=enc(dict(**binding,payload=paths,archives={k:info(b) for k,b in a.items()},destination=D.as_posix(),gaps='See ce11/MATRIX.csv and ce11/HANDOFF.md. Netlist absolute prefixes kept local. Confirm final A separately.'))
 validation=inspect_pair(a)
 print(validation,info(ib),info(ob))
 D.mkdir(exist_ok=False)
 for k,b in a.items():
  with (D/k).open('xb') as f:f.write(b)
 assert inspect_pair({k:(D/k).read_bytes() for k in a})==validation
 return validation
if __name__=='__main__':dict(stage=stage_c,archive=archive)[sys.argv[1]]()
