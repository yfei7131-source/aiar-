"""E01. Fixed Z-only evidence. Mechanical data is a vendor component envelope, never a DFM or electrical release."""
from fixed import *
assert not master
V=['OD-367','PP-363']
A=doc(7);B=doc(8);Z=doc(12)
ledger=rows(src(11));me=rows(src(10))
K=lambda t:(t['variant'],t['uid'])
M={K(t):t for t in me}
assert len(M)==730 and set(M)==set(map(K,ledger))
def links(*mpn,refs=()):
 return {v:[t['uid'] for t in ledger if t['variant']==v and (t['candidate'] in mpn or t['ref'] in refs)] for v in V}
live=obj('PUBLIC_ACCESS_LOG.json');proof=obj('DRAWING_RUN.json')
catalog={}
for k,t in live.items():
 direct=bool(t['http']==200 and t['sha256']!=U and ('pages' in t or all(t.get('hits',{'x':False}).values())))
 catalog[k]=dict(url=t['url'],retrieved=t['time'],raw_sha256=t['sha256'] if direct else U,local_raw_verified=direct,method='direct GET and indexed check' if direct else 'public manufacturer / vendor page via web search or page reader only, local result separate',log_key=k)
for k,t in proof.items():
 assert t['sha256']==catalog[k]['raw_sha256'] and all(r['rc']==0 for i,r in t.items() if i.isdigit())
for k,url in [('419','https://www.onsemi.com/download/package-drawing/pdf/419-04.pdf'),('463A','https://www.onsemi.com/download/package-drawing/pdf/463a.pdf')]:
 catalog[k]=dict(url=url,raw_sha256=U,method='web manufacturer mechanical drawing table, limits in mm. Direct bytes unverified.')
assert live['ESD-TI']['fixed_SCM_same_bytes']
t= ax(11,'PRIMARY_DOCUMENT_PROBES.json')['TI_TLV9024_TLV9034_SNOSDA3H']
b=read(3,t['commit'],t['path'])
assert sha(b)==live['ESD-TI']['sha256']==t['sha256']
geom=[]
def part(m,s,edition,pages,x,y,z,lead,annotation):
 use=links(m)
 assert use[V[0]] and set(use[V[0]])==set(use[V[1]])
 g=dict(MPN=m,applies=use,sources=s,revision=edition,pages=pages,class_of_data='Published drawing min/max. Raw hash or UNKNOWN in source index. No mount/stack confirmation.',body_XYZ_mm=[x,y,z],max_XYZ_mm=[a[1] for a in [x,y,z]],lead_span_mm=lead,annotation=annotation)
 geom.append(g)
part('DMM-4026-B-I2S-R',['PUI'],'A, revision list p11',[1,6,11],[3.90,4.10],[2.90,3.10],[.90,1.10],'LGA','Acoustic port diameter 0.25 ±0.05 mm. Use p6 explicit ±0.10 for L/W/H. PCB NPTH is distinct. No acoustic change.')
part('USBLC6-2SC6',['USBLC'],'DS4260 Rev 7',[12,18],[2.8,3.05],[1.50,1.75],[.9,1.45],[2.60,3.00],'Table 3. D,E,A for SOT23-6L, H across leads. Reject SOT-666 table and A2-only reading.')
part('LP5907SNX-1.8/NOPB',['LP5907'],'Rev Q, DQN0004A 4215302/E',[23,49],[.95,1.05],[.95,1.05],[U,.40],'X2SON','Ordering table maps SNX to 4 DQN. Use drawing and exposed thermal pad notes, not reel pocket dimensions.')
part('NTS4101PT1G',['NTS','419'],'98ASB42819B case 419 issue R',[1,6],[1.80,2.20],[1.15,1.35],[.80,1.00],[2.00,2.40],'SOT-323. Pin-to-case link datasheet p1. Separate mechanical drawing p1. Direct PDF HTTP 403, web only.')
part('NST3946DXV6T1G',['NST','463A'],'98AON11126D case 463A issue J',[1],[1.5,1.7],[1.1,1.3],[.5,.6],[1.5,1.7],'SOT-563. D/E/A body, H span. Indexed manufacturer document only. Not transferable to a different transistor.')
per=[]
for g in geom:
 for variant,ids in g['applies'].items():
  for uid in ids:
   old=M[variant,uid]
   assert old['classification']=='UNKNOWN'
   z=old['X1_z_mm'];new=g['max_XYZ_mm'][2]
   d=round(new-float(z),4) if z not in ('NA',U,'') else U
   per.append(dict(variant=variant,uid=uid,MPN=g['MPN'],max_height_component_mm=new,old_X1_height_mm=z,delta_component_minus_old_mm=d,prior_position_basis=old['X1_position_evidence'],result='RECHECK_HEIGHT' if d!=U and d>0 else 'NO_COMPARABLE_BOUND' if d==U else 'HEIGHT_ONLY',source_keys=g['sources']))
assert len(per)==32
seq=[]
for s in B['surges']:
 for item in s['branch']:
  seq.append(dict(fixed_id=s['id'],variant=V[int(s['id'].startswith('PP'))],cell_tag=item['cell'],C_loc_assumption_uF=s['param']['C_loc_uF'],peak_positive_mA=round(item['fwd_mA'],6),peak_reverse_abs_mA=round(item['reverse_mA'],7),positive_integral_uC=round(item['positive_uC'],6),positive_A2s=item['positive_A2s'],absolute_lt_10mA=item['absolute_all_direction_lt10']))
maxrow={k:max(seq,key=lambda r:r[k]) for k in ['peak_positive_mA','peak_reverse_abs_mA','positive_integral_uC','positive_A2s']}
assert len(seq)==16 and maxrow['peak_positive_mA']['fixed_id']=='PP_bounce_1p0' and maxrow['positive_A2s']['fixed_id']=='OD_bounce_1p0'
gap=dict(old_request_mA=137,scope='Internal comparison only. A branch is not an identified cell terminal or single contact. No request sent. Requesting additional waveforms/levels would require approval.',original_pulse_windows_ms=[[3,10],[50,200]],Z_STRESS_series=B['bounce'],Z_records=seq,maxima_with_provenance=maxrow,earlier_separate_max_mA=B['old_Y1_max_forward_mA'],key_finding='PP has the largest Z forward peak. OD has the largest positive charge and I²t over the four closures. Do not collapse to a rectangular pulse, combine nonconcurrent maxima or scale SOA from 2C. 137 mA does not cover either. Legacy Y maxima have distinct boundary conditions.',RF_reference=A['profiles_3v3_description_mW_ms_limit']['bleTX'],RF_limit='3V3 demand illustration only, no direct translation into cell amperes, no new simulation.',fail='No independent SOA/PVT. TB6 absolute per-branch screen fails in the inherited model, even if reverse-only subcheck passed.')
items=[]
def add(code,subjects,who,sources,edition,locator,conditions,grade,delta,missing):
 items.append(dict(id=code,MPNs=subjects,uid_links=who,sources=sources,revision=edition,page_or_section=locator,conditions=conditions,evidence=grade,increment=delta,blocking=missing,guarantee_for_HALO=U,gate='WAIT_EVIDENCE'))
base=links(refs=['J_BAT_RB','J_BAT_LB','U9','U24']);mini=links(refs=['U10','U25','J_POGO_L','J_POGO_R'])
add('PACK-HV',['GRP220535','GRP220550'],mini,['BAT01','I12'],U,'Ultra narrow table and fixed Z1 cell_evidence','31/47 mAh, 4.35 V, catalog 2C; PACK-142/149 separate','Catalog only','Second Grepow table cross-reference supports part names. No transfer of a generic low-temperature line to these cells. UID links are protection/interface context, not mounted cell identities.','Exact pulse SOA, signed SOC/T/time DCIR matrix including aged cells, PCM+tab geometry and current limits, recovery, reverse flow, lot and mass.')
add('PACK-BASE',['LP400718'],base,['BAT02','I12'],U,'Polybattery electrical table and quantity breaks','Supplier variant PCM yes, NTC no, listed 40 mA discharge, 20 mA charge. 0.5C charge/discharge at 23±5 C, >=80% after 500 cycles in listing.','Supplier listing, test condition only','Same code appears with different protection descriptions. New page lists 40 min/45 typical mAh, about 0.8g and impedance below 200 mΩ with method unresolved. No inference of aged DCIR from impedance or cycle rating.','Need approved maker and protected configuration, PCM thresholds versus external BQ29700, folded dimensions, SOA and low temperature DCIR. No confirmed domestic MOQ.')
for m in ['TLV9022DSGR','TLV9032DSGR']:
 add(m,[m],links(m),['ESD-TI','I12'],'SNOSDA3H','pp12,18,38-39,59','Dual table §5.10 at 25 C, VS=5 V, 15 pF, VID ±100 mV, RP 2.5k for OD. Request both directions at 10/20 mV and actual VCM, slew, load, rail and temperature.','TYP_ONLY. No guaranteed MAX established.',dict(fixed_bytes_equal=True,documented_typ_ns={'HL':100,'LH':150 if '9022' in m else 115},caution='No extrapolation from curves or Q1 parts. PP output clamp and OD pullup differ. U39 conflict excluded.'),'600 ns inherited model setting is unqualified. Need guaranteed low-OD PVT delays, end-to-end path and tolerances.')
add('POGO',[U],links(refs=['J_POGO_L','J_POGO_R']),['Pogo','CFE-drawing','I13'], 'CFE BF37111-10254H0A A0 (rejected comparison)','family specifications and drawing p1','Target 2×4, pitch 1.27 mm SMT, ≤50 mΩ, 0.48 mm stroke, DET pin offset 0.18±0.05, two sides.','EXCLUDED_GEOMETRY','Family 50 mΩ figure is still-contact only. The ten-contact round drawing uses 2.54 mm pitch, diameter 10 mm, working stroke 0.7 mm and 2 A DC. No transfer of its rating to the required eight-contact assembly.','No exact matching MPN or bounce distribution. Need make/break skew, force and lifecycle-stroke distribution, resistance after wear, environmental and pulse data. No production substitution.')
add('C_LOC',['GRM155R61A106ME44D'],links('GRM155R61A106ME44D'),['MLCC','I12'],'Murata dynamic model list 2608','p31 family rows','4.2 and 4.35 V at 60 C, tolerance, aging, measurement amplitude/frequency and ESL/ESR','RELATED_CODES_EXCLUDED','Inspected entries end ME11 or ME18. Neither is ME44D. Failure to establish an exact-code model is not proof of obsolescence. No bias curve transfer, 1/1.5 uF and 4.7 uF remain model or screening settings.','Actual ME44D lot and packing definition, guaranteed worst-case effective capacitance and impedance curve. Native list fetch denied.')
add('TH-DFM',['TLV9002IDSGR','TLV9022DSGR','TLV9032DSGR','OPA2333PIDSGR'],links('TLV9002IDSGR','TLV9022DSGR','TLV9032DSGR','OPA2333PIDSGR'),['JLC-via','JLC-capability','JLC-spacing','I13'],U,'PCB capabilities, Plugged vias and Via-in-Pad rows. Via Covering §limitations. SMD clearance matrix.','Fixed 0.80 mm FR4, 6/6/4 L ENIG, ordinary TH. RFQ pad/hole 0.40/0.20 mm.','Process capability only','Ink plug requires no mask opening both sides, >=0.35 mm from other mask openings, via diameter <=0.5 mm. Six-layer and above default filled/capped via process is not approval for POFV. Tenting is distinct. The QFN spacing table does not grant a WSON or opposite-face waiver.','Written ordinary TH option on specified stack, explicit mask and opposite-face rules, EPAD and stencil, joint and assembly yield, price, lead time. U39/U40 unresolved. No release.')
out=dict(task=task,scope='Independent consumption of fixed inputs. Refer to EVIDENCE_01_SOURCE_INDEX for hashes, verified captures versus web-only. No HALO applicability by family resemblance.',status='PARTIAL / WAIT_EVIDENCE',items=items,cell_sets=Z['cell_evidence']['sets'],DCIR_required=Z['cell_evidence']['missing'],stress_gap=gap,manufacturer_drawings=geom,dimension_links=per,physical='NOT_RUN',independent='NOT_RUN')
if __name__=='__main__':
 dump('EVIDENCE_01_REGISTER.json',out)
 print('E01',len(items),'topics',len(seq),'fixed metadata points, no simulations',len(per),'dimensional links')
 print('OD above old Z',[(x['uid'],x['delta_component_minus_old_mm'])for x in per if x['result']=='RECHECK_HEIGHT'])
 print('raw documents',sum(r['local_raw_verified'] for r in catalog.values() if 'local_raw_verified' in r))
 print('peak and integral',[(k,v['fixed_id'],v[k])for k,v in maxrow.items()])
else:
 assert out==obj('EVIDENCE_01_REGISTER.json')
