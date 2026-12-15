"""DEC-223. Build only after C. Read-only verify checks both local files and all nested bytes."""
from basis import *
from guards import unzip,check_contents,strict,unique,M,S
folder='deliveries/ENERGY-ARCH-05/'
arc=D/folder
prefix=task.replace('-','_')
inner=prefix+'_ENGINEERING.zip'
outer=prefix+'_DELIVERY.zip'
index='ENGINEERING_INDEX.json'
receipt='DELIVERY_RECEIPT.json'
state='FAIL / REWORK_SCOPED / NOT FROZEN / NOT FOR FAB'
ck=lambda name,b:(sha(b)+'  '+name+'\n').encode()
def pack(items):
 unique(items)
 buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w') as z:
  for n,d in sorted(items.items()):
   assert not n.lower().endswith('.zip') or n==inner
   a=zipfile.ZipInfo(n,(2026,12,16,0,0,0))
   a.create_system=3;a.external_attr=0o100644<<16
   z.writestr(a,d,compress_type=zipfile.ZIP_STORED if n.endswith(('.xz','.gz','.zip','.FCStd')) else zipfile.ZIP_DEFLATED,compresslevel=6)
 return buf.getvalue()
def hdr(commit,tree):
 return dict(task=task,version=version,repo=repo,branch=branch,scope=scope,parent=P,central=central,payload=commit,payload_tree=tree,engineering=state,central_acceptance='PENDING',formal_routing_authorized=False)
def parts():
 return {'ed.py','geo.py','guards.py','joint.py','cad_ref.py','T0.json','GATE_PRESERVATION_MATRIX.json','SAFETY_REQUIREMENTS_MATRIX.json','spice/od.lib','spice/inputs.json','checks/assembly.json','checks/reference_cad.json','FACT_COST.json','ce2/ki/erc3.json','ce2/ki/final3.json','ce2/ki/pcbnew.json','ce2/ICD.json','ce2/BOM.csv','ce2/UID.csv','ce2/GPIO.csv','ce2/FPC.csv','ce2/identity.csv','ce2/contact84.csv','ce2/slots.json','ce2/DFM.json','ce2/native.json','ce2/assembly.json','ce2/waves/stagger.cir','ce2/core.py','ce2/fixture.py','ce2/layout.py','ce2/fitcheck.py','ce2/space.py','ce2/kgraph.py','ce2/sym-lib-table'}
  # Unchanged historical raw files remain in the same Git tree at P. Embed only the necessary negative control.
def historical():
 return {n for n in obj('ce5/T0.json')['inputs'] if n.startswith(('ce3/','ce4/','log/'))}|{'ce3/privacy.csv','ce3/order.csv','ce3/native/balanced.partial.raw.bp.xz','ce3/native/balanced.cir','ce3/cost.json','ce3/section.json','ce3/serial.csv','ce3/ICD.json','ce4/rails.csv','ce4/margin.csv','ce4/cycle.csv','ce4/charge/v_skip2.cir','ce4/charge/v_reset155.cir','ce4/charge/fine_primary.cir','ce4/power/qualfine.cir','ce4/power/pack.cir','ce4/power/packshort.cir'}
def include(n):return n in parts() or n in historical() or n.startswith(('ce5/','ecad/','mechanical/'))
def archived(n):return 'ce5/workspace-ignore.txt' if n=='ce5/.gitignore' else n
def original(n):return 'ce5/.gitignore' if n=='ce5/workspace-ignore.txt' else n
def build():
 assert D==root/scope and not arc.exists() and Path.cwd()==D
 assert not git('status','--porcelain=v1','-uall')
 assert git('branch','--show-current').decode().strip()==branch
 c,ct,p=git('rev-parse','HEAD','HEAD^{tree}','HEAD^').decode().split()
 assert p==P
 hw=hdr(c,ct)
 log=obj('ce5/_run/C-readback.json')
 assert log['commit']==c and log['tree']==ct and log['parent']==p
 assert log['status'] in ('REMOTE_VERIFIED','PARTIAL','LOCAL_ONLY')
 tree={x.split('\t')[1]:x.split()[2] for x in git('ls-tree','-r',c+':'+scope).decode().splitlines()}
 fs={k:(D/k).read_bytes() for k in tree if include(k)}
 assert parts()|historical()<=fs.keys() and all(blob(b)==tree[k] for k,b in fs.items())
 change={n.removeprefix(scope+'/') for n in git('diff','--no-renames','--name-only',p,c).decode().splitlines()}
 assert change<=fs.keys()
 delta={n:info(fs[n]) for n in sorted(change)}
 assert log['delta']==delta
 hist=obj('ce5/T0.json')
 assert hist['binding']==fixed and hist['parent']==p
 idx=dict(**hw,payload_sync=log['status'],readback=log,changed_count=len(delta),included_originals=len(fs),same_parent_reused=len(fs)-len(delta),fixed_inputs=fixed,predecessor=dict(tree=hist['tree'],candidate_tree=hist['candidate_tree'],paths='P:ce4/HANDOFF.md and ce5/T0.json. EA04 evidence and scripts remain at P. T0.json at package root is the legacy dependency for ed.py.'),entry='ce5/HANDOFF.md',acceptance='ce5/acceptance.csv',recovery='ce5/decisions.md',remaining=['DG-RC01 service envelope and independent current protection','DG-RC02 cells, OVP and low-current control','DG-RC03 signed connector and 84 contact obligations','DG-RC04 data chain and privacy cut-off','DG-RC05 missing positions, drivers and native layout','DG-RC06 assembly, stack, skin and mass','DG-RC07 verified supply and real cash'])
 idx['workspace_translation']={'ce5/workspace-ignore.txt':'ce5/.gitignore'}
 assert 'ce5/workspace-ignore.txt' not in fs
 fs={archived(k):v for k,v in fs.items()}
 fs['VERSION_INDEX.json']=enc(idx)
 fs['HANDOFF.md']=('# '+task+' · '+version+'\n\n'+state+'\n\n工程提交 '+c+'  \n固定父 '+P+'  \n仓库 https://github.com/'+repo+'/tree/'+c+'/'+scope+'\n\n从 [本轮工程交接](ce5/HANDOFF.md)、[量化矩阵](ce5/acceptance.csv) 和 [裁定输入](ce5/decisions.md) 开始。VERSION_INDEX.json 绑定工程提交及增量。原生设计见 ecad 和 mechanical，研究夹具、原始数据与复核代码见 ce5。历史失败和全部门禁保留。SNAP-1 BLOCKED，FINAL NOT_GENERATED。禁止制造、上电或生产放行。\n').encode()
 fs[M]=enc(dict(**hw,file_count=len(fs),total_bytes=sum(map(len,fs.values())),files=[dict(path=n,**info(b),source='C:'+scope+'/'+original(n) if original(n) in tree and tree[original(n)]==blob(b) else 'generated at seal') for n,b in sorted(fs.items())]))
 fs[S]=b''.join(ck(n,fs[n]) for n in sorted(fs))
 assert not check_contents(fs)
 ib=pack(fs)
 rx=dict(**hw,inner=dict(name=inner,**info(ib)),inner_files=len(fs),original_files=idx['included_originals'],changed_files=len(delta),payload_sync=log['status'],archive='LOCAL_ONLY at creation. Subsequent A receipt external.',manifest_sha256=sha(fs[M]),handoff_sha256=sha(fs['ce5/HANDOFF.md']),version_index_sha256=sha(fs['VERSION_INDEX.json']),created=now())
 z={inner:ib,inner+'.sha256':ck(inner,ib)}
 ob=pack({**z,receipt:enc(rx)})
 assert len(ob)<100*1024**2
 z.update({outer:ob,outer+'.sha256':ck(outer,ob)})
 idx['sealed']={n:info(b) for n,b in z.items()}
 idx['receipt']=rx
 z[index]=enc(idx)
 for n,b in z.items():out(folder+n,b,'xb')
def verify():
 names={inner,inner+'.sha256',outer,outer+'.sha256',index}
 assert {p.name for p in arc.iterdir()}==names
 fs={n:(arc/n).read_bytes() for n in names}
 for n in [inner,outer]:assert fs[n+'.sha256']==ck(n,fs[n])
 ext=unzip(fs[outer])
 assert set(ext)=={inner,inner+'.sha256',receipt}
 assert all(ext[n]==fs[n] for n in (inner,inner+'.sha256'))
 r=strict(ext[receipt]);x=strict(fs[index]);contents=unzip(ext[inner])
 assert not check_contents(contents) and x.pop('receipt')==r
 assert x.pop('sealed')=={n:info(b) for n,b in fs.items() if n!=index}
 assert contents['VERSION_INDEX.json']==enc(x)
 assert r['inner']==dict(name=inner,**info(fs[inner])) and r['inner_files']==len(contents)
 assert r['manifest_sha256']==sha(contents[M]) and r['handoff_sha256']==sha(contents['ce5/HANDOFF.md']) and r['version_index_sha256']==sha(contents['VERSION_INDEX.json'])
 m=strict(contents[M]);c=x['payload'];ct=x['payload_tree']
 assert all(re.fullmatch('[0-9a-f]{40}',a) for a in [c,ct])
 for a in (x,m,r):
  assert all(a[k]==v for k,v in hdr(c,ct).items())
 assert r['payload_sync']==x['payload_sync']==x['readback']['status']
 assert x['readback']['commit']==c and x['readback']['tree']==ct and x['readback']['parent']==P
 current=strict(contents['ce5/T0.json'])
 assert current['binding']==fixed and current['parent']==P and x['fixed_inputs']==fixed
 for item in m['files']:
  n=item['path'];b=contents[n]
  assert blob(b)==item['git_blob']
  if n in ['HANDOFF.md','VERSION_INDEX.json']:assert item['source']=='generated at seal'
  else:
   assert include(n) and item['source']=='C:'+scope+'/'+original(n)
   assert (D/original(n)).read_bytes()==b,n
 assert len(contents)-4==x['included_originals']==r['original_files']
 assert len(x['readback']['delta'])==r['changed_files']==x['changed_count']
 for n,rec in x['readback']['delta'].items():assert info(contents[archived(n)])==rec
 for key in (task,version,P,c,'NOT FOR FAB','ce5/HANDOFF.md'):assert key in contents['HANDOFF.md'].decode()
 for key in (task,version,P,central,'NOT FOR FAB','formal_routing_authorized=false','SNAP-1 BLOCKED','FINAL NOT_GENERATED','ce5/cross.py'):
  assert key in contents['ce5/HANDOFF.md'].decode()
 assert len(list(csv.DictReader(contents['ce5/acceptance.csv'].decode().splitlines())))==20
 assert not any(n.lower().endswith('.zip') or n.startswith(('deliveries/','ce5/_run/','delivery/')) for n in contents)
 assert strict(contents['ce5/V.json'])['complete_raw']==62
 for item in strict(contents['ce5/V.json'])['records']:
  assert sum('ce5/'+f+'/'+item+'.raw.bp.xz' in contents for f in ('power','charge'))==1
 assert len([n for n in contents if n.endswith('.raw.bp.xz')])==63
 assert strict(contents['ce5/V.json'])['formal_defects_closed']==0
 print(enc(dict(payload=c,checks='names, paths, duplication, CRC, MANIFEST, SUMS, Git blobs, all disk originals, HANDOFF, receipt, index and both external digests OK',files_inner=len(contents),files_outer=len(ext),archive={n:info(fs[n]) for n in sorted(fs)})).decode())
if __name__=='__main__':
 assert sys.argv[1:] in (['build'],['verify'])
 if sys.argv[1]=='build':build()
 verify()
