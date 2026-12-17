"""One study sheet, distinct scopes. No PCB or symbol type shortcuts."""
from base9 import *
lib={};body=[];parts=[];expected={};seq=0
def id7():
 global seq
 seq+=1;return str(uuid.uuid5(uuid.NAMESPACE_URL,'HALO/J09/study/'+str(seq)))
sid=id7()
def prop(n,w,x,y):
 return f'(property "{n}" "{w}" (at {x} {y} 0) (effects (font (size 1.27 1.27))))'
def note(x,y,msg,size=1.6):
 body.append(f'(text "{msg}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size {size} {size})) (justify left bottom)) (uuid "{id7()}"))')
def add(r,value,x,y,kind,ports,nets,section):
 assert len(ports)==len(nets) and r not in [z['ref']for z in parts]
 x=round(x/1.27)*1.27;y=round(y/1.27)*1.27
 top=math.ceil(len(ports)/2);h=2.54*(top+1)/2
 width=27.94 if top>5 else 15.24 if top>1 else 5.08
 ps='';pi=''
 for j,((num,(pn,typ)),name)in enumerate(zip(ports.items(),nets)):
  side=1 if j>=top else -1;z=round((top-1-2*(j%top))*1.27,3)
  xx=side*(width+2.54);ang=180 if side==1 else 0;rev=180-ang
  fx=round(x+xx,3);fy=round(y-z,3);lx=round(fx+side*3.81,3)
  ps+=f'(pin {typ} line (at {xx} {z} {ang}) (length 2.54) (name "{pn}" (effects (font (size 1.016 1.016)))) (number "{num}" (effects (font (size 1 1)))))\n'
  pi+=f'(pin "{num}" (uuid "{id7()}"))'
  if not name:body.append(f'(no_connect (at {fx} {fy}) (uuid "{id7()}"))');continue
  expected[r,num]=name
  just='left' if side>0 else 'right'
  body.append(f'(wire (pts (xy {fx} {fy}) (xy {lx} {fy})) (stroke (width 0) (type default)) (uuid "{id7()}"))\n(label "{name}" (at {lx} {fy} {rev}) (effects (font (size 1 1)) (justify {just} bottom)) (uuid "{id7()}"))')
 shape=f'(rectangle (start {-width} {h}) (end {width} {-h}) (stroke (width 0.25) (type default)) (fill (type background)))'
 if kind=='Cap':
  shape=' '.join('(polyline (pts '+' '.join(f'(xy {u} {v})'for u,v in l)+') (stroke (width 0.35) (type default)) (fill (type none)))'for l in [[(-5.08,0),(-.635,0)],[(.635,0),(5.08,0)],[(-.635,-1.905),(-.635,1.905)],[(.635,-1.905),(.635,1.905)]])
 value=value.replace('"','')
 sym=f'(in_bom no) (on_board yes) {prop("Reference",r[0],0,h+1.9)} {prop("Value",kind,0,-h-1.9)} (symbol "{kind}_0_1" {shape}) (symbol "{kind}_1_1" {ps}))'
 assert lib.setdefault(kind,sym)==sym
 parts.append(dict(section=section,ref=r,value=value,study_symbol=kind,connected_pins=sum(bool(n)for n in nets),production='NO'))
 body.append(f'(symbol (lib_id "Mobile09:{kind}") (at {x:.3f} {y:.3f} 0) (unit 1) (exclude_from_sim no) (in_bom no) (on_board yes) (dnp no) (uuid "{id7()}") {prop("Reference",r,round(x,3),round(y-h-1.9,3))}{prop("Value",value,round(x,3),round(y+h+1.9,3))} {pi} (instances (project "Mobile09" (path "/{sid}" (reference "{r}") (unit 1)))))')
def ports(names):return {str(j):tuple(s.split(':')) for j,s in enumerate(names.split(),1)}
def passive(r,val,x,y,a,b,section):
 add(r,val,x,y,{'C':'Cap','R':'Res','L':'Coil','J':'Port','D':'Blocking'}[r[0]],ports('A:passive K:passive'if r[0]=='D'else '~:passive ~:passive'),[a,b],section)
def build():
 note(15,12,'HALO    /    J09     F2    +    LP    /    ENERGY, DETACH, PERMISSION AND I/O STUDY                                      ECN ONLY   -   NOT FOR FAB',2.7)
 note(15,20,'01     Every cell terminal precedes the first guard. Floating returns. Bidirectional ports. X = behavioral requirement, not selected silicon. A detached rail must remain fail-open.',1.7)
 def box(r,val,x,y,names,nets,se='control'):
  add('X'+str(r),val,x,y,'Model'+str(r),ports(' '.join(t+':passive' if ':'not in t else t for t in names.split())),nets.split(),se)
 def io(r,val,x,y,nets,se='control'):
  p=nets.split();add('J'+str(r),val,x,y,'Header'+str(len(p)),ports(' '.join(['~:passive']*len(p))),p,se)
 for j,m in enumerate(rows('ce7/slots.csv')):
  s=m['slot'];x=60+225*j
  P=s+'P';N=s+'N';hi='H'+s;lo='L'+s
  passive('J'+str(j+1),s+' PACK after PCM',x,43,P,N,s)
  for k,(l,r) in enumerate([(P,hi),(N,'K'+s),('K'+s,lo)]):
   add('X'+str(3*j+1+k),'6m8 +/-5% bidir',x+111,43+20*k,'Guard',ports('A:passive B:passive'),[l,r],s)
  box(20+j,'isolated power bound',x,76,'P N LINK GND ALLOW:input SELF:input',f'{hi} {lo} STORE RET BOOT_OK SELF{s}',s)
  box(80+j,'local bootstrap only',x,59,'P N POR:output',f'{hi} {lo} SELF{s}',s)
  box(30+j,'isolated CC/CV '+m['Vreg'],x,112,'USB G TS PRE EN:input OUT RTN',f'IN{s} RET TS{s} {lo} OK{s} {hi} {lo}',s)
  passive('R'+str(10+j),'TS curve HOLD',x+111,108,'TS'+s,lo,s)
  passive('R'+str(20+j),'2nd sensor HOLD',x+111,129,'TEMP'+s,'RET',s)
  box(40+j,'independent trip',x,144,'T:input AON G E:input GO:output',f'TEMP{s} AON RET DRY OK{s}',s)
  box(50+j,'N.O. charge veto',x+111,152,'BUS A:input B:input OUT G',f'USB5 PERMIT OK{s} IN{s} RET',s)
  passive('C'+str(j+1),'2u2 trial',x,168,hi,lo,s)
  passive('C'+str(j+5),'2u2 trial',x+111,174,'IN'+s,'RET',s)
 note(15,196,'02     Current-limited USB and independently qualified mobile rail. Hardware gating independent of software commands. Cold bootstrap and no backfeed must be demonstrated.',1.8)
 io(5,'USB-C / CC boundary',60,216,'USB5 DP DM RET CC1 CC2')
 box(60,'contract + wet trip',177,216,'USB CC1 CC2 WET G DRY:output OK:output','USB5 CC1 CC2 WET RET DRY PERMIT')
 box(61,'blocking power path',283,216,'VBUS G STORE OK:input DRY:input','USB5 RET STORE PERMIT DRY')
 passive('C9','220u effective HOLD',386,216,'STORE','RET','power')
 box(62,'cold / monitor',487,216,'STORE G AON:power_out OK:input EN:output WET START:output','STORE RET AON DRY RUN WET BOOT_OK')
 box(63,'3V LP  / UVLO',598,216,'IN G EN:input OUT:power_out','STORE RET RUN LP3')
 box(64,'3V3 HS  / UVLO',710,216,'IN G EN:input REQ:input OUT:power_out','STORE RET RUN WAKE HS33')
 passive('C10','22u trial',825,216,'LP3','RET','power')
 passive('C11','22u trial',825,237,'HS33','RET','power')
 io(6,'contacts / thermal',60,244,'RET WET DETR DETL SKINR SKINL')
 io(7,'telemetry isolated',177,244,'VRB VRR VLB VLR RET')
 box(65,'Ioff for DP DM',283,244,'D+ D- P N G EN:input','DP DM UDP UDM RET HS33')
 box(66,'fail dark camera rail',408,244,'IN G USER LED_OK MUTE RUN:input OUT:power_out EN:output','HS33 RET USER LED_OK MUTE RUN CAM18 CAM_EN')
 io(8,'consent + LED feedback',541,244,'USER LED_OK MUTE RET')
 io(9,'buttons, IMU + bus',696,244,'SCL SDA IMU BTN LP3 RET')
 note(15,267,'03     3 V   /   low duty sensor and phone radio       |       QIAA Fxx+ only.     SPI and audio isolation required.      No Classic HFP.      No antenna / clock sign-off.',1.8)
 pins=read('iso/ball.json')
 def typ(name):
  if name.startswith(('P0.','P1.','SWDIO')):return 'bidirectional'
  if name in ['VDD','VSS','VDDH','VBUS','VSS_PA']:return 'power_in'
  return 'input' if name=='SWDCLK' else 'passive'
 sn={'VDD':'LP3','VSS':'RET','VDDH':'LP3','VSS_PA':'RET','DEC1':'DC1','DEC2':'DC2','DEC3':'DC3','DEC4':'DC4','DEC6':'DC4','DCC':'CHOKE','XC1':'HF1','XC2':'HF2','ANT':'NANT','SWDCLK':'SWC','SWDIO':'SWD'}
 assigns=dict(A12='VRB',B13='VRR',J1='VLB',K2='VLR',A10='SKINL',B11='SKINR',L1='BCLK',M2='WS',N1='SDI',T2='SDO',G1='SCL',H2='SDA',AC15='SCK',AD16='MOSI',AC17='MISO',AD18='CSN',AC13='NRST',P2='IMU',R1='BTN',V23='DETR',W24='DETL',P23='WAKE',R24='WET',U24='MUTE',D2='LF1',F2='LF2',T23='PLAY')
 nk={p:assigns.get(p,sn.get(n,''))for p,n in pins.items()}
 add('U90','nRF52840-QIAA-R Fxx+',100,337,'QIAA',{p:(n,typ(n)) for p,n in pins.items()},list(nk.values()),'LP')
 passive('L1','10uH 50mA',244,291,'CHOKE','LC','LP')
 passive('L2','15nH',337,291,'LC','DC4','LP')
 for j,(value,n)in enumerate([('100n','LP3')]*4+[('4u7','LP3'),('1u','DC4'),('100n trial','DC1'),('100p trial','DC2'),('100p trial','DC3'),('12p','HF1'),('12p','HF2'),('12p','LF1'),('12p','LF2'),('4u7','LP3'),('1u','DC4')]):
  passive('C'+str(20+j),value,432+96*(j%5),291+22*(j//5),n,'RET','LP')
 passive('J10','HF XTAL 32M',243,314,'HF1','HF2','LP')
 passive('J11','LF XTAL 32768',339,314,'LF1','LF2','LP')
 passive('R1','10k',243,337,'NRST','LP3','LP')
 io(12,'SWD',339,337,'NRST SWC SWD RET LP3','LP')
 io(13,'ANT pad study only',243,363,'RF50 RET','LP')
 passive('C60','0p8 trial',246,387,'NANT','RET','LP')
 passive('L3','4n7 trial',366,387,'NANT','RF50','LP')
 passive('C61','0p5 trial',484,387,'RF50','RET','LP')
 box(67,'Ioff SPI link',365,367,'LP HS G C O I S HC HO HI HSCS','LP3 HS33 RET SCK MOSI MISO CSN HCK HMO HMI HCS')
 box(68,'independent audio clock',510,367,'LP G EN CK:output WS:output','LP3 RET PLAY BCLK WS')
 box(69,'Ioff audio, two-way',645,367,'LP VA G B W I O AB AW AI AO','LP3 AUD33 RET BCLK WS SDI SDO ACK AWS ADI ADO')
 box(70,'3V3 audio',792,367,'IN G EN MUTE V:power_out','STORE RET PLAY MUTE AUD33')
 note(15,408,'04     Switched high-rate side        /       local DVP bus. Camera clocks and data are behind a separate power-off isolation boundary. No production FPC remap.',1.8)
 hs=obj('ce8/facts.json')['parts'];hp=hs['PCB1:U1']['pins']
 cm='D0 D1 D2 D3 D4 D5 D6 D7 XCLK PCLK VSYNC HREF SDA1 SCL1'.split()
 gpio=dict(zip([1,2,4,5,6,7,8,9,10,14,15,16,17,18],cm))
 gpio.update({19:'UDM',20:'UDP',39:'HCK',40:'HMO',41:'HMI',42:'HCS',11:'OPT_CS_L',48:'OPT_CS_R',47:'OPT_MOSI',38:'OPT_CLK',0:'BOOT',43:'TX',44:'RX'})
 def dest(pin,n):
  if pin.startswith('GPIO') and '_'not in pin:return gpio.get(int(pin[4:]),'')
  return {'3V3':'HS33','GND':'RET','NC':'','EN_RST':'RESET'}.get(n,n)
 add('U91','ESP32-S3FH4R2',100,470,'High',{k:(p,t)for k,(p,t,n)in hp.items()},[dest(p,n) for p,t,n in hp.values()],'HS')
 box(71,'Ioff / gated DVP8',284,466,'A B G E '+' '.join(['H'+t for t in cm]+['C'+t for t in cm]),'HS33 CAM18 RET CAM_EN '+' '.join(cm+['C'+t for t in cm]))
 io(14,'local DVP header',445,453,'CAM18 RET CAM_EN '+' '.join('C'+t for t in cm),'HS')
 io(15,'HS service port',578,444,'BOOT TX RX RET RESET HS33','HS')
 io(16,'optical reserve',714,444,'OPT_CLK OPT_MOSI OPT_CS_L OPT_CS_R HS33 RET','HS')
 io(17,'HS RF + 40 MHz boundary',824,444,'RF_50OHM RET XTAL_N XTAL_P','HS')
 passive('C41','1u trial',445,490,'VDD_SPI_U1','RET','HS')
 passive('R2','10k trial',578,470,'RESET','HS33','HS')
 passive('C42','1u trial',578,490,'RESET','RET','HS')
 passive('R3','10k trial',715,470,'BOOT','HS33','HS')
 passive('C43','2u2 trial',715,490,'CAM18','RET','HS')
 for j in (1,2):
  r='MK'+str(j);u=hs['PCB'+str(j)+':'+r]['pins']
  add(r,'DMM-4026-B-I2S-R',92+148*(j-1),546,'Mic',{k:(p,t)for k,(p,t,n)in u.items()},[{'3V3':'AUD33','GND':'RET','I2S_LRCLK':'AWS','I2S_BCLK':'ACK','I2S_DIN':'ADI'}[n]for p,t,n in u.values()],'audio')
  passive('C'+str(50+j),'100n',390+107*(j-1),546,'AUD33','RET','audio')
 io(18,'audio sink',637,546,'AWS ACK ADO AUD33 RET','audio')
 io(19,'FPC HOLD',789,546,'DETR DETL ACK AWS ADI ADO SCL SDA RET','audio')
 note(17,580,'Guard path, safety, RF, LED, clocks, audio, IOFF and charge blocks require silicon closure. Ports are requirements. Visible open sources and ERC retained. No attachment to the baseline.',1.7)
 def library(pfx):return '\n'.join(f'(symbol "{pfx}{k}" {s}'for k,s in lib.items())
 emit('iso/Mobile09.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "J09")\n'+library('')+')\n')
 emit('iso/sym-lib-table','(sym_lib_table (version 7) (lib (name "Mobile09")(type "KiCad")(uri "\u0024{KIPRJMOD}/Mobile09.kicad_sym")(options "")(descr "J09 isolated domain experiments")))\n')
 emit('iso/Mobile09.kicad_sch',f'(kicad_sch (version 20231120) (generator "J09") (uuid "{sid}") (paper "User" 900 600) (lib_symbols\n'+library('Mobile09:')+')\n'+'\n'.join(body)+f'\n(sheet_instances (path "/" (page "1"))))\n')
 emit('iso/Mobile09.kicad_pro','{}\n')
 tab('iso/parts.csv',parts);put('iso/nodes.json',{r+'.'+p:n for (r,p),n in expected.items()})
def verify():
 k=net(load(B/'check/final1.net'));assert {r+'.'+p:n.removeprefix('/') for (r,p),n in k.items()}==read('iso/nodes.json')
 print(len(read('iso/nodes.json')),len(k))
if __name__=='__main__':
 build();shutil.copytree(B/'iso',temp/'study9');runnative('final',1,temp/'study9/Mobile09.kicad_sch',False);verify()

