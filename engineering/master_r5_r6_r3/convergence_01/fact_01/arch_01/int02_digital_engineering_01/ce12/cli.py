"""J12 single offline background renderer. Never target a user session."""
from native import *
EX=P(r'D:\lceda-pro\lceda-pro.exe')
session=W/'headless.id'
def cli(*args,body=None,timeout=95):
 z=sp.run([str(EX),*map(str,args)],input=body.encode() if body else None,timeout=timeout,creationflags=sp.CREATE_NO_WINDOW,capture_output=True)
 try:r=json.loads(z.stdout.decode('utf-8-sig').strip())
 except Exception:raise RuntimeError((z.returncode,tidy(z.stdout)[:130],tidy(z.stderr)[:120]))
 return r
def logcli(key,a,r,dt=0):
 t=json.dumps(r,ensure_ascii=False).replace(str(P.cwd()).replace('\\','\\\\'),'$D').replace(str(P.home()).replace('\\','\\\\'),'$HOME')
 t=tidy(t)
 data=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),s=dt,category='P1',request=tidy(a.replace('\\\\','\\')),response=json.loads(t))
 path=J/'log'/('cli_'+key+'.json')
 assert not path.exists()
 dump(path,data)
def start(target=None):
 assert not session.exists() and cli('mode','query')['value']['mode']=='OFFLINE'
 args=['open','--headless','true']
 if target:
  assert target.resolve().is_relative_to(I.resolve()) and target.name.endswith('.eprj3') and target.is_file()
  args+=['--path',str(target.absolute())]
 r=cli(*args)
 print(tidy(str(r))[:490]);assert r['ok']
 dump(session,r['value'])
def call(key,s,scope='',verbose=True):
 h=get(session);assert h.get('headless')==True and h['sessionId'] and not (J/'log'/('cli_'+key+'.json')).exists()
 pre="""if(!eda.sys_Environment.isOfflineMode()||eda.sys_Environment.isOnlineMode()||eda.sys_Environment.isHalfOfflineMode())throw Error('mode');
 const p=await eda.dmt_Project.getCurrentProjectInfo();const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 """
 if scope=='blank':pre+="if(p||d?.parentProjectUuid) throw Error('not blank');\n"
 elif scope:pre+="if(!p||p.uuid!=="+json.dumps(scope)+") throw Error('identity');\n"
 t=time.time()
 r=cli('invoke','--session',h['sessionId'],'--code-file','-',body=pre+s)
 logcli(key,re.sub(r'new Uint8Array\(\[[\d, ]+\]\)','new Uint8Array([bytes omitted])',pre+s),r,time.time()-t)
 if verbose:print(key,tidy(str(r))[:545])
 return r
def imp(i):
 name='HALO12B'+str(i)
 f=[(bd(i,k).name,E0/bd(i,k)) for k in ['kicad_pro','kicad_sch','kicad_pcb','kicad_dru']]
 z=bundle(i,name,f);out=N/name
 assert not out.exists() and out.resolve().is_relative_to(I.resolve())
 out.mkdir(parents=True)
 cmd="""const f=new File([new Uint8Array([%s])],'%s',{type:'application/zip'});
 if(f.size!==%d)throw Error('bytes');
 const r=await eda.sys_FileManager.importProjectByProjectFile(f,'KiCad',
 {importOption:ESYS_ImportProjectImportOption.IMPORT_DOCUMENT,associateFootprint:false,associate3DModel:false},
 {operation:'Offline Client Local Path',folderPath:%s,fileFormat:EDMT_ProjectFileFormat.EPRJ3},{updateExistingLibrariesWithTheSameName:false});
 return {size:f.size,uuid:r?.uuid||null,okFile:!!r};"""%(','.join(map(str,z.read_bytes())),z.name,z.stat().st_size,json.dumps(str(out.absolute()),ensure_ascii=False))
 r=call(name,cmd,'blank')
 print('dir',[(a.name,a.stat().st_size) for a in out.rglob('*.eprj3')])
 return r

def close_own(suffix):
 h=get(session);assert h['headless'] and (not h['path'] or P(h['path']).resolve().is_relative_to(I.resolve()))
 r=cli('session','close','--session',h['sessionId'],'--destroy','true')
 print(tidy(str(r))[:180]);assert r['ok']
 assert not (W/('headless.'+suffix)).exists()
 session.rename(W/('headless.'+suffix))

