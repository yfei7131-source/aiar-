"""05 source keys; only public documents, X/Y fixed inputs. No physical, cart or production signoff."""
from preflight import *
UNKNOWN='UNKNOWN'
sources={}
def add(m,source,detail,dims=UNKNOWN,grade='PRIMARY_MPN'):
 sources[m]=dict(grade=grade,source=source,detail=detail,XYZ_mm=dims)
dims={'tlv9041':'DCK0005A 1.85..2.15 x 1.1..1.4 x <=1.1, span 1.8..2.4 p59','tlv7031':'DCK0005A 1.85..2.15 x 1.1..1.4 x <=1.1, span 1.8..2.4 p49','bq2970':'DSE0006A 1.45..1.55 x 1.45..1.55 x <=0.80 p32','tps22919':'DCK0006A 1.85..2.15 x 1.1..1.4 x 0.8..1.1, span 1.8..2.4 p24','tps62a01':'DRL0006A 1.50..1.70 x 1.1..1.3 x <=0.6, span 1.5..1.7 p28','tca6408a':'RSV0016A 2.55..2.65 x 1.75..1.85 x 0.45..0.55 p44','bq27427':'YZF0009 E 1.55..1.61 x D 1.59..1.651 x <=0.625 p20','csd85301q2':'1.9..2.1 x 1.9..2.1 x <=0.8 p9','ref33':'DBZ0003A 2.80..3.04 x 1.2..1.4 x <=1.12, span 2.10..2.64 p33','tusb320lai':'RWB0012A 1.55..1.65 x 1.55..1.65 x <=0.40 p35','tpd1e10b06':'DPY0002A 0.9..1.1 x 0.5..0.7 x 0.30..0.45 p19'}
for document,r in obj('PRIMARY_DOCUMENT_PROBES.json').items():
 for m,hits in r['orderable_string_pages'].items():
  if not hits:continue
  outline='DSG0008A 1.9..2.1 x 1.9..2.1 x 0.70..0.80' if m.endswith('DSGR') else dims.get(document,UNKNOWN)
  add(m,r.get('path',r.get('url')),document+' exact string p'+str(hits)+'; indexed SHA256 in PRIMARY_DOCUMENT_PROBES',outline)
for m,t in obj('YAGEO_VALUES.json').items():
 if t.get('metric') and set(t['metric'])=={'L','W','T'}:
  add(m,t['url'],'p1 '+t['resistance'].replace(' .','.')+'; '+('0.1% RT' if m.startswith('RT') else '1% RC'),', '.join(k+' '+v for k,v in t['metric'].items()))
add('ESP32-S3FH4R2','https://documentation.espressif.com/esp32_s3_datasheet_en.pdf','p13 flash 4 MB Quad, PSRAM 2 MB Quad, no independent RF rail assumed')
add('NST3946DXV6T1G','https://www.onsemi.com/download/data-sheet/pdf/nst3946dxv6t1-d.pdf','p1 SOT-563; manufacturer reel 4000, not cut MOQ')
add('NTS4101PT1G','https://www.onsemi.com/pdf/datasheet/nts4101p-d.pdf','p1 SOT-323')
add('DMG2301L-7','https://www.diodes.com/datasheet/download/DMG2301L.pdf','ordering table p1')
for m in ['BAT54T-7-F','BAT54CT-7-F']:add(m,'https://www.diodes.com/datasheet/download/BAT54ST.pdf','ordering table p1 SOT523')
add('TUSB320LAIRWBR',sources['TUSB320LAIRWBR']['source'],'TUSB320LAI p31/33/34',dims['tusb320lai'])
add('USBLC6-2SC6','https://www.st.com/resource/en/datasheet/usblc6-2.pdf','p18 SOT23-6L 16.7 mg base pack 3000')
add('MAX98357AETE+T','https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf','p34 16 TQFN')
add('SGM8199A2XC6G/TR','https://www.sg-micro.com/product/SGM8199','SC70-6; 100 V/V. Reel not sample MOQ.')
add('RB521CM-30T2R','https://www.rohm.com/products/diodes/schottky-barrier-diodes/ultra-low-vf/rb521cm-30-product','manufacturer part page; no lot or price guarantee')
add('BMI270','https://www.bosch-sensortec.com/en/products/motion-sensors/imus/bmi270','14 LGA, ordering suffix unverified','nominal 2.5 x 3.0 x 0.8; tolerance UNKNOWN','PRIMARY_FAMILY')
add('DF40C-10DP-0.4V(51)','https://www.hirose.com/product/p/CL0684-4035-0-51','10-position plug')
add('FH35C-25S-0.3SHW(50)','https://www.hirose.com/product/p/CL0580-2912-0-50','25 contacts, reel 5000; sample qty unknown','catalog A 9.1 / UNKNOWN / series 0.9 nominal')
add('NCP15XH103F03RC','https://www.murata.com/-/media/webrenewal/products/thermistor/ntc/ncp/ncp15.ashx?cvid=20231225010000000000&la=en-us','10k ±1%, B25/50 3380 §3','1.0 ±0.05 x 0.5 ±0.05 x 0.5 ±0.05')
for m,val,t in [('GRM0335C1H471JA01D','470pF C0G 50V',.33),('GRM0335C1H221JA01D','220pF C0G 50V',.33),('GRM033R61A104KE15D','100nF X5R 10V',.33),('GRM188R60J476ME15','47uF X5R 6.3V',1)]:
 add(m,'https://www.murata.com/-/media/webrenewal/tool/library/common-pdf/static-model/component-list-s-mlcc-2608.ashx?cvid=20260827010000000000&la=ja-jp',val+' base code only; packing not established','X/Y UNKNOWN, T <= '+str(t),'PRIMARY_BASE_CODE')
add('GRM155R61A106ME44D','https://www.lcsc.com/product-detail/C77000.html','C77000 10uF 10V X5R ±20%, bias guarantee UNKNOWN',UNKNOWN,'DISTRIBUTOR_ONLY')
offers={
'TLV9022DSGR':('https://www.digikey.com/en/products/detail/texas-instruments/TLV9022DSGR/15856746',1,1.88),
'TLV9032DSGR':('https://www.digikey.com/en/products/detail/texas-instruments/TLV9032DSGR/15856601',1,2.13),
'SGM8199A2XC6G/TR':('https://www.sg-micro.com/product/SGM8199',1,.875),
'GRM155R61A106ME44D':('https://www.lcsc.com/product-detail/C77000.html',10,.0603)}

add('T527I107M006ATE100','https://yageogroup.com/component-documentation/download/specsheet/T527I107M006ATE100?lang=en','p1 Yageo group KEMET','3.2 ±0.2 x 1.6 ±0.2 x 0.9 ±0.1')
add('2450AT18A100E','https://www.johansontechnology.com/datasheets/antennas/2450AT18A100.pdf','p1 E tape/reel, 3000, status unverified','3.2 ±0.2 x 1.6 ±0.2 x 1.3 +0.1/-0.2')
add('SSM3K15AMFV','https://toshiba.semicon-storage.com/eu/semiconductor/product/mosfets/detail.SSM3K15AMFV.html','manufacturer part page, packing pending')
add('MMDT3906V-7','https://www.diodes.com/assets/Part-Support-Files/MMDT3906VC/BC8xxBV_MMDTxxxxV.pdf','Historical manufacturer notice contains string only, current lifecycle UNKNOWN',UNKNOWN,'HISTORICAL_ONLY')
add('USB4505-03-0-A','https://gct.co/connector/usb4505','rev A exact ordering code, USB-C')
add('DMM-4026-B-I2S-R','https://puiaudio.com/product/microphones/dmm-4026-b-i2s-r','PUI microphone')
