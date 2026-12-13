"""Public part numbers only. Read once. Transient bytes, no cookies, no RFQ."""
from stage import *
from urllib import request,parse
class Limited(request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,url):
  assert parse.urlparse(url).scheme=='https' and parse.urlparse(url).hostname in ('www.ti.com','documentation.espressif.com')
  return super().redirect_request(req,fp,code,msg,headers,url)
def collect():
 src={}
 urls={k:'https://www.ti.com/lit/ds/symlink/'+k+'.pdf' for k in ['bq2970','bq25170','csd85301q2','tlv9022']}
 urls['s3']='https://documentation.espressif.com/esp32-s3_datasheet_en.pdf'
 for k in ('BQ29700DSER','BQ29703DSER'):urls[k]='https://www.ti.com/product/BQ2970/part-details/'+k
 for k,url in urls.items():
  m=src[k]=dict(url=url,time=now(),result='UNVERIFIED')
  try:
   with request.build_opener(Limited()).open(url,timeout=13) as h:
    data=h.read(16000000)
    assert 0<len(data)<16000000
    m.update(http=h.status,bytes=len(data),sha256=sha(data),content_type=h.headers.get_content_type(),modified=h.headers.get('Last-Modified',U),final_url=h.geturl().split('?')[0])
    if url.endswith('.pdf'):
     assert data.startswith(b'%PDF-') and b'%%EOF' in data[-2048:]
    else:
     assert k.encode() in data
     m.update(active_text=b'ACTIVE' in data,carrier_3k_text=b'3,000' in data)
    m['result']='BYTES_READ'
  except Exception as e:m['failure']=repr(e)
  print(k,m,flush=True)
 return src
if __name__=='__main__':
 assert not (D/'PUBLIC_READS.json').exists()
 dump('PUBLIC_READS.json',collect())
