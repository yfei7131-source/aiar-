"""Public product PDFs and exact part lifecycle records only. No uploads, proposal or RFQ."""
from fixed_arch import *
import io,pypdf,logging,urllib.request,html
logging.getLogger('pypdf').setLevel(logging.ERROR)
specs={
 'charger':('https://www.ti.com/lit/ds/symlink/bq25170.pdf',r'SLUSDJ8A|R.?VSET|ISET|VSET|4\.35|4\.2 V |BQ25170DSGR'),
 'pmic':('https://www.ti.com/lit/ds/symlink/bq25120a.pdf',r'BQ25120AYFPR|[sS]ingle [cC]ell|[bB]uck |300 mA|3\.3 V|[dD]efault.*1\.8|0\.4 *mm|YFP00'),
 'module':('https://documentation.espressif.com/esp32-s3-mini-1_mini-1u_datasheet_en.pdf',r'[vV]ersion|MINI-1-N4R2|FH4R2|15\.4|20\.5|3\.3 V|Keepout|[Aa]ntenna [Aa]rea|[Kk]eep-out|[Ss]upply [Cc]urrent|500 mA'),
 'chip':('https://documentation.espressif.com/esp32-s3_datasheet_en.pdf',r'S3FH4R2|USB_D[M|P]|GPIO19.*25|3\.3 V|GPIO35.*40|GPIO34.*39|500 mA'),
 'lifecycle_P':('https://www.ti.com/product/BQ25120A/part-details/BQ25120AYFPR','BQ25120AYFPR'),
 'lifecycle_C':('https://www.ti.com/product/BQ25170/part-details/BQ25170DSGR','BQ25170DSGR')}
log={}
for code,(url,pattern) in specs.items():
 t=log[code]=dict(url=url,date=datetime.datetime.now(datetime.timezone.utc).isoformat(),raw_sha256=U)
 try:
  if code=='charger':
   b=inherited('TI_BQ25170_SLUSDJ8A.pdf');t['source']=extra['TI_BQ25170_SLUSDJ8A.pdf'];t['method']='pinned primary PDF, official URL is corroboration only'
  else:
   with urllib.request.urlopen(url,timeout=13) as res:
    t.update(http=res.status,final_url=res.url,mime=res.headers.get_content_type(),method='GET')
    b=res.read(20000001)
   assert res.status==200 and len(b)<20000001
  t.update(response_bytes=len(b),response_sha256=sha(b))
  if code.startswith('lifecycle_'):
   st=html.unescape(re.sub('<[^>]+>',' ',b.decode('utf8','replace')))
   t.update(exact=pattern in st,active_label=bool(re.search(r'\bACTIVE\b',st)))
   if t['exact'] and t['active_label']:t.update(raw_sha256=sha(b))
   print(code,t,flush=True)
   continue
  assert b.startswith(b'%PDF')
  rd=pypdf.PdfReader(io.BytesIO(b))
  t.update(raw_sha256=sha(b),pages=len(rd.pages),parser=pypdf.__version__,hits={},match_regex=pattern)
  print(code,sha(b),len(rd.pages),flush=True)
  for n,page in enumerate(rd.pages,1):
   if code=='chip' and n not in (1,2,13,14,15,16,17,18,19,20,21,22,63,64,65,66,67):continue
   txt=page.extract_text()
   matches=[line.strip() for line in txt.splitlines() if re.search(pattern,line)]
   if n==1:print('header',txt[:340],flush=True)
   if matches:
    t['hits'][n]=dict(text_sha256=sha(txt.encode()),lines=len(matches))
    if code=='charger':matches=[v for v in matches if 'SLUSDJ8A' not in v]
    if matches:print(code,n,' | '.join(matches)[:420],flush=True)
 except Exception as e:t['error']=str(e)[:300];print(code,t['error'],flush=True)
 dump('DOCUMENT_PROBES.json',log)
dump('DOCUMENT_PROBES.json',log)
