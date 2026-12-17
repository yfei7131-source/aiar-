"""Show selected tables once, with raw-byte match to the probe. No PDF or image copies in project."""
from fixed_arch import *
import base64,io,urllib.request,pypdf,logging
logging.getLogger('pypdf').setLevel(logging.ERROR)
p=obj('DOCUMENT_PROBES.json')
check={}
for k,ns in [('charger',[14,6]),('pmic',[6,68]),('module',[42]),('chip',[64,16])]:
 t=p[k];a=check[k]={}
 try:
  if k=='charger':b=inherited('TI_BQ25170_SLUSDJ8A.pdf')
  else:
   with urllib.request.urlopen(t['url'],timeout=16) as res:b=res.read(20000001)
  a['sha256']=sha(b)
  assert t['raw_sha256']==a['sha256']
  for n in ns:
   args=['pdftoppm.exe','-f',str(n),'-l',str(n),'-singlefile','-scale-to','1110','-png','-']
   r=sp.run(args,capture_output=True,input=b)
   a[n]=dict(argv=args,rc=r.returncode,stderr=r.stderr.decode('utf8','replace')[:130],preview_sha256=sha(r.stdout))
   assert r.returncode==0 and r.stdout.startswith(b'\x89PNG')
   print(k,n,base64.b64encode(r.stdout).decode(),flush=True)
 except Exception as e:a['error']=repr(e)[:180];print(k,'error',a['error'])
 dump('TABLE_READS.json',check)
