from preflight import *
import urllib.request,logging,pypdf
logging.getLogger('pypdf').setLevel(logging.ERROR)
url='https://datasheet.lcsc.com/datasheet/pdf/c584d8f05c6f0e1651016087270de127.pdf?productCode=C77000'
q=dict(url=url,time=now(),mpn='GRM155R61A106ME44D')
try:
 with urllib.request.urlopen(url,timeout=15) as ans:b=ans.read(15000000);q['HTTP']=ans.status
 q['sha256']=sha(b);q['size']=len(b)
 assert b.startswith(b'%PDF')
 pdf=pypdf.PdfReader(io.BytesIO(b));q['pages']=len(pdf.pages)
 texts=[t.extract_text() for t in pdf.pages]
 q['part_pages']=[i+1 for i,t in enumerate(texts) if 'GRM155R61A106ME44' in t]
 q['bias_mentions']=[i+1 for i,t in enumerate(texts) if re.search('bias|direct current',t,re.I)]
 print(texts[0][:950])
except Exception as e:q['error']=str(e)
dump('ME44_SOURCE.json',q);print(q)
