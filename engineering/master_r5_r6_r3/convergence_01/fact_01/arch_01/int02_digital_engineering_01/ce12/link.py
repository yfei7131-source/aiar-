"""Bind by matching *both* symbol and footprint IDs, and the matching Designator. Never infer from ordering."""
from merge import *
V=I/'native/Joint12'
def parsed(p):
 for l in read(p).splitlines():
  h,d=l.split('||',1);d=d.removesuffix('|');yield json.loads(h),(json.loads(d) if d else None)
def devices(p):
 t={}
 for h,d in parsed(p):
  if h['type']=='DOCHEAD':active=d
  if active['docType']=='DEVICE' and h['type']=='META':
   a=d['attributes'];k=(a.get('Symbol'),a.get('Footprint'));assert k not in t;t[k]=[active,d]
 return t
def fix():
 mappings={};delta={}
 for i in [1,2,3]:
  f=devices(Q/f'pcb/PCB{i}.epcb2');s=devices(Q/f'sch/J12_B{i}/P1.esch2')
  assert set(f)<=set(s)
  for k,(header,d) in f.items():
   h,m=s[k]
   assert d['title'].removesuffix('_XY')==m['title']
   mappings[header['uuid']]=[h,m];delta[header['uuid']]=dict(after=h['uuid'],symbol=k[0],footprint=k[1],title=m['title'])
 assert len(delta)==11
 raw={p.relative_to(Q).as_posix():sha(p.read_bytes()) for p in Q.rglob('*') if p.is_file()}
 other=get(J/'log/cli_S4_edit.json')['response']['value']['wire']
 z=[(h,d) for h,d in parsed(Q/'sch/J12_Audio12/P1.esch2') if d and d.get('parentId')==other and d.get('key')=='NET']
 assert len(z)==2 and all(d['value']=='ADI' for h,d in z)
 omit=z[-1][0]['id']
 dump(J/'N_repair_lock.json',dict(before=raw,afterDevice=delta,duplicate=omit,wire=other))
 for p in Q.rglob('*'):
  if not p.is_file():continue
  q=V/p.relative_to(Q)
  if q.suffix=='.eprj3':
   a=get(p);a['name']='Joint12';dump(q.with_name('Joint12.eprj3'),a);continue
  if q.suffix=='.evar':cp(p,q);continue
  out=[]
  for h,t in parsed(p):
   typ=h['type']
   if typ=='DOCHEAD':
    scope=t['docType'];domain=scope;src=t.get('uuid');change=scope=='DEVICE' and src in mappings
    if change:t=mappings[src][0].copy()
    t['client']=sha('JOINT12local')[:16]
   if typ=='ATTR' and h.get('id')==omit:continue
   if t is not None:
    if change and typ=='META':t=mappings[src][1].copy()
    if scope=='PCB' and typ=='ATTR' and t['key']=='Device' and t['value'] in delta:t['value']=delta[t['value']]['after']
    if scope=='PCB' and typ=='COMPONENT':
     if t.get('specialColor') is None:t.pop('specialColor',None)
     item=json.loads(t['attrs']['DeviceName']);old=item['uuid']
     assert old in delta
     item.update(name=delta[old]['title'],uuid=delta[old]['after']);t['attrs']['DeviceName']=compact(item)
    if 'groupID' in t and 'groupId' not in t:t['groupId']=t.pop('groupID')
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
    if typ=='META' and scope in ('SCH','PCB'):t.setdefault('folder','')
    if typ=='PREFERENCE':t.setdefault('preferenceConfig','')
    if typ=='PRIMITIVE':t.setdefault('display',True)
   out.append(compact(h)+'||'+(compact(t) if t is not None else '')+'|\n')
  put(q,''.join(out))
if __name__=='__main__':fix();assert verify('native',V)

