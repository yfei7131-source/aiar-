"""Evaluate current UID groups with positive evidence only. Does not contact vendors or transact."""
from preflight import *
from decimal import Decimal
UNK='UNKNOWN'
ref=csvread(Path('ORDER_GROUPS.csv').read_bytes())
uid=csvread(Path('Z0_MPN_AND_VENDOR_EVIDENCE_LEDGER.csv').read_bytes())
packs=obj('Z1_RFQ_AND_SAFETY_EVIDENCE.json')['cell_evidence']['sets']
fixed={'U5-31 SMT consumables':60,'U5-39 rework':80,'U5-40 validation':100,'U5-42 reserve':150}
assert sum(fixed.values())==390
addon=[('U5-13 camera module incl lens, check FPC ends',1),('U5-15 speakers',2),('U5-29 three boards 6/6/4L ENIG TH',1),('U5-30 FPC and complementary ends, avoid board duplication',1),('U5-31 assembly + stencil EXCLUDING consumables',1),('U5-32 frame and temples + needed processing',1),('U5-33 hinges APG liner',1),('U5-34 lenses',2),('U5-35 dock PCB',1),('U5-37 dock USB/pogo/magnets only, check RFQ03 overlap',1),('U5-38 dock housing',1),('Additional functions, harness and fit items if not in sets, review coverage',1),('Consolidated domestic incl hazardous transport, off-line charges only',1),('Overseas incl duties, hazmat and FX charges not already in lines',1)]
def qty(n,moq,step,extra):
 assert all(type(i)==int for i in [n,moq,step,extra]) and min(n,moq,step)>0 and extra>=0
 return ((max(n+extra,moq)+step-1)//step)*step
def extension(n,offer):
 if offer is None or not offer.get('verified') or not offer.get('scope_and_identity_confirmed') or not offer.get('source'):return None
 k=qty(n,offer['MOQ'],offer['step'],offer['extra'])
 if k!=offer['binding_qty']:return None
 tax=Decimal(offer['unpaid_tax_CNY'])
 unit=Decimal(offer['unit_CNY'])
 if tax<0 or unit<0:return None
 return k,unit*k+tax
def payable(lines):
 return None if any(v is None for v in lines) else sum(fixed.values())+sum(v[1] for v in lines)
assert qty(2,10,10,0)==10 and qty(4,1,1,0)==4 and qty(8,5,5,3)==15
assert extension(2,None) is None and extension(7,{'verified':False}) is None
assert payable([None]) is None
offers={} # No firm quotes or verified checkouts. Never import USD public tiers or X1 guesses.
results=[];unpriced=[]
for var in ['OD','PP']:
 v=var+('-367' if var=='OD' else '-363')
 rows=[a for a in uid if a['variant']==v and int(a['design_qty'])]
 g={a['group']:a for a in ref if a['variant']==var}
 seen=[u for a in g.values() for u in a['refs'].split()]
 assert len(seen)==len(set(seen))==len(rows) and set(seen)=={a['uid'] for a in rows}
 assert len([a for a in rows if 'J_POGO_' in a['ref']])==2
 for p in packs:
  pack=p['variant']
  # Each QR component placeholder is costed once as a complete 1-side set, subject to vendor delineation.
  lines={k:(int(a['design_pcs']),0,a['refs']) for k,a in g.items()}
  lines['BQ25170DSGR']=(4,2,'4 board positions plus U5-36 dock pair, conditional pooling')
  for k,n in addon:lines[k]=(0,n,'fixed external scope or reconciliation bucket')
  for k,n in p['installed'].items():
   if n:lines[k]=(0,n,'cell set, confirm PCM and MOQ')
  assert sum(t[0] for t in lines.values())==len(rows)
  for mode in ['Lab','AXI']:
   extensions=[]
   for k,(mount,external,note) in list(lines.items())+[('Inspection '+mode+' only, incremental unbundled charge', (0,1,'mutually exclusive'))]:
    t=extension(mount+external,offers.get((v,pack,mode,k)))
    extensions.append(t)
    unpriced.append(dict(board=v,cell_pack=pack,inspection=mode,group=k,board_demand=mount,outside_board_demand_or_scope_units=external,scope=note,MOQ=UNK,increment=UNK,authorized_extra=UNK,buy_qty=UNK if t is None else t[0],cash_tax_incl_CNY=UNK if t is None else str(t[1])))
   cash=payable(extensions)
   assert cash is None
   results.append(dict(board=v,pack=pack,mode=mode,board_mounts=len(rows),uid_groups=len(g),total_price_groups=len(extensions),missing=extensions.count(None),verified_payable_CNY=UNK if cash is None else str(cash),gate='BLOCKED'))
assert len(results)==8
table('SAME_VERSION_PRICING_INPUTS.csv',unpriced)
dump('SAME_VERSION_CASH_GATE.json',dict(fixed=fixed,remaining_hard_CNY=1610,remaining_goal_CNY=1110,internal_checks='quantity step/MOQ/excess, absence of quote, UID conservation, cells and Lab vs AXI alternatives. Zero must have documented inclusion. Conditional pooling only, unresolved identities require regrouping before any real quote. Do not add independent alternative carts.',cases=results))
print('verified coverage of board demand and blocked cash across 8 mutually exclusive evaluations',len(unpriced),'pricing input rows')
for t in results:print(t)
