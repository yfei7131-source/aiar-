from preflight import *
import urllib.request,pypdf,logging
logging.getLogger('pypdf').setLevel(logging.ERROR)
records={}
for part,mpn,start,end,match in [('tlv9041','TLV9041IDCKR',23,42,'TLV9041IDCKR'),('ref33','REF3312AIDBZR',1,80,'DBZ0003|REF3312AIDBZR'),('bq27427','BQ27427YZFR',20,20,'MAX|MIN|D =|E =|DIM'),('csd85301q2','CSD85301Q2',9,9,'[0-9][.][0-9]')]:
 url='https://www.ti.com/lit/ds/symlink/'+part+'.pdf'
 a=records[mpn]=dict(url=url,matches=[])
 try:
  with urllib.request.urlopen(url,timeout=12) as f:b=f.read()
  a['sha256']=sha(b)
  src=pypdf.PdfReader(io.BytesIO(b))
  for j in range(start,min(end,len(src.pages))+1):
   t=src.pages[j-1].extract_text()
   if re.search(match,t):
    a['matches'].append(j)
    print(part,j,' '.join(t[-490:].split()) if part=='bq27427' else ' '.join(t[:400].split()) if 'DBZ0003' in t or part=='csd85301q2' else 'found')
 except Exception as exc:a['error']=str(exc)[:100];print(part,exc)
 dump('VENDOR_DELTA.json',records)
