"""Main candidate. Rebuild high-risk electrical chains as real wires, with no new device or net.
Keep all UUIDs including the old end labels. Passive terminal graphics mirror about the center only in the schematic.
"""
from base8 import *
libfile=D/'ecad/symbols/HALO_IC01.kicad_sym'
def inner(s,k):return extract(s,s.index(k))
def passive(s,kind,rev):
 old0=inner(s,'(rectangle ')
 lines={'C':[[(-7.62,0),(-.7,0)],[(.7,0),(7.62,0)],[(-.7,-2),(-.7,2)],[(.7,-2),(.7,2)]],
 'R':[[(-7.62,0),(-3.81,0),(-3.81,1.27),(3.81,1.27),(3.81,0),(7.62,0)],[(-3.81,0),(-3.81,-1.27),(3.81,-1.27),(3.81,0)]],
 'L':[[(-7.62,0)]+[(round(-5.08+i*.15875,6),round(1.35*abs(math.sin(i*math.pi/16)),6))for i in range(65)]+[(7.62,0)]]}
 gfx='\n        '.join('(polyline (pts '+' '.join(f'(xy {x} {y})'for x,y in l)+') (stroke (width 0.33) (type default)) (fill (type none)))'for l in lines[kind])
 s=replaceone(s,old0,gfx)
 for block in blocks(s,'pin'):
  assert block.startswith('(pin passive line')
  a=block
  if rev:
   x,y,ang=pos(parse(a),'at');a=replaceone(a,inner(a,'(at '),f'(at {-x} 0 {int(180-ang)})')
  a=replaceone(a,inner(a,'(name '),'(name "~" (effects (font (size 1.016 1.016))))')
  s=replaceone(s,block,a)
 return s
def power(i,y):
 gs=[]
 def group(x,r,left,right,title):
  # (R,C,L ref, U pin, passive pin) left to right
  gs.append((x,y,r,left,right,title))
 if i<=2:
  for j,h in enumerate(('RB','RR')if i==1 else ('LB','LR')):
   u=('U7','U8','U22','U23')[2*i-2+j]
   group(142.24+269.24*j,u,('R_ISET_'+h,'2','1'),('R_VSET_'+h,'7','1'),h+'   /   ISET AND VSET     |     CHARGE CURRENT EXCEEDS TB6 LIMIT')
  group(650.24,'U6'if i==1 else'U21',None,('C_FG_VDD_'+('R'if i==1 else'L'),'B3','1'),'GAUGE   /   INTERNAL REGULATOR ONLY     |     BAT AND SRX DISTINCT')
 if i==1:
  group(914.4,'U4',('L1','2','1'),('R_FB_3V3_1','5','2'),'BUCK   /   L1 AND FEEDBACK     |     22uF LOCAL RETURN UNRESOLVED')
  group(1130.3,'U5',None,None,'1V8   /   EN = IN     |     LOCAL CAPS MISSING')
 if i>=2:
  s='L'if i==2 else'R'
  group(932.18 if i==2 else 477.52,'U27'if i==2 else'U36',('R_WET_SNS_'+s,'3','2'),('R_VTH_'+s+'2','4','1'),'WET COMPARATOR   /   NO SOFTWARE OVERRIDE     |     SHUTDOWN HOLD')
 if i==3:group(144.78,'U35',('R_TUSB_VBUS','4','2'),('C_U35_VDD','12','1'),'TYPE-C   /   SENSE AND SUPPLY     |     REVERSE POWER TO BE VERIFIED')
 return gs
def build(i,rawlib):
 s=pre(board(i,'kicad_sch'));parent=parse(s);mm={props(a)['Reference']:a for a in many(parent,'symbol')}
 lk={a[1]:a for a in many(many(parent,'lib_symbols')[0],'symbol')}
 wires={tuple(map(float,many(many(parse(a),'pts')[0],'xy')[0][1:])):a for a in blocks(s,'wire')}
 labs={coords(parse(a)):a for a in blocks(s,'global_label')}
 nc={coords(parse(a)):a for a in blocks(s,'no_connect')}
 assert len(wires)==len(labs)==len(many(parent,'wire'))
 source=net(load(board(i,'net')));delta=[];ann=[];log=[];moves={}
 def putxy(r,x,y,mirror=False):
  assert r not in moves;moves[r]=x,y,mirror
 def pin(r,p):
  q=mm[r];return next(t for z in many(lk[v(q,'lib_id')],'symbol')for t in many(z,'pin') if v(t,'number')==p)
 def rnd(x):return round(x,5)
 def point(r,p,after):
  x,y,mirror=moves[r]if after else (*coords(mm[r]),False)
  dx,dy=coords(pin(r,p))
  return rnd(x+(-dx if mirror else dx)),rnd(y-dy)
 def text8(x,y,title):
  ann.append(f'(text "{title}" (exclude_from_sim no) (at {rnd(x)} {rnd(y)} 0) (effects (font (size 1.85 1.85) (thickness .27)) (justify left bottom)) (uuid "{uid8((i,title))}"))')
 links=[]
 y={1:1254.76,2:949.96,3:185.42}[i]
 for x,_,r,left,right,title in power(i,y):
  putxy(r,x,y);text8(x-94,y-18,title)
  for a,direction in [(left,-1),(right,1)]:
   if a is None:continue
   rr,k,p=a;xx,yy=point(r,k,True);assert (xx-x)*direction>0
   putxy(rr,rnd(x+direction*63.5),yy,(p=='1')==(direction==-1))
   links.append((r,k,rr,p))
  if r=='U5':links.append((r,'3',r,'4'))
  if r=='U4':
   putxy('R_FB_3V3_2',rnd(x+63.5),rnd(y+17.78))
   links.append(('R_FB_3V3_1','2','R_FB_3V3_2','1'))
 text8(46,y-28,'JOINT 08   /   POWER REVIEW     |     DIRECT CONNECTIONS REBUILT FROM ELECTRICAL ENDPOINTS     |     NOT FOR FAB')
 stubs={}
 for r,(x,y1,rev)in moves.items():
  q=mm[r];px,py=coords(q);key=v(q,'lib_id');name=key.split(':')[1]
  prev=inner(s,'(symbol (lib_id "'+key+'"')
  def adj(m):return f'(at {rnd(float(m[1])+x-px)} {rnd(float(m[2])+y1-py)} {m[3]})'
  nxt=re.sub(r'\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)',adj,prev)
  s=replaceone(s,prev,nxt)
  if r[0]in 'LRC':
   for islib,pre0,tag in [(False,s,key),(True,rawlib,name)]:
    orig=inner(pre0,'(symbol "'+tag+'"')
    post=passive(orig,r[0],rev)
    if islib:rawlib=replaceone(rawlib,orig,post)
    else:s=replaceone(s,orig,post)
  for z in many(lk[key],'symbol'):
   for pa in many(z,'pin'):
    p=v(pa,'number');a,b=point(r,p,False);e,f=point(r,p,True)
    if (a,b)in nc:
     o=nc[a,b];s=replaceone(s,o,replaceone(o,inner(o,'(at '),f'(at {e} {f})'));continue
    orig=wires[a,b];l=tuple(map(float,many(many(parse(orig),'pts')[0],'xy')[1][1:]))
    lab=labs[l];n=source[r,p];assert parse(lab)[1]==n
    d=-1 if e<x else 1
    h=rnd(e+d*5.08);w=replaceone(orig,inner(orig,'(pts '),f'(pts (xy {e} {f}) (xy {h} {f}))')
    la=replaceone(lab,inner(lab,'(at '),f'(at {h} {f} {180 if d<0 else 0})')
    la=re.sub(r'\(justify (left|right)\)','(justify '+('right'if d<0 else'left')+')',la)
    s=replaceone(s,orig,w);s=replaceone(s,lab,la);stubs[r,p]=h,f
 for r,k,rr,p in links:
  a,b=stubs[r,k];x,yy=stubs[rr,p]
  assert (x==a)^(yy==b);assert source[r,k]==source[rr,p]
  ident=uid8((i,r,k,rr,p))
  ann.append(f'(wire (pts (xy {a} {b})(xy {x} {yy}))(stroke(width 0)(type default))(uuid "{ident}"))')
  log.append(dict(board=i,net=source[r,k],start=r+'.'+k,end=rr+'.'+p,xy0=[a,b],xy1=[x,yy],wire_uuid=ident,operation='direct on-sheet conductor, all old labels retained, identical endpoint set'))
 s=s.replace('CR07 PCB','JOINT08 PCB').replace('OD367-CR07-r1','OD367-J08-r1')
 s=replaceone(s,'(sheet_instances','\n  '.join(ann)+'\n  (sheet_instances')
 after=parse(s)
 assert len(many(parent,'wire'))+len(links)==len(many(after,'wire'))
 for tag in ['symbol','global_label','no_connect','wire']:
  uu=lambda a:{v(x,'uuid')for x in many(a,tag)}
  assert uu(parent)<=uu(after)
 return s,rawlib,log
def design():
 scope8();rawlib=pre(libfile);r=sibling('schematic');log=[]
 for i in [1,2,3]:
  val,rawlib,w=build(i,rawlib);log+=w;writecopy(r,board(i,'kicad_sch'),val)
 writecopy(r,libfile,rawlib);tab('chains.csv',log);print(len(log))
def qualify():
 r=temp/'schematic';cc=[]
 for i in (1,2,3):
  runnative('sch',i,r/rel(board(i,'kicad_sch')),False)
  t=netcheck(i,'sch');p=read('check/sch'+str(i)+'erc.json')
  ref=obj('ce7/check/post'+str(i)+'erc.json')
  def ercset(j):
   return {(z['type'],z['severity'],t[tuple(z['items'][0]['description'].split()[j0]for j0 in (1,3))])for z in j['sheets'][0]['violations']}
  assert ercset(p)==ercset(ref)and p['ignored_checks']==ref['ignored_checks']
  cc.append(len(ercset(p)))
 put('schematic_validation.json',dict(erc=cc,netlist='all nodes including NC exact',scope='functional continuity only'))
if __name__=='__main__':design();qualify()

