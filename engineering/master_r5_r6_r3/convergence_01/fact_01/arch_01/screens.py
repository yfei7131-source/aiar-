"""Necessary conditions, not a simulation. Consume only archived signals and fixed drawings."""
from analysis_fixed import *
current_bound=[]
for v in V:
 ex,=[x for x in Z['historical_domains'] if ('_'+v[:2].lower()+'_b170_155mW_step4ms_ctrl' in x['id'])]
 for state,n,p in [('pre',4,ex['terminal']),('referenced_post',2,ex['post_ss_referenced']['p_batt_terminal_mW'])]:
  # Conditional bound: all power crosses the counted cell terminals, |V| <= OCV
  # under passive discharge. No assumption of equal sharing is needed.
  cap=n*10*ex['cell_V']
  current_bound.append(dict(variant=v,Z0_id=ex['id'],state=state,n=n,OCV_V=ex['cell_V'],archived_terminal_mW=p,TB6_strict_upper_mW=cap,at_least_one_required_mA_lower_bound_truncated=int(p/(n*ex['cell_V'])*1000)/1000,compatible_if_same_boundary=p<cap))
assert len(current_bound)==4 and not any(r['compatible_if_same_boundary'] for r in current_bound)
events=[{k:r[k]for k in ['id','inputs','min3_V','status','one_event_in_1s_mean3_mW','actual_model_3_uJ','load_minus_terminal_uJ']}for r in S['events']]
assert Counter(e['status']for e in events)=={'FAIL_MARGIN':2,'FAIL_3V':6}
surges=[dict(case=s['id'],**d)for s in S['surges']for d in s['branch']]
assert len(surges)==16 and not any(x['absolute_all_direction_lt10']for x in surges)
worst={k:max(surges,key=lambda t:t[k]) for k in ['fwd_mA','reverse_mA','positive_uC','positive_A2s']}
for k,k2 in zip(worst,['peak_positive_mA','peak_reverse_abs_mA','positive_integral_uC','positive_A2s']):
 z=E['stress_gap']['maxima_with_provenance'][k2]
 assert z['fixed_id']==worst[k]['case'] and z['cell_tag']==worst[k]['cell'] and abs(z[k2]-worst[k][k])<=1e-6
aggregate=[]
for q in Z['historical_domains']:
 if 'avg155_burst' in q['id']:aggregate.append([q['id'],q['vmin']])
assert len(aggregate)==4 and all(x[1]<3 for x in aggregate)
domains=Z['reconciliation']['master_B_y1_02']
assert abs(domains['direct3']+domains['planeVSYS']+domains['load18']-domains['useful'])<.001
tf=Z['reconciliation']['fixed_FW_estimate']
assert domains['direct3']==155 and domains['load18']==35
power=dict(source='I10 reconciliation + historical_domains, I11 events / surges, I06 stress_gap. Historical model and algebra only.',reconciliation=dict(case=domains['id'],direct3_mW=155,load18_mW=35,VSYS_mW=domains['planeVSYS'],useful_mW=domains['useful'],LDO_loss_mW=domains['LDO_loss'],terminal_mW=domains['terminal'],ideal_source_mW=domains['ideal'],FW_plane_estimate_mW=tf['domain_3_vsys_plane_a_hardware_cuttable_lt_6us']['prefault_active_mW'],FW_effective_mW=tf['domain_4_total_effective_load_vs_battery_input']['total_effective_system_load_prefault_mW'],limit='3V3直载与U4总输出、三域有效功率、电池端和理想源分开。1V8经U5时不得把U4输出重复计入。模型带光学假负载，额定估值用全开，A0无显示，不能预扣光学负载作真实节省。独立源、夹位和转换余量待同版实测。'),
 TB6=dict(rule='每支路双向绝对峰值严格小于10 mA。任何方向触线即失败。未经负责人裁定不缩窄窗口或改测点。',fixed_record_failures=16,worst_by_statistic=worst,conditions=S['bounce'],surge_note='固定电容假设、时延600 ns、10 nH、正向积分跨四次闭合。最大正向峰值与最大正向电荷及I²t分属不同工况。反向子项小于10 mA不能覆盖正向。禁止把支路峰值直接指定为电芯端或单触点规格。',terminal_necessary_condition=current_bound,
 derivation='条件推导。若TB6覆盖供电全时段且测点等同这些电池端，仅被动放电，V端≤给定OCV，则 P端=ΣViIi < N·OCV·10mA。至少一支路的峰值≥P端/(N·OCV)。适用于同一边界的瞬时值或其时间均值，无需假设均流。post为原模型参考值，不宣称稳态。若测点不同或有其他能量源，需逐点重新对齐，此必要条件不得直接当作实测。',
 consequence='在上述边界下两种候选既有持续点都无解。另有与模型无关的必要上限，3.2 V 双电池时严格低于64 mW，4节时低于128 mW。即使无损，单靠重排芯片也无法持续满足170 mW负载。储能只能搬移有限时窗。保留原门禁，先由中央核对节点、方向、计时与持续服务要求。'),
 voltage=dict(archived_I11=S['test'],fixed_points=events,margin_fail=2,below_3V=6,older_avg155_burst_id_and_minV=aggregate,limits='8个事件均为OD。307 mW老化点仍按原FAIL_MARGIN处理。combined同时变化OCV、温度和内阻。不可把OD瞬态移给PP，或用低平均功率覆盖单次峰值。旧库重定义及瞬态工作点回退待独立环境复核。'),
 necessary='每个事件前缀同时满足各轨瞬时下限、裕量与∫(负载+损耗−端功率)dt ≤ 可释放储能−保留量。先锁定参考面、源、回流和时钟。负载减端功率不是电容实测。禁止把独立电容模型与3V3事件拼接。',
 unknown_actual={k:U for k in ['rail_joint_traces','sustained_mW','peak_duration_and_repetition','cold_aged_SOA','cell_identity_by_slot','effective_capacitance','PVT_delay','physical_thermal_margin','TB6_node_equivalence']},physical='NOT_RUN',independent='NOT_RUN',new_simulation=False)
# Conditions and drawing screens. The host recommendation is a source-size requirement.
for k,t in obj('TABLE_READS.json').items():
 assert t['sha256']==obj('DOCUMENT_PROBES.json')[k]['raw_sha256'] and all(v['rc']==0 for p,v in t.items() if p.isdigit())
board_short=sizes['PCB1']['XY_sample_span_mm'][1]
screens=dict(
 discrete=dict(part='BQ25170DSGR',source='charger + lifecycle_C',decision='保留为比较基准。四个本地充电通道已有接口基础，保护、温感、反灌、充电终止和电芯限值仍须分别验证。'),
 pmic=dict(part='BQ25120AYFPR',source='pmic + lifecycle_P vs chip',single_cell_channels=1,independent_needed=4,SW_DC_max_recommended_mA=300,MCU_single_supply_min_recommended_mA=500,shortfall_to_host_source_recommendation_mA=500-300,decision='淘汰单片包办四路或单独以其降压输出供现有主控的直接替换。独立电芯端不足，单电源供电能力也不符。500 mA是供电建议，非持续耗电。多片加外部稳压会重新引入均流、启动态、I²C寻址、掉电默认值和共因故障。0.4 mm DSBGA的扇出与检测未获普通通孔证明，不从集成度推断面积或良率。'),
 module=dict(part='ESP32-S3-MINI-1-N4R2',source='module pp3,9,10,28,42,45 vs I03 PCB1 Edge.Cuts',nominal_mm=[15.4,20.5,2.4],tolerance_mm=[.2,.2,.15],minimum_projected_width_any_flat_rotation_mm=15.2,minimum_excess_over_PCB1_width_mm=round(15.2-board_short,3),body_thickness_min_mm=2.25,decision='淘汰现有主板内平贴直换。对于任意平面角，短方向投影为a|cosθ|+b|sinθ|，下界为短边。即使忽略天线净空和焊盘，最小短边仍超限。模块可减少独立射频匹配开发，但不证明供电、引脚、音频时钟或天线可复用。开发载板仅作为待批协议替身，不能替代整机。'),
 native_eda=dict(source='EDA_DOCUMENT.json + ME.native',benefit='优先用KiCad 9的sch erc、pcb drc --schematic-parity和--exit-code-violations检查同版工程。自研脚本限于跨候选来源、产品门禁、插合编号和预算。',boundary='文档能力与旧KiCad/FreeCAD见证独立记录。当前PATH未定位CLI，外部官方页本地GET未取得有效原文哈希。原生执行NOT_RUN。后续须锁定程序、库、项目、排除项和规则。工具无违规仍不证明接触次序、公差、负载实测或保护独立。'))
issues=[dict(uid=t['uid'],MPN=t['MPN'],max_body_Z_mm=t['max_height_component_mm'],vs_X1_mm=t['delta_component_minus_old_mm'],sources=t['source_keys']) for t in E['dimension_links']if t['result']=='RECHECK_HEIGHT' and t['variant']==V[0]]
nrnd=sorted(u for u,t in od.items()if t['exact_MPN']=='MMDT3906V-7')
assert len(issues)==10 and len(nrnd)==4 and all(pp[u]['exact_MPN']=='MMDT3906V-7'for u in nrnd)
mechanical=dict(historical_only='ME from I03.objects. Edge point span is a static read, PCB3 arc extrema not certified. No native run or placement.',stage_mm=sizes,OD_X1_height_reviews=issues,PP='未取得PP同版位置。不得复制OD干涉结论。',NRND_shared=nrnd,
 fit=dict(native_previous=me['native']['pairs'],strict_0p05=me['native']['strict_0p05'],available_slot_mm=me['native']['stroked_slot_mm'],required_slot_mm=me['native']['required_mm'],WSON_0p8_residual_mm=me['Z_margins_for_0p8_WSON_mm'],process=me['DFM'],interpretation='0.040 mm是含线宽的庭院间隙，非铜间隙或实体碰撞。0.85 mm槽小于0.87 mm所需宽度，单靠居中无法满足两侧各0.05 mm。ME示例0.30/0.50孔径与盘径，I09的0.20/0.40预询另案，不得互证。'),
 thermal='ME.thermal 的520 ms损耗不等于稳态皮温，工况不跨用。G26 ≤41°C 未实测，APG历史−0.080 mm WC仍OPEN。保护及充电热源、皮肤、软排与接触热阻需同工况。')
print('TB6',[(p['variant'],p['state'],p['TB6_strict_upper_mW'],p['at_least_one_required_mA_lower_bound_truncated']) for p in current_bound])
print('Old Z1 failures',len(surges),Counter(e['status']for e in events),'no new simulation')
print('Board XY samples',[(k,v['XY_sample_span_mm'])for k,v in sizes.items()],'OD height reviews',len(issues),'NRND',nrnd)
