from fixed import *
import urllib.request,pypdf,logging
logging.getLogger('pypdf').setLevel(logging.ERROR)
r=dict(source='https://www.diodes.com/assets/Quality-Reliability-Docs/Master_CofC.pdf',MPN='MMDT3906V-7',utc=now(),evidence='Manufacturer Master CofC GL-106_R239 p219 via published page. SOT563 NRND. An identifier, not guaranteed availability, substitution or complete outline.',raw_sha256=U)
try:
 with urllib.request.urlopen(r['source'],timeout=20) as f:b=f.read(30000000);r['http']=f.status
 pdf=pypdf.PdfReader(io.BytesIO(b))
 for page in [219,218,220]:
  s=pdf.pages[page-1].extract_text()
  line=next((l for l in s.splitlines() if re.search(r'MMDT3906V-7\b(?!-F)',l) and 'NRND' in l and 'SOT563' in l),'')
  if line:
   r.update(raw_sha256=sha(b),size=len(b),page=page,exact_row_match=True);break
 else:r['issue']='Downloaded edition did not corroborate indexed page. No digest assigned to search copy.'
except Exception as e:r['issue']=str(e)
dump('COFC_CHECK.json',r);print(r)
