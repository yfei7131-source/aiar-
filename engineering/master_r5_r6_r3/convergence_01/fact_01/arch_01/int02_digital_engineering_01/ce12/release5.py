"""Preserve API original privately, strip client token and supply normal form defaults on a detached derivative."""
from link import *
import s3eda as rx
def release():
 src=rx.U;dest=I/'native/release/S3RX12'
 assert not dest.exists()
 files={}
 for p in src.rglob('*'):
  if not p.is_file():continue
  q=dest/p.relative_to(src)
  files[q.as_posix()]=sha(p.read_bytes())
  if p.suffix in ('.eprj3','.evar'):cp(p,q);continue
  out=[]
  for h,t in parsed(p):
   typ=h['type']
   if typ=='DOCHEAD':
    domain=scope=t['docType'];t['client']=sha('JOINT12local')[:16]
   if t is not None:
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
 dump(J/'N5_release.json',dict(preimage=files,derivative={k:sha(P(k).read_bytes()) for k in files}))
 assert verify('release5',dest)
 rx.U=dest
 try:
  rx.connect('release');rx.check5('release')
 finally:
  if rx.session.is_file() and P(get(rx.session)['path']).resolve()==(dest/'S3RX12.eprj3').resolve():rx.close_own('release')
 assert {k:sha(P(k).read_bytes()) for k in files}==get(J/'N5_release.json')['derivative']
if __name__=='__main__':release()
