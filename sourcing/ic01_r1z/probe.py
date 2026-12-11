"""Independent 05 supplier evidence probe. No Z peers, no order, no customer payload, plain public datasheets only."""
from preflight import *
import urllib.request,logging,pypdf
assert window==3
logging.getLogger('pypdf').setLevel(logging.ERROR)
index={}
for code,parts,pages in [
 ('TI_TLV9024_TLV9034_SNOSDA3H','TLV9022DSGR TLV9032DSGR',[10,12,14,18,38,39,59]),
 ('TI_TLV9002_SBOS833','TLV9002IDSGR',[41,45,47,97]),
 ('TI_BQ25170_SLUSDJ8A','BQ25170DSGR',[28,29,30,32]),
 ('TI_OPA2333P_SBOS908A','OPA2333PIDSGR',[23,25,26,28]),
 ('tlv9041','TLV9041IDCKR',[32,35,37,59]),('tlv7031','TLV7031DCKR',[34,38,40,49]),('bq2970','BQ29700DSER BQ29703DSER',[24,28,30,32]),
 ('tps22919','TPS22919DCKR',[20,22,23,24]),('tps62a01','TPS62A01DRLR',[21,23,28]),('tca6408a','TCA6408ARSVR',[35,37,38,44]),('bq27427','BQ27427YZFR',[14,15,16,17,18,19,20]),
 ('csd85301q2','CSD85301Q2',[1,9]),('ref33','REF3312AIDBZR',[23,33]),('tusb320lai','TUSB320LAIRWBR',[]),('tpd1e10b06','TPD1E10B06DPYR',[]),('lp5907','LP5907SNX-1.8/NOPB',[])]:
 rec=index[code]=dict(timestamp=now(),orderable_string_pages={m:[] for m in parts.split()},drawings={})
 try:
  if code.startswith('TI_'):
   rec.update(commit=parent,path=old+'/evidence_pdfs/'+code+'.pdf');blob=raw(3,rec['path'])
  else:
   rec['url']='https://www.ti.com/lit/ds/symlink/'+code+'.pdf'
   with urllib.request.urlopen(rec['url'],timeout=12) as rsp:
    rec['status']=rsp.status;blob=rsp.read(20000000)
  rec['sha256']=sha(blob)
  doc=pypdf.PdfReader(io.BytesIO(blob))
  for page in pages or range(max(len(doc.pages)-24,1),len(doc.pages)+1):
   t=doc.pages[page-1].extract_text()
   for mpn,hits in rec['orderable_string_pages'].items():
    if mpn in t:hits.append(page)
   if 'PACKAGE OUTLINE' in t or (code=='csd85301q2' and page==9):
    rec['drawings'][page]=re.findall(r'[A-Z]{3}\d{4}[A-Z]?|4\d{6}/[A-Z]',t)[:5]
    if code in ['lp5907','tpd1e10b06','tusb320lai']:print(code,page,' '.join(t[:250].split()))
   if code.endswith('SNOSDA3H') and page in (10,12,14,18):
    rec.setdefault('timing_page_probes',{})[page]={'table_100mV_or_figure':bool(re.search(r'100\s*mV|Overdrive',t,re.I)),'page_text_sha256':sha(t.encode())}
 except Exception as exc:rec['error']=str(exc)[:140]
 dump('PRIMARY_DOCUMENT_PROBES.json',index)
 print(code,rec['orderable_string_pages'],rec.get('error',''),flush=True)
