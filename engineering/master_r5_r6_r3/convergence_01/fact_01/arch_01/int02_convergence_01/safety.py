"""DEC-191 A1/A2. Evidence transforms only. Never starts circuit simulation or instrumentation."""
from native import *
def regs():
 sc=doc('s4/SAFETY_CONTRACT_DRAFT.json')['separated_safety_regimes_draft']
 ds=[
 ('Cell tabs on both sides of any PCM plus switch branch, into cell negative. Keep intentional USB event tagged separately.','Capture both signs and charge through recovery. Reverse-only never clears peak.'),
 ('Out of each pack and corresponding switch through full service, including startup in parallel peak record.','Do not use legacy 100 kS/s for a 100 kHz band. Proposed >=500 kS/s on band-limited slow channel with characterized stop band. Keep fast channel independent.'),
 ('Forward at every branch plus simultaneous individual contact and FET observations for stress transfer.','Integrate clipped positive and negative portions separately and i²dt per closure and whole train. 1 MS/s long burst envelope alone misses fast edges.'),
 ('Each cell current negative in charge, simultaneous VBUS, TS, ISET and OUT. Capture attach, removal and recharge, not only CV.','Slow thermal and AC stability records need separate anti-alias filters. Keep fast event channel. Include VBUS backfeed, absent thermistor, open and short, aged PCM and all four slots.')]
 out=[]
 for i,x in enumerate(sc):
  assert x['regime_id'].startswith('SC-0'+str(i+1)) and x['approval_status']=='DRAFT_WAIT_APPROVAL'
  out.append(dict(id=x['regime_id'],base='s4/SAFETY_CONTRACT_DRAFT.json#/separated_safety_regimes_draft/'+str(i),status=x['approval_status'],node_sign_delta=ds[i][0],window=x['time_window'],envelope_proposal_only=x['operating_envelope_soc_temp_age_pvt'],legacy_instrument_proposal=x['measurement_bandwidth_sampling_and_error'],acceptance_delta=ds[i][1],approved_exceptions=[],action='WAIT_EVIDENCE'))
 z=doc('evidence')['stress_gap']['Z_records']
 assert len(set((i['fixed_id'],i['cell_tag']) for i in z))==len(z)==16
 assert all(not i['absolute_lt_10mA'] and i['peak_positive_mA']>=10 for i in z)
 # max >= integral(i+^2)/integral(i+) for any bounded waveform, regardless of sampling of its peak
 q=[]
 for j in z:
  lower=j['positive_A2s']*1e9/j['positive_integral_uC']
  assert lower<=j['peak_positive_mA']*1.001
  q.append(dict(id=j['fixed_id'],branch=j['cell_tag'],forward_peak_mA=j['peak_positive_mA'],reverse_mag_mA=j['peak_reverse_abs_mA'],aggregate_ratio_lower_mA=round(lower,5),over_even_from_moments=lower>=10,status='FAIL'))
 p=[]
 for r in doc('s3/POWER_FEASIBILITY.json')['recalculation_vs_archived_power_references']:
  n=r['N'];u=r['V_ocv_V'];P=r['archived_P_term_mW'];assert u==3.2 and n in (2,4)
  # Equal support is the most optimistic utilization. Storage draw expressed per ms for arbitrary dwell.
  lim=n*u*10
  p.append(dict(ref=r['ref_id'],branches=n,terminal_mW=P,upper_exclusive_mW=lim,peak_at_least_mA=round(P/n/u,6),minimum_branch_count_if_same_ceiling=math.floor(P/(10*u))+1,ideal_other_source_or_net_buffer_depletion_strictly_above_uJ_per_ms_if_held=round(P-lim,5),status='INCOMPATIBLE_IF_SAME_BOUNDARY'))
 return dict(standing='Each branch max |I| <10 mA. No window/charging/direction carve-out granted. 16/16 historical FAIL. No reference-point substitution.',regimes=out,history=q,moment_basis='Y/Z historical switch branch, not a measured tab/contact. Since i+² <= max(i+) i+, divide A²s by positive coulombs. Rounded input consistency screen only. Positive Q and I²t use the same full train. No independent experiment.',bounds=p,basis='Battery-only passive discharge V_i <=3.2 V. sum V_i I_i < N*32 mW. For a sustained equivalent demand elsewhere, lost energy must come from other sources. Table does not modify historical terminal demand or infer actual dwell. A0 has no display. Do not pre-credit removal of modeled 35/1 mW optical load.',requested_measurement=dict(status='S0 PLAN_ONLY NO ENERGIZING',targets=['A0 actual no-display idle and low battery shutdown','audio plus RF wake and burst, permitted service, shed and safe recovery','camera load only as separately approved surrogate, no images','USB charge, single-side removal and repeat bounce at SOC mismatch'],simultaneous='4 signed terminal pairs, 4 switch branches, VSYS and rail loads, contact marks, HW_SHED_N, VBUS, synchronized trigger, pre/post storage voltage and skin/cell temperature. Retain SKU, lot, pack age, SOC, raw traces, bandwidth/deskew/calibration and hashes. No combined gauge substitutions.',instrument_delta='100 MS/s gives 10 ns spacing, not 5 ns. Use >=200 MS/s and >=20 MHz as proposed starting floor, with measured impulse response and sufficient anti-alias suppression. Verify convergence against fastest edge and shorter pulses. Preserve asynchronous maxima without dead time. Reject clipping, offsets left unbounded, misalignment or missing events.',criterion='Bound max(abs(samples)) + amplitude uncertainty + missed-edge bound + bandwidth/fixture error strictly below 10 mA at every applicable branch. If a verified slew bound S exists missed nearest-sample error <= S*(Ts/2 + jitter). Otherwise UNKNOWN. No averaging or confidence claim in lieu of safety proof. Reconcile integral powers including net storage and losses within error.',actual_load_mW=U,authorization='Requires node/window decision, qualified SOA and separate instrument/physical safety approval.'))
def slots():
 sources=obj('PUBLIC_READS.json')
 assert all(sources[k]['result']=='BYTES_READ' for k in ('bq25170','bq2970','csd85301q2'))
 bb={b:read(b) for b in ('PCB1','PCB2','PCB3')};out={}
 for ch in doc('ARCH')['charge']['channels']:
  tag=ch['tag'];b,r=ch['charger'].split(':');p,f=[y.split(':')[1] for y in ch['external_protection']]
  _,fs,on,seg=bb[b];prot=fs[p];fet=fs[f];chg=fs[r];base=tag[1]=='B';expect='BQ29700DSER' if base else 'BQ29703DSER'
  assert prot['value']==expect and fet['value']==fet['mpn']=='CSD85301Q2' and chg['value']==chg['mpn']=='BQ25170DSGR'
  def net(k):return k+'_'+tag
  def resistor(k):
   x=fs[net('R_'+k)]
   assert pmap(x)=={'1':net(k),'2':'GND'} and x['value'].endswith('k_1pct')
   return float(x['value'].split('k_')[0])
  ri,rv=resistor('ISET'),resistor('VSET')
  assert (ri,rv)==(ch['RISET_kohm'],ch['RVSET_kohm']) and pmap(chg)['3']==net('NTC')
  assert pmap(prot)==dict(zip('123456',['',net('G_CHG'),net('G_DSG'),net('BAT')+'_N',net('BQ_BAT'),net('BQ_VM')]))
  assert pmap(fet)==dict(zip('123456',['GND',net('G_CHG'),net('PROT_MID'),net('BAT')+'_N',net('G_DSG'),net('PROT_MID')]))
  assert fs[net('R_VM')]['value']=='2.2k' and pmap(fs[net('R_VM')])=={'1':net('BQ_VM'),'2':'GND'}
  ip=[round(k/(ri*t),5) for k,t in [(270,1.01),(300,1),(330,.99)]]
  assert ip==ch['fast_charge_calc_mA_min_nom_max'] and ip[0]>10 and ip[2]<50
  vs=ch['policy_V'];lo,hi=[round(vs*t,5) for t in (.992,1.008)];assert [lo,hi]==ch['regulation_range_if_full_T_accuracy_V']
  m=prot['mpn']
  def check(j):
   ov={'BQ29700DSER':4.275,'BQ29703DSER':4.425}[j]
   return dict(part=j,ovp_0_60V=[round(ov-.020,4),round(ov+.020,4)],separation_OVPmin_minus_REGmax_mV=round((ov-.020-hi)*1e3,2),OVPmax_minus_REGmin_mV=round((ov+.020-lo)*1e3,2))
  scope=[net(k) for k in ('ISET','VSET','NTC','G_CHG','G_DSG','PROT_MID','BQ_VM','BQ_BAT')]
  graph={n:{d:dict(endpoints=sorted(nodes[n]),segments=ss[n]) for d,(_,_,nodes,ss) in bb.items() if n in nodes} for n in scope}
  assert len(on[net('ISET')])==2 and net('R_ISET')+'.1' in on[net('ISET')]
  out[tag]=dict(PCB=b,charger=r,protector=p,fets=f,pack142_research='LP400718' if base else 'GRP220535',ISET_kohm=ri,VSET_kohm=rv,current_mA=ip,charge_V=[lo,hi],hypothetical_TB6_charge_excess_at_min_mA=round(ip[0]-10,5),by_Value=check(expect),by_MPN=check(m),identity_conflict=m!=expect,evidence=graph,protector_pins=pmap(prot),fet_pins=pmap(fet),NTC_assembly_return_curve_limits=U,low_current_RC_on_listed_ISET=False,physical_release=False)
 assert sorted(t for t,vv in out.items() if vv['identity_conflict'])==['LR','RR']
 return dict(slots=out,critical='U10 and U25 Value 03 versus MPN 00. If populated per property 00 at 4.35 V setting, even upper OVP 4.295 V is below lower regulation 4.3152 V by 20.2 mV for common conditions. If 03, only 20.2 mV separation in opposite direction. This compares thresholds only, without path errors, delay, overshoot, cell maximum or PCM. Halt selection, obtain signed BOM and reconcile all views before any physical work.',limits=dict(bq2970='SLUSBU9I pp3-6. OVP ±20 mV at 0..60°C with 1.00..1.50 s delay. 00/03 UVP 2.800/2.300 V ±50 mV at 25°C, delay 115.2..172.8/16..24 ms. OCC -100 mV, OCD +100/+160 mV, ±15 mV at -40..85°C, delay OCC 6.4..9.6 ms and OCD 16..24/6.4..9.6 ms. Short 500±100 mV at 25°C, 125..375 us. V- relative VSS, not current thresholds.',csd85301q2='Correct S4 SLPS489 citation to SLPS521A pp1,3,9-10. Dual independent devices. Common drain intended only via PROT_MID pads 3/6. No copper segments there. At 25°C 2.5 V gate, 5 A per-device max 39 mOhm, neither min nor all-PVT. Even a conditional pair of 78 mOhm drops only 0.78 mV at 10 mA if constant. Cannot certify 10 mA trips or transfer to actual bias.',bq25170='SLUSDJ8A pp6,14,16,21. KISET 270/300/330 A ohm at 10..800 mA interior, ±1% resistor assumed from value not MPN. All four in <50 mA recommendation for extra ISET RC, two endpoints only. Need loop/noise, charge termination under concurrent load and passives signoff. Regulation ±0.8% Tj -40..125°C. Cell limits unknown. Charging current only conflicts if same node/time and actually delivered. No scope exception inferred.',TS='TS references charger ground. Verify NTC return independent of PCM switch, bias and offset if BAT_N floats. Open/short, cold/hot trips and hysteresis need exact NTC curve, mounting, tolerance, fault tests. TH_SKIN_L/R not pack thermistors. No numeric battery temperature guarantee.'),protection='Nominal Z train 0.605 ms shorter than even min OCC/OCD delay. Neither protection timer nor SCP proves fast limiting. Require signed PCM delay, independent single-fault isolation and terminal-referenced V/I(t), Vgs and SOA. No fault data, no credit.',configurations=doc('evidence')['cell_sets'],policy='PACK-142 priority, 2+2 not approved. PACK-149 1+3 has one excess HV and one vacant base class. No silent remap or changes.',cell_limits={k:{x:U for x in ('SOA_both_directions','DCIR','charge_ceiling','PCM','NTC','lot','swelling')} for k in ('LP400718','GRP220535','GRP220550')},required=doc('evidence')['DCIR_required'],status='WAIT_EVIDENCE')
if __name__=='__main__':
 a=regs();b=slots()
 print('Z historical fails',len(a['history']),'also bounded by Q/I2t inputs',sum(t['over_even_from_moments'] for t in a['history']))
 for k,c in b['slots'].items():print(k,c['protector'],c['current_mA'],c['by_Value'],c['by_MPN'])
 print('conditional sustained',a['bounds'])
 dump('SAFETY_AND_INTERFACE_DELTA.json',dict(task=task,A1=a,A2=b,S2='NATIVE_READBACK.json',A3_A4='INTERFACE_BUDGET.json'))
