from base8 import *
def cash(lots=None,shipments=None,other=None):
 # Single kit. Each released buy group only once, allowances per group include loss and spares.
 if not lots or not shipments or not other:return 'UNKNOWN'
 assert len({t['id']for t in lots})==len(lots) and all(x['approved'] for x in lots)
 assert {'pcb','tooling','assembly','housing','test','consumables','reserve'}<=other.keys()
 assert set(shipments)=={x['shipment'] for x in lots}
 total=sum(shipments.values())+sum(other.values())
 for x in lots:
  q=math.ceil(x['quantity']/(1-x['loss']))
  total+=math.ceil(max(q,x['moq'])/x['increment'])*x['increment']*x['CNY_tax_in']
 return total
def cost():
 pd={};sch={};facts=read('facts.json')
 for i in [1,2,3]:
  pd.update({'PCB'+str(i)+':'+r:f for r,f in mapf(load(board(i))).items()})
  sch.update({'PCB'+str(i)+':'+props(f)['Reference']:f for f in many(load(board(i,'kicad_sch')),'symbol')})
 a=rows('ce7/bom.csv');assert len(a)==len({q['uid']for q in a})==383
 assert {x['uid'] for x in a if x['native_present']=='1'}==set(pd)
 change=[]
 for t in a:
  uid=t['uid'];f=pd.get(uid);s=sch.get(uid)
  t.update(version='J08',parent=P,old_land=t['native_land'],delta_body=0,remapped_pad_numbers=0,quantity_price='UNKNOWN',mass_g='UNKNOWN',schematic_present=int(s is not None),source='ce7/bom.csv @ P + J08 native',C_geometry='P assembly envelope. Not rebound.')
  t['P_pins_changed']=t.pop('pins_changed')
  if s:assert v(s,'uuid')==t['sch_uuid']
  if f:
   assert v(f,'uuid')==t['pcb_uuid'] and v(f,'layer')==t['side']
   if f[1]!=t['old_land']:
    assert s and props(s)['Footprint']==f[1] and t['pcb_MPN']==t['sch_MPN']=='NST3946DXV6T1G'
    t.update(native_land=f[1],remapped_pad_numbers=6,state='LAND_DELTA_HOLD',hold='Only pin and land correction. OD, physical model, mask process and sourcing remain open.')
    change.append(uid)
 assert len(change)==7
 tab('bom.csv',a)
 b=rows('ce8/envelopes.csv')
 iz=[]
 for t in rows('ce8/iso/parts.csv'):
  ref=t['ref'];env=[r for r in b if r['tag']==ref]
  iz.append(dict(**t,category='extra_envelope'if env else 'boundary' if ref.startswith('J')else 'substitute model'if ref=='L1'else 'reused identity',count=1,price='UNKNOWN',mass='UNKNOWN',source='iso/Power08.kicad_sch',envelope_mm3=[x['volume']for x in env],approved=False))
 tab('iso/BOM.csv',iz)
 c=obj('ce6/cost.json');oldmass=c['mass']['old_model'];da=42*(.3*.45-(.3*.60-(4-math.pi)*.060**2));md=[da*x*.00896 for x in [.018,.035]]
 extras=[]
 for m in ('standard','compact'):
  for focus in ('local','all'):
   z=[r for r in b if r['case']==m and (focus=='all'or r['kind']==focus)]
   vol=sum(float(x['volume'])for x in z)
   extras.append(dict(case=m,scope=focus,quantity=len(z),area_mm2=sum(float(x['L'])*float(x['W'])for x in z),envelope_mm3=vol,proxy_added_g_at_2_6_mg_mm3=[vol*x*.001 for x in (2,6)],note='Fill complete model box, density sensitivity only. Macro cells unknown. Excludes changes to magnetics, interconnects and removed parts. Not mass bounds.'))
 z=dict(native=len(pd),sch=len(sch),delta_refs=change,unknown_native=sum(t['pcb_MPN']=='UNKNOWN' and t['native_present']=='1' for t in a),unknown_ledger=sum(t['OD_ledger_MPN']=='UNKNOWN'for t in a),native_smt=sum(int(x['present_SMT'])for x in a),status=Counter(t['state'] for t in a),absent=len(a)-len(pd),quantity_changes=0,quotes=0,total=cash(),prototypes_loss_shipping='UNKNOWN. ce6/cost.json fixed allocation 240 +150 once only. Unpriced tooling, MOQ, attrition, shipping, labor and test.',other_CNY_for_2000_1500=[1610,1110],old_cost_if_reused_gap_hard_target=[c['prior_cost_is_not_a_quote']-k for k in [2000,1500]],reuse_as_quote=False,prev_g=oldmass,antenna_and_optics_overlap='UNKNOWN',optical_6_8_added=[oldmass+k for k in (6,8)],remaining_to_50=[50-oldmass-k for k in (6,8)],plus_8pct_nonoptical_sensitivity=[oldmass*1.08+k for k in (6,8)],pad_delta_mm2=da,Cu_g_assume_18_35um_8p96mg_mm3=md,actual_mass_g='UNKNOWN',candidates=extras)
 put('cost.json',z);print({k:v for k,v in z.items()if k in ['unknown_native','unknown_ledger','native_smt','native','sch','pad_delta_mm2','Cu_g_assume_18_35um_8p96mg_mm3']},extras[-1])
def thermal():
 a=[]
 cc=sum(float(r['hi_mA'])for r in rows('ce7/slots.csv'))*(5.25-3)
 for q in rows('ce8/ABCD.csv'):
  if q['state']!='four' or q['corner']!='mid':continue
  for r in [q['route']]+(['E1','E2']if q['route']=='A'else[]):
   m=float(q['mean_mW']);sys=(m+3)/.86 if r[0]=='E'else float(q['battery_input_mW'])+float(q['DCIR_mW'])
   for inc in [0,cc]:
    peak=sys+inc
    # Charging loss conservative for nominal voltage window. Guarded E branch current would be lower.
    a.append(dict(phase=q['phase'],id=q['id'],mode=q['mode'],route=r,source='USB'if r.startswith('E')else 'force demand at assumed efficiency even if infeasible',ambient=35,proxy_charge_heat_mW=inc,demand_mW=m,conversion_bias_and_cell_mW=sys-m,total_possible_heat_mW=peak,max_K_per_W_at35=6000/peak,T_at_20_KW=35+.020*peak,T_at_60_KW=35+.060*peak,condition='counterfactual if delivered, charger losses at I_hi and 5.25 to 3.0 additive. No charge or G26 approval',flag='FAIL_SCENARIO' if .06*peak>6 else 'UNPROVEN'))
 tab('thermal.csv',a)
if __name__=='__main__':cost();thermal()
