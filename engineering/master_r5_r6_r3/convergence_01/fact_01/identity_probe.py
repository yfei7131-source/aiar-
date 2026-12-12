from fixed import *
import urllib.request,pypdf,logging
logging.getLogger('pypdf').setLevel(logging.ERROR)
log={}
for name,patterns in [('ref35',['REF35250YBHR']),('tps3808',['TPS3808G25DRVR','TPS3808G12DRVR']),('tps3840',['TPS3840DL30DBVR','TPS3840PL18'])]:
 u='https://www.ti.com/lit/ds/symlink/'+name+'.pdf'
 entry=log[name]=dict(url=u,utc=now(),method='GET',terms={p:[] for p in patterns},drawings={})
 try:
  with urllib.request.urlopen(u,timeout=18) as rr:
   entry['status']=rr.status; data=rr.read(16000000)
  entry.update(sha256=sha(data),size=len(data))
  pdf=pypdf.PdfReader(io.BytesIO(data))
  for j,page in enumerate(pdf.pages,1):
   s=page.extract_text()
   if j==1:entry['doc_id']=re.findall(r'S[A-Z]{3}\d{3}[A-Z]?',s)[:2]
   for p in patterns:
    if p in s:entry['terms'][p].append(j)
   if 'PACKAGE OUTLINE' in s:entry['drawings'][j]=re.findall(r'[A-Z]{3}\d{4}[A-Z]?|4\d{6}/[A-Z]',s)[:4]
   if j<=6 and re.search('Pin Functions|Pin Configuration|Device Comparison|Ordering Information',s,re.I):
    print(name,j,' '.join(s.split())[:445])
   if re.search('TPS3840PL1',s):entry.setdefault('PL1x',[]).extend(sorted(set(re.findall(r'TPS3840PL1[0-9]\w*',s)))[:6])
  entry['pages']=len(pdf.pages)
  entry['PL1x']=sorted(set(entry.get('PL1x',[])))
 except Exception as e:entry['error']=str(e)
 print(name,entry)
 dump('TI_IDENTITY_PROBES.json',log)
