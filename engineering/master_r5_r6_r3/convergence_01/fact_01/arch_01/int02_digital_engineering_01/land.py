from ed import *
import urllib.request,urllib.parse
url='https://www.espressif.com/sites/default/files/chips-dxf/ESP32-S3_Footprint.asc'
assert url in obj('log/S3_link.json')['stdout']
with urllib.request.urlopen(url,timeout=12) as r:
 assert urllib.parse.urlparse(r.url).hostname in ['www.espressif.com','documentation.espressif.com']
 b=r.read(500000);print(r.status,r.url,len(b),r.headers.get('Last-Modified'),sha(b),repr(b[:160]));assert b'PADS' in b[:155]
 out('delivery/U1.asc',b,'xb')
