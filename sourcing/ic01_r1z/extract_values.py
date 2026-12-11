from preflight import *
import urllib.request,logging,pypdf
logging.getLogger('pypdf').setLevel(logging.ERROR)
results={}
for m,r in obj('YAGEO_PROBES.json').items():
 try:
  with urllib.request.urlopen(r['url'],timeout=9) as f:b=f.read()
  a=pypdf.PdfReader(io.BytesIO(b)).pages[0].extract_text().replace('\u200b','')
  assert m in a
  results[m]=dict(url=r['url'],sha256=sha(b),identical_bytes=sha(b)==r['sha256'],metric={s.split()[0]:' '.join(s.split()[1:]) for s in a.splitlines() if re.match(r'^[LWT] [\d.]+mm',s)},resistance=next(s[11:] for s in a.splitlines() if s.startswith('Resistance ') and 'Ohm' in s),title=next(s for s in a.splitlines() if 'SMD Chip,' in s))
 except Exception as exc:results[m]=dict(error=str(exc))
 dump('YAGEO_VALUES.json',results)
 print(m,results[m].get('metric'),results[m].get('resistance'),flush=True)
