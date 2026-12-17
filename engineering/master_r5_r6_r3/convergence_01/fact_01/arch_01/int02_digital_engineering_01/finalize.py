"""Finalize a single candidate index once. Publication data belongs solely to the transport receipt."""
from ed import *
from guards import unique,strict,canon,M,S
from verify_delivery import INDEX
guard()
assert not any((D/q).exists() for q in (M,S,INDEX,'delivery/TRANSFER.json'))
tests=obj('JOINT_VALIDATION.json')['tests']
utc=now()
gate0=prev('GATE_PRESERVATION_MATRIX')
gate={k:gate0[k]for k in ['before','after','status_changes','gate_count','stage','WBS_points','formal','formal_pct','M09','T02','D08_B','G26_max_degC','TB6','power','S0_to_S5','RFQ','SNAP_1','FINAL','INT_03','formal_routing_authorized','product','roles','EDA','PERF_00','constraints','pass_scope']}
assert gate['before']==gate['after']==dict(PASS=6,OPEN=29,CONDITIONAL=1,FAIL=1,BLOCKED=1) and gate['gate_count']==38
assert gate['M09']=='FAIL' and gate['T02']=='OPEN' and not gate['formal_routing_authorized'] and gate['SNAP_1']=='BLOCKED'
gate.update(version=version,task=task,retained_from=pins['prev/GATE_PRESERVATION_MATRIX.json'],WBS=pins['wbs'],OD367='RESEARCH_START_ONLY',PP363='COMPARISON_ONLY',safety='All 16 historical TB6 failures retained. Eight additional conditional scenarios each have a counterexample. No change to the 38 formal gates. Direction, window, charge and branch aggregation exceptions unapproved.',candidate_only=tests,production_release=False)
dump('GATE_PRESERVATION_MATRIX.json',gate)
todo={
'DG-RC01':('FAIL','8/8 new model counterexamples and retained 16/16. On stagger RR is above the threshold before changing contact. Early shed fails. Side gauges do not identify all four signed currents.','中央裁定是否分开 SC-01 至 SC-04 的测点、方向、时窗和不确定度。未裁定前继续每支路绝对峰值严格小于 10 mA。要求低过驱 MAX、实测负载、容差与失效、有效容量、反灌、DCIR 与时变 SOA。D08-B 不冻结。','POWER.json'),
'DG-RC02':('BLOCKED','U10 and U25 disputed. For 4.35 V slots the 00 OVP upper bound is 20.2 mV below the regulation lower bound. A threshold gap for 03 does not qualify the cell. All four ISET below 50 mA.','签认 2+2 电芯、每槽 PCM 和保护确切型号、NTC 与独立参考回路、低电流补偿、热和时延，核对全温老化边界。禁止未经批准替换或改槽。','POWER.json'),
'DG-RC03':('BLOCKED','1x8 vs 2x4, DET pad 5 vs recessed 7, no signed handed transform. 84 pairwise event obligations open. J_TAIL_3 held.','确认左右四段针序、接触先后和机械键位。确认右尾配对、力程、磨耗、汗液、回弹及断开前硬隔离时间。','ICD.json'),
'DG-RC04':('BLOCKED','DVP data short at least 3 pins even counting straps. No authorized pin assignment, safety switch, optical indicator proof or signed module.','决定是否重新分配接口或调整主控。签认合法告知、指示、撤销、独立电源与时钟关断和单故障验证。现阶段禁止采集。','ICD.json'),
'DG-RC05':('BLOCKED','322 common UID, 45 absent OD positions, 16 native-only, 36 exchange parameters, 19 property holds. Three IC identities and two divider MPNs remain unresolved.','按同版电气角色和全引脚核对 U38、U39、U40_G12、R_SHED_V1/V2 及其他冲突。提供原厂版本、封装、公差及采购对应，不从旧库回填。','FACT_COST.json'),
'DG-RC06':('FAIL','13 ERC errors, 812 unconnected, 153 warnings, 23 courtyard pairs. Two 0.040 mm skin gaps. APG, ANT1, right acoustic registration, hinge and ordinary via issues. Four existing power width warnings.','确认安装朝向和孔位、外壳及 FPC 公差、U1 完整焊盘和板边、散热过孔工艺、板厂叠层及可靠性。M09 和 T02 保留，实重与 G26 缺证。','DFM.json'),
'DG-RC07':('BLOCKED','Model Lab CNY 2636.89 OD and 2660.19 PP. Cash unknown. No verified current price group for the PACK142 Lab case. No procurement or RFQ dispatch.','同一版本确认 MOQ、耗损、装配检验、税运及有效价格。240 与 150 各计一次。外发另批。','REPRICE_OD.csv')}
assessment=dict(version=version,task=task,stage='INT-02',status='REWORK_SCOPED',exit_met=False,formal_defects_closed=[],new_formal_candidates=0,remaining={k:dict(condition=v[0],evidence=v[1],minimum_next=v[2],reference=v[3])for k,v in todo.items()},unrun=['Hardware and wearer contact tests, cell SOA and skin measurement','Fabricator DFM, environmental sealing, assembly yield','RFQ send, purchase, production engineering, merge and deployment','Independent central acceptance, SNAP-1 and FINAL'],decision='DEC-198 reserved for central review. Do not authorize automatic promotion. Do not change topology, MCU, cell order, D08-B, frozen geometry, safety, budget or interfaces here.',formal_routing_authorized=False)
dump('INT02_EXIT_ASSESSMENT.json',assessment)
logs={p.stem:obj(p)for p in (D/'log').glob('*.json')}
for n in ['V_persist_checks','V_labels','V_energy_cost','V_stage_labels','P1_persist_assembly','P1_persist_read','P1_dfm_link','I1_NC','E1_KCL','F1_identity','D0','T0_native']:assert logs[n]['rc']==0
for i in (1,2,3):
 dr=obj(f'checks/persist{i}_drc.json');erc=obj(f'checks/post{i}_erc.json');z=obj('NATIVE.json')['statistics'][f'PCB{i}']['reports']
 assert len(dr['unconnected_items'])==z['post']['unconnected'] and len(obj(f'checks/pre{i}_drc.json')['unconnected_items'])==z['pre']['unconnected']
 assert sum(len(q['violations'])for q in erc['sheets'])==sum(z['post']['erc'].values())
 assert logs[f'persist{i}_drc']['rc']==5 and len(dr['schematic_parity'])==0
periods=[('T0',[],['contract','unified','draft','review','standard','wbs','previous'],'T0.json TOOL_ADMISSION.json','PASS_SCOPE','Five fixed trees and input hashes. Native tools smoke tested. Local capabilities only, quota and telemetry unknown.','T0_native'),
('D0',['T0'],['s4/SAFETY_CONTRACT_DRAFT.json','s3/POWER_FEASIBILITY.json','prev/SAFETY_AND_INTERFACE_DELTA.json','ARCH'],'ARCH_DECISION_DELTA.json SAFETY_REQUIREMENTS_MATRIX.json IMPORT.json','PASS_SCOPE','Trade study and safety requirements saved. No major decision issued.','D0'),
('E1',['D0'],['prev/SAFETY_AND_INTERFACE_DELTA.json','prev/SOURCE_INDEX.json','HW','FACT'],'ECAD_DELTA.json POWER.json spice/od.lib spice/inputs.json spice/results.json BOUNDARY_CHECKS.json','FAIL','Four port-checked chargers and protectors, U19, 8 new transients, 2 DC sweeps. Safety release fails.','E1_KCL'),
('I1',['D0'],['HW','prev/INTERFACE_BUDGET.json','prev/NATIVE_READBACK.json'],'ICD.json CONTACT_ORDER.csv','BLOCKED','111 connector pins tested. Only requirements model, no capture. No signed mating or independent hardware proof.','I1_NC'),
('P1',['D0','E1','I1'],[k for k in pins if k.startswith('ec/') or k.endswith('.FCStd')]+['prev/DIGITAL_FEASIBILITY.json'],'NATIVE.json ECAD_DELTA.json LAND_FRAME_DELTA.json PACKAGE_IDENTITY.json DFM.json checks/pcbnew.json checks/assembly.json checks/frame_invariance.json mechanical/HALO.FCStd mechanical/HALO_screen.step','FAIL','33 component placement changes, 12 local ADC segments, 10 package land changes, 36 frame corrections. Connected only the stated pad pairs. Full DRC and ERC fail. No new vias.','P1_persist_assembly'),
('F1',['D0','E1','I1','P1'],['FACT','BOM','conflicts','cash','rfq','evidence','prev/COST_EVIDENCE_DELTA.json'],'FACT_COST.json BOM_OD367.csv REPRICE_OD.csv PACKAGE_IDENTITY.json BOUNDARY_CHECKS.json','BLOCKED','OD-only group and SKU reconciliation. No actual cash or order authorization.','V_energy_cost'),
('V',['E1','I1','P1','F1'],['review','wbs','prev/GATE_PRESERVATION_MATRIX.json'],'JOINT_VALIDATION.json INT02_EXIT_ASSESSMENT.json GATE_PRESERVATION_MATRIX.json HANDOFF.md','FAIL','Affected controls and waveform checks complete. Joint readiness fails. No new formal progression.','V_persist_checks')]
groups=[]
for k,dep,keys,arts,state,decision,checkpoint in periods:
 local=[n for n in logs if n.startswith(k) or k=='E1' and n.startswith('ng_') or k=='P1' and n.startswith(('S3_','pre','post','persist','orient','final','pcb_','baseline','modified'))]
 if k=='F1':local.append('V_energy_cost')
 groups.append(dict(id=k,version=version,depends=dep,fixed_keys=keys,logs=sorted('log/'+n+'.json'for n in set(local)),artifacts=arts.split(),status=state,work_and_acceptance=decision,checkpoint=dict(log=checkpoint,utc_start=logs[checkpoint]['start'],rc=logs[checkpoint]['rc'])))
recovery={'T0_kicad':'wx path. T0_ki_* retest succeeded','T0_drc_help':'see T0_ki_drc','T0_net_help':'see T0_ki_net','T0_erc_help':'see T0_ki_erc','P1_drawings':'Bundled pdfium confirmed the hash and drawings in P1_pdfium','S3_ASC':'HTTP 403. Public text only, no local file or digest. Full perimeter blocked','P1_read':'Direct neighbours exclude track chains. BFS of native connectivity in P1_trackgraph','P1_chain':'Wrong SWIG collection type. No compliance credit. See P1_trackgraph','I1':'NO_NET is an explicit empty string in HW and native. Corrected representation and repeated all comparisons in I1_NC','E1_dc':'Vread sign error in parser. Reused raw CC sweep and corrected sign against 12 formula targets in E1_KCL','V_identity':'Pre field was incorrectly bound to persist DRC in the aggregation. No raw report changed. Corrected label binding and asserted baseline, post and native inputs in V_labels.'}
failures={k:v['rc'] for k,v in logs.items() if v['rc'] not in (0,5)}
assert not (set(failures)-set(recovery)),failures
dump('STAGE_TASK_LEDGER.json',dict(task=task,version=version,groups=groups,initial_failure=ad['pre_write_failure'],other_rc=failures,diagnosis=recovery,exit_5='Native violations present. Separate post2 short and mask failure retained. See HANDOFF.md.',solver='See ng_* stderr for intermediate stepping warnings. Computed results require nonempty finite time series and measured extrema. No nonconvergence promoted.',scope='Engineering process records only. Previous source checksums in log refer to script stages. Only final source is active.',resource_policy='Tool wall times in UTC log records, nested calls must not be summed. Token, quota, cost, active, wait, rework duration and efficiency improvement UNKNOWN. No installations, paid services or production operations.',resume='Candidate delta complete within evidence bounds. Use transport receipt and check actual branch before any later authorized work. No replay or role activation.'))
dump('SIGNOFF.json',dict(task=task,version=version,time_utc=utc,executor='Codex 00 MASTER',model=ad['runtime_model'],branch=branch,scope=scope,parent=parent,tree_of_parent=C['ptree'],central=C['central'],contract=pins['contract'],unified=pins['unified'],tests=tests,stage_exit='REWORK_SCOPED',review='LOCAL CANDIDATE ONLY / CENTRAL INDEPENDENT REVIEW PENDING',SNAP_1='BLOCKED',FINAL='NOT_GENERATED',wbs=38,formal=[2,11],formal_routing_authorized=False,release=False,identity='NOT FROZEN / NOT FOR FAB',git_receipt='Outer DELIVERY_RECEIPT.json only. No self-reference.'))
assets={}
for p in sorted(D.rglob('*')):
 if 'delivery' in p.relative_to(D).parts or not p.is_file():continue
 n=rel(p);b=p.read_bytes();assert b and not p.is_symlink()
 if n.endswith('.json'):canon(strict(b))
 if n.endswith('.py'):compile(b,n,'exec')
 assets[n]=dict(bytes=len(b),sha256=sha(b),git_blob=blob(b))
unique(assets)
assert set(assets)=={p.decode()[len(scope)+1:] for p in git('ls-files','--others','--exclude-standard','-z','--',scope+'/').split(b'\0') if p}
assert len(assets)<297 and all(set(g['artifacts']+g['logs'])<=set(assets) and set(g['fixed_keys'])<=set(pins) for g in groups)
dump(INDEX,dict(task=task,version=version,scope=scope,branch=branch,tree_of_parent=C['ptree'],central=C['central'],source_trees=ad['source_locks'],entry='HANDOFF.md',mark='NOT FROZEN / NOT FOR FAB',formal_routing_authorized=False,inputs='T0.json / IMPORT.json / spice/inputs.json / FACT_COST.json',master='OD367 partial only, PP363 comparison excluded from master BOM',firmware='UNMODIFIED',tools='TOOL_ADMISSION.json',exclude=[INDEX,M,S,'delivery/'],board_map={str(i):[rel(board(i,x))for x in ('kicad_pro','kicad_dru','kicad_sch','net','kicad_pcb')]for i in range(1,4)},assets=assets))
print('Indexed',len(assets),'assets plus index and two seal files. Native findings',tests['erc_errors'],tests['drc_warnings'],tests['drc_unconnected'])
