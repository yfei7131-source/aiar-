from preflight import *
import logging,pypdf,urllib.request
logging.getLogger('pypdf').setLevel(logging.ERROR)
assert window==3
parts=sorted({a['exact_mpn_or_unknown'].split()[1] for a in oldjson(0,'Y0_UNIFIED_REFDES_LEDGER.json')['rows'] if a['in_k2_od_unified'] and a['exact_mpn_or_unknown'].startswith('Yageo ') and len(a['exact_mpn_or_unknown'].split())==2})
index={}
for part in parts:
 url='https://yageogroup.com/component-documentation/download/specsheet/'+part
 rec=index[part]=dict(url=url,at=now())
 try:
  with urllib.request.urlopen(url,timeout=9) as ans:
   rec['status']=ans.status;data=ans.read(5000000)
  assert data.startswith(b'%PDF')
  rec['sha256']=sha(data)
  doc=pypdf.PdfReader(io.BytesIO(data));t=doc.pages[0].extract_text()
  rec['exact_hit_page1']=part in t
  rec['dimensions_text']=[s[:82] for s in t.splitlines() if re.search(r'(Length|Width|Thickness|\d mm|Height)',s)][:5]
  print(part,rec['exact_hit_page1'],rec['dimensions_text'],flush=True)
 except Exception as exc:rec['error']=str(exc)[:130];print(part,rec['error'])
 dump('YAGEO_PROBES.json',index)
