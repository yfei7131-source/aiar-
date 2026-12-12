"""Extract actual pre-fault domains, propagate uncertainties and check directed cases."""
from preflight import *
assert window==0
m=oldjson(0,'Y1_PREFAULT_POWER_BOUNDARY.json')
f=oldjson(1,'Y0_PREFAULT_POWER_REQUIREMENTS.json')
g=oldjson(1,'Y1_FUNCTION_AND_CONTROL_FEASIBILITY.json')
ys=list(m['part_a_system_boundary_cases'].values())
demand=f['subsystem_functional_power_demands_on_3v3']
mapping=g['g01_to_g12_and_safety_function_impact_matrix']['functions']
domains=[]
for a in ys:
 data=prev(0,a['log_rel']);assert sha(data)==a['log_sha256']
 ms={k:float(v)*1000 for k,v in re.findall(r'^(\w+)\s+=\s+([-+0-9.eE]+)',data.decode(),re.M)}
 v=[ms[k] for k in ('p3_pre','p3_buck_pre','p1_pre','pa_pre','pbatt_term_pre','pbatt_src_pre')]
 direct,buck,one,plane,term,src=v
 useful=direct+one+plane
 ldo=buck-direct-one if a['route']=='B' else 0
 residual=term-useful-ldo
 assert abs(src-(useful+ldo+residual+(src-term)))<1e-6 and abs(ms['v3_min']/1000-a['v3_min_V'])<2e-6
 domains.append(dict(id=a['case_id'],temp_C=a['temp_C'],cell_V=a['v_cell_V'],base_DCR=a['r_cell_small_ohm'],route=a['route'],direct3=direct,buck3out=buck,load18=one,planeVSYS=plane,useful=round(useful,6),LDO_loss=round(ldo,6),other_terminal_residual=round(residual,6),terminal=term,cell_loss=round(src-term,6),ideal=src,eta_terminal=round(useful/term,6),eta_source=round(useful/src,6),post_ss_referenced=a['domain_power_post_fault_ss_mW'],vmin=a['v3_min_V'],observed_minus_target_mW=round(direct-a['p3_pre_target_mW'],5)))
B=domains[1]
est=f['exact_155mw_candidate_audit_from_00_r1x_x1']['power_domain_exact_breakdown']
assert est['domain_4_total_effective_load_vs_battery_input']['total_effective_system_load_prefault_mW']==307
diff={'R1Y-GPT-04':'different definitions, actual pack input UNKNOWN','fixed_FW_estimate':est,'master_B_y1_02':B,'delta_FW_minus_00_mW':dict(plane=117-B['planeVSYS'],LDOinput=35*3.3/1.8-(B['buck3out']-155),effective=307-B['useful'],terminal_if_FW_input_is_terminal=[x-B['terminal'] for x in (365,385)],ideal_if_FW_includes_ESR=[x-B['ideal'] for x in (365,385)],unassigned_after_plane_and_LDO_if_includes_ESR=[round(x-B['ideal']-(117-B['planeVSYS'])-(35*3.3/1.8-(B['buck3out']-155)),6) for x in [365,385]]),'difference_cause':'FW estimates rated 3.30 V LDO and fully on VSYS plus estimated losses incl. ESR. Netlist measures I*V, uses partial enable tanh/linear gates, includes optical dummy even though A0 has no display. No A0 real input substitution. ESR belongs upstream of terminal. Other residual includes parasitics, conversion and any stored-energy change or model artifacts. Reference and behavioral drives are not all supplied from pack.'}
profiles={
'local':('local I2S + MCU, RF off',120,4,'conditional engineering upper illustration, no wake bound'),
'bleRX':('BLE receive',307,0.4,'rounded historical Y0, hypothetical short event'),
'bleTX':('BLE 0 dBm',580.8,0.4,'3.3 V × 176 mA, hypothetical event'),
'wifi':('11b 21 dBm',1122,4,'3.3 V × 340 mA, illustrative hold'),
'cam':('camera MCU+DMA estimate only',363,4,'1V8 adds 120..250 mW estimate, overlap UNKNOWN'),
'flash':('write/erase estimate',380,4,'example segment only, hold time UNKNOWN'),
'sensor':('sensors only',5,4,'excludes MCU, RF and VSYS')}
features=['local bleTX wifi','cam wifi','local bleTX wifi','bleRX bleTX','local flash wifi','cam wifi','bleRX local','cam flash','sensor bleTX','','','cam wifi','flash wifi','sensor']
low=['本地唤醒待证，停云端','拒拍摄和传输','暂停流式','短包未获准，断链','仅挥发缓存待证，拒写','禁拍摄和上传','停联网导航','停止录像','只保留本地键控，唤醒待证','A0能力阻塞','A0无显示','A0阻塞','禁止提交','持续硬件保护']
matrix=[]
for i,t in enumerate(mapping):
 matrix.append(dict(id=t['req_id'],normal_requirement=t['a0_s3fh4r2_baseline'],low_candidate=low[i],critical_candidate='保护持续，故障锁存' if i==13 else '拒绝新请求，安全退出；写入须预先证明完整不可中断段',components_and_avg_ref={[0,1,2,3,4,5,6][j]:demand[j]['subsystem'] for j in range(7) if j in [[0,4,1,2],[0,3,1],[4,1,2],[2],[4,6,1],[3,1],[2,4],[3,6],[5,0,2],[],[],[3,1],[1,6],[5]][i]},peak_examples=[dict(profile=k,p_mW=profiles[k][1],window_ms=profiles[k][2],rect_uJ=round(profiles[k][1]*profiles[k][2],4)) for k in features[i].split()],actual_all_modes=dict(avg_mW='UNKNOWN',peak_mW='UNKNOWN',duration_ms='UNKNOWN',energy_uJ='UNKNOWN')))
assert len(matrix)==14 and [x['id'] for x in matrix[:12]]==[f'G{i:02}' for i in range(1,13)]
dump('Z0_FUNCTION_POWER_DOMAIN_CONTRACT.json',dict(task=task,status='MODEL_ONLY / R-A OPEN',product_trace=[prod,'02 Y0 + Y1 G01..G12 and safety rows; fixed parent only'],units='mW unless explicit. Mean of instantaneous power 29.60..29.95 ms before 4→2 at 30 ms. Load=direct3+load18+planeVSYS, do not sum buck output again. eta dimensionless. ideal=terminal+cell loss. Post values separate, not necessarily safe.',historical_domains=domains,reconciliation=diff,subsystems_historical_only=demand,public_data=dict(url='https://documentation.espressif.com/esp32-s3_datasheet_en.pdf',reference='ESP32-S3 Series Datasheet v2.2 §5.6.1 tables 5-7/8 pp66–67',conditions='25 C 3.3 V TX duty 100%, RX idle CPU / peripherals disabled. Not module/board PVT MAX or timing. BLE 0/+9 dBm 176/193 mA vs historical 187/202. RX 93. No simultaneous-load addition.',legacy_input_kept=True),profiles_3v3_description_mW_ms_limit=profiles,functions=matrix,limit='Illustrative rectangular events and averages by subsystem index, no duty/current correlation or integrated board guarantee. No thresholds frozen.'))
events=[];surges=[]
for r in obj('NATIVE_RUNS.json'):
 x=r['measured_SI'];k=r['id'];assert r['execution']['rc']==0 and not r['missing']
 if 'e3_evt' in x:
  peak=r['delta']['peak3_command_mW']; e=135*.4+(peak-135)*.399
  assert abs(x['e3_evt']*1e6-e)<.2
  delivered=(x['e3_evt']+x['e1_evt']+x['epa_evt'])*1e6
  events.append(dict(id=k,inputs=r['delta'],request3_uJ=e,extra3_uJ=e-54,one_event_in_1s_mean3_mW=135+(e-54)/1000,actual_model_3_uJ=x['e3_evt']*1e6,delivered_all_uJ=delivered,term_uJ=x['eterm_evt']*1e6,ideal_uJ=x['esrc_evt']*1e6,load_minus_terminal_uJ=delivered-x['eterm_evt']*1e6,pre3_V=x['vp_pre'],min3_V=x['v3_min'],min18_V=x['v1_min'],at_min_ms=x['t_v3_min']*1e3,delta_to_3V_mV=round((x['v3_min']-3)*1000,3),status='FAIL_3V' if x['v3_min']<3 else 'FAIL_MARGIN' if x['v3_min']<3.05 else 'MODEL_MARGIN_ONLY'))
 else:
  rows=[]
  for side in ['rb','lb','rr','lr']:
   neg=max(0,-x['pk_'+side]*1000);pos=x['fwd_'+side]*1000
   rows.append(dict(cell=side,reverse_mA=neg,fwd_mA=pos,TB6_reverse_only=neg<10,absolute_all_direction_lt10=max(neg,pos)<10,positive_uC=x['q_'+side]*1e6,positive_A2s=x['i2t_'+side],SOA='BLOCKED'))
  surges.append(dict(id=k,param=r['delta'],branch=rows))
assert len(events)==8 and len(surges)==4
assert all(e['status']!='MODEL_MARGIN_ONLY' for e in events)
# capacitor-only upper bound for specified bus endpoints, not a rail conversion model
caps=[]
for u in [264,261.4,260.4]:
 for start in [3.10,3.15,3.20]:
  caps.append(dict(uF=u,V0=start,Vend=3.0,ideal_releasable_uJ=round(.5*u*(start**2-3**2),4)))
dump('Z1_ENERGY_AND_SAFETY_FEASIBILITY.json',dict(task=task,verdict='REWORK_SCOPED / WAIT_EVIDENCE',source='NATIVE_RUNS.json ↔ native/decks/*.cir + *.log. Behavioral self-test, not independent.',test='OD Y1-07 A and Y1-06 B power paths, identical 135+35 mW direct+1V8, VSYS hardware clamp retained. No FW. Four equal sources lose both removable cells at ~30 ms. Constant power 400 us envelope inc 1 us each ramp. Integral 30..30.4 ms, min 30..80 ms. Combined corner changes both OCV and R/temp, cannot attribute solely to temperature. No SOC% inferred.',events=events,bounce='Y1-19/20. 0.295..0.900 ms incl 4 closures, 60 C, 3.2/3.35/3.80/4.35 V RB/RR/LB/LR; R 0.44/0.55/0.4/0.48 ohm. Integral of positive current and its square over whole sequence, not one pulse width. Fixed 131+131 uF, varies C_LOC separately; dt max 5 ns. TB6 historical reverse only; if unqualified absolute current applies, also report failure. No absolute sign-off.',surges=surges,old_Y1_max_reverse_mA=3.8729,old_Y1_max_forward_mA=1747.132,cap_model='System bank 200+54.6+2*C_LOC at 4.7/1.5/1 uF per side, independent of bounce deck. Ideal 0.5*C*(Vi²−Vf²), no ESR, no source. Endpoints illustrative bus only, cannot substitute for 3V3. No DC-bias guarantee.',caps=caps,necessary='For every allowed prefix integrate P_load+loss−P_terminal ≤ releasable stored energy with required reserve and instantaneous voltage margins. Other rails and independent reference sources must be instrumented before physical closure. A violated Vmin suffices to reject. Positive terminal deficit is not a direct capacitor measurement.',risks=['Autonomous VSYS gating cannot isolate on-die RF, flash/cache, direct 3V3 or 1V8. No 95–115 mW fictional switch. Fail closed before event.','PACK-142/149 lot, SOC, cold aged DCIR and repetitive SOA, DET/CMRR, low-OD MAX and bias/thermal/tolerance still UNKNOWN.','Legacy library redefinition and transient OP fallback warnings retained. No guaranteed solver convergence envelope or product-level PVT.'],manufacturer_guarantee='BLOCKED',independent='NOT_RUN',physical='NOT_RUN',stop='DEC-135 stop until measured joint rail traces and supplier limits or separate approval for changed architecture.'))
print('Y1 logs reconciled',len(domains),'events',[(e['id'],e['min3_V']) for e in events])
print('surge maxima per case',[(a['id'],max(x['reverse_mA'] for x in a['branch']),max(x['fwd_mA'] for x in a['branch'])) for a in surges])
