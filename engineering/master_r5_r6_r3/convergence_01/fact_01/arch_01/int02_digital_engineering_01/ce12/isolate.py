from j import *
E0=I/'parent'
def lock():
 ledger={}
 for p,h in T['inputs'].items():assert blob(P(p).read_bytes())==h,p
 for i in range(1,4):
  path=bd(i);s=read(path);b=parse(s);n=netlist(f'ce11/raw/F{i}S.net')
  sig={v(t,'uuid'):dict(ref=ref(t),raw=sha(x),lib=t[1],layer=v(t,'layer'),at=one(t,'at')[1:],pads=[dict(uuid=v(u,'uuid'),pin=u[1],at=one(u,'at')[1:],size=one(u,'size')[1:],shape=u[3],layers=one(u,'layers')[1:],net=one(u,'net')[2] if many(u,'net') else '',expected=n.get((ref(t),u[1]),[''])[0]) for u in many(t,'pad')]) for x in blocks(s,'footprint') for t in [parse(x)]}
  assert len(sig)==len(many(b,'footprint'))
  rule=get(bd(i,'kicad_pro'))['board']['design_settings']
  ledger[i]=dict(board=sha(s),blob=blob(s.encode()),schematic=sha(read(bd(i,'kicad_sch'))),pro=sha(read(bd(i,'kicad_pro'))),dru=sha(read(bd(i,'kicad_dru'))),units='mm, native KiCad',copper=[dict(type=k,uuid=v(parse(t),'uuid'),signature=sha(t),obj=parse(t)) for k in ['segment','arc','via','zone'] for t in blocks(s,k)],edges=[parse(t) for k in ['gr_line','gr_arc','gr_rect','gr_circle'] for t in blocks(s,k) if 'Edge.Cuts' in t],stack=many(one(b,'setup'),'stackup'),layers=one(b,'layers'),rules=rule['rules'],footprints=sig)
  print('lock',i,len(sig),len(ledger[i]['copper']),len(ledger[i]['edges']))
 dump(J/'parent.json',ledger)
 dst=E0
 for p in [*(bd(i,k) for i in [1,2,3] for k in ['kicad_pcb','kicad_sch','kicad_pro','kicad_dru']),E/'sym-lib-table',E/'fp-lib-table',*P('ecad/symbols').glob('*.kicad_sym'),*P('ecad/footprints').glob('*/*.kicad_mod')]:
  b=p.read_bytes()
  assert b==src(p),p
  q=dst/p
  if q.exists():assert q.read_bytes()==b
  else:put(q,b)
if __name__=='__main__':lock()
