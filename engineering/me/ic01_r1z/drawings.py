import re
# Manufacturer body axes before board rotation. Lead span reported separately. Z maximum from seating plane.
unknown='UNKNOWN'
catalog={}
def reg(mpns,x,y,z,zmax,source,span=unknown):
 for part in mpns.split():catalog[part]=dict(X_range_mm=x,Y_range_mm=y,Z_range_mm=z,Zmax_mm=zmax,lead_span_mm=span,source=source)
for parts,source in [('TLV9022DSGR TLV9032DSGR','SNOSDA3H p59'),('TLV9002IDSGR','SBOS833 p97'),('OPA2333PIDSGR','SBOS908A p28'),('BQ25170DSGR','SLUSDJ8A p32')]:
 reg(parts,'1.90..2.10','1.90..2.10','0.70..0.80',.8,'fixed R1-X SCM '+source+' DSG0008A')
reg('TLV9041IDCKR','1.85..2.15','1.10..1.40','MAX only',1.1,'TI tlv9041 p59 DCK0005A','1.8..2.4')
reg('TLV7031DCKR','1.85..2.15','1.10..1.40','MAX only',1.1,'TI tlv7031 p49 DCK0005A','1.8..2.4')
reg('TPS22919DCKR','1.85..2.15','1.10..1.40','0.80..1.10',1.1,'TI tps22919 p24 DCK0006A','1.8..2.4')
reg('REF3312AIDBZR','2.80..3.04','1.20..1.40','MAX only',1.12,'TI ref33 p33 DBZ0003A','2.10..2.64')
reg('BQ29700DSER BQ29703DSER','1.45..1.55','1.45..1.55','MAX only',.8,'TI bq2970 p32 DSE0006A')
reg('TPS62A01DRLR','1.50..1.70','1.10..1.30','MAX only',.6,'TI tps62a01 p28 DRL0006A','1.5..1.7')
reg('CSD85301Q2','1.90..2.10','1.90..2.10','MAX only',.8,'TI csd85301q2 p9 §7.1')
reg('TCA6408ARSVR','2.55..2.65','1.75..1.85','0.45..0.55',.55,'TI tca6408a p44 RSV0016A')
reg('BQ27427YZFR','1.55..1.61','1.59..1.651','MAX only',.625,'TI bq27427 p20 YZF0009 X=E Y=D')
reg('NCP15XH103F03RC','0.95..1.05','0.45..0.55','0.45..0.55',.55,'Murata NCP15 §3 L W T')
reg('GRM0335C1H471JA01D GRM0335C1H221JA01D GRM033R61A104KE15D',unknown,unknown,'MAX only',.33,'Murata static S MLCC list, base code only')
reg('GRM188R60J476ME15',unknown,unknown,'MAX only',1.0,'Murata static S MLCC list, base code only')
reg('FH35C-25S-0.3SHW(50)','9.10 nominal only',unknown,'0.90 nominal only',unknown,'Hirose D49358_en p4 family height, X=A')
def part_for(a,variant):
 if a['refdes'].startswith('U_CMP_'):return 'TLV9022DSGR' if variant=='OD' else 'TLV9032DSGR'
 if a['refdes'] in ('U38','U39','U40_G12'):return 'CONFLICT'
 return re.sub(r'^(TI |Murata |Yageo )','',a['exact_mpn_or_unknown']).split(' (')[0]
public={'NCP15':'https://www.murata.com/-/media/webrenewal/products/thermistor/ntc/ncp/ncp15.ashx?cvid=20231225010000000000&la=en-us','MLCC':'https://www.murata.com/-/media/webrenewal/tool/library/common-pdf/static-model/component-list-s-mlcc-2608.ashx?cvid=20260827010000000000&la=ja-jp','FH35C':'https://www.hirose.com/en/product/document?clcode=&documentid=D49358_en&documenttype=Catalog&lang=en&productname=&series=FH35C'}
