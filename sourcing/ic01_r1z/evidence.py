"""Executable sourcing delta over the fixed Y0/Y1 and X0/X1/X2. Works offline given the indexed documentary probes."""
from ledger import *
assert len(q['rfq_groups'])==5
pack=checked(3,parent,q['owner_manual_dispatch_pack'])
rr=[{k:a[k] for k in ('rfq_id','item_description','associated_gates','bom_ids','qty','status','blocking_evidence_missing','me02_hard_mechanical_limits_mm','dispatch_pack_section') if k in a} for a in q['rfq_groups']]
assert all(t['status']=='BLOCKED_WAIT_SEND' for t in rr)
for t in rr:t.update(sent=False,reply_in_evidence=False,firm_offer=UNKNOWN,share='NONE')
cells=['LP400718','GRP220535','GRP220550']
def cellset(name,d,b):
 assert sum(d)==4 and sum(i*j for i,j in zip(d,[40,31,47]))==int(name[-3:])
 return dict(variant=name,installed=dict(zip(cells,d)),requested_samples_not_order=dict(zip(cells,b)),excess_at_sample_qty=dict(zip(cells,[a-v for v,a in zip(d,b)])),actual_taxed_CNY=UNKNOWN,order_qty=UNKNOWN)
packrows=[cellset('PACK-142',[2,2,0],[5,4,0]),cellset('PACK-149',[1,2,1],[5,4,2])]
# Read only the fixed 00 Y1 data and verify the source log bytes against that record.
cases=[]
for k,t in Y1['part_b_cloc_extreme_dcbias_cases'].items():
 for tag in ('log','netlist'):
  assert sha(prev(0,t[tag+'_rel']))==t[tag+'_sha256']
 assert (t['v_lr_V'],t['temp_C'],t['l_pogo'],t['tpd_ns'],t['rc'])==(4.35,60,'10n',600,0)
 cases.append({k:t[k] for k in ['case_id','c_loc_eff','c_bus_per_side','max_single_branch_abs_reverse_peak_mA','fwd_lr_peak_mA','log_sha256']})
peak=max(t['fwd_lr_peak_mA'] for t in cases)
rev=max(t['max_single_branch_abs_reverse_peak_mA'] for t in cases)
assert (peak,rev)==(1747.132,3.8729)
url1='https://www.grepow.com/wearables/smart-glasses.html'
url2='https://li-polymer-battery.com/3-7v-rechargeable-li-polymer-battery-lp400718-40mah-without-protection-circuit/'
specs=[
 dict(part=cells[0],source=url2,level='SUPPLIER_CATALOG',nominal_mAh=40,nominal_V=3.7,continuous_mA=40,charge_standard_mA=20,public_sample_min=5,catalog_T_W_L_mm=[4,7,18],RFQ_incl_PCM_limit_T_W_L=[4.10,7.60,19.5],issue='Product title excludes protection, table indicates protection. Confirm PCM configuration, thresholds, external BQ29700 compatibility, tabs, swelling, lead and lot. Domestic three-piece supply unproved.'),
 dict(part=cells[1],source=url1,level='MANUFACTURER_CATALOG',nominal_mAh=31,charge_limit_V=4.35,catalog_C=2,catalog_T_W_L_mm=[2.38,5.6,35],RFQ_incl_PCM_limit_T_W_L=[2.50,5.75,39.2]),
 dict(part=cells[2],source=url1,level='MANUFACTURER_CATALOG',nominal_mAh=47,charge_limit_V=4.35,catalog_C=2,catalog_T_W_L_mm=[2.38,5.6,50],RFQ_incl_PCM_limit_T_W_L=[2.75,5.75,51.5])]
for t in specs:
 t['nominal_geometry_difference_only_mm']=[round(a-b,3) for a,b in zip(t['RFQ_incl_PCM_limit_T_W_L'],t['catalog_T_W_L_mm'])]
 t.update(full_assembly_XYZ_mass=UNKNOWN,pulse_SOA=UNKNOWN,DCIR_life_grid=UNKNOWN,verified_MOQ=UNKNOWN)
 if t.get('catalog_C'):
  scale=t['catalog_C']*t['nominal_mAh'];t.update(catalog_scale_mA=scale,ratio_137mA_to_scale=round(137/scale,3),hypothetical_LR_max_to_scale=round(peak/scale,3))
ic=obj('PRIMARY_DOCUMENT_PROBES.json')['TI_TLV9024_TLV9034_SNOSDA3H']
assert ic['sha256']==sha(raw(3,ic['path'])) and len(ic['timing_page_probes'])==4
r=obj('YAGEO_VALUES.json')
assert len(r)==11 and all(t['identical_bytes'] and len(t['metric'])==3 for t in r.values())
Dg=dict(date='2026-12-12 Asia/Shanghai',task=task,inputs='FIXED_INPUT_INDEX plus raw95 SHA and blob in QUANTITY_AUDIT. No Z peer files.',public_source_policy='Catalog pages, parsed PDFs or manual manufacturer drawing readings as indexed. Search/display time independent of publication date. No quote inferred. No private files uploaded.',
 rfq=dict(authorization=q['authorization_basis'],dispatch=pack,preflight=dict(status='BLOCKED / WAIT_SEND',get_profile='Gmail connector not connected',search_email_ids='Gmail connector not connected',sender='No approved sender/account established in fixed pack or active connection',recipient='No authorized paired sender and verified destination for dispatch. No contact by alternate channels.',counts_scope='R1-X record and evidence available in this task only. External inbox outside connection UNKNOWN.',sent=0,replies_on_record=0,binding_offers=0,attachments=0,orders=0,paid_CNY=0),groups=rr),
 cell_evidence=dict(sets=packrows,specs=specs,priority='PACK-142, PACK-149 only a separate conditional comparison. Capacity arithmetic is not delivered energy, nor permission for a change of charge chain.',
  fixed_model=dict(boundary='4.35 V LR, 60 C, Lpogo 10 nH, 600 ns assumed, two different Cbus conditions. No re-run or new peer result.',cases=cases,max_LR_forward_mA=peak,reverse_max_across_branches_and_cases_mA=rev,interpretation='Scale ratios only. No assignment of current to a cell solely from the branch label, no peak-duration inference from maxima. 2C provides no short-pulse or reverse-charge guarantee. Reverse trace cannot bound forward stress.'),
  missing=dict(SOC_pct=[100,50,20,5],temperature_C=[0,25,45,60],life='fresh, aged and low temperature after cycling incl lot spread and pack PCM/contact contributions',pulse='RFQ 137 mA class 3-10 ms and 50-200 ms, droop, recovery, duty, heating, repeated exposure and life. Also require actual sub-ms bounce waveform, I²t, charge direction, contact/PCM/MOSFET and branch SOA before signoff. These extra internal gaps have not been sent.',method='Require delta V / delta I at specified time with preconditioning, sense points and limits. No substitution by 1 kHz AC ESR or a scalar C-rate.'),gate='BLOCKED / WAIT_EVIDENCE'),
 comparator=dict(MPN=['TLV9022DSGR','TLV9032DSGR'],document=ic['path'],sha256=ic['sha256'],locator='SNOSDA3H §5.10 p12 dual x2. §5.12 p14 is quad x4. p18 typical curves.',conditions='VS 5 V, VCM VS/2, TA 25 C, CL 15 pF, RP 2.5 kOhm for OD, VID ±100 mV stimulus per table',typ_ns=dict(HL=100,LH_push_pull=115,LH_open_drain=150),max_column='blank at these timing rows',low_overdrive_10_20mV_PVT_MAX_ns=UNKNOWN,gate='BLOCKED. Obtain guaranteed bounds both edges at actual VCM/slew, rail, T, load and pull-up, including low overdrive and propagation through chain. 600 ns model is not a production bound. PP output and ESD path need separate treatment.'),
 cloc=dict(MPN='GRM155R61A106ME44D',listing=sources['GRM155R61A106ME44D'],mirror=obj('ME44_SOURCE.json'),design_pcs_each_variant=2,listed_nominal_uF=10,lower_tolerance_only_uF=8,legacy_screen_uF=4.7,necessary_retained_fraction_after_tolerance=4.7/8,screen_only='4.7/(10*0.8), no independent stacking of correlated tolerances. Obtain exact order-code bias/temperature/signal frequency/amplitude/aging envelope and ESR/ESL with lot data. No sister suffix substitution. Models of 1 and 1.5 uF too are sensitivity cases only.',effective_uF_at_4p2_4p35V_60C=UNKNOWN,gate='BLOCKED'),
 ordinary_through_via=dict(source='https://jlcpcb.com/capabilities/Capabilities',level='Public FR4/Multilayer capability only, no project approval',RFQ='0.80 mm 6L ENIG PCB1/2 and 4L PCB3, WSON 0.50/0.65 pitch, via pad/hole 0.40/0.20 mm, 0.125 stencil. No POFV or HDI.',public_mm=dict(board_0p8_tolerance=0.1,multilayer_min_hole=0.15,preferred_hole=0.20,via_min_pad_diameter_increment=0.10,preferred_increment=0.15,via_hole_to_hole=0.20,inner_via_hole_to_copper=0.20,multilayer_1oz_trace_space=[0.09,0.09],mask_bridge_reference=0.10),qualification='0.20/0.35 special cost option gets no credit. Mask color/registration and 0.085 web unconfirmed. No HASL on 6L per capabilities. Stack-specific service and yield require written acceptance.',
  geometry='Adjacent coaxial via pair at 0.50 pitch only. Hole edge gap = pitch - hole. Outer gap = pitch - pad. Intervening 1 oz trace needs at least 3 x 0.09. No judgment on other staggered layouts.',
  necessary_pair_tests_mm=[dict(pad=pad,hole=hole,ring=round((pad-hole)/2,3),hole_gap=round(.5-hole,3),outer_gap=round(.5-pad,3),room_for_one_trace=.5-pad>=.27) for pad,hole in [(.4,.2),(.5,.3)]],
  missing='EPAD tent/plug, stencil, annular tolerance, reverse pad relief, mask, on-board escape, ENIG stack confirmation, coupons, tax/freight/lead time and price. A 0.040 mm courtyard distance has different semantics from copper clearance.',binding_quote_CNY=UNKNOWN,gate='BLOCKED'),
 verdict='WAIT_EVIDENCE. Model, primary specification, independent native validation NOT_RUN and physical NOT_RUN remain separate.')
dump('Z1_RFQ_AND_SAFETY_EVIDENCE.json',Dg)
print('PASS checks, 5 wait send, Y1 LR/rev mA',peak,rev,'C fraction',Dg['cloc']['necessary_retained_fraction_after_tolerance'],'DFM',Dg['ordinary_through_via']['necessary_pair_tests_mm'])
