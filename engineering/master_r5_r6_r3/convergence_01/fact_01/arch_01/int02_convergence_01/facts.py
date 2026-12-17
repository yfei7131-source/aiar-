"""Same-version delta, never changes the 730-row source."""
from native import *
def ledger():
 q=doc('FACT')['records'];m={}
 for i,x in enumerate(q):
  key=(x['variant'],x['uid'])
  assert key not in m and x['uid']==x['board']+':'+x['refdes'] and not x['order_approval']
  m[key]=(i,x)
 assert len(m)==730 and Counter(v for v,k in m)=={'OD-367':367,'PP-363':363}
 return m
def boards():
 return {b+':'+r:f for b in ('PCB1','PCB2','PCB3') for r,f in read(b)[1].items()}
def delta():
 m=ledger(); F=boards();co=doc('conflicts')
 by={};keys=set()
 for v in ['OD-367','PP-363']:
  z=[x for (t,k),(i,x) in m.items() if t==v and x['assembly'].startswith('MOUNTED')]
  nd=doc('FACT')['summary'][v]['audit'];M=doc('ARCH')['inventory']['by_variant'][v]
  assert len(z)==M['mounts'] and sum(x['history_unconfirmed'] for x in z)==221
  miss=sum(x['exact_MPN']==U for x in z);known=sum(all(type(y) in (int,float) for y in r['geometry']['body_max_XYZ']) for r in z)
  assert miss==nd['current_missing_name'] and known==nd['three_axis_body_limits']
  by[v]=dict(mounts=len(z),original_missing_names=miss,history_unconfirmed=221,full_max_XYZ_as_indexed=known,other_XYZ=len(z)-known,official_selection=0)
 findings={}
 def add(k,code):
  findings.setdefault(k,dict(native=None if k not in F else {a:F[k][a] for a in ('value','mpn','pkg')},holds=[]))['holds'].append(code)
 for uid,f in sorted(F.items()):
  r=uid.split(':')[1]
  if f['mpn'] and f['value']!=f['mpn'] and (r.startswith(('U','Q','J_','D','MK','Y')) or f['mpn']=='NCP15XH103F03RC'):
   add(uid,'STALE_OR_INCONSISTENT_PROPERTY')
 for j in co['groups']:add(j['uid'],'LEGACY_CONFLICT')
 add('PCB1:U19','STALE_HW_PIN_TABLE')
 add('PCB1:U1','PACKAGE_GPIO_DELTA')
 for c in obj('SAFETY_AND_INTERFACE_DELTA.json')['A2']['slots'].values():
  for f in ['protector','fets','charger']:add(c['PCB']+':'+c[f],'PROTECTION_OR_LAND_REVIEW')
 records=[]
 for uid in sorted(findings):
  for v in by:
   i,x=m[v,uid]
   assert x['procurement']['approved']==False
   if 'LEGACY_CONFLICT' in findings[uid]['holds']:assert x['electrical']['scope']=='CONFLICT'
   if uid in ['PCB2:U25','PCB1:U10']:assert x['exact_MPN']=='BQ29703DSER'
   records.append(dict(variant=v,uid=uid,FACT_index=i,FACT_name=x['exact_MPN'],link=x['electrical']['scope'],group=x['procurement']['group'],delta_key=uid,disposition='HOLD_NO_ORDER'))
 assert len({(r['variant'],r['uid']) for r in records})==len(records)
 source=doc('factsources')['electrical_by_uid'];diff=[];checked=0
 for uid,r in source.items():
  if uid not in F or 'pcb_pad_net' not in r:continue
  a=sorted((str(p['id']),p['net'] or U) for p in F[uid]['pads'])
  b=sorted((str(i),n) for i,n in r['pcb_pad_net']);checked+=1
  if a!=b:diff.append(dict(uid=uid,native=a,source=b))
 reasons=['Separate reference output from 3.0 V reset. TPS3840DL30 cannot supply reference. Require VREF_2V5 sink list, startup, accuracy and supply headroom.','DSG8 dual comparator versus DRV6 supervisor with RESET. No pad reuse or equivalence. Require sense, timeout, polarity and power domain.','1.8 V VDD detect push-pull stem versus 1.12 V separate sense open drain. Require exact code, pinout and pull-up domain.','PCB1 series top from VSYS to VSYS_SNS. Reject NTC property. Keep linked with bottom and Vref.','PCB1 bottom to GND. Reject NTC property. Pin both resistor tolerance and drift with reference and feedback.']
 c=[]
 for j,why in zip(co['groups'],reasons):
  uid=j['uid'];ref=j['id']
  assert (uid in F)==ref.startswith('R_')
  c.append(dict(uid=uid,legacy_BOM=j['legacy_bom_id'],choices=j['evidence']['choices'],decision=why,record='conflicts#/part_comparison and groups',assigned_MPN=U))
 assert [z['uid'].split(':')[1] for z in c]==['U38','U39','U40_G12','R_SHED_V1','R_SHED_V2']
 assert pmap(F['PCB1:R_SHED_V1'])=={'1':'VSYS','2':'VSYS_SNS'} and pmap(F['PCB1:R_SHED_V2'])=={'1':'VSYS_SNS','2':'GND'}
 assert pmap(F['PCB1:R_SHED_HYS'])=={'1':'VSYS_SNS','2':'HW_SHED_N'}
 assert pmap(F['PCB1:U19'])==dict(zip('123456789',['HW_SHED_N','VREF_1V25','VSYS_SNS','GND','VSYS','GND','','VSYS','GND']))
 assert all(a[1]=='U19' for a in obj('NATIVE_READBACK.json')['active_pin_delta_native_then_HW'])
 return dict(base=pins['FACT'],key=['variant','uid'],index_base=0,summary=by,records=records,shared_findings=findings,selection='All deltas HOLD for signoff. Native stage, candidate ledger and assembly identity are separate. Never import a PCB property as an automatic replacement. Evidence linked once by UID. Active part or connector Value vs explicit MPN mismatch and unrelated NCP15 fields only, no generic passive string comparison.',legacy_conflicts=c,source_crosscheck=dict(matched_scope_compared=checked,deltas=diff,limit='Pad multisets for indexed staging rows, including repeated pad IDs, not an OD or PP netlist.'),U19='HW embedded table describes MCP6566T-E/LT SC70-5. Persisted PCB uses TLV9022DSGR. Pin names match TI dual DSG topology p4 including EP at GND. HW_SHED_N.1, VREF_1V25.2, VSYS_SNS.3, GND.4, VSYS.5, GND.6, no net.7, VSYS.8, EP GND. Six pin deltas in NATIVE_READBACK. No copper signoff.',U1_package=dict(source='s3 v2.2 p78 Fig 7-2 FH4R2 only',unit='mm',body_xy_basic=[7,7],edge_profile_aaa=.1,coplanarity_eee=.08,body_max_XY=[U,U],total_thickness_min_nom_max=[.8,.85,.9],pitch=.4,EP_XY_each=[5.6,5.7,5.8],lead_width=[.15,.2,.25],lead_length=[.3,.4,.5],limit='BSC and profile control retained separately. Do not infer independent bilateral dimensions or installed stack.'),order_releases=0)
if __name__=='__main__':
 x=delta();print(x['summary'],'affected links',len(x['records']))
 a=x['source_crosscheck'];print('indexed',a['matched_scope_compared'],'deltas',len(a['deltas']),[r['uid'] for r in a['deltas']][:10])
 print('property review',[(k,v['native']['value'],v['native']['mpn']) for k,v in x['shared_findings'].items() if 'STALE_OR_INCONSISTENT_PROPERTY' in v['holds']])
 dump('FACT_DELTA.json',x)
