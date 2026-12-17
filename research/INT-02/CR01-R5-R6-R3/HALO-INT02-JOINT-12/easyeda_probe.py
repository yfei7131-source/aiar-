"""JOINT-12: no GUI. Run in the local executor, never expose loopback."""
import hashlib,json,os,shutil,subprocess as sp,sys,time,urllib.request as u
from pathlib import Path
rev="0a4d671b3df9bcb5c305d32cca30452854be6697"
root=Path.home()/".agents"/"skills"/"easyeda-api"
if len(sys.argv)>1: root=Path(sys.argv[1]).resolve()
def run(*args):
    return sp.run(args,cwd=root,check=True,stdout=sp.PIPE,text=True,timeout=100).stdout.strip()
if not root.exists():
    root.parent.mkdir(parents=True,exist_ok=True)
    root.mkdir()
    run("git","init","-q")
    run("git","-c","credential.interactive=false","fetch","--depth=1","https://github.com/easyeda/easyeda-api-skill.git",rev)
    run("git","-c","core.autocrlf=false","checkout","--detach",rev)
if (root/".git").exists() and (run("git","rev-parse","HEAD")!=rev or run("git","status","--porcelain","--untracked-files=no")):
    sys.exit("Existing checkout differs; preserve it and use a new dedicated path.")
for f,h in [("scripts/bridge-server.mjs","2c62579c37c0963405b46e47f653c1b1882d7cf661654769b7955635bc9f0bb6"),("package-lock.json","ebd3a76e9728f400864ccd7b95d1f3850aec5201e8c4c7d6ff54b9237458208a"),("package.json","b92a99f13ed213d2681c9f2da3ae507651563f44dad708578563c97f6102d630")]:
    if hashlib.sha256((root/f).read_bytes()).hexdigest()!=h: sys.exit("Skill mismatch: "+f)
if int(run("node","-p","process.versions.node.split('.')[0]"))<18:sys.exit("Node 18+ required")
if not (root/"node_modules/ws/package.json").exists():
    run("npm.cmd" if os.name=="nt" else "npm","ci","--ignore-scripts","--no-audit","--no-fund")
if run("node","-p","require('ws/package.json').version")!="8.21.3":sys.exit("ws mismatch")
op=u.build_opener(u.ProxyHandler({}))
def api(port,path,payload=None):
    req=u.Request("http://127.0.0.1:%d/"%port+path,None if payload is None else json.dumps(payload).encode(),{"Content-Type":"application/json"})
    with op.open(req,timeout=10 if payload else .4) as res:return json.load(res)
def discover():
    found=[]
    for p in range(49620,49630):
        try:
            if api(p,"health").get("service")=="easyeda-bridge":found.append(p)
        except (OSError,ValueError,AttributeError):pass
    return found
ports=discover()
if not ports:
    proc=sp.Popen(["node","scripts/bridge-server.mjs"],cwd=root,stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,start_new_session=os.name!="nt",creationflags=sp.CREATE_NO_WINDOW if os.name=="nt" else 0)
    print("Bridge PID",proc.pid,flush=True)
    time.sleep(1)
    ports=discover()
if len(ports)!=1:sys.exit("BLOCKED: expected one bridge")
p=ports[0]
for attempt in range(12):
    s=api(p,"health")
    if s.get("edaConnected"):break
    time.sleep(1)
print("bridge",p,"edaConnected",s.get("edaConnected"),"windows",s.get("edaWindowCount"))
if not s.get("edaConnected") or s.get("edaWindowCount")!=1:sys.exit("BLOCKED: require one EDA window; no commands sent")
w=api(p,"eda-windows")["windows"]
if len(w)!=1 or not w[0]["connected"]:sys.exit("Ambiguous session")
r=api(p,"execute",{"windowId":w[0]["windowId"],"code":"const p=await eda.dmt_Project.getCurrentProjectInfo(); const d=await eda.dmt_SelectControl.getCurrentDocumentInfo(); return {projectOpen:!!p,documentOpen:!!d};"})
if not r.get("success") or not isinstance(r.get("result"),dict):sys.exit("Read-only probe failed")
print("READ_ONLY_PROBE",r["result"])
