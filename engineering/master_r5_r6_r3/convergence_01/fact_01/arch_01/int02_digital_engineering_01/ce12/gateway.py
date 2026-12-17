"""Read only. Only the official pinned loopback instance with a single gateway."""
from j import *
import urllib.request as u
op=u.build_opener(u.ProxyHandler({}))
def request(path,data=None):
 r=u.Request('http://127.0.0.1:49620/'+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
 with op.open(r,timeout=12) as f:return json.load(f)
def check():
 health=request('health');assert health['service']=='easyeda-bridge'
 a={k:health[k] for k in ('service','edaConnected','edaWindowCount')}
 if not a['edaConnected'] or a['edaWindowCount']!=1:return dict(**a,status='BLOCKED_SESSION',execute=False)
 w,=request('eda-windows')['windows'];assert w['connected']
 a['window_sha256']=sha(w['windowId'])
 code="""const p=await eda.dmt_Project.getCurrentProjectInfo();
 const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 const e=eda.sys_Environment;
 return {client:e.isClient(),offline:e.isOfflineMode(),online:e.isOnlineMode(),half:e.isHalfOfflineMode(),version:e.getEditorCurrentVersion(),project:p?.uuid||null,doc:d?.uuid||null,docProject:d?.parentProjectUuid||null,docType:d?.documentType};"""
 r=request('execute',dict(windowId=w['windowId'],code=code))
 if not r.get('success') or not isinstance(r.get('result'),dict):return dict(**a,status='BLOCKED_QUERY',execute=True)
 for k,vv in r['result'].items():a[k]=sha(vv) if k in ['project','doc','docProject'] and vv else vv
 return dict(**a,status='READ_ONLY',execute=True)
if __name__=='__main__':
 result=check();result['utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();print(result)
 p=J/'log/bridge.json';dump(p,([*get(p)] if p.exists() else [])+[result])
