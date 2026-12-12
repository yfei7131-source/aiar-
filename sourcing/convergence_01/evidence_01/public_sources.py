"""GET public product documents and contact pages. No login, form submissions, private data or supplier communication."""
from fixed import *
import urllib.request,logging,pypdf,html
logging.getLogger('pypdf').setLevel(logging.ERROR)
assert not master
parts={r['candidate']:r['source'] for r in rows(src(11))}
urls={'PUI':'https://api.puiaudio.com/filename/DMM-4026-B-I2S-R.pdf','USBLC':parts['USBLC6-2SC6'],'NST':parts['NST3946DXV6T1G'],'NTS':parts['NTS4101PT1G'],'LP5907':parts['LP5907SNX-1.8/NOPB'],
'ESD-TI':'https://www.ti.com/lit/ds/symlink/tlv9022.pdf',
'CFE-drawing':'https://www.cfeconn.com/wp-content/uploads/2017/06/BF37111-10254H0A.pdf',
'MLCC': 'https://www.murata.com/-/media/webrenewal/tool/library/common-pdf/dynamic-model/component-list-d-mlcc-2608.ashx?cvid=20261106010000000000&la=en-us',
'BAT01':'https://www.grepow.com/shaped-battery/ultra-narrow-battery.html',
'BAT02':'https://polybattery.com/product/4mm-thin-3-7-volt-small-rechargeable-lipo-battery-40mah-lp400718',
'Pogo':'https://cfeconn.com/1-27mm-pitch-hole-pogo-pin-connector/',
'JLC-via':'https://jlcpcb.com/help/article/pcb-via-covering',
'JLC-capability':'https://jlcpcb.com/capabilities/pcb-capabilities',
'JLC-spacing':'https://jlcpcb.com/help/article/minimum-spacing-for-smd-components',
'RFQ-01':'https://www.grepow.com/pages/kontakt.html','RFQ-02':'https://www.eemb.com/support/3','RFQ-04':'https://jlc3dp.com/help/article/how-do-i-get-support','RFQ-05':'https://www.soberton.com/contact/'}
terms={'BAT01':['GRP220535','GRP220550'],'BAT02':['LP400718','0.148Wh','500 cycles'],'Pogo':['cfe@cfeconn.com','50mΩ'],'RFQ-01':['info@grepow.com'],'RFQ-02':['EEMBAsia@eemb.com'],'RFQ-04':['support@jlcpcb.com'],'RFQ-05':['info@soberton.com'],'JLC-via':['0.35mm','plugged'],'JLC-capability':['0.35 mm','6-layer and above','plugged vias'],'JLC-spacing':['chip 0402','QFN']}
log={}
for key,u in urls.items():
 rec=log[key]=dict(time=now(),url=u,method='GET',sha256=U)
 try:
  with urllib.request.urlopen(u,timeout=10) as res:
   rec['http']=res.status;rec['final_url']=res.url;rec['type']=res.headers.get_content_type()
   b=res.read(17500001)
  assert len(b)<17500001
  rec['size']=len(b);rec['sha256']=sha(b)
  if key in terms:
   content=' '.join(html.unescape(re.sub('<[^>]*>',' ',b.decode('utf8','replace'))).split()).lower()
   rec['hits']={s:s.lower() in content for s in terms[key]}
  elif b.startswith(b'%PDF'):
   doc=pypdf.PdfReader(io.BytesIO(b));rec['pages']=len(doc.pages)
   rec['page_locators']={}
   for n in range(1,1+len(doc.pages)):
    if key=='MLCC' and n not in [30,31,32]:continue
    if key=='ESD-TI' and n not in (1,12,18,38,39):continue
    txt=' '.join(doc.pages[n-1].extract_text().split())
    m=re.findall(r'(?:GRM155R61A106ME\w{2,3}|GRM155C80E106ME44|SNOSDA3\w|SNX-1.8/NOPB|LP5907SNX-1.8/NOPB|YKG0004|YKM0004|YKE0004|TLV90[23]2DSGR|NTS4101PT1G|NST3946DXV6T1G|USBLC6-2SC6|DMM-4026-B-I2S-R|BF37111|PACKAGE OUTLINE|CASE \w+|[Mm]echanical data|[Dd]imensions|SOT-?563|SOT-?323|SOT23-6L|SC70-\d)',txt)
    if m:rec['page_locators'][n]=sorted(set(m))[:12]
    if (key=='LP5907' and 'SNX-1.8/NOPB' in txt) or (key=='USBLC' and 'mechanical data' in txt.lower()) or (key in ['NTS','NST'] and 'DIM' in txt) or key=='PUI' and 'imensions' in txt:
     at=max(0,txt.find('LP5907SNX-1.8/NOPB')-80) if key=='LP5907' else 0
     print('inspect',key,n,txt[at:at+480],flush=True)
   if key=='ESD-TI':rec['fixed_SCM_same_bytes']=sha(b)==ax(11,'PRIMARY_DOCUMENT_PROBES.json')['TI_TLV9024_TLV9034_SNOSDA3H']['sha256']
  else:rec['issue']='no expected PDF bytes'
 except Exception as exc:rec.update(issue=str(exc)[:150],http=getattr(exc,'code',rec.get('http',U)))
 dump('PUBLIC_ACCESS_LOG.json',log)
 print(key,rec.get('http'),rec.get('issue'),rec.get('hits',rec.get('pages')),flush=True)
