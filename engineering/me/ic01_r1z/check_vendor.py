from preflight import *
import pypdf, logging,urllib.request
logging.getLogger('pypdf').setLevel(logging.ERROR)
out={}
sources={'tlv9041':'TLV9041IDCKR','tlv7031':'TLV7031DCKR','tps22919':'TPS22919DCKR','ref3312':'REF3312AIDBZR','bq2970':'BQ29700DSER','tps62a01':'TPS62A01DRLR','csd85301q2':'CSD85301Q2','tca6408a':'TCA6408ARSVR','bq27427':'BQ27427YZFR'}
for pr,mpn in sources.items():
 url='https://www.ti.com/lit/ds/symlink/'+pr+'.pdf'
 res=out[mpn]=dict(url=url,at=now(),drawing_pages={},mpn_pages=[])
 try:
  with urllib.request.urlopen(url,timeout=12) as ans:
   blob=ans.read(20000000);res.update(http=ans.status,sha256=sha(blob),bytes=len(blob))
  book=pypdf.PdfReader(io.BytesIO(blob));res['page_count']=len(book.pages)
  for j in range(max(len(book.pages)-40,0),len(book.pages)):
   s=book.pages[j].extract_text()
   if mpn in s:res['mpn_pages'].append(j+1)
   if 'BQ29703DSER' in s:res.setdefault('BQ29703DSER',[]).append(j+1)
   if 'PACKAGE OUTLINE' in s.upper():
    res['drawing_pages'][j+1]=dict(codes=re.findall(r'[A-Z]{3}\d{4}[A-Z]',s)[:3],drawing_ids=re.findall(r'4\d{6}/[A-Z]',s)[:3])
    if mpn[0:2]!='TC' or 'RSV' in s:print(pr,j+1,' '.join(s[:280].split()),flush=True)
 except Exception as exc:res['error']=str(exc)[:200];print(pr,res['error'],flush=True)
 dump('VENDOR_PDF_INDEX.json',out)
