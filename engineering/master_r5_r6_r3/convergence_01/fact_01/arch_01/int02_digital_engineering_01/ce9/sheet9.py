"""Point-to-point protection and sense loops. Only symbols, SCH conductors and derived NET can be adopted."""
from base9 import *
libfile=D/'ecad/symbols/HALO_IC01.kicad_sym'
def token(s,k):return extract(s,s.index(k))
def edit(t,ports,mode):
 # ports in local drawing grid (2.54 mm); fixed pin order, fixed name/number/type
 g=2.54
 H=max(abs(u[1]) for u in ports)+1
 for pa in blocks(t,'pin'):
  p=parse(pa);idx=int(v(p,'number'));x,y=ports[idx-1]
  a=replaceone(pa,token(pa,'(at '),f'(at {x*g:.2f} {-y*g:.2f} {0 if x<0 else 180})')
  if mode in ('R','C'):a=replaceone(a,token(a,'(name '),'(name "~" (effects (font (size 1.016 1.016))))')
  t=replaceone(t,pa,a)
 rect=token(t,'(rectangle ')
 def stroke(a):return '(polyline (pts '+' '.join(f'(xy {x} {y})'for x,y in a)+')(stroke(width .30)(type default))(fill(type none)))'
 if mode=='C':
  f=' '.join(stroke(a)for a in [[(-7.62,10.16),(0,10.16),(0,.8)], [(-7.62,-10.16),(0,-10.16),(0,-.8)],[(-3,.8),(3,.8)],[(-3,-.8),(3,-.8)]])
 elif mode=='R':f=stroke([(-7.62,0),(-3,0),(-3,1.27),(3,1.27),(3,0),(7.62,0)])+stroke([(-3,0),(-3,-1.27),(3,-1.27),(3,0)])
 else:
  w=(abs(ports[0][0])-1)*g
  f=f'(rectangle (start {-w} {H*g:.2f})(end {w} {-H*g:.2f})(stroke(width .30)(type default))(fill(type background)))'
  if mode=='Q':
   # Show both internal source-to-drain body diode directions without adding external nets.
   for yy in [-7.62,7.62]:
    f+=stroke([(-10.75,yy),(-1.25,yy),(-1.25,yy+1.4),(1.25,yy),(-1.25,yy-1.4),(-1.25,yy)])+stroke([(1.25,yy-1.5),(1.25,yy+1.5)])+stroke([(1.25,yy),(10.75,yy)])
 t=replaceone(t,rect,f)
 for name,m in [('Reference',1),('Value',-1)]:
  oldp=token(t,'(property "'+name+'"')
  new=replaceone(oldp,token(oldp,'(at '),f'(at 0 {m*(H+1)*g:.2f} 0)')
  t=replaceone(t,oldp,new)
 return t
def drawing(i,rawlib):
 s=pre(board(i,'kicad_sch'));a=parse(s);mm={props(u)['Reference']:u for u in many(a,'symbol')}
 lk={e[1]:e for e in one(a,'lib_symbols')[1:]};nn=net(load(board(i,'net')))
 w={tuple(map(float,many(many(parse(t),'pts')[0],'xy')[0][1:])):t for t in blocks(s,'wire')}
 l={coords(parse(t)):t for t in blocks(s,'global_label')};nc={coords(parse(t)):t for t in blocks(s,'no_connect')}
 d=2.54;start=[0,520,404,112][i];add=[];links=[];tips={};objects=[]
 def label(x,y,t,h=1.8):
  add.append(f'(text "{t}" (exclude_from_sim no)(at {x*d:.2f} {y*d:.2f} 0)(effects(font(size {h} {h})(thickness .25))(justify left bottom))(uuid "{uid9((i,x,y,t))}"))')
 def move(r,x,y,ports,kind='U'):
  nonlocal rawlib,s
  q=mm[r];q0=coords(q);key=v(q,'lib_id');e=lk[key]
  assert len(ports)==len(pinsym(e))
  z=token(s,'(symbol (lib_id "'+key+'"')
  h=max(abs(a[1]) for a in ports)+2
  def adj(m):return f'(at {x*d:.2f} {(y+(0 if abs(float(m[2])-q0[1])<.01 else -h if float(m[2])<q0[1] else h))*d:.2f} {m[3]})'
  z1=re.sub(r'\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)',adj,z)
  s=replaceone(s,z,z1)
  orig=token(s,'(symbol "'+key+'"');new=edit(orig,ports,kind)
  s=replaceone(s,orig,new)
  origlib=token(rawlib,'(symbol "'+key.split(':')[1]+'"');newlib=edit(origlib,ports,kind)
  rawlib=replaceone(rawlib,origlib,newlib)
  objects.append(dict(board=i,ref=r,uuid=v(q,'uuid'),symbol_before=sha(orig.encode()),symbol_after=sha(new.encode()),instance_before=sha(z.encode()),instance_after=sha(z1.encode()),pins=pinsym(e),x=x*d,y=y*d))
  for u in many(e,'symbol'):
   for p in many(u,'pin'):
    k=v(p,'number');dx,dy=ports[int(k)-1];xx,yy=round((x+dx)*d,2),round((y+dy)*d,2)
    x0,y0=coords(p);old0=(round(q0[0]+x0,4),round(q0[1]-y0,4))
    if old0 in nc:
     t=nc[old0];s=replaceone(s,t,replaceone(t,token(t,'(at '),f'(at {xx} {yy})'));continue
    t=w[old0];r1=tuple(map(float,many(many(parse(t),'pts')[0],'xy')[1][1:]));b=l[r1]
    assert parse(b)[1]==nn[r,k]
    tx=round(xx+(-2 if dx<0 else 2)*d,2);tips[r,k]=tx,yy
    s=replaceone(s,t,replaceone(t,token(t,'(pts '),f'(pts (xy {xx} {yy})(xy {tx} {yy}))'))
    b1=replaceone(b,token(b,'(at '),f'(at {tx} {yy} {180 if dx<0 else 0})')
    b1=re.sub(r'\(justify (left|right)\)','(justify '+('right'if dx<0 else 'left')+')',b1)
    s=replaceone(s,b,b1)
 def join(r,k,r2,k2):
  a0=r,str(k);b0=r2,str(k2);x,y=tips[a0];x1,y1=tips[b0]
  assert nn[a0]==nn[b0] and ((x==x1)^(y==y1)),(a0,b0,nn[a0],nn[b0],x,y,x1,y1)
  uid=uid9((i,a0,b0))
  add.append(f'(wire(pts(xy {x} {y})(xy {x1} {y1}))(stroke(width 0)(type default))(uuid "{uid}"))')
  links.append(dict(board=i,wire=uid,net=nn[a0],start=r+'.'+str(k),end=r2+'.'+str(k2),xy=[[x,y],[x1,y1]]))
 label(14,start-5,'JOINT 09   /   CELL-SIDE CURRENT AND RETURN PATHS     |    FULL-BAND PEAK AT THE CELL, BEFORE ANY BRANCH    /    NO HARDWARE',2.4)
 if i!=3:
  for j,h in enumerate(['RB','RR'] if i==1 else ['LB','LR']):
   idx=(i-1)*2+j;u=['U9','U10','U24','U25'][idx];q=['Q1','Q2','Q5','Q6'][idx];sr='R_S'+str(idx+1)
   cp='C_BP_'+h;bp='R_BP_'+h;vm='R_VM_'+h
   ds='D_SUP_'+h;cmp=['U15','U18','U31','U34'][idx];cc='C_CMP_'+h;cur=['U13','U16','U29','U32'][idx]
   y=start+25+54*j
   label(14,y-15,h+'   /   1   SEPARATE PACK RETURN    |    G1 CHARGE   G2 DISCHARGE    |    COMMON DRAIN')
   move(q,35,y,[(-7,-3),(7,-5),(7,3),(-7,3),(7,5),(7,-3)],'Q')
   move(u,87,y,[(-7,0),(-7,-5),(-7,5),(7,4),(7,-4),(7,10)])
   move(cp,135,y,[(-4,-4),(-4,4)],'C')
   move(bp,135,y-17,[(4,0),(-4,0)],'R')
   move(vm,135,y+10,[(-4,0),(4,0)],'R')
   join(q,2,u,2);join(q,5,u,3);join(q,3,q,6);join(u,5,cp,1);join(cp,1,bp,2);join(u,4,cp,2);join(u,6,vm,1)
   label(176,y-10,'2   MEASURED PATH    |    UNRESOLVED SHUNT   /   PRE-SHUNT BRANCHES EXCLUDED')
   move(sr,202,y,[(-4,0),(4,0)],'R')
   move(cur,202,y+19,[(-4,0),(-4,4),(4,4),(-4,-4),(4,-4),(4,0)])
   join(sr,1,cur,4);join(sr,2,cur,5)
   label(295,y-11,'3   COMPARATOR KEEP-ALIVE    |    A1 DRAIN    A2 SHARED RAW    /    NO REVERSE ASSURANCE')
   move(ds,390,y-15,[(-6,-3),(-6,3),(6,-4)])
   move(cmp,355,y,[(-6,0),(6,4),(-6,-4),(-6,4),(6,-4)])
   move(cc,404,y,[(-4,-4),(-4,4)],'C')
   join(ds,3,cc,1);join(cc,1,cmp,5);join(cc,2,cmp,2)
   label(301,y+16,'Loss of a local cell does not discharge VCC_CMP if the opposite input remains high.')
 if i in (2,3):
  y=start+(126 if i==2 else 15);s0='L' if i==2 else 'R';u='U28' if i==2 else 'U37';r='J_POGO_'+s0
  label(14,y-11,s0+'   /    ACCESSORY SUPPLY     |    VBUS FEED   /   VOUT WITH QOD    |   CELL_N IS NOT ACCESSORY GND')
  move(u,46,y,[(-6,-5),(-6,5),(-6,0),(6,5),(6,0),(6,-5)])
  move(r,106,y,[(-7,-5),(-7,0),(-7,5),(-7,10),(7,-5),(7,0),(7,5),(7,10)])
  join(u,5,u,6);join(u,6,r,1)
  label(171,y,'Wet feedback can hold the accessory switch on. Do not infer a safe default from the net name.')
 s=replaceone(s,token(s,'(paper '),f'(paper "User" 1240 {int((start+{1:113,2:151,3:36}[i])*d)})')
 s=s.replace('JOINT08 PCB','JOINT09 PCB').replace('OD367-J08-r1','OD367-J09-r1').replace('2026-12-16','2026-12-17')
 s=replaceone(s,'(sheet_instances','\n  '.join(add)+'\n  (sheet_instances')
 a1=parse(s)
 for k in ['symbol','wire','global_label','no_connect']:
  uu=lambda g:{v(t,'uuid') for t in many(g,k)}
  assert uu(a)<=uu(a1)
 return s,rawlib,objects,links


def prepare(name):
 scope9();t=sibling(name);lib=pre(libfile);ob=[];edges=[]
 for i in range(1,4):
  s,lib,a,b=drawing(i,lib);writecopy(t,board(i,'kicad_sch'),s);ob+=a;edges+=b
 writecopy(t,libfile,lib);tab('loops.csv',edges);tab('symbols.csv',ob)
 print(t,len(ob),len(edges))
if __name__=='__main__':prepare(sys.argv[1])
