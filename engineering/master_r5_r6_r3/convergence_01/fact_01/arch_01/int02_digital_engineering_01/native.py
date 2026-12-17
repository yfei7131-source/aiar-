from ed import *
import pcbnew as k
print(k.GetBuildVersion())
boards={}
for i in range(1,4):
 b=k.LoadBoard(str(board(i)));u={}
 for fp in b.GetFootprints():
  r=str(fp.GetReference());assert r not in u
  pads=[]
  for p in fp.Pads():
   pads.append([str(p.GetNumber()),str(p.GetNetname()),k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y),k.ToMM(p.GetSize().x),k.ToMM(p.GetSize().y),p.GetOrientationDegrees(),str(p.GetLayerName())])
  u[r]=dict(value=str(fp.GetValue()),lib=str(fp.GetFPID().GetLibNickname())+':'+str(fp.GetFPID().GetLibItemName()),pads=pads)
 conn=b.GetConnectivity();links=[]
 for path in obj('ECAD_DELTA.json')['tracks']:
  if path['PCB']!=i:continue
  def pad(s):
   r,n=s.split('.');return next(p for p in b.FindFootprintByReference(r).Pads() if p.GetNumber()==n)
  a,c=map(pad,path['endpoints']);seen=conn.GetConnectedPads(a)
  # Direct neighbours alone do not traverse a multi-segment route. Expand actual tracks, never a net-name search.
  seen=list(seen);stack=list(conn.GetConnectedTracks(a));visited=set()
  while stack:
   tr=stack.pop();tid=tr.m_Uuid.AsString()
   if tid in visited:continue
   visited.add(tid);seen.extend(conn.GetConnectedPads(tr));stack.extend(conn.GetConnectedTracks(tr))
  print(path["net"],len(visited),[p.GetParentFootprint().GetReference() for p in seen])
  linked=any(t.GetParentFootprint().GetReference()==c.GetParentFootprint().GetReference() and t.GetNumber()==c.GetNumber() for t in seen)
  links.append([path['endpoints'],a.GetNetname(),linked])
  assert a.GetNetname()==c.GetNetname()==path['net'] and linked
 print(i,len(u),links)
 boards[i]=dict(parts=u,source_sha256=sha(board(i).read_bytes()),tracks=len(b.GetTracks()),thickness=k.ToMM(b.GetDesignSettings().GetBoardThickness()),layers=b.GetCopperLayerCount(),connected_new=links)
dump('checks/pcbnew.json',boards)
