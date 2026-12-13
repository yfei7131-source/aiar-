from stage import *
from public_reads import request,Limited
for k in ('s3','bq25170','csd85301q2'):
 m=obj('PUBLIC_READS.json')[k]
 f=D/'delivery'/(k+'.pdf')
 if not f.exists():
  with request.build_opener(Limited()).open(m['url'],timeout=18) as h:
   data=h.read(15000000)
   assert sha(data)==m['sha256']
   with f.open('xb') as out:out.write(data)
 assert sha(f.read_bytes())==m['sha256']
 print(k,m['sha256'])
print('Windows.Data.Pdf page review',sha((D/'read_pdf.ps1').read_bytes()),flush=True)
sys.exit(sp.call(['powershell.exe','-NoProfile','-NonInteractive','-File','read_pdf.ps1']))
