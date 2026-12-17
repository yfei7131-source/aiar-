"""Documented local repair of the first candidate only. Board-only dependency retest."""
from ktools import *
from geo import *
guard()
d=obj('ECAD_DELTA.json')
p=board(2);s=p.read_text()
tr=d['tracks'][-1];assert tr['net']=='ADC_VBAT_LB'
pts=tr['xy'][:4]+[[10.6,6.22],[10.77,6.39],[11.205,6.39],[11.405,6.59],tr['xy'][-1]]
key='PCB2:R_ADCLB1C_ADCLB'
n=next(q[1] for q in many(parse(s),'net') if q[2]==tr['net'])
was={uid(key+str(j)) for j in range(3,len(tr['xy'])-1)}
s=blocks(s,'segment',lambda q:'' if v(parse(q),'uuid') in was else q)
for j in range(3,len(pts)-1):
 a,b=pts[j:j+2];x,y=map(abs,(a[0]-b[0],a[1]-b[1]));assert min(x,y)==0 or abs(x-y)<.00001
 s=s.rstrip()[:-1]+f'\n(segment (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (width 0.12) (layer "F.Cu") (net {n}) (uuid "{uid(key+str(j))}"))\n)\n'
tr.update(xy=pts,length_mm=sum(math.dist(a,b) for a,b in zip(pts,pts[1:])))
assert len(many(parse(s),'segment'))==len(many(load(p),'segment'))+2
out(rel(p),s)
def marker(q):
 assert '(fp_circle' in q
 return re.sub(r'\(fp_circle\s*\(center -3(?:\.0+)? -3(?:\.0+)?\)\s*\(end -2\.88(?:0+)? -3(?:\.0+)?\)','(fp_circle (center -3.36 -3.24) (end -3.24 -3.24)',q)
def adjust(q):
 r=props(parse(q))['Reference']
 if r=='U1':return marker(q)
 if r=='C_INMB_RR':
  return blocks(q,'property',lambda z:re.sub(r'\(at 0 ', '(at 0.04 ',z,1) if parse(z)[1] in ['Reference','Value'] else z)
 return q
for p in [board(1),next((D/'ecad').rglob('QFN56*.kicad_mod'))]:
 s=p.read_text();t=marker(s) if p.suffix=='.kicad_mod' else blocks(s,'footprint',adjust)
 assert '(center -3.36 -3.24)' in t
 out(rel(p),t)
d['remedy']='post2: ADC_LB first approach crossed opposite pad. Enter from north, leaving original tracks intact. post1: shift pin-one mark out of expanded EP and two annotations away from diode. final1/2 DRC supersedes post1/2 only.'
dump('ECAD_DELTA.json',d)
for i in [1,2]:
 n=f'checks/final{i}_drc.json'
 run('final%d_drc'%i,ki('pcb','drc','--format','json','--severity-all','--schematic-parity','--all-track-errors','--exit-code-violations','-o',n,rel(board(i))),ok=(0,5))
 a=obj(n)
 print(i,Counter((q['type'],q['severity'])for q in a['violations']),len(a['unconnected_items']),len(a['schematic_parity']))
