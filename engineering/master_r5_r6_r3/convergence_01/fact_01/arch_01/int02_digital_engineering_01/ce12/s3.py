"""Alternative S3 synchronous full duplex, retain all external functions. Do not edit either earlier version."""
from j import *
S=I/'s3';M=I/'mobile'
pre=read(M/'Mobile12.kicad_sch');doc=parse(pre)
parts={ref(parse(q)):q for q in blocks(pre,'symbol')}
pins={q[1].split(':')[1]:{v(t,'number'):t for a in many(q,'symbol') for t in many(a,'pin')} for q in many(one(doc,'lib_symbols'),'symbol')}
n=netlist(J/'raw/M12.net');bom={q['ref']:q for q in rows(M/'BOM.csv')}
def xy(q):return tuple(round(float(x),4) for x in q[1:3])
wires={xy(one(parse(z),'pts')[1]):z for z in blocks(pre,'wire')}
labs={xy(one(parse(z),'at')):z for z in blocks(pre,'label')}
ncs={xy(one(parse(z),'at')):z for z in blocks(pre,'no_connect')}
retire={r for r,b in bom.items() if b['block_origin']=='X68'}
assert retire==set('U1148 U1149 U1150 C1151 U1203 R1212 C1203 C1206'.split())
update={'U90.'+x:None for x in ['L1','M2','N1','T2']}
update.update({'U91.17':'BCLK','U91.18':'WS','U91.27':'SDI','U91.38':'SDO'})
update.update({k:'HS33' for k in ['U69.5','U69.14','U69.15','U69.16','R1204.1','C1205.1']})
for k,num in zip([17,18,27,38],[12,13,21,33]):
 assert n['U91',str(k)][2]=='GPIO%d_%d'%(num,k) and 'no_connect' in n['U91',str(k)][1]
intent={'.'.join(k):v0[0][1:] for k,v0 in n.items() if v0[0].startswith('/')}
delta=[];s=pre
for r,t in parts.items():
 a=parse(t);u,w=xy(one(a,'at'))
 for q in many(a,'pin'):
  p=q[1];key=r+'.'+p
  if r not in retire and key not in update:continue
  typ=bom[r]['symbol'];x,y=xy(one(pins[typ][p],'at'));pos=round(u+x,4),round(w-y,4)
  old=intent.get(key);new=update.get(key)
  delta.append(dict(pin=key,uuid=v(q,'uuid'),before=old or 'NC',after=new or ('retire' if r in retire else 'NC')))
  if old:
   t1=wires[pos];q1=labs[xy(one(parse(t1),'pts')[2])];assert parse(q1)[1]==old
   if new:s=s.replace(q1,q1.replace('"'+old+'"','"'+new+'"',1),1)
   else:
    x0='' if r in retire else f'(no_connect (at {pos[0]} {pos[1]})(uuid "{uid("nc"+key)}"))'
    s=s.replace(t1,x0,1).replace(q1,'',1)
  elif pos in ncs:
   s=s.replace(ncs[pos],'' if not new else f'(label "{new}" (at {pos[0]} {pos[1]} {180 if x<0 else 0})(effects(font(size 1 1))(justify {"right" if x<0 else "left"} bottom))(uuid "{uid("s3"+key)}"))',1)
  else:assert not new and (r,p) in n and n[r,p][1]=='no_connect'
  if new:intent[key]=new
  else:intent.pop(key,None)
 if r in retire:s=s.replace(t,'',1);del bom[r]
for q in bom.values():q['connected_pins']=sum(k.startswith(q['ref']+'.') for k in intent)
s=s.replace('Mobile12','S3RX12').replace('X68 Audio Clock study','X68 clock migrated to U91 I2S').replace('06 / S3RX12','06 / S3RX12').replace('(sheet_instances',f'(text "U91 FULL DUPLEX / GPIO12 BCLK - GPIO13 WS - GPIO21 RX - GPIO33 TX (Quad only). X68 discrete chain retired. HS33 required. NOT FOR FAB" (exclude_from_sim no)(at 15 1585 0)(effects(font(size 2 2)))(uuid "{uid("s3title")}"))\n(sheet_instances')
tab(J/'S3_delta.csv',delta);tab(S/'BOM.csv',bom.values())
put(S/'S3RX12.kicad_sch',s)
for x in ['Mobile12.kicad_pro','Mobile12.kicad_sym','sym-lib-table']:put(S/x.replace('Mobile12','S3RX12'),read(M/x).replace('Mobile12','S3RX12'))
a=ktest('S3',S/'S3RX12.kicad_sch')
m={'.'.join(k):v0[0][1:] for k,v0 in netlist(J/'raw/S3.net').items() if v0[0].startswith('/')}
print(len(bom),len(m),Counter(x['type'] for x in a),[t['description'] for t in a if t['type']!='power_pin_not_driven'][:3])
assert m==intent,(list(set(m.items())-set(intent.items()))[:4],list(set(intent.items())-set(m.items()))[:4])
