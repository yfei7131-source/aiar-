from preflight import *
assert window==1
y0=oldjson(1,'Y0_PREFAULT_POWER_REQUIREMENTS.json')
y1=oldjson(1,'Y1_FUNCTION_AND_CONTROL_FEASIBILITY.json')
fixed00=oldjson(0,'Y1_PREFAULT_POWER_BOUNDARY.json')
impact=y1['g01_to_g12_and_safety_function_impact_matrix']['functions']
ce=y1['concrete_counterexamples_reproduced']
assert [x['id'] for x in ce]==['Y1-CE-%02d'%i for i in range(1,7)]
# Subsystem indices into the original 02 Y0 data, not simultaneous-load arithmetic.
policies=[
([4,2,1],'可降级','限本地唤醒研究，禁联网和功放','撤销音频会话，重连后由用户重试','离线无云问答'),
([3,1],'可延迟','拒绝拍摄和同步，已有媒体排队','停 DMA 并确认相机关闭后才撤拍摄提示，须再次获准','错过拍摄，媒体延迟'),
([4,1,2],'可延迟','暂停转写，显式标注中断','清空未处理帧，用户确认重启','会议记录有空段'),
([2],'可延迟','断开，短保活也未证','重建链路并对账，不连续重试','通知滞后，重连时限不保证'),
([4,6,1],'可降级','只研究有限 RAM 缓冲并提示未存盘，默认拒录','停止采集，不以掉电为由触发紧急 Flash 写','未保存内容可能丢失'),
([3,1,4],'可延迟','拒绝取景、云上传','停传感器后撤指示，重新授权','无法看图问答'),
([2,4],'可降级','停实时导航，不能重播过期指令','清除过期路点，重新定位再恢复','导航可能中断，必须显式告知'),
([3,6],'硬件能力受限','拒录像，A0 MJPEG 仅研究','停 DMA 后撤指示，不承诺文件可恢复','不支持完整 H.264 目标'),
([5,0,2],'必需本地退出操作','保留安全退出键，有条件本地 IMU，停遥测','防抖后重评，丢弃旧手势','本地控制优先，手机状态滞后'),
([],'硬件能力受限','不开放 BR/EDR','无自动恢复','裸 S3 不能提供经典音频'),
([],'A0 无显示','不开放投屏','无自动恢复','双目 AR 独立'),
([3,1],'硬件能力受限','不开放直播','停相机，停止传输','直播不可用'),
([6,1],'可延迟','NV 含清除、OTA 预擦/分片/切换均拒绝新写','先核对持久记录及镜像完整性，单独重新获准','升级推迟，待保存不等于已保存'),
([5],'必需','保护持续，禁止静默取消隐私提示','锁存故障，实物安全条件满足后单独清除','保护优先，故障切断不能依赖 MCU')]
loads=y0['subsystem_functional_power_demands_on_3v3']
rows=[]
for i,(idx,kind,low,exit_,ux) in enumerate(policies):
 a=impact[i]
 crit='拒绝启动，安全退出并撤销旧许可'
 if i==8:crit='只保留可证明安全的关机/退出路径'
 if i==12:crit='不发下一操作；已开始的不可中断段须有预留供电，未知则进入故障待核'
 if i==13:crit='湿切/过流/反灌/隐私互锁持续，锁存并安全停机'
 rows.append(dict(id=a['req_id'],function=a['function'],priority_candidate=kind,normal_requirement=a['a0_s3fh4r2_baseline'],normal_admission='BLOCKED_A0_FULL' if i in (7,9,10,11) else ('MANDATORY_AUTONOMOUS' if i==13 else '新准入条件成立才可启动，实际能力待证'),low_candidate=low,critical_candidate=crit,safe_exit_and_recovery=exit_,user_impact=ux,avg_peak_and_window=[dict(subsystem=loads[j]['subsystem'],average=loads[j]['avg_mW'],peak_4ms=loads[j]['peak_4ms_mW'],evidence=loads[j]['evidence_class']) for j in idx] or ['UNKNOWN_A0_BLOCKED'],joint_board_peak_duration_energy='UNKNOWN',CE_refs=[x['id'] for j,x in enumerate(ce) if j!=4 or i in [1,4,7,12,13]]))
assert [x['id'] for x in rows[:12]]==['G%02d'%i for i in range(1,13)]
dump('Z0_FUNCTION_DEGRADATION_MATRIX.json',dict(task=task,mode='RESEARCH_ONLY thresholds, clocks, UX and policy all UNFROZEN',trace=[prod,'fixed 02 Y0 subsystem order; Y1 function labels. WL-04 microphone count is an old workload estimate. Dual mics retained.'],meaning='正常代表功能需求清单，不授权上线。低电量按最弱基础电池及供电不确定性提前限用。临界电量含脱离、硬故障与保底失败。低/临界策略不可据此发布。历史单模块电流仅作负载预筛，非原厂最坏保证或可直接相加的整机预算。保留历史 0.3–0.6 ms BLE、2/4 ms 平台和长擦写测试窗口，均未冻结。',common_recovery='故障源清除，基础电池和拓扑重新观测，稳定时间及迟滞经测量批准，作废缓存请求并用新代次逐一重评，禁止恢复瞬时齐启。',functions=rows))
audit=[]
for file,i,j,keyword,obs in [
 ('battery_mgr',146,155,'aggregate_soc_pct','四电池低电量分支由 VSYS/聚合值判定，基础电池弱项可能被遮蔽'),
 ('battery_mgr',548,558,'HALO_SOC_PROV_STALE','过期 SOC 与可显示估算可共存，不能充当放行凭证'),
 ('fw_app',112,126,'!active','清除记录也能越过电压条件，NV 清除需与设置同等供电证据'),
 ('fw_app',298,310,'persist_nv_flush_pending','延迟刷新同样需要重新取得许可'),
 ('dfu_mgr',97,127,'ota_write_chunk','分片序号、长度等检查不证明持续供电'),
 ('dfu_mgr',137,170,'ota_commit','摘要确认不能替代持久切换的保电条件'),
 ('power_mgr',50,62,'set_opt_rail_enable','仍先调 OPT，再调 WiFi，端到端延时未界定')]:
 path='firmware/src/core/'+file+'.c'
 lines=raw(1,path,fw).decode().splitlines()[i-1:j]
 assert any(keyword in line for line in lines)
 audit.append(dict(**checked(1,fw,path),span=[i,j],matched=[i+n for n,s in enumerate(lines) if keyword in s],finding=obs))
w1=checked(1,'6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188','firmware/docs/ic01_r1w/W1_SHED_FEASIBILITY_MATRIX.json','e5c41bef55e02c62970d82db539e5edced5a463f')
test=obj('MODEL_COMMANDS.json');assert all(t['rc']==0 for t in test) and '786432' in test[1]['stdout']
dump('Z1_ADMISSION_AND_OBSERVABILITY_STUDY.json',dict(task=task,status='CONDITIONAL_RESEARCH / BLOCKED_HW_TARGET',source_audit=audit,fixed_W1=w1,historical_only_no_host_replay=ce,levels_as_central_review=['P0','P1','P1 → P0 candidate','ARCHITECTURAL_BOUNDARY → P0 candidate','P0','P0'],prior_defects=y1['inherited_open_defects_preserved'],delta_IDF='Legacy absence retained for provenance. Current IDF 5.4.3-dirty --version and Xtensa syntax only. No ESP-IDF target build, WCET or hardware validation.',observability=y0['soc_and_topology_observability_audit'],admission=dict(signals=['RB/LB independent timestamped loaded voltages with ADC/calibration error bounds, cell current and temperature, conservative DCIR, separate validity. RR/LR and banks cannot replace base cells.','Two bank gauges are not four per-cell SOC sensors. Use lower confidence bound per base or deny. No direct conversion of loaded V to guaranteed SOC.','Topology, DET/USB/PG and protection latch consistent across acquisition. Reject reordered, stale, missing, disagreeing, post-charge, resync pending or expired records.'],predicate='Generation and issue must linearize together; invalidate on any source, reset, topology, timebase, fault or validity change; no reuse on wrap. Check every launch after queueing. Age>=bound or negative denies. Require calibrated RB and LB capability, verified simultaneous peak envelope, exclusive reservation, HW guarantees and continuous source through work+safe exit under detachment. ALL is hypothetical, not currently established.',transition='UNKNOWN/boot → restricted. Fault overrides all → critical latch. Recovery requires qualified dwell + hysteresis, valid measurements, new generation and explicit retry. No automatic OTA resume.',proof='For every prefix and credible detach, V3 floor and reserve integral must hold. A scalar mWh check or VBUS bit cannot prove voltage or pulse capability. 100ms/1s provide telemetry only.'),NV_OTA=['Before prepare, erase, each chunk, verify metadata/commit, slot switch, rollback write, NV flush and CLEAR: check worst non-interruptible WCET plus finish or safe-abort cost including cache stalls. Require PGOOD and ride-through on loss, or bounded independent source.','On fault prevent next transaction. Never rely on aborting mid-erase. Do not acknowledge incomplete records. Recover last intact CRC/sequence slot or known-good image, mark uncertainty, keep interlocks latched. No production keys or interface changes.'],model=dict(hypothesis='An epoch check excludes level-only ABA if invalidate and issue are atomic. It does not establish analog hold-up.',log=test[1]['stdout'],test_space='8 operations × 4096 flags × 2 generations × 4 ages × 3 hold intervals. 10+2 abstract ticks. 16 positive controls. 12 false-certificate loss placements are a boundary argument, not measured brownouts.',negative='ABA return to same level remained denied until reacquisition. Unseen source loss after valid check still defeats software alone.',excludes='No proof of ISR ordering, clock continuity, real ADC calibration, certificate generation, concurrency linearizability, target timings, radio current or safe physical behavior.'),R1Y_GPT_04={'00':fixed00['power_domain_definition_of_155mW_candidate'],'02':y0['exact_155mw_candidate_audit_from_00_r1x_x1']['power_domain_exact_breakdown']},stop='DEC-135 WAIT_EVIDENCE for independently bounded sensor errors, real supply guarantee and synchronized hardware traces.'))
print('PASS',len(rows),'rows',len(audit),'fixed code spans',len(ce),'counterexamples inherited')
