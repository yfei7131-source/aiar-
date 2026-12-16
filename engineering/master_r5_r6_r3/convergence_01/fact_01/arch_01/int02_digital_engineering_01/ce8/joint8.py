"""Regenerate directly from adopted source originals. Never update PCB from SCH."""
from isolate8 import *
def finalrun():
 scope8();p=sibling('final');fresh=[]
 for i in [1,2,3]:
  runnative('after',i,p/rel(board(i,'kicad_sch')))
  netcheck(i,'after')
  fresh+=verify_board(i,p,'after')
  assert (p/rel(board(i))).read_bytes()==board(i).read_bytes()
 tab('pads42.csv',fresh)
 assert len(fresh)==42
 for i in [1,2,3]:
  assert board(i,'net').read_bytes()==old(rel(board(i,'net')))
  out(rel(board(i,'net')),(B/f'check/after{i}.net').read_bytes())
if __name__=='__main__':finalrun()

