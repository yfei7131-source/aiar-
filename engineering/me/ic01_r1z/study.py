from preflight import *
from drawings import *
from collections import Counter
assert window==2
a=oldjson(0,'Y0_UNIFIED_REFDES_LEDGER.json')['rows']
assert len({v['uid'] for v in a})==len(a)==405
x=oldjson(2,'X0_K2_ENTITY_AND_PACKAGE_LEDGER.json')
x1=oldjson(2,'X1_K2_SPACE_AND_DFM_EVIDENCE.json')
x2=oldjson(2,'X2_K2_WEIGHT_THERMAL_MATRIX.json')
delta=csvread(prev(2,'X0_K2_ENTITY_AND_PACKAGE_LEDGER.csv'))
positions=csvread(prev(2,'X1_K2_FULL_PLACEMENT_AND_CLEARANCE.csv'))
oldpos={t['board']+':'+t['ref']:t for t in positions if t['case_id']=='K2_OD_RECON_367_'+t['board']+'_PRIMARY'}
assert len(oldpos)==349 and not any('PP_RECON_363' in r['case_id'] for r in positions)
od_refs=set(oldpos)|{'PCB1:H_MK1_ACOUSTIC','PCB2:H_MK2_ACOUSTIC'}|{r['uid'] for r in a if r['board']=='PCB3' and r['in_formal_338']}
pu={r['board']+':'+r['ref'] for r in delta if r['in_k2_od_recon_367']=='True' and r['in_k2_pp_recon_363']=='False'}
assert len(od_refs)==367 and len(pu)==4
tot={};ledger=[];exceptions=[];diff=[]
for var,total,boards in [('OD',367,[208,143,16]),('PP',363,[206,141,16])]:
 flag='in_k2_'+var.lower()+'_unified'
 refset=od_refs if var=='OD' else od_refs-pu
 key='in_k2_'+var.lower()+'_recon_'+str(total)
 subset={r['board']+':'+r['ref']:r for r in delta}
 group=[v for v in a if v[flag]]
 expected=x['four_category_entity_reconciliation']['K2_'+var+'_RECON_'+str(total)+'_NO_PHANTOM_DEL']
 assert [sum(v['board']==i for v in group) for i in ['PCB1','PCB2','PCB3']]==boards
 assert sum(boards)==expected['cat1_actual_pcb_footprints']==len(group)==total
 assert sum(t['entity_type']=='PHYSICAL_MOUNTED_SMT' for t in group)==expected['cat2_physical_mounted_smt_th_components']==total-10
 for u in sorted({r['uid'] for r in a}|set(subset)):
  y=next((v[flag] for v in a if v['uid']==u),False)
  d=subset[u][key] if u in subset else 'NO_DELTA_ROW'
  diff.append(dict(variant=var,uid=u,Y0=y,reconstructed_X=u in refset,X0_explicit=d,match=y==(u in refset),X0_conflict=d!='NO_DELTA_ROW' and d!=str(y)))
 assert refset=={v['uid'] for v in group}
 for v in group:
  u=v['uid'];q=oldpos.get(u) if var=='OD' else None
  mounted=v['entity_type']=='PHYSICAL_MOUNTED_SMT';lib=v['native_pkg_xyz_mm_or_unknown'].startswith('HALO')
  pn=part_for(v,var);kind='NON_COMPONENT' if not mounted else 'CONFLICT' if pn=='CONFLICT' else 'DRAWING_XYZ_LIMITS' if pn in catalog and catalog[pn]['Y_range_mm']!=unknown else 'PARTIAL' if pn in catalog else 'UNKNOWN'
  geo=catalog.get(pn,dict.fromkeys(next(iter(catalog.values())),unknown if mounted else 'NA'))
  dz=round(geo['Zmax_mm']-float(q['h_max_mm']),5) if q and geo['Zmax_mm']!=unknown and mounted else unknown
  if isinstance(dz,float) and dz>0:exceptions.append(dict(uid=u,side=q['layer'],old_Z=float(q['h_max_mm']),Zmax=geo['Zmax_mm'],increase=dz))
  ledger.append(dict(variant=var+'-'+str(total),uid=u,board=v['board'],ref=v['refdes'],mounted_qty=int(mounted),type=v['entity_type'],Y0_source=v['source_blob'],input_part=v['exact_mpn_or_unknown'],candidate_part=pn,Y0_pkg_verbatim=v['native_pkg_xyz_mm_or_unknown'],GPT02_library_only=mounted and lib,X0_delta=subset.get(u,{}).get(key,'RECON_ONLY'),X1_position_evidence=q['case_id'] if q else ('PCB3_FORMAL_UNCHANGED' if v['board']=='PCB3' else 'NPTH' if 'NPTH' in v['entity_type'] else 'NO_PP363_PRIMARY'),X1_label=q['mpn'] if q else 'NA',X1_z_mm=q['h_max_mm'] if q else 'NA',Zmax_minus_old_mm=dz,classification=kind,**geo))
 sub=[r for r in ledger if r['variant'].startswith(var)]
 tot[var]=dict(boards=boards,mounted=total-10,non_component=10,by_evidence=dict(Counter(t['classification'] for t in sub)),library_only=sum(t['GPT02_library_only'] for t in sub),explicit_X0_mismatches=[t['uid'] for t in diff if t['variant']==var and t['X0_conflict']],set_mismatch=0)
assert len(ledger)==730 and tot['OD']['library_only']==274 and all(t['match'] for t in diff)
table('Z0_SAME_VERSION_ENTITY_AND_PACKAGE_LEDGER.csv',ledger);table('ENTITY_DIFF.csv',diff)
occ=obj('OCC_WITNESS.json');ki=obj('KICAD_WITNESS.json')
assert all(len(t['blocked_by_projected_courtyards'])>0 for t in occ['trial']) and ki['via_drill_dia']==[.3,.5]
o=ki['objects'];slot=o['J_FPC_R2']['B.CrtYd'][0]-o['J_FPC_R1']['B.CrtYd'][2];th=o['TH_SKIN_R']['B.CrtYd'];w=th[2]-th[0]
assert abs((slot-w)/2-.04)<1e-6
mass={k:r for k,r in x2['same_version_k2_mass_matrix']['headline_w1_tr90_pack142_plus8_ONCE_cat_g'].items() if 'RECON' in k}
for name,row in mass.items():assert abs(row['net_cat_g']*1.08-row['plus8_ONCE_cat_g'])<.0002
assert len(mass)==8
h=x2['thermal_analysis_bound_to_pinned_00_r1w_f622db77']
dm=oldjson(0,'Y1_PREFAULT_POWER_BOUNDARY.json')['power_domain_definition_of_155mW_candidate']['route_b_LP5907_domain_breakdown_mW']
ldo=round(dm['p_3v3_buck_out_mW']-dm['p_3v3_load_mW']-dm['p_1v8_load_mW'],4)
assert ldo==25.363
dump('Z1_DFM_CLEARANCE_AND_THERMAL_DELTA.json',dict(task=task,verdict='REWORK / BLOCKED',counts=tot,set_basis='OD 349 X1 positioned + 2 acoustic holes + PCB3 16. PP via X0 four pullup deletions only, identical count of comparators but changed MPN. No PP363 coordinate export. No inference from legacy 363/359, stress or remediation. ENTITY_DIFF includes negatives.',excluded_pullups_PP=sorted(pu),critical_mapping_conflicts={k:dict(Y0=next(t['exact_mpn_or_unknown'] for t in a if t['uid']==k),X1=oldpos[k]['mpn'],side=oldpos[k]['layer']) for k in ['PCB1:U38','PCB1:U39','PCB1:U40_G12']},height_underestimates=exceptions,native=dict(KiCad=ki['native'],FreeCAD=occ['version'],pcb1_thickness=ki['thickness'],raw=['KICAD_WITNESS.json','OCC_WITNESS.json'],pairs=ki['pair_gap_mm'],X1_prior=x1['central_0p040mm_counterexample_audit_R1W_GPT_ME_01']['pairs'],stroked_slot_mm=round(slot,4),stroked_ntc_mm=round(w,4),required_mm=round(w+.1,4),best_horizontal_min_mm=round((slot-w)/2,4),strict_0p05='FAIL',axial_probes=len(occ['trial']),blocked_projected_probes=sum(bool(t['blocked_by_projected_courtyards']) for t in occ['trial'])),DFM=dict(via_drill_diameter=ki['via_drill_dia'],via_pair_edge_at_0p5_pitch=round(.5-ki['via_drill_dia'][1],4),annular_radial_mm=.1,mask_web_lead_EP_at_70um=round(.225-2*.07,4),stencil_AR_at_125um=round(.55*.25/(2*(.55+.25)*.125),5),stencil_AR_at_100um=round(.55*.25/(2*(.55+.25)*.1),5),release='BLOCKED EP path, six layers, opposing lands, stencil/mask registration, rework, AXI. No routing; no change to process.'),Z_constraints=x['four_0p80mm_wson8_spatial_z_boundary_lock'],Z_margins_for_0p8_WSON_mm=dict(PCB1_Z2=.45,PCB1_APG=-.06,PCB1_tail=-.38,PCB1_speaker=-.05),same_version_mass_reference=mass,mass_physical='UNKNOWN, no new BOM, no double allowance. Changed Z bounds do not imply a known mass delta.',thermal=dict(fixed_X2_ref=h['source_commit'],data_520ms=h['k2_520ms_energy_and_loss_cases'],Y1_routeB_155_LDO_prefault_mW=ldo,illustrative_4ms_if_constant_uJ=4*ldo,actual_joint_loss='UNKNOWN; unrelated 520ms case cannot be subtracted. Thermal interfaces, skin and contact resistance unmeasured.',APG='legacy R1I-ME-APG-01 -0.080 mm WC OPEN',wear_G26='≤41C NOT_RUN'),sources=public,vendor_scope='VENDOR_PDF_INDEX + VENDOR_DELTA sha256 and fixed PDFs. Body min/max before orientation; any MAX only does not supply min. No solder or placement tolerance implied.',stop='DEC-135 WAIT_EVIDENCE exact package/net reconciliation, same-variant placement and process evidence or approved ECO. No formal edits.'))
print(tot);print('z exceed',len(exceptions),[a['uid'] for a in exceptions]);print('pullups',sorted(pu))
