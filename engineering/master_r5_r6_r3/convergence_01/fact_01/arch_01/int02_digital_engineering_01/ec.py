"""Single delta over verified staging assets. No renumbering, PCB graph, overrides or stack changes."""
from geo import *
guard()
src=obj('IMPORT.json')['source']
def read0(p):
 b=raw('ec/'+rel(p)[5:])
 assert sha(b)==src[rel(p)]['sha256']
 return b.decode('utf-8-sig')
risk=prev('FACT_DELTA')['shared_findings']
holds={k:x['native'] for k,x in risk.items() if 'STALE_OR_INCONSISTENT_PROPERTY' in x['holds']}
slots=prev('SAFETY_AND_INTERFACE_DELTA')['A2']['slots']
assert len(holds)==19 and len(slots)==4
func={};pkg={};links={}
def register(name,pins,kind,link):
 func[name]=dict(enumerate(pins.split(),1));pkg[name]=kind;links[name]=link
for t,s in slots.items():
 a=s['PCB']+':'
 register(a+s['charger'],'IN ISET TS GND STAT PG VSET OUT EP_GND','DSG','CC_'+t)
 register(a+s['protector'],'NC COUT DOUT VSS BAT V_MINUS','DSE','OVP_'+t)
 register(a+s['fets'],'S1 G1 D2 S2 G2 D1','CSD','PATH_'+t)
register('PCB1:U19','OUT1 IN1- IN1+ V- IN2+ IN2- OUT2 V+ EP_GND','DSG','SHED_SENSE')
pkg['PCB1:U1']='S3'
func['PCB1:U1']={8:'GPIO3_STRAP',28:'SPICS1_PSRAM',41:'GPIO36',42:'GPIO37',51:'GPIO45_STRAP',52:'GPIO46_STRAP',57:'EP_GND'}
seen=Counter()
def symbol(s):
 m=re.match(r'\(symbol "(?:HALO_IC01:)?IC01R1C_(PCB\d)_(\w+)"',s)
 if not m:return s
 name=':'.join(m.groups())
 if name not in func:return s
 def pin(q):
  a=parse(q);n=int(v(a,'number'))
  if n not in func[name]:return q
  seen[name]+=1
  q=re.sub(r'\(name "[^"]+"','(name "'+func[name][n]+'"',q)
  # Enhance ERC coverage on driven pins. Preserve explicit NC topology and never synthesize power flags.
  if a[1]!='passive':return q
  typ={'IN':'power_in','ISET':'input','TS':'input','VSET':'input','OUT':'power_out','GND':'power_in','EP_GND':'power_in','BAT':'power_in','VSS':'power_in','V_MINUS':'input','COUT':'output','DOUT':'output','OUT1':'open_collector','IN1-':'input','IN1+':'input','IN2-':'input','IN2+':'input','V+':'power_in','V-':'power_in','G1':'input','G2':'input'}.get(func[name][n],'passive')
  return q.replace('(pin passive ','(pin '+typ+' ',1)
 return blocks(s,'pin',pin,3)
def instance(s,i):
 f=parse(s);p=props(f);k='PCB%d:'%i+p['Reference']
 if k not in holds and k not in pkg:return s
 x,y=pos(f,'at')[:2]
 values={'DG_UID':k,'DG_Status':'IDENTITY_HOLD' if k in holds else 'RESEARCH_ONLY'}
 if k in holds:values.update(MPN=U,DG_Disputed_MPN=holds[k]['mpn'])
 if k in links:values['DG_ModelPort']=links[k]
 if k=='PCB1:U1':values['DG_Status']='PAD28_PSRAM_NO_CAMERA_ALLOCATION'
 fields=''.join(f'\n    (property "{n}" "{u}" (at {x} {y} 0) (effects (font (size 1 1)) hide))' for n,u in values.items())
 return s.replace('\n    (pin ',fields+'\n    (pin ',1)
def sch(s,i):
 s=blocks(s,'symbol',symbol,3)
 s=blocks(s,'symbol',lambda q:instance(q,i))
 s=re.sub(r'\(rev "[^"]*"\)','(rev "'+version+'")',s,1)
 s=re.sub(r'\(comment 1 "[^"]*"\)','(comment 1 "OD367 partial candidate. Unproven identities on HOLD. Original labels retained.")',s,1)
 s=re.sub(r'\(title "([^"]*)"\)',lambda m:'(title "DG01 PCB'+str(i)+' NOT FOR FAB")',s,1)
 s=re.sub(r'\(date "[\d-]+"\)','(date "2026-12-14")',s,1)
 return s
def land(s,kind,key,lib):
 # Shapes applied to both parent library and each corresponding board instance.
 if kind=='DSE':return s
 fp=parse(s);a=0 if lib else (pos(fp,'at')+[0])[2]
 assert v(fp,'layer')=='F.Cu'
 paste=[]
 def pad(q):
  p=parse(q);n=int(p[1]);x,y=pos(p,'at')[:2]
  if kind=='S3':
   if n!=57:return q
   assert pos(p,'size')==[3.4]*2 and (lib or one(p,'net')[1]=='GND')
   w=h=5.7;shape='rect'
   paste.extend((u/10,vv/10,1.1,1.1,'rect') for u in (-21,-7,7,21) for vv in (-21,-7,7,21))
  elif kind=='CSD':
   shape='rect'
   if x:
    x=math.copysign(.975,x);w,h=.45,.30
   else:
    y=math.copysign(.488,y);w,h=.9,.625
    assert (n==3 and y>0) or (n==6 and y<0)
    paste.append((0,y,.85,.59,'rect'))
  else:
   assert kind=='DSG'
   shape='roundrect'
   if n!=9:w,h=.5,.25
   else:
    w,h=.9,1.6
    assert lib or one(p,'net')[1]=='GND'
    paste.extend([(0,y0,.9,.7,'roundrect') for y0 in [-.45,.45]])
  q=q.replace('smd '+p[3],'smd '+shape,1)
  q=re.sub(r'\(at [^)]+\)',f'(at {x:g} {y:g} {a:g})',q,1)
  q=re.sub(r'\(size [^)]+\)',f'(size {w:g} {h:g})',q,1)
  q=re.sub(r'\(roundrect_rratio [^)]+\)','',q)
  if shape=='roundrect':q=q[:-1]+f' (roundrect_rratio {.05/min(w,h):.9f}))'
  if (kind=='S3' or (kind=='DSG' and n==9) or (kind=='CSD' and x==0)):q=q.replace(' "F.Paste"','')
  return q
 s=blocks(s,'pad',pad)
 if kind=='CSD':
  def court(q):
   if v(parse(q),'layer')=='F.CrtYd':return re.sub(r'(?<=\b)1\.12(?:0+)?(?= )','1.23',q)
   return q
  s=blocks(s,'fp_rect',court)
 extra=''
 for j,(x,y,w,h,t) in enumerate(paste):
  uq='' if lib else ' (uuid "'+uid(key+'/paste/'+str(j))+'")'
  rr=' (roundrect_rratio 0.071428571)' if t=='roundrect' else ''
  extra+=f'\n  (pad "" smd {t} (at {x:g} {y:g} {a:g}) (size {w:g} {h:g}) (layers "F.Paste"){rr}{uq})'
 return s.rstrip()[:-1]+extra+'\n)'
changes={};moves=[];paths=[];floors={}
def clearance(f,g):
 def stroke(x):
  q=next(y for y in many(x,'fp_rect') if v(y,'layer').endswith('CrtYd'))
  return float(v(many(q,'stroke')[0],'width'))
 return (stroke(f)+stroke(g))/2
def floorlist(e):
 f=mapf(e);rs={k:rect(x) for k,x in f.items() if rect(x)}
 pairs=[];count=0
 for k,l in itertools.combinations(sorted(rs),2):
  if v(f[k],'layer')!=v(f[l],'layer'):continue
  count+=1
  d=gap(rs[k],rs[l])
  if d<.25:
   g=round(d-clearance(f[k],f[l]),6)
   if g<.05:pairs.append([g,k,l,d])
 return dict(screened=count,violations=sorted(pairs))
def pcb(s,i):
 prefix='PCB%d:'%i
 def edit(q):
  f=parse(q);r=props(f)['Reference'];k=prefix+r
  if k in holds:
   val=holds[k]['mpn'];assert props(f)['MPN']==val
   q=q.replace('(property "MPN" "'+val+'"','(property "MPN" "UNKNOWN"')
   assert props(parse(q))['MPN']==U
  if k in pkg:q=land(q,pkg[k],k,False)
  return q
 base=parse(s);s=blocks(s,'footprint',edit)
 e=parse(s);f=mapf(e);nets={n[1]:n[2] for n in many(e,'net')};segments=many(e,'segment')
 floors[i]={'before':floorlist(base)}
 # Only local R/Cs not carrying existing traces or frozen functions can move.
 boxes={k:rect(x) for k,x in f.items() if rect(x)}
 steps={}
 def free(r):
  y=f[r];a,b,c,d=boxes[r]
  if not re.match('[CR](_|[0-9])',r) or re.search('RF|_X[12]|XTAL',r) or prefix+r in holds or v(y,'locked')=='yes':return False
  if not ('PASSIVE' in y[1] or 'MLCC' in y[1]):return False
  if a<.34 or b<.34:return False
  return all(v(t,'layer')!=v(y,'layer') or gap(boxes[r],tuple(min(u) for u in zip(pos(t,'start'),pos(t,'end')))+tuple(max(u) for u in zip(pos(t,'start'),pos(t,'end'))))>.34 for t in segments)
 def scan(r,dx,dy,angle=None):
  if r in steps or not free(r):return False
  a,b,c,d=boxes[r];box=(a+dx,b+dy,c+dx,d+dy)
  if min(box[:2])<.29 or box[2]>[0,42,30][i]-.29 or box[3]>[0,7.8,7.4][i]-.29:return False
  for t,y in boxes.items():
   if r!=t and v(f[r],'layer')==v(f[t],'layer'):
    g=gap(box,y)
    if g<.2 and g-clearance(f[r],f[t])<.051:return False
  steps[r]=(dx,dy,angle);boxes[r]=box;return True
 if i==2:
  assert scan('R_ADCLB2',-.10,0) and scan('C_ADCLB',0,0,180)
 if i==1:
  for r in ('C_SKINR','C_SKINL'):scan(r,-.04,0,180)
 for d,a,b,_ in floorlist(e)['violations']:
  if gap(boxes[a],boxes[b])-clearance(f[a],f[b])>=.05:continue
  if not any(scan(r,x*t/100,y*t/100) for t in range(1,11) for r in [a,b] for x,y in [(1,0),(-1,0),(0,1),(0,-1)]):continue
 def move(q):
  a=parse(q);r=props(a)['Reference']
  if r not in steps:return q
  dx,dy,angle=steps[r];x,y,rot=(pos(a,'at')+[0])[:3]
  if angle:
   assert rot==0
   q=blocks(q,'pad',lambda u:re.sub(r'\(at ([^()]+)\)',lambda m:'(at '+' '.join(m[1].split()[:2])+' 180)',u,1))
  q=re.sub(r'\(at [^)]+\)',f'(at {x+dx:.6f} {y+dy:.6f} {angle or rot:g})',q,1)
  moves.append([prefix+r,[x,y,rot],pos(parse(q),'at')])
  return q
 s=blocks(s,'footprint',move)
 e=parse(s);f=mapf(e);floors[i]['after']=floorlist(e)
 def padref(r,n):
  x=f[r];p=next(t for t in many(x,'pad') if t[1]==n)
  return world(x,pos(p,'at')),v(p,'net'),v(x,'layer')
 def join(r,n,t,m,via):
  nonlocal s
  a,net,l=padref(r,n);b,k,ll=padref(t,m)
  assert net==k and l==ll and nets[k].startswith('ADC_')
  pts=[a]+via+[b]
  for j,(p,q) in enumerate(zip(pts,pts[1:])):
   dx,dy=map(abs,(q[0]-p[0],q[1]-p[1]));assert dx+dy>0 and (min(dx,dy)<.00001 or abs(dx-dy)<.00001)
   ident=uid(prefix+r+t+str(j))
   s=s.rstrip()[:-1]+f'\n(segment (start {p[0]} {p[1]}) (end {q[0]} {q[1]}) (width 0.12) (layer "{l}") (net {net}) (uuid "{ident}"))\n)\n'
  paths.append(dict(PCB=i,net=nets[k],layer=l,width=.12,endpoints=[r+'.'+n,t+'.'+m],xy=pts,length_mm=sum(math.dist(p,q) for p,q in zip(pts,pts[1:]))))
 if i==2:
  join('C_ADCLB','1','R_ADCLB2','1',[])
  join('R_ADCLB1','2','C_ADCLB','1',[[10.8,3.365],[10.8,4.28],[10.6,4.48],[10.6,6.495],[10.855,6.75]])
 if i==1:join('R_ADCRR1','2','R_ADCRR2','1',[[37.03,1.545],[37.03,.825]])
 if i==1:
  print('ADC',[(r,padref(r,n)) for r,n in [('U1','10'),('U1','11'),('C_SKINR','1'),('C_SKINL','1'),('R_ADCRR1','2'),('R_ADCRR2','1')]])
 return s
for kind,pat in [('DSG','WSON8_BQ*'),('DSG','WSON8_TLV*'),('CSD','WSON6_CSD*'),('S3','QFN56*')]:
 p=next((D/'ecad').rglob(pat+'.kicad_mod'));changes[p]=land(read0(p),kind,pat,True)
p=D/'ecad/symbols/HALO_IC01.kicad_sym'
changes[p]=blocks(read0(p),'symbol',symbol)
for i in (1,2,3):
 p=board(i,'kicad_sch');changes[p]=sch(read0(p),i)
 p=board(i);changes[p]=pcb(read0(p),i)
assert seen=={k:2*len(x) for k,x in func.items()},seen
for p,s in changes.items():parse(s)
print('pins',sum(seen.values())//2,'moves',moves,'routes',paths)
for i,q in floors.items():print(i,len(q['before']['violations']),len(q['after']['violations']),q['after']['violations'])
delta=dict(version=version,identity_hold=holds,functions=func,model_ports=links,grid_mm=.01,placement=moves,tracks=paths,courtyard=floors)
if '--apply' in sys.argv:
 for p,s in changes.items():
  assert sha(p.read_bytes())==src[rel(p)]['sha256']
 for p,s in changes.items():out(rel(p),s)
 dump('ECAD_DELTA.json',delta)
else:dump('delivery/plan.json',delta)
