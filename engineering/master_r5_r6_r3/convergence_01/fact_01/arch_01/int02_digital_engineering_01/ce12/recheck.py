from client import *
from link import V,verify
def identify(tag):
 call(tag,'return {p:p?.uuid||null,doc:d?.uuid||null,owner:d?.parentProjectUuid||null,boards:(await eda.dmt_Board.getAllBoardsInfo()).map(b=>b.uuid), pcbs:(await eda.dmt_Pcb.getAllPcbsInfo()).map(t=>t.uuid),schemas:(await eda.dmt_Schematic.getAllSchematicsInfo()).map(t=>t.uuid)};')
def read_final():
 assert not session.exists() and get(J/'log/atoms_native.json')['bad']==0
 start(V/'Joint12.eprj3')
 ready=call('tree_wait','return await eda.dmt_Project.waitForReady('+json.dumps(sha(str(V.absolute())))+',30000);')
 assert ready.get('value') is True
 identify('identity_ready')
 ids(True)
 for i in [4,1,2,3]:
  assert op(i,False,'final')
  if i<4:assert op(i,True,'final')
 close_own('verified')
if __name__=='__main__':read_final()

