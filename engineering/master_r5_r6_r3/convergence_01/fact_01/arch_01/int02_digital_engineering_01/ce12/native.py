"""JOINT-12. Explicit isolated destination only, no active project writes, no UI."""
from gateway import *
from isolate import E0
N=I/'native';ST=I/'_stage'
def invoke(key,code):
 a=check()
 locked=get(J/'log/bridge.json')[0]
 assert a.get('window_sha256')==locked.get('window_sha256') and a['offline'] and not a['online'] and not a['half'] and a['client'] and a['version']==locked['version']
 w,=request('eda-windows')['windows'];assert w['connected'] and sha(w['windowId'])==a['window_sha256']
 script="""const env=eda.sys_Environment;
 if(!env.isOfflineMode()||env.isHalfOfflineMode()||env.isOnlineMode()||!env.isClient())throw Error('not offline');
 """+code
 log=J/'log'/('api_'+key+'.json')
 assert not log.exists()
 start=time.time()
 try:
  r=u.Request('http://127.0.0.1:49620/execute',json.dumps(dict(windowId=w['windowId'],code=script)).encode(),{'Content-Type':'application/json'})
  with op.open(r,timeout=42) as f:res=json.load(f)
 except u.HTTPError as e:res=json.load(e)
 except Exception as e:res=dict(success=False,error=tidy(str(e)))
 if 'windowId' in res:res['windowId']=sha(res['windowId'])
 x=tidy(json.dumps(res,ensure_ascii=False))
 x=x.replace(str(P.cwd()).replace('\\','\\\\'),'$D').replace(str(P.home()).replace('\\','\\\\'),'$HOME')
 dump(log,dict(identity=a,start_utc=datetime.datetime.fromtimestamp(start,datetime.timezone.utc).isoformat(),s=time.time()-start,category='P1',request=tidy(re.sub(r"new Uint8Array\(\[[0-9,]+\]\)",'new Uint8Array([archived input omitted])',script).replace('\\\\','\\')),response=json.loads(x)))
 print(key,x[:450],flush=True)
 return res
def bundle(i,name,files):
 assert re.fullmatch('[a-zA-Z0-9_-]+',name)
 z=ST/(name+'.zip');z.parent.mkdir(parents=True,exist_ok=True)
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w',compression=8) as f:
  for nm,p in files:
   assert p.is_relative_to(I) and '..' not in p.parts
   a=zipfile.ZipInfo(nm,(2026,12,18,0,0,0));a.compress_type=8;f.writestr(a,p.read_bytes())
 if not z.exists():put(z,b.getvalue())
 assert z.read_bytes()==b.getvalue()
 return z
def load_trial(name,z):
 assert z.resolve().is_relative_to(ST.resolve()) and not z.is_symlink()
 out=N/name
 assert not out.exists() and out.resolve().is_relative_to((P.cwd()/I).resolve())
 out.mkdir(parents=True)
 cmd="""const input=new File([new Uint8Array([%s])],'%s',{type:'application/zip'});
 if(!input || input.size!==%d) return {status:'INPUT_FAIL',size:input?.size};
 const r=await eda.sys_FileManager.importProjectByProjectFile(input,'KiCad',
 {associate3DModel:false,associateFootprint:false},
 {operation:'Offline Client Local Path',folderPath:%s},{updateExistingLibrariesWithTheSameName:false});
 return {status:r?'RETURNED':'UNDEFINED',uuid:r?.uuid};
 """%(','.join(map(str,z.read_bytes())),z.name,z.stat().st_size,json.dumps(out.absolute().as_posix(),ensure_ascii=False))
 res=invoke('import_'+name,cmd)
 if res.get('success') and (res.get('result') or {}).get('uuid'):
  dump(W/(name+'.id'),dict(uuid=res['result']['uuid'],source=sha(z.read_bytes()),folder=out.as_posix()))
 print('disk',len(list(out.rglob('*'))),[a.name for a in out.glob('*')][:4])
def board(i):
 name='J12B'+str(i)
 b=get(J/'parent.json')[str(i)]
 f=[(bd(i,k).name,E0/bd(i,k)) for k in ['kicad_pro','kicad_sch','kicad_pcb','kicad_dru']]
 assert [sha(p.read_bytes()) for _,p in f]==[b['pro'],b['schematic'],b['board'],b['dru']]
 return load_trial(name,bundle(i,name,f))
if __name__=='__main__':
 assert len(sys.argv)==2 and sys.argv[1] in ('1','2','3')
 board(int(sys.argv[1]))

