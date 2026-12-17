"""Check documentation only. No EDA launch or project opening."""
from fixed_arch import *
import urllib.request,shutil,html
u='https://docs.kicad.org/9.0/en/cli/cli.html'
log=dict(url=u,version='9.0',locator='pcb drc / sch erc',date=datetime.datetime.now(datetime.timezone.utc).isoformat(),method='GET',raw_sha256=U,in_PATH=shutil.which('kicad-cli'),native='NOT_RUN')
try:
 with urllib.request.urlopen(u,timeout=12) as r:
  b=r.read(4000000);log.update(http=r.status,bytes=len(b),final_url=r.url)
 t=' '.join(html.unescape(re.sub('<[^>]*>',' ',b.decode('utf-8','replace'))).split())
 log['hits']={k:k in t for k in ['--schematic-parity','--exit-code-violations','sch erc','pcb drc']}
 if all(log['hits'].values()) and log['http']==200 and len(b)<4000000:log['raw_sha256']=sha(b)
except Exception as exc:log['error']=str(exc)[:200]
dump('EDA_DOCUMENT.json',log);print(log)
