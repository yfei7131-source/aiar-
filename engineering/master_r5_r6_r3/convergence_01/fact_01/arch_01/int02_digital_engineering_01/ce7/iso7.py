"""One study sheet, distinct scopes. No PCB or symbol type shortcuts."""
from base7 import *
lib={};body=[];parts=[];expected={};seq=0
def id7():
 global seq
 seq+=1;return str(uuid.uuid5(uuid.NAMESPACE_URL,'HALO/CR07/study/'+str(seq)))
sid=id7()
def prop(n,w,x,y):
 return f'(property "{n}" "{w}" (at {x} {y} 0) (effects (font (size 1.27 1.27))))'
def note(x,y,msg,size=1.6):
 body.append(f'(text "{msg}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size {size} {size})) (justify left bottom)) (uuid "{id7()}"))')
def add(r,value,x,y,kind,ports,nets,section):
 assert len(ports)==len(nets) and r not in [z['ref']for z in parts]
 x=round(x/1.27)*1.27;y=round(y/1.27)*1.27
 top=math.ceil(len(ports)/2);h=2.54*(top+1)/2
 width=10.16 if top>1 else 5.08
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
 body.append(f'(symbol (lib_id "Study:{kind}") (at {x:.3f} {y:.3f} 0) (unit 1) (exclude_from_sim no) (in_bom no) (on_board yes) (dnp no) (uuid "{id7()}") {prop("Reference",r,round(x,3),round(y-h-1.9,3))}{prop("Value",value,round(x,3),round(y+h+1.9,3))} {pi} (instances (project "Study" (path "/{sid}" (reference "{r}") (unit 1)))))')
def ports(names):return {str(j):tuple(s.split(':')) for j,s in enumerate(names.split(),1)}
def passive(r,val,x,y,a,b,section):
 add(r,val,x,y,{'C':'Cap','R':'Res','L':'Coil','J':'Port','D':'Blocking'}[r[0]],ports('A:passive K:passive'if r[0]=='D'else '~:passive ~:passive'),[a,b],section)
def build():
 note(12,10,'ZYD HALO    /    CR07    01     |     LOCAL DECOUPLING AND MICROPHONE ECO     /     RESEARCH ONLY    -    NO PCB SYNC',2.4)
 note(12,17,'P1 and P2 nets are board-local. Actual U pins from post-ECO netlist. Missing sources, TS and interboard links are deliberate open boundaries. Do not hot-connect outputs.')
 actual={}
 for i in [1,2]:
  a=load(board(i,'kicad_sch'));lk={q[1]:pinsym(q)for q in many(many(a,'lib_symbols')[0],'symbol')}
  nn=net(load(board(i,'net')))
  for q in many(a,'symbol'):
   r=props(q)['Reference'];ps=lk[v(q,'lib_id')]
   actual[r]=props(q)['Value'],ps,[f'P{i}_'+nn[r,k] if (r,k)in nn else '' for k in ps]
 def reuse(r,x,y):
  v,ps,n=actual[r];add(r,v,x,y,'Native_'+r,ps,n,'A_fragment')
 for j,r in enumerate('U4 L1 R_FB_3V3_1 R_FB_3V3_2 U5 MK1 MK2'.split()):reuse(r,48+j*91,36)
 for j,s in enumerate(['RB','RR','LB','LR']):
  x=48+160*j;reuse(['U7','U8','U22','U23'][j],x,93)
  reuse('R_ISET_'+s,x+80,85);reuse('R_VSET_'+s,x+80,103)
 for j,row in enumerate(rows('ce6/caps.csv')):
  k='P'+row['board']+'_'
  x,y=(124+91*j,58) if j<3 else (48+80*(j-3),123)
  passive(row['id'],'22u X7R study'if not j else '2.2u bias TBD',x,y,k+row['net'],k+'GND','A_cap')
  note(x-23,y+9,'Local to '+row['function']+'.'+row['pad'],1.2)
 for i in (1,2):passive('C11'+str(i+1),'100n',410+91*i,60,f'P{i}_3V3',f'P{i}_GND','A_mic')
 passive('R114','100k SD bus',403,59,'P1_I2S_DIN','P1_GND','A_mic')
 note(12,149,'02    /    B     CURRENT-LIMITED HARVEST    +    MONITOR HOLD-UP    +    BUSINESS UVLO',2.4)
 note(12,156,'B model ports have no part approval. Each input is one protected cell. Hard reverse block and independent backup limiter required per branch. VAON sees a one-way feed. Requests do not override UVLO.')
 for j,s in enumerate(['RB','RR','LB','LR']):
  x=48+143*j
  passive(f'J{201+j}','PACK '+s,x,171,'B_'+s,'B_RET','B')
  add(f'X{201+j}','7.5m / 8.5m backup',x,194,'Guard',ports('IN:passive RTN:passive OUT:passive'),['B_'+s,'B_RET','B_RAW'],'B')
  passive(f'C{201+j}','Cpar 20p stress',x+67,183,'B_'+s,'B_RAW','B')
 passive('C205','4700u test only',49,219,'B_RAW','B_RET','B')
 passive('D201','AON feed',128,219,'B_RAW','B_AON','B')
 passive('C206','22u',209,219,'B_AON','B_RET','B')
 passive('R201','47k monitor',287,219,'B_AON','B_RET','B')
 add('X205','3.55 ON / 3.0 OFF',377,219,'Supervisor',ports('SENSE:input VDD:power_in RET:power_in RUN:output'),['B_RAW','B_AON','B_RET','B_RUN'],'B')
 add('X206','DC/DC load boundary',484,219,'Business',ports('VIN:power_in EN:input RET:power_in OUT:power_out'),['B_RAW','B_RUN','B_RET','B_3V3'],'B')
 passive('J205','3.3V service',580,219,'B_3V3','B_RET','B')
 note(12,244,'03    /    C     FOUR SEPARATE BQ25180 CHANNELS    -    RESET CURRENT FAILS STRICT CRITERION',2.4)
 note(12,251,'Do not tie SYS or cell outputs together. Independent bus segments, return isolation, hardware cut and TS verification required. Each battery interface is a protected port. No component selection.')
 for j,s in enumerate(['RB','RR','LB','LR']):
  x=50+159*j;g='C_'+s+'_';y=277
  ps=dict(zip('A2 B2 C2 D2 B1 C1 A1 D1'.split(),[tuple(s.split(':')) for s in 'IN:power_in SYS:power_out BAT:passive GND:power_in SCL:bidirectional SDA:bidirectional INT:open_collector TS_MR:bidirectional'.split()]))
  add('U'+str(301+j),'BQ25180YBGR / '+s,x,y,'BQ25180',ps,[g+k for k in 'IN SYS BAT RET SCL SDA INT TS'.split()],'C')
  for h,(n,c)in enumerate(zip(['IN','SYS','BAT'],['2.2u','22u','2.2u'])):passive('C'+str(301+3*j+h),c,x+74,y+(h-1)*16,g+n,g+'RET','C')
  for h,n in enumerate(['SCL','SDA','INT']):passive('R'+str(301+3*j+h),'10k',x+74,310+h*17,g+n,g+'IO','C')
  passive('R'+str(320+j),'NTC TBD',x,305,g+'TS',g+'RET','C')
  passive('J'+str(301+j),'CELL '+s,x,322,g+'BAT',g+'RET','C')
  add('X'+str(301+j),'default open',x,343,'Cut',ports('VIN:passive VALID:input LOAD:passive RET:passive'),['C_USB',g+'ALLOW',g+'IN',g+'RET'],'C')
 note(12,366,'Each block is a separate experiment. Cross-domain safety logic, real current-limit devices, startup, RAM state, interface return and RF/thermal fit remain open. No hidden connections.',1.55)
 def library(pfx):return '\n'.join(f'(symbol "{pfx}{k}" {s}'for k,s in lib.items())
 emit('iso/Study.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "CR07")\n'+library('')+')\n')
 emit('iso/sym-lib-table','(sym_lib_table (version 7) (lib (name "Study")(type "KiCad")(uri "\u0024{KIPRJMOD}/Study.kicad_sym")(options "")(descr "CR07 isolated domain experiments")))\n')
 emit('iso/Study.kicad_sch',f'(kicad_sch (version 20231120) (generator "CR07") (uuid "{sid}") (paper "User" 660 380) (lib_symbols\n'+library('Study:')+')\n'+'\n'.join(body)+f'\n(sheet_instances (path "/" (page "1"))))\n')
 emit('iso/Study.kicad_pro','{}\n')
 tab('iso/parts.csv',parts);put('iso/nodes.json',{r+'.'+p:n for (r,p),n in expected.items()})
def verify():
 k=net(load(B/'check/iso1.net'));assert {r+'.'+p:n.removeprefix('/') for (r,p),n in k.items()}==read('iso/nodes.json')
 print(len(parts),len(k))
if __name__=='__main__':
 build();shutil.copytree(B/'iso',temp/'isolated');runnative('iso',1,temp/'isolated/Study.kicad_sch',False);verify()
