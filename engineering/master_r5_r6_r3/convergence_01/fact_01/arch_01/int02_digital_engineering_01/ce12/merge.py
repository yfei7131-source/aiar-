"""Group the four native studies. Preserve design IDs; never coalesce nets across boards."""
from eda import *
Q=I/'native/HALO12'
def walk(p):
 scope=None
 for line in read(p).splitlines():
  h,t=line[:-1].split('||',1);a=json.loads(h);v0=json.loads(t) if t else None
  if a['type']=='DOCHEAD':scope=v0['docType']
  yield scope,a,v0
def compact(o):return json.dumps(o,ensure_ascii=False,separators=(',',':'))
def outline(i):
 e=get(J/'parent.json')[str(i)]['edges'];h=7.8 if i==1 else 7.4
 pos=['0','0'];ans=[0,mil(h)]
 while e:
  q,=[t for t in e if one(t,'start')[1:]==pos or t[0]=='gr_arc' and one(t,'end')[1:]==pos];e.remove(q);rev=one(q,'end')[1:]==pos
  if q[0]=='gr_arc':ans.extend(['ARC',90 if rev else -90])
  else:ans.append('L')
  pos=one(q,'start' if rev else 'end')[1:];ans.extend([mil(pos[0]),mil(h-float(pos[1]))])
 assert pos==['0','0'];return ans
def compile_docs(i,src,dst):
 nm='B'+str(i) if i<4 else ('Audio12' if i==4 else 'S3RX')
 sch='J12_'+nm
 m=get(J/f'native{i}.json')
 docs={}
 for p in src.rglob('*'):
  if not p.is_file() or p.suffix=='.eprj3':continue
  q=dst/('pcb/PCB%d.epcb2'%i if p.suffix=='.epcb2' else f'sch/{sch}/'+p.name.replace('Schematic1',sch))
  text=[]
  for domain,h,t in walk(p):
   typ=h['type']
   if t is not None:
    if typ=='ELE_PLACEHOLDER':continue # unused template allocation ranges
    if t.get('groupId')==0:t['groupId']=''
    if typ=='PANELIZE':t.update(markPosition=[],positionHolePosition=[])
    if typ=='ATTR':
     if t.get('specialColor','') is None:t.pop('specialColor',None)
     if domain in ['SYMBOL','SCH_PAGE']:
      if t.get('value') is None:t['value']=''
      if t.get('rotation') is None:t['rotation']=0
      if not t.get('align'):t['align']='LEFT_MIDDLE'
     for k in ['keyVisible','valueVisible']:
      if t.get(k) is None:t[k]=False
     if domain in ['PCB','FOOTPRINT']:
      for k in ['bold','italic','reverse','mirror','keyVisible','valueVisible']:
       t[k]=bool(t.get(k))
      for k in ['expansion','angle','x','y']:
       if t.get(k) is None:t[k]=0
    if typ=='D3_ATTRIBUTE':t.update(boardColor='#0000ff',sprayColor='#ffd700')
    if typ=='PANELIZE':
     for k in ['verticalStamp','horizontalStamp']:t[k]['center_percent']=t[k]['center_percent'] or []
    if typ=='LAYER_PHYS':
     for k in ['material','permittivity','lossTangent']:
      if t.get(k) is None:t[k]='' if k=='material' else 0 # unspecified placeholder, never used as dielectric
    if typ=='PRIMITIVE' and t.get('color') is None:t['color']=''
    if typ=='PAD_NET':
     if t.get('padLen') is None:t['padLen']=0
     if t.get('propagationDelay') is None:t.pop('propagationDelay',None)
    if typ=='OBJ' and str(t.get('content','')).startswith('blob:') and domain=='SYMBOL' and h['id']=='e727':continue # unbound template logo
    if typ=='META' and domain in ['PCB','SCH']:
     t.update(folder='',title=sch if domain=='SCH' else 'PCB'+str(i))
    if typ=='PREFERENCE' and domain=='PCB':t.setdefault('preferenceConfig','')
    if typ=='PRIMITIVE' and domain=='PCB':t.setdefault('display',True)
    if domain=='PCB' and typ=='POLY' and t.get('layerId')==11:t.update(path=outline(i),width=mil(.05))
    if domain=='PCB' and typ=='COMPONENT':
     r=json.loads(t['attrs']['DeviceName'])['name'][4:-3]
     if m[r]['layer']=='B.Cu':t['layerId']=2
     docs[r]=dict(id=h['id'],source=m[r]['uuid'],before=[t['x'],t['y'],t['angle']],after=m[r]['target'],layer=m[r]['layer'])
    # Stop the ADI stub 30 sheet units short of the pin so the original completion is by API.
    if domain=='SCH_PAGE' and typ=='LINE' and i==4 and (t['startX'],t['startY'])==(1310,510):
     assert t['endX']==1250 and t['endY']==510;t['startX']=1280
     docs['R1203.1']=dict(id=h['id'],before=[1280,510],after=[1310,510],target='ADI',pin='R1203.1')
   text.append(compact(h)+'||'+(compact(t) if t is not None else '')+'|\n')
  put(q,''.join(text))
 return docs
def combine():
 d0=None;deltas={}
 for i in [1,2,3,4]:
  src=I/f'_stage/NC{i}';d=get(next(src.glob('*.eprj3')));profile=d['profile']
  board=next(iter(profile['boards'].values()));board.update(title='B'+str(i) if i<4 else 'Mobile12',zIndex=i)
  sch=next(iter(profile['schematics'].values()));sch.update(name='J12_B'+str(i) if i<4 else 'J12_Audio12')
  if i<4:next(iter(profile['pcbs'].values()))['title']='PCB'+str(i)
  if not d0:
   d0=d;d0.update(name='HALO12',pcb_count=3,content='Isolated partial endpoints. NOT FOR FAB. No route authorization.');profile['panels']={}
  else:
   for a in ['boards','schematics','sheets','pcbs']:
    assert not set(profile[a])&set(d0['profile'][a])
    d0['profile'][a].update(profile[a])
  deltas[str(i)]=compile_docs(i,src,Q)
 dump(Q/'HALO12.eprj3',d0)
 dump(J/'N_lock.json',dict(changes=deltas,project=d0['profile'],baseline={p.relative_to(Q).as_posix():sha(p.read_bytes()) for p in Q.rglob('*') if p.is_file()}))
def verify(tag,folder=Q):
 a=[]
 for q in folder.rglob('*'):
  if q.suffix not in ['.esch2','.epcb2','.ecfg']:continue
  z=sp.run(['node',FS/'validate-source.js',q,'--json'],capture_output=True);r=json.loads(z.stdout)
  a.append(r);print(q.name,r['ok'],r['summary']['error'],[(t.get('field'),t['message'][:48]) for t in r['problems'] if t['severity']=='error'][:2])
 dump(J/'log'/('validate_'+tag+'.json'),a)
 v0=sp.run(['node',J/'atoms.cjs',FS,folder],capture_output=True);print(tidy(v0.stdout)[:360],tidy(v0.stderr)[:160]);put(J/'log'/('atoms_'+tag+'.json'),v0.stdout)
 return all(x['ok'] for x in a) and v0.returncode==0
if __name__=='__main__':combine();assert verify('pre_api')

