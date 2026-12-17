"""Final identification delta. Keep every copper, mask, pad, field on board and mechanical datum invariant."""
from ktools import *
from geo import *
guard()
old=obj('ECAD_DELTA.json')['identity_hold']
generic={x['pkg'].split(':')[1]for x in old.values()};assert len(generic)==5
notes={
'WSON6_CSD85301Q2_IPC':'TI CSD85301Q2 DQK0006B 4221525/A. Body X and Y 1.9 to 2.1 mm, max Z 0.8 mm. Pads 1 S1, 2 G1, 3 D2, 4 S2, 5 G2, 6 D1. Drain copper and thermal signoff pending.',
'WSON6_BQ2970X_DSE_IPC':'DSE 6. Footprint does not identify a protection threshold. U10 and U25 on hold.',
'PASSIVE_0402_1005M_IPC':'1005 metric shared land. Select no part from this footprint. Confirm the device, tolerance and height by UID.',
'DF40C_10P_0P4V_HIROSE_IPC':'DF40C 10 position study only. Plug and receptacle are not interchangeable. J_TAIL_3 on hold.',
'SC70_5_MCP6566_IPC':'SC70-5 land study. Pinout and function must be verified against exact SKU, not assigned by library nickname.',
'SOT563_NST3946DXV6_IPC':'SOT563 land study. Check both transistor pin maps and package drawing by UID.',
'QFN56_ESP32S3_EPAD_IPC':'ESP32-S3FH4R2 EP 5.7 mm provisional. Perimeter land and thermal escape on hold. Do not fabricate.',
'WSON8_BQ25170DSGR_IPC':'BQ25170 DSG0008A 4218900/E land and split stencil study. Ground EP vias and thermal qualification blocked.',
'WSON8_TLV9022DSGR_IPC':'TLV9022 DSG0008A 4218900/E land and split stencil study. Check low-overdrive delay, EP connection and thermal path.'}
changes={};tracked={};affected={};outmap={}
def revise(s,lib=False):
 x=parse(s);k=x[1].split(':')[-1]
 if k not in notes:return s
 t=re.sub(r'\(descr "[^"]*"\)','(descr "'+notes[k]+'")',s,1)
 if lib and k in generic:
  t=re.sub(r'\(property "MPN" "[^"]*"','(property "MPN" "UNKNOWN"',t,1)
  t=re.sub(r'\(property "Value" "[^"]*"','(property "Value" "PACKAGE_ONLY"',t,1)
  assert props(parse(t))['MPN']==U
 a=parse(t);assert v(a,'descr')==notes[k]
 if lib:tracked[k]=dict(old_description=v(x,'descr'),new_description=notes[k],old_MPN=props(x).get('MPN',U),new_MPN=props(a).get('MPN',U))
 else:
  assert props(x)==props(a)
  affected[f'PCB{i}:'+props(x)['Reference']]=k
 assert [z for z in x if type(z)!=list or z[0]not in ('descr','property')]==[z for z in a if type(z)!=list or z[0]not in ('descr','property')]
 return t
for k in notes:
 p=next((D/'ecad').rglob(k+'.kicad_mod'));changes[p]=revise(p.read_text(),True)
for p in [prj/'sym-lib-table',prj/'fp-lib-table']:
 changes[p]=re.sub(r'\(descr "[^"]*"\)','(descr "DG01 partial study. Check UID and drawings. NOT FOR FAB.")',p.read_text())
for i in [1,2,3]:
 p=board(i);s=p.read_text();assert '(title_block' not in s
 t=blocks(s,'footprint',revise)
 t=t.replace('(paper "A4")',f'(paper "A4")\n\t(title_block (title "ZYD HALO PCB{i} partial candidate") (rev "{version}") (company "NOT FROZEN / NOT FOR FAB") (comment 1 "No production routing or fabrication authority"))',1)
 a,b=parse(s),parse(t)
 assert len(many(b,'title_block'))==1
 assert [q for q in a if not(type(q)==list and q[0]=='footprint')]==[q for q in b if not(type(q)==list and q[0]in ('footprint','title_block'))]
 assert set(mapf(a))==set(mapf(b)) and len(many(a,'footprint'))==len(many(b,'footprint'))
 changes[p]=t
assert set(old)<=set(affected)
for p,t in changes.items():outmap[rel(p)]=dict(before=sha(p.read_bytes()),after=sha(t.encode()))
dump('PACKAGE_IDENTITY.json',dict(source='TI SLPS521A p9 Fig 7.1 DQK0006B Max height 0.8. FACT geometry already used 2.1 x 2.1 x 0.8 limits. Technology and merchant identifiers must not inherit from shared land templates.',version=version,notes=tracked,UID=affected,files=outmap,prior_readback=sha((D/'checks/pcbnew.json').read_bytes())))
for p,t in changes.items():out(rel(p),t)
print('descriptions',len(affected),'shared no order defaults',len(generic))
for i in [1,2,3]:
 name=f'persist{i}_drc';n='checks/'+name+'.json'
 run(name,ki('pcb','drc','--format','json','--severity-all','--schematic-parity','--all-track-errors','--exit-code-violations','-o',n,rel(board(i))),ok=(0,5))
 a=obj(n);old=obj('checks/'+('orient' if i<3 else 'post')+str(i)+'_drc.json')
 def ids(q):return Counter((t['type'],t['severity'],tuple(sorted(k['uuid'] for k in t['items'])))for t in q['violations'])
 assert ids(a)==ids(old) and len(a['unconnected_items'])==len(old['unconnected_items']) and not a['schematic_parity']
 print('same errors and warnings',i,Counter(q['type']for q in a['violations']))
