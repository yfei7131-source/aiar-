"""Run with WSL python3 -B. Track+land copper components, including same net islands."""
from core import *
import pcbnew as k
def inspect(b):
 items={};w=b.GetConnectivity();groups=[];seen=set();table={}
 def uid(x):return str(x.m_Uuid.AsString())
 for fp in b.GetFootprints():
  r=str(fp.GetReference());assert r not in table
  row=[]
  for p in fp.Pads():
   row.append([str(p.GetNumber()),str(p.GetNetname()),k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y),k.ToMM(p.GetSize().x),k.ToMM(p.GetSize().y),p.GetOrientationDegrees(),str(p.GetLayerName())])
   if p.GetNumber():items[uid(p)]=p
  table[r]=dict(value=str(fp.GetValue()),lib=str(fp.GetFPID().GetLibNickname())+':'+str(fp.GetFPID().GetLibItemName()),pads=row)
 for t in b.GetTracks():items[uid(t)]=t
 for i,p in items.items():
  if i in seen:continue
  q=[p];g=set()
  while q:
   r=q.pop();j=uid(r)
   if j in g:continue
   g.add(j);seen.add(j)
   q.extend(w.GetConnectedTracks(r));q.extend(w.GetConnectedPads(r))
  assert len({items[j].GetNetname() for j in g})==1
  if len(g)>1:groups.append(sorted(g))
 return dict(parts=table,groups=sorted(groups),tracks=len(b.GetTracks()),layers=b.GetCopperLayerCount(),thickness=k.ToMM(b.GetDesignSettings().GetBoardThickness()))
outp={}
for i in range(1,4):
 scratch=D/f'delivery/ce2/board{i}.kicad_pcb'
 before=inspect(k.LoadBoard(str(scratch)))
 b=k.LoadBoard(str(board(i)))
 current=inspect(b)
 print(i,len(current['parts']),len(before['groups']),len(current['groups']),before['groups']==current['groups'])
 k.SaveBoard(str(D/f'delivery/ce2/round{i}.kicad_pcb'),b)
 after=inspect(k.LoadBoard(str(D/f'delivery/ce2/round{i}.kicad_pcb')))
 outp[str(i)]=dict(**current,pre_groups=before['groups'],roundtrip_equal=current==after,geometry_match_pre=before['parts']==obj('checks/pcbnew.json')[str(i)]['parts'],sha256=sha(board(i).read_bytes()))
record('ki/pcbnew.json',outp)
