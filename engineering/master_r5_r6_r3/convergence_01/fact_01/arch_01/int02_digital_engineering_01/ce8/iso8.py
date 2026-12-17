"""One study sheet, distinct scopes. No PCB or symbol type shortcuts."""
from base8 import *
lib={};body=[];parts=[];expected={};seq=0
def id7():
 global seq
 seq+=1;return str(uuid.uuid5(uuid.NAMESPACE_URL,'HALO/J08/study/'+str(seq)))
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
 body.append(f'(symbol (lib_id "Power08:{kind}") (at {x:.3f} {y:.3f} 0) (unit 1) (exclude_from_sim no) (in_bom no) (on_board yes) (dnp no) (uuid "{id7()}") {prop("Reference",r,round(x,3),round(y-h-1.9,3))}{prop("Value",value,round(x,3),round(y+h+1.9,3))} {pi} (instances (project "Power08" (path "/{sid}" (reference "{r}") (unit 1)))))')
def ports(names):return {str(j):tuple(s.split(':')) for j,s in enumerate(names.split(),1)}
def passive(r,val,x,y,a,b,section):
 add(r,val,x,y,{'C':'Cap','R':'Res','L':'Coil','J':'Port','D':'Blocking'}[r[0]],ports('A:passive K:passive'if r[0]=='D'else '~:passive ~:passive'),[a,b],section)
def build():
 note(16,11,'J08   /   E2   -   PROTECTED CELL TELEMETRY   +   USB BUSINESS SUPPLY    |    ISOLATED RESEARCH    -    NO BOARD UPDATE',2.45)
 note(16,18,'All new X blocks require independent physical implementation. Open unless positively permitted. Contact is downstream of both resistors. E1 control shorts the second resistor. No shunt before RA.')
 actual={}
 for i in [1,2]:
  a=load(board(i,'kicad_sch'));lk={q[1]:pinsym(q)for q in many(many(a,'lib_symbols')[0],'symbol')}
  for q in many(a,'symbol'):
   r=props(q)['Reference'];actual[r]=props(q)['Value'],lk[v(q,'lib_id')]
 def use(r,x,y,ns,part='USB'):
  val,ps=actual[r];add(r,val,x,y,'Full_'+r,ps,ns.split(),part) if '-' not in ns else add(r,val,x,y,'Full_'+r,ps,[n if n!='-'else''for n in ns.split()],part)
 def cap(j,x,y,node,part):
  t=rows('ce8/caps11.csv')[j]
  passive(t['id'],'22u effective TBD'if j==0 else '2u2 effective TBD',x,y,node,'RET',part)
  note(x-16,y+9,'Local '+t['at']+' / P'+t['board'],1.25)
 passive('J50','USB-C contracted port',47,34,'VBUS','RET','USB')
 for j in [0,1]:add(f'X{51+j}','N.O. independent path',137+j*94,34,'Veto',ports('IN:passive OK:input OUT:passive G:passive'),[['VBUS','RUN','MID','RET'],['MID','SAFE','BUS','RET']][j],'USB')
 passive('C50','10u input',326,34,'BUS','RET','USB')
 use('U4',415,34,'RET SW BUS BUS FB -')
 passive('L1','1uH isolated trial',501,34,'SW','V33','USB')
 cap(0,592,34,'V33','USB')
 use('R_FB_3V3_1',415,56,'V33 FB');use('R_FB_3V3_2',504,56,'FB RET')
 cap(1,49,59,'V33','USB');use('U5',137,59,'V18 RET V33 V33');cap(2,232,59,'V18','USB')
 add('J51','3V3 / camera boundary',326,59,'Load',ports('A:passive B:passive G:passive'),['V33','V18','RET'],'USB')
 note(16,81,'01     /     FOUR INDEPENDENT PROTECTED PACK PORTS     -     SENSING AND CHARGE ONLY.       TS is not the independent veto. No cell-side pre-cap. Do not bridge OUT pins.',2)
 for j,q in enumerate(rows('ce7/slots.csv')):
  x=45+160*j;s=q['slot'];n=lambda a:a+'_'+s
  passive(f'J{j+1}','PCM port '+s,x,97,n('P'),'RET',s)
  passive(f'R{j*2+1}','620 total tol 2%',x+76,97,n('P'),n('M'),s)
  passive(f'R{j*2+2}','620 total tol 2%',x,116,n('M'),n('LIM'),s)
  passive(f'J{j+5}','contact '+s,x+76,116,n('LIM'),n('CELL'),s)
  passive(f'D{j+1}','OR to monitor',x,136,n('CELL'),'AON',s)
  add(f'X{j+1}','default open',x+76,136,'Veto',ports('IN:passive OK:input OUT:passive G:passive'),['VBUS',n('OK'),n('IN'),'RET'],s)
  use(q['charger'],x,161,' '.join([n('IN'),n('ISET'),n('TS'),'RET','-','-',n('VSET'),n('CELL'),'RET']),s)
  cap(3+2*j,x+76,157,n('IN'),s);cap(4+2*j,x+76,179,n('CELL'),s)
  for k,r in enumerate(['ISET','VSET']):use('R_'+n(r),x,186+18*k,n(r)+' RET',s)
  passive(f'R{j+11}','NTC curve TBD',x+76,202,n('TS'),'RET',s)
  add(f'X{j+11}','separate temperature trip',x,227,'Window',ports('V:power_in G:passive T:input E:input OK:output'),['AON','RET',n('TB'),'SAFE',n('OK')],s)
  passive(f'R{j+21}','2nd sensor + bias in X',x+76,227,n('TB'),'RET',s)
 note(16,254,'02     /     ALWAYS-ON DOMAIN     -     no supply to business converter from pack. Wet, trip, absent or invalid monitor must remove permit. Residual common-mode failure in lab/L2common1.',2)
 passive('C60','22u',47,273,'AON','RET','AON')
 passive('R60','47k load proxy',139,273,'AON','RET','AON')
 for j in (0,1):
  add('X'+str(61+j),['service request','independent monitor'][j],239+101*j,273,'Supervisor',ports('V:power_in G:passive IN:input OUT:output'),['AON','RET',['REQ','VALID'][j],['RUN','SAFE'][j]],'AON')
 passive('J61','request',436,273,'REQ','RET','AON');passive('J62','hard trip chain',532,273,'VALID','RET','AON')
 note(16,299,'Ports include the return boundary, not a verified inter-board harness. NTC references, isolation, CC/CV, UVLO, PCM return, wet state and hardware de-energization remain open.')
 note(16,306,'DO NOT FABRICATE. Passive guards reduce useful power. Any parasitic crossing both guards can exceed TB6. Startup on USB does not demonstrate untethered operation.')

 def library(pfx):return '\n'.join(f'(symbol "{pfx}{k}" {s}'for k,s in lib.items())
 emit('iso/Power08.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "J08")\n'+library('')+')\n')
 emit('iso/sym-lib-table','(sym_lib_table (version 7) (lib (name "Power08")(type "KiCad")(uri "\u0024{KIPRJMOD}/Power08.kicad_sym")(options "")(descr "J08 isolated domain experiments")))\n')
 emit('iso/Power08.kicad_sch',f'(kicad_sch (version 20231120) (generator "J08") (uuid "{sid}") (paper "User" 680 322) (lib_symbols\n'+library('Power08:')+')\n'+'\n'.join(body)+f'\n(sheet_instances (path "/" (page "1"))))\n')
 emit('iso/Power08.kicad_pro','{}\n')
 tab('iso/parts.csv',parts);put('iso/nodes.json',{r+'.'+p:n for (r,p),n in expected.items()})
def verify():
 k=net(load(B/'check/iso1.net'));assert {r+'.'+p:n.removeprefix('/') for (r,p),n in k.items()}==read('iso/nodes.json')
 print(len(parts),len(k))
if __name__=='__main__':
 build();shutil.copytree(B/'iso',temp/'isolated');runnative('iso',1,temp/'isolated/Power08.kicad_sch',False);verify()

