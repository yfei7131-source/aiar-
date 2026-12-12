"""Target diagram reads excluded from text extraction. Emit transient previews to stdout, store hashes only."""
from fixed import *
import urllib.request,base64
log={}
for key,ns in [('PUI',[6]),('USBLC',[12]),('LP5907',[49]),('CFE-drawing',[1])]:
 r=obj('PUBLIC_ACCESS_LOG.json')[key];audit=log[key]={}
 try:
  with urllib.request.urlopen(r['url'],timeout=15) as res:b=res.read(16000000)
  audit['sha256']=sha(b);assert sha(b)==r['sha256']
  for n in ns:
   args=['pdftoppm.exe','-f',str(n),'-l',str(n),'-singlefile','-scale-to','1120','-png','-']
   cp=sp.run(args,input=b,capture_output=True)
   audit[n]=dict(argv=args,rc=cp.returncode,stderr=cp.stderr.decode('utf8','replace')[:200],preview_sha256=sha(cp.stdout))
   assert cp.returncode==0 and cp.stdout.startswith(b'\x89PNG')
   print(key+' '+base64.b64encode(cp.stdout).decode(),flush=True)
 except Exception as e:audit['error']=str(e)
 dump('DRAWING_RUN.json',log)
