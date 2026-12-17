"""Recheck manufacturer pin tables against actual C11b netlist. Never infer qualification from net names."""
from j import *
n=netlist(J/'raw/C11b.net');names=get(J/'C2_refs.json')
def net(r,p):return n[names.get(r,r),str(p)][0].removeprefix('/')
def expect(r,p,x):
 assert net(r,p)==x,(r,p,x,net(r,p))
docs=[
('tps3839','SBVS193D pp4-5','DBZ ground 1 reset 2 supply 3. K33 2.93V, G33 3.08V.'),
('tlv7031','SLVSE13J p3','DCK OUT,V-,IN+,IN-,V+. Open NTC reads high in the trial.'),
('sn74aup1g08','SCES502Q p4','DCK A B GND Y VCC. Validate other domains separately.'),
('sn74aup1g04','SCES571K p3','DCK A2 Y4. OE logic voltage still open.'),
('tps22917','SLVSDW8B p4','DBV VIN GND ON CT QOD VOUT. No guarantee taken for a shorted switch.'),
('tps22919','SLVSEN5B p3','DCK 4 NC, 5 QOD, 6 OUT. Switch does not regulate.'),
('tps7a02','SBVS277C p3','DBV IN GND EN NC OUT. STORE must exist first.'),
('tps62840','SLVSEC6D pp4-5,13','DLC 8 pins, no pin 9. VSET 5. Rset 52.3k or 267k for 3.0 or 3.3V.'),
('tusb320lai','SLLSEQ8D pp3-4','RWB PORT3 VBUS4 ADDR5 INT6 SDA7 SCL8 ID9. Sink cannot infer attach from source ID. VDD 2.7..5V.'),
('ts3usb221a','SCDS277C p3','RSE DP/DM common 8/7, bank 1 on 1/2, GND5.'),
('lp5907','SNVS798Q pp3,23','DQN EN3 IN4 OUT1. SNX-1.8/NOPB option.'),
('sn74axc4t774','SCES898C p3','RSV A1..4 on 1..4; OE7 VCCA14 VCCB13.'),
('sn74axc8t245','SCES875C pp3,20 Table 7-1','RHL 2/11 = H/H gives A-to-B 1..4 and B-to-A 5..8. OE referenced to A.'),
('tca9517','SCPS242D p4','DGK 5 EN, 6 SDAB, 7 SCLB. Both sides require pull-ups.'),
('sn74axc1t45','SCES882E p3','DCK A3 B4 DIR5 references A.'),
('sn74lv4040a','SCES226K p3','CLK10, CLR11 QF2 divides by 64; pin5 divides by 16.')]
sources=[dict(key=k,doc_page=d,check=s,url='https://www.ti.com/lit/ds/symlink/'+k+'.pdf') for k,d,s in docs]
for k,d,s,url in [
 ('sit8021','Rev 2.0 p2 Table 2','ST low active; exact option code and jitter pending','https://www.sitime.com/api/gated/SiT8021-datasheet.pdf'),
 ('esp','ESP32-S3 v2.2 Table 1-1, pp26-27, Fig 7-2','FH4R2 quad 4MB+2MB, dedicated exposed pad drawing. Exclude GPIO26..32 buses.','https://documentation.espressif.com/esp32_s3_datasheet_en.pdf'),
 ('PUI','2019 pp1,6-7','Original stereo LR select, configuration and pins 3..7. F.Cu candidate only.','https://www.mouser.com/datasheet/3/360/1/specs_DMM_4026_B_I2S_R.pdf'),
 ('Knowles','SPH0644HM4H-1 Rev B pp3,6','PDM clock performance 1.4..4.8 MHz. Above 3 MHz constrain duty. Example land only.','https://media.digikey.com/pdf/Data%20Sheets/Knowles%20Acoustics%20PDFs/SPH0644HM4H-1.pdf'),
 ('LP','ce10/sources.md at P; primary package table NOT reproduced','nRF52840 QIAA balls need independent vendor check; no nRF7002 connected','https://docs.nordicsemi.com/')]:
 sources.append(dict(key=k,doc_page=d,check=s,url=url))
tab(J/'C_sources.csv',sources)
# Rows are tied to old IDs, not numbers of newly instantiated ICs.
e=rows(J/'C2_endpoints.csv');bom=rows(I/'rev2/Mobile11_BOM.csv')
reviews={}
for i,s in enumerate(['RB','RR','LB','LR']):
 for j in range(3):
  x=3*i+j+1;reviews[x]=('B_hf/B_stress','X retained. Guard %d of %s. F4 split impedance with ideal clamp. Front capacitance and overdrive fail. Require measured winding C and independent bidirectional switch SOA.'%(j+1,s))
 reviews[20+i]=('B_lf','X retained. STORE converter isolated efficiency model only. BOOT_OK requires RUN and STORE, missing self-start. No verified magnetic/driver path.')
 reviews[30+i]=('C_slots','X retained. CC/CV target %.2f V. TS return and enable cross domains without verified galvanic transfer or termination.'%(4.2 if i%2==0 else 4.35))
 reviews[40+i]=('tlv7031 sn74aup1g08','TEMP bias added. Open sensor exceeds 0.9V divider and falsely qualifies. Add independent window and fail-silent coupling.')
 reviews[50+i]=('tps22917','Two switches. Charge OK lost under temperature fault. Single welded permit path and false OK not excluded. Test reverse and CT/QOD physically.')
 reviews[80+i]=('tps3839','Local K33 reset map checked. Reset is local to slot. Self output cannot establish isolated STORE startup.')
 for pin,wire in enumerate(['L'+s,'SELF'+s,'H'+s],1):expect('U'+str(80+i),pin,wire)
 for pin,wire in enumerate(['THOK_'+s,'RET','TEMP'+s,'VTH_TEMP','AON'],1):expect(f'U{40+i}A',pin,wire)
 expect(f'R{300+i}',2,'TEMP'+s);expect(f'R{20+i}',2,'RET')
 expect(f'X{20+i}',5,'BOOT_OK');expect(f'X{30+i}',5,'OK'+s)
 for j,k in [('A','PERMIT'),('B','OK'+s)]:expect(f'U{50+i}'+j,3,k)
reviews.update({
60:('tusb320lai tlv7031 sn74aup1g04 sn74aup1g08','Returned. RWB corrected. LP3 VDD instead of 1.8V. Sink ID cannot issue positive permit. Cold start and fail-safe wet input open.'),
61:('tps22917 sn74aup1g08','One welded switch + 10 ohm allows backfeed. Not an independent isolation proof.'),
62:('tps7a02 tps3839 sn74aup1g08','G33 nominal trip 3.08 V. STORE=3.05 is not healthy despite behavioral LF load fraction. STORE-to-BOOT cycle open.'),
63:('tps62840','Wrong Rset and EP corrected. VIN bypass added. Unverified headroom and local distribution via L63.'),
64:('tps62840 sn74aup1g08','Wrong Rset and EP corrected. HS33 cannot be maintained with STORE below 3.3 V. Need dropout characterization.'),
65:('ts3usb221a','Returned. Common port and ground corrected. OE tied active. Unpowered isolation and surge protection pending.'),
66:('lp5907 sn74aup1g08','Conditional logic only. Physical consent and LED response unverified. Fail-dark required.'),
67:('sn74axc4t774','RSV 3 forward 1 return, OE held active. Test HS33 off and high impedance sequence.'),
68:('sit8021 sn74axc1t45 sn74lv4040a','Returned. ST and divider corrected. 3.072MHz/64=48kHz. Exact oscillator option, skew and format pending.'),
69:('sn74axc4t774 PUI Knowles','I2S only. PDM decimation, select, clock quality absent. No data capture or acoustic approval.'),
70:('tps22919 sn74aup1g08','Switch source changed STORE to HS33. Additional dependency prevents claiming always-on LP audio savings.'),
71:('sn74axc8t245 tca9517 esp','Returned. B split direction and TCA pins corrected. DVP8 only ends at J14, no sensor. 1.8V driving HS33-referenced OE, timing unproved.')})
out=[]
for r in rows('ce10/t03_44_blocks_map.csv'):
 x=r['original_id'];i=int(x[1:]);doc,gap=reviews[i]
 rr=[names[t] for t in r['mobile10_refs'].split(',')];rr+= [t['ref'] for t in bom if t['legacy_ref']=='ADD' and t['block_origin']==x]
 group=[t for t in e if t['physical'].split('.')[0] in rr]
 out.append(dict(id=x,prior=r['status'],refs=' '.join(rr),part_candidates=' | '.join(t['mpn'] for t in bom if t['ref'] in rr and t['ref'].startswith('U')) or 'NO_VERIFIED_MPN',docs=doc,remapped=sum(t['pin_remap']=='True' for t in group),changed_or_added=sum(t['net_changed']=='True' for t in group),evidence_and_exit=gap,review='RETAINED_X' if r['status']=='RETAINED_X' else ('RETURNED' if gap.startswith('Returned') else 'UNPROVEN'),silicon_release='NO'))
assert len(out)==len(reviews)==44
tab(J/'C_blocks.csv',out)
for j in range(8):
 expect('U71A',3+j,'D'+str(j));expect('U71A',21-j,'CD'+str(j));expect('J14',4+j,'CD'+str(j))
for pn,net0 in [(2,'HS33'),(11,'HS33'),(3,'XCLK'),(7,'PCLK'),(8,'VSYNC'),(9,'HREF'),(14,'RET')]:expect('U71B',pn,net0)
for p,net0 in [(5,'CAM_EN'),(6,'SDA1'),(7,'SCL1')]:expect('U71C',p,net0)
for p,net0 in [(8,'DP'),(7,'DM'),(5,'RET'),(1,'UDP'),(2,'UDM')]:expect('U65',p,net0)
for p,net0 in [(3,'RET'),(4,'VBUS_DET_60'),(9,'CC_ID_N'),(12,'LP3')]:expect('U60A',p,net0)
expect('U68A',1,'RET');expect('U68C',2,'WS');expect('U68C',10,'BCLK')
for j in (28,30,31,32,33,34,35):assert net('U91',j).startswith('unconnected-')
for j in (63,64):
 r='U63' if j==63 else 'U64B'
 expect(r,5,f'VSET_{j}');assert (names[r],'9') not in n
for r in [67,69]:
 for p,rail in [(14,'LP3'),(15,'LP3'),(16,'LP3'),(5,'LP3'),(6,'RET'),(7,'RET'),(8,'RET')]:expect('U'+str(r),p,rail)
for p,net0 in [(1,'USER'),(2,'LED_OK')]:expect('U66A',p,net0)
expect('U66B',2,'RUN');expect('U66C',2,'MUTE');expect('U66D',3,'CAM_EN')
fault=[]
for consent,led,run_on,allow in itertools.product([0,1],repeat=4):
 demand=bool(consent and led and run_on and allow)
 for case in ('healthy','stage1_high','stage2_high','stage3_high','regulator_short'):
  a=(consent and led) or case=='stage1_high'
  b=(a and run_on) or case=='stage2_high'
  c=bool((b and allow) or case in ['stage3_high','regulator_short'])
  fault.append(dict(test=case,consent=consent,feedback=led,run=run_on,mute_assumed_allow=allow,requested=demand,model_power_if_HS33=c,unsafe_power=c and not demand))
tab(J/'C_privacy.csv',fault)
slots=[]
for j,s in enumerate(['RB','RR','LB','LR']):
 for r in rows('ce7/battery.csv'):
  if r['slot']!=s or r['state']!='four':continue
  v0=float(r['OCV_V']);res=float(r['DCIR_ohm'])+11.30
  for operation in ['convert','charge']:
   # An optimistic voltage/efficiency envelope, not verification of chemistry, PCM or USB authorization.
   sign=1 if operation=='charge' else -1;vm=v0+sign*.00646*res;limit=4.2 if j%2==0 else 4.35
   slots.append(dict(slot=s,operation=operation,condition=r['corner'],T_C=r['T_C'],source_OCV=v0,total_R=res,proxy_terminal=vm,CC_limit_mA=6.46,CC_to_CV_margin_V=limit-vm if sign>0 else 'NA',STORE_mW_upper_or_USB_mW_required=6.46*(vm-.12)*.85 if sign<0 else 6.46*(vm+.12)/.85,conclusion='CC_EXCEEDS_CV' if sign>0 and vm>limit else 'NO_SILICON_OR_CHARGE_AUTHORITY'))
tab(J/'C_slots.csv',slots)
failure=[
 ('USB loss','X60/61/65','ID is a source-mode indication. UFP VBUS does not give the assumed attach assertion.','FAIL'),
 ('Backfeed','X61','Welded switch, 3.6V STORE & grounded USB via 10 ohms gives 360mA ideal resistor-only upper sensitivity. Not a measured cell current.','FAIL'),
 ('Loss of consent','X66',str(sum(t['unsafe_power'] for t in fault))+' unsafe power combinations / 80 possible with HS33 present, LED and MUTE logic assumptions. Sensor not fitted or energized.','FAIL'),
 ('Undervoltage','X62/63/64','3.05V falls below nominal G33. HS33 also loses regulation. Do not infer service under LF f=1.','FAIL'),
 ('Open NTC','X40-43','100k pullup and open lower leg gives 1.8 V vs 0.9V threshold. No upper cutoff.','FAIL'),
 ('Startup','X20-23/62','If BOOT_OK is mandatory, uncharged STORE has no self supply and no asserted enable.','BLOCKED'),
 ('Isolation','X30-33','No confirmed barrier between OK in RET domain and per-slot CC/CV. See C_slots for voltage headroom.','BLOCKED')]
tab(J/'C_faults.csv',[dict(test=a,ids=b,observation=c,status=d) for a,b,c,d in failure])
print(Counter(r['review'] for r in out),failure[2][2],len(slots))
