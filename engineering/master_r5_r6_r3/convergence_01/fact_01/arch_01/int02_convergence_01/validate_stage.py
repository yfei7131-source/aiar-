"""Joint invariants on actual persisted outputs. A successful invariant is never a product pass."""
from stage import *
from guards import (strict,canon,snapshot_directory_hashes,verify_archive_readonly,evaluate,
                    REAL_RULES,suite_status,tb6,synthetic_trace)
from copy import deepcopy
import itertools
def get(n):return strict((D/(n+'.json')).read_bytes())
def registry():
 names='C01 C02 C03 C04 C05 C06 C07 C08 C09'.split()+['PATH'+str(i) for i in range(12)]
 names+='JSON_DUP MISSING_ID DUPLICATE_ID EDA_missing_domain EDA_duplicate EDA_downgrade EDA_bool_status'.split()
 names+=['TB6_'+v for v in 'id origin node branch senses window event temperature_C SOC_pct life unit peaks_mA NO_EVIDENCE SIGN RANGE'.split()]
 names+='POGO_UNBOUND POGO_BOOL POGO_ZERO_MARGIN POGO_REORDER'.split()
 names+=['BAD_PLANE_'+side+str(i) for side in ('left','right') for i in range(4)]
 return names
def archive_anchor():
 s=get('VALIDATION_RESULTS');d=get('MISSING_PARENT_CONTROL')
 t=doc('s4/VALIDATION_RESULTS.json')['tests'];ids=[r['id']for r in t]
 assert len(ids)==len(set(ids))==18 and ids==s['required']==d['required']
 assert s['original_complete'] is True and s['all_pass'] is True and s['unchanged'] is True and s['central_closure'] is False
 assert suite_status(s['original'],ids)
 for row in s['original']:
  assert canon(row['expected'])==canon(row['actual'])==canon(t[ids.index(row['id'])]['expected'])
 assert len(d['original'])==18 and not suite_status(d['original'],ids) and d['all_pass'] is False
 assert {x['id']:x['status'] for x in d['original']}=={k:'NOT_RUN' if k==ids[4] else 'PASS' for k in ids}
 assert next(x for x in d['original'] if x['id']==ids[4])['pass'] is False
 assert get('RUN_DEP')['rc']==3 and get('RUN_S1')['rc']==0
 assert [z['id'] for z in s['controls']]==registry() and len(set(registry()))==55
 for i,c in enumerate(s['controls']):
  assert c['status']=='PASS'
  if 'candidate'in c:assert c['candidate']['pass'] is False and 'exception' not in c['candidate']
  else:assert c['actual_rejection'] is True
  if i<9:
   if i==4:assert c['prior'].get('exception')=='OverflowError'
   else:assert c['prior']['pass'] is True
 for k,folder,n in [('s3','req_conv_01',15),('s4','safety_icd_01',17)]:
  h={k1[3:]:v['sha256']for k1,v in pins.items() if k1.startswith(k+'/')}
  assert len(h)==n and s['pre_'+k]==h==snapshot_directory_hashes(D.parent/folder)
  assert verify_archive_readonly(D.parent/folder)['pass']
 return dict(original=18,central_reconstructed=9,prior_false_accept=8,prior_exceptions=1,other_controls=46,withheld_parent=dict(rc=3,completed=17,NOT_RUN=[ids[4]],all_pass=False),source_siblings=[15,17],unchanged=True)
def fpc_ok(rows,expected):
 return (len(rows)==len(expected)==25 and all(type(x['pad']) is int and type(x['net'])is str for x in rows) and
   {p['pad']:p['net'] for p in rows}==expected)
def fact_ok(rows,refs,expected):
 keys=[]
 for y in rows:
  k=y['variant'],y['uid'];keys.append(k);i=y['FACT_index']
  if type(i)is not int or not 0<=i<len(refs):return False
  x=refs[i]
  if (x['variant'],x['uid'])!=k or x['exact_MPN']!=y['FACT_name'] or y['disposition']!='HOLD_NO_ORDER':return False
 return len(keys)==len(set(keys)) and set(keys)==expected
def inspect():
 g=get('GATE_PRESERVATION_MATRIX');n=get('NATIVE_READBACK');si=get('SAFETY_AND_INTERFACE_DELTA')
 it=get('INTERFACE_BUDGET');fa=get('FACT_DELTA');di=get('DIGITAL_FEASIBILITY');cash=get('COST_EVIDENCE_DELTA')
 a=si['A1'];b=si['A2'];c=it['A3'];cam=it['A4'];ele=di['B1'];me=di['C1'];pcb=di['D1']
 tests=[]
 def check(name,b):
  assert type(b)is bool and b,name
  assert name not in tests
  print(name,'PASS')
  tests.append(name)
 ix=get('SOURCE_INDEX')
 check('LOCK',ix['lock_sha256']==sha((D/'T0.json').read_bytes()) and ix['fixed_input_keys']==list(pins) and len(pins)==52 and pins['contract']['blob']=='14411c4560a2215748acd109bd100fd9de36fdf4' and pins['contract']['commit']=='d4685a3cfa43650ed197d48c686c12bdbbcae3e1' and all(t['rc']==0 for t in ad['commands']))
 check('PUBLIC_RECORDS',len(ix['public'])==7 and all(x['sha256']==get('PUBLIC_READS')[k]['sha256'] and x['scope'] and x['location'] and x['revision'] for k,x in ix['public'].items()))
 run={'S1':0,'DEP':3,'S2':0,'PUB':0,'A12':0,'A34':0,'A5':0,'BCD':0,'F1':0,'VIS':0,'PAGES':1,'TRACE':0}
 for k,code in run.items():
  l=get('RUN_'+k)
  assert l['rc']==code and l['source_sha256']==sha((D/next(n for n in l['argv'] if n.endswith('.py'))).read_bytes())
 check('RUN_LINEAGE',len(run)==12 and 'disabled' in get('RUN_PAGES')['stderr'] and 's3 78' in get('RUN_VIS')['stdout'])
 anchor=archive_anchor()
 check('S1_FIXED_ROSTER',anchor['original']==18 and anchor['unchanged'] is True)
 check('S1_AB_NEGATIVES',anchor['central_reconstructed']+anchor['other_controls']==55)
 check('S1_MISSING_PARENT',anchor['withheld_parent']['all_pass'] is False)
 check('GATES',g['before']==g['after']==dict(PASS=6,OPEN=29,CONDITIONAL=1,FAIL=1,BLOCKED=1) and sum(g['after'].values())==38 and not g['status_changes'] and (g['WBS_points'],g['formal'])==(38,[2,11]))
 check('STAGE_STOP',g['power']=='WAIT_EVIDENCE' and g['D08_B']=='UNFROZEN' and [g[k] for k in ('SNAP_1','FINAL','INT_03','formal_routing_authorized')]==['BLOCKED','NOT_GENERATED','NOT_AUTHORIZED',False] and g['product']=='NOT FROZEN / NOT FOR FAB')
 check('NO_CLOSURE',[(x['id'],x['status']) for x in get('REMAINING_ROOT_CAUSES')['central']]==[('CONV04-GPT-%02d'%i,'OPEN') for i in range(1,6)])
 catalog=g['research_coverage_only']
 assert len(catalog)==len(REAL_RULES)==11
 mandatory=[dict(id=x['id'],scene=x['applicability_scope'],tier='MANDATORY_SAFETY',applicability_status=x['status']) for x in catalog]
 ev=evaluate(mandatory)
 check('EDA_COMPLETE_FAIL_CLOSED',not ev['pass'] and not ev['release'] and not ev['errors'] and set(ev['mandatory_loaded_ids'])==set(ev['unknown_mandatory_ids'])==set(REAL_RULES))
 check('EDA_NO_PRODUCTION_AUTHORITY',not evaluate([dict(x,applicability_status='PASS') for x in mandatory])['pass'] and g['advisory_knowledge']['admitted_as_mandatory']==0)
 check('PCB_PIN_LOCK',it['S2_sha256']==sha((D/'NATIVE_READBACK.json').read_bytes()) and all(pins[k]['sha256']==z['sha256'] for k,z in n['boards'].items()) and [sum(z['counts'][k] for z in n['boards'].values())for k in ('footprint','segment','via')]==[338,86,0])
 icd=doc('s4/SYSTEM_ICD.json')['icd_03_brow_fpc_and_camera_privacy']['brow_fpc_three_connector_audit']
 hw=doc('HW')['cross_board_connectors_live'];changed={};ctr=0
 for r in ('J_FPC_R1','J_FPC_R2','J_FPC_L1'):
  src=n['connectors'][r];rows=src['pins']
  expected={int(k):v or 'NO_NET' for k,v in hw[r].items()};assert set(expected)==set(range(1,26))
  check('ALL_PADS_'+r,fpc_ok(rows,expected))
  legacy=icd[src['board']+'_'+r];nc=set(legacy['unassigned_pins']);native={i for i,x in expected.items() if x=='NO_NET'}
  changed[r]=dict(legacy_NO_NET=sorted(nc),native_NO_NET=sorted(native),wrong_assignment_status={str(i):expected[i] for i in sorted(nc^native)},legacy_wired_count=legacy['wired_pins'],native_net_assigned_count=25-len(native))
  bad=deepcopy(rows);bad[0]['pad']=bad[1]['pad']
  check('REJECT_DUPLICATE_'+r,not fpc_ok(bad,expected))
  for i,j in itertools.combinations(range(25),2):
   if rows[i]['net']==rows[j]['net']:continue
   v=deepcopy(rows);v[i]['net'],v[j]['net']=v[j]['net'],v[i]['net']
   assert not fpc_ok(v,expected)
   ctr+=1
 check('FPC_DRIFT',[(k,list(v['wrong_assignment_status'])) for k,v in changed.items()]==[('J_FPC_R1',['21','25']),('J_FPC_R2',['12','25']),('J_FPC_L1',['4','6','19','25'])])
 check('FPC12_25',changed['J_FPC_R2']['wrong_assignment_status']=={'12':'NO_NET','25':'GND'})
 check('FPC75_EXCHANGE_NEGATIVES',ctr>0 and all(t['legacy_wired_count']==t['native_net_assigned_count'] for t in changed.values()))
 print('FPC changed assignments',changed,'different-net swaps rejected',ctr)
 refs=doc('FACT')['records'];sets=fa['summary'];rows=fa['records'];keys={(v,k)for v in sets for k in fa['shared_findings']}
 check('FACT_INDEX',len(refs)==len({(r['variant'],r['uid']) for r in refs})==730 and len(keys)==len(rows)==68 and fact_ok(rows,refs,keys) and len(fa['legacy_conflicts'])==5 and fa['source_crosscheck']['matched_scope_compared']==322 and not fa['source_crosscheck']['deltas'])
 check('REJECT_VARIANT_DRIFT',not fact_ok(rows[:-1],refs,keys) and not fact_ok(rows[:-1]+rows[:1],refs,keys) and not fact_ok([dict(rows[0],FACT_index=rows[1]['FACT_index']),*rows[1:]],refs,keys))
 mismatch=[k for k,y in fa['shared_findings'].items() if 'STALE_OR_INCONSISTENT_PROPERTY' in y['holds']]
 check('HOLD_PROPERTIES',len(mismatch)==19 and set(['PCB1:U10','PCB2:U25','PCB3:J_TAIL_3'])<=set(mismatch) and fa['order_releases']==0)
 check('SAME_VARIANT',set(sets)==set(cash['versions'])==set(me['variants'])==set(g['active'])=={'OD-367','PP-363'} and all(t['mounts']==cash['versions'][v]['mounts']==sum(i['mounts']for i in me['variants'][v]['indexed'].values()) and t['original_missing_names']==217 and t['other_XYZ']==273 for v,t in sets.items()))
 check('TB6',len(a['history'])==16 and all(t['status']=='FAIL' and t['over_even_from_moments'] for t in a['history']) and all(r['status']=='DRAFT_WAIT_APPROVAL' and r['approved_exceptions']==[]for r in a['regimes']) and len(a['regimes'])==4)
 check('NO_TELEMETRY_AUTHORITY',not tb6(9.9999,-2.817775,'cell_terminal','0.295..0.900ms',evidence=synthetic_trace())['pass'] and a['requested_measurement']['actual_load_mW']==U)
 check('BOUND',len(a['bounds'])==4 and all(t['terminal_mW']>t['upper_exclusive_mW']==32*t['branches'] for t in a['bounds']))
 sl=b['slots'];check('SLOT_PCM',set(sl)=={'RB','RR','LB','LR'} and all(not v['physical_release'] and v['NTC_assembly_return_curve_limits']==U and v['identity_conflict']==(k[1]=='R') for k,v in sl.items()) and all(sl[k]['by_MPN']['OVPmax_minus_REGmin_mV']==-20.2 and sl[k]['by_Value']['separation_OVPmin_minus_REGmax_mV']==20.2 for k in ('RR','LR')))
 base=doc('s4/VENDOR_EVIDENCE.json')['battery_and_charging_vendor_evidence'][0]
 assert base['part_number']=='LP400718' and 'NTC=no' in base['typical_or_catalog_values']['listed_pcm_ntc'] and base['typical_or_catalog_values']['listed_charge_mA'].startswith('20 mA')
 pack=dict(source='s4/VENDOR_EVIDENCE.json LP400718 and evidence PACK-BASE. Only listed variant.',catalog_NTC='NO',catalog_charge_mA=20,programmed_upper_minus_listing_mA={k:round(sl[k]['current_mA'][2]-20,5)for k in ('RB','LB')},effect='Nominal already equals the listing. Tolerance can exceed it. Listing is not an absolute manufacturer maximum. No transfer of 2C HV discharge rating to permitted charging or bounce. Pack NTC, bias, return, actual terminal current and compatibility remain unconfirmed.',status='WAIT_EVIDENCE')
 check('PACK_BASE',set(pack['programmed_upper_minus_listing_mA'].values())=={2.22222} and all(len(s['evidence']['ISET_'+k])==1 and not s['low_current_RC_on_listed_ISET'] for k,s in sl.items()))
 check('FPC_DET',set(c['sides'])=={'L','R'} and all(len(t['rows'])==8 and all(x['fpc_pad']==x['plug_contact']==x['target_face']==U for x in t['rows']) for t in c['sides'].values()) and c['worst_case']['example_debit_mm_at_2deg']>.13 and c['status']=='UNKNOWN_WAIT_EVIDENCE')
 check('CAM_PRIV',cam['status']=='BLOCKED' and cam['resources']['optimistic_upper_including_straps']==5 and cam['resources']['approved_new_GPIO']==[] and not cam['privacy']['acquisition_implemented'] and cam['privacy']['abstract_truth_table_counts']=={'require_off':4095,'eligible_for_later_review':1})
 check('ELECTRICAL',n['HW_active_tables_checked']==123 and len(n['active_pin_delta_native_then_HW'])==6 and all(x[1]=='U19' for x in n['active_pin_delta_native_then_HW']) and ele['HW_SHED']['device_delay_MAX_ns']==U and ele['observability']['opposite_peak_decisions'])
 check('M09',g['M09']=='FAIL' and all(t['actual_g']==U for t in me['variants'].values()) and len(me['prior_heights_OD_only'])==10)
 check('G26',g['G26_max_degC']==41 and me['thermal']['skin_actual_C']==U)
 check('T02',g['T02']=='OPEN' and me['thermal']['status']=='T02 OPEN')
 cr=pcb['courtyard'];web=pcb['WSON']
 check('DFM',sum(t['same_side_pairs']for t in cr.values())==12741 and sum(len(t['below_050']) for t in cr.values())==53 and sum(1 for q in cr['PCB1']['below_050'] if q[0]==.04 and 'PCB1:TH_SKIN_R'in q)==2 and len(pcb['CSD85301Q2']['native'])==4 and pcb['DFM']=='BLOCKED')
 check('EP_MASK',len(web)==5 and all(r['EP']==[.8,1.5] and r['web_if_both_70um_expanded'][1]==.135 for r in web))
 check('FIRMWARE',g['roles']['02']=='HOLD' and g['roles']['03']=='HOLD' and ad['targetAbsent'] is True and scope.endswith('arch_01/int02_convergence_01'))
 check('CASH',cash['payable']==U and cash['gate']=='BLOCKED' and cash['remaining_spend_cap_excluding_240_150_CNY']=={'2000':1610,'1500':1110} and len(cash['cases'])==8 and all(t['gate']=='BLOCKED' and t['missing']==t['total_price_groups'] for t in cash['cases']))
 check('RFQ',cash['sent_count']==cash['orders']==cash['payments']==0 and len(cash['drafts'])==5 and all(t['status']=='WAIT_SEND' and not t['sent'] for t in cash['drafts']))
 check('ALL_REQUIRED_SCREENS',set(REAL_RULES)<=set(tests))
 return dict(task=task,status='LOCAL_CHECKS_ONLY',checks=[dict(id=x,status='PASS') for x in tests],count=len(tests),S1=anchor,S2_ICD_assignment_delta=changed,new_S2_different_net_swap_rejections=ctr,A2_pack_check=pack,D1_delta='Native .80 x 1.50 EP vs .90 x 1.60 pre-inquiry. At same lead and two 70 um mask expansions, .135 mm native lead-to-EP web versus .085 historical. Shape difference accounts for .050 mm, no process advantage claimed.',EDA_screen=ev,release=False,verdict='REWORK_SCOPED',physical_validation='NOT_RUN',independent_review='PENDING')
if __name__=='__main__':
 report=inspect()
 if '--check' in sys.argv:
  assert canon(report)==canon(get('JOINT_VALIDATION'))
 else:
  assert not (D/'JOINT_VALIDATION.json').exists()
  dump('JOINT_VALIDATION.json',report)
 print('Joint invariants',report['count'],'ok. Engineering release',report['release'],report['verdict'])
