"""Version-specific electrical contradictions. No circuit execution or automatic substitution."""
from fixed import *
def conflicts(trace,y):
 a=next(r for r in y if r['refdes']=='U38')
 x0=json.loads(read(2,a['source_commit'],a['source_path'],a['source_blob']))
 delta={r['ref']:r for r in x0['k2_refdes_delta_rows']}
 mx=ax(10,'Z1_DFM_CLEARANCE_AND_THERMAL_DELTA.json')['critical_mapping_conflicts']
 raw=ax(11,'QUANTITY_AUDIT.json')['raw95']
 price={r['bom_id']:r['mpn'] for r in rows(read(3,raw['commit'],raw['path'],raw['blob']))}
 lib='power_validation/lib/halo_ic01_r1r_portable.lib'
 deck='power_validation/netlists/y1_02_od_b170_155mW_step4ms_ctrl.cir'
 L=aux(5,lib);D=aux(5,deck)
 def selected(b,ids):return {str(i):b.decode().splitlines()[i-1] for i in ids}
 st=selected(L,[67,86,87,88,90,91,92,111,114]);case=selected(D,[8,9,57])
 assert 'R1_VAL=11.5k R2_VAL=49.9k' in st['67'] and 'vsys_sns' in st['92'] and 'vref2v5_f1' in st['92'] and 'R1_VAL=11500.0 R2_VAL=49900.0' in case['57']
 assert 'n_ref2' in case['9'] and '2.500000' in case['9']
 T=obj('TI_IDENTITY_PROBES.json')
 assert all(t.get('status')==200 and all(t['terms'].values()) for t in T.values())
 T['tps3840']['doc_id']=['SNVSB03E']
 m='TI_TLV9024_TLV9034_SNOSDA3H'
 info=ax(11,'PRIMARY_DOCUMENT_PROBES.json')[m]
 ti=read(3,info['commit'],info['path']);assert sha(ti)==info['sha256']
 T['tlv9022']=dict(source=blob(ti),doc_id='SNOSDA3H',sha256=sha(ti),pages=[4,38,59])
 ids={'U38':'U5-05S','U39':'U5-05U','U40_G12':'U5-Q03','R_SHED_V1':'U5-05Q','R_SHED_V2':'U5-05Q'}
 design={
 'REF35250YBHR':dict(doc='ref35',pages=[3,31,34],function='2.5 V voltage reference',package='YBH 4 balls',pins='A1 VREF, A2 VIN, B1 GND, B2 EN'),
 'TPS3840DL30DBVR':dict(doc='tps3840',pages=[3,4,33,48],function='3.0 V nominal threshold, open drain active-low reset. No reference output.',package='DBV 5',pins='1 RESET, 2 VDD, 3 GND, 4 MR, 5 CT'),
 'TPS3840PL18':dict(doc='tps3840',pages=[3,4,30,35,48],function='stem only, 1.8 V threshold code, push-pull active-low, VDD sensed. Does not establish ordering suffix.',package='DBV 5 in cited family table',pins='1 RESET, 2 VDD, 3 GND, 4 MR, 5 CT'),
 'TLV9022DSGR':dict(doc='tlv9022',pages=[4,38,59],function='dual open-drain comparator',package='DSG 8 plus thermal pad',pins='1 OUT1, 2 IN1-, 3 IN1+, 4 V-, 5 IN2+, 6 IN2-, 7 OUT2, 8 V+')}
 for n,thr,p in [('25',2.33,21),('12',1.12,20)]:
  design['TPS3808G'+n+'DRVR']=dict(doc='tps3808',pages=[3,4,p,30,33],function=f'Open-drain reset, separate sense input, nominal threshold {thr} V',package='DRV 6 plus thermal pad, outline revision to be tied to lot',pins='WSON column: 1 VDD, 2 SENSE, 3 CT, 4 MR, 5 GND, 6 RESET')
 pairs={'U38':['TPS3840DL30DBVR','REF35250YBHR'],'U39':['TLV9022DSGR','TPS3808G25DRVR'],'U40_G12':['TPS3840PL18','TPS3808G12DRVR']}
 conclusions={
 'U38':'Y0 calls for a VSYS to VREF_2V5 source but names a reset-only IC. No VREF pin. X1 and old U5-05S point to a reference in a different footprint. The ideal source in Y1 line 9 does not instantiate U38. Fix reference role, supply, enables, net and land pattern before any part decision.',
 'U39':'Y0 combines an 8-pin comparator name with 6-pin WSON. The legacy monitor instance uses the 2V5 rail and distinct RESET/VDD. X0 requires B.Cu while X1 records F.Cu. Verify monitor/divider vs POR architecture, pin map, reset delay, side and output net.',
 'U40_G12':'A five-pin push-pull, supply-sensing reset family cannot be treated as the six-pin open-drain separate-sense monitor on the historical 1V25 rail. PL18 is incomplete. Verify polarity, shared output drive, POR timing and CT pin.',
 'R_SHED_V1':'Top arm VSYS to VSYS_SNS. The board and model reference different voltage domains. Pin 1/2 order evidenced only for the board. Do not replace one resistor in isolation.',
 'R_SHED_V2':'Lower arm VSYS_SNS to GND. Pair both arms with the actual U19 negative input and feedback path. Susumu text contains alternatives, no per-position order authority.'}
 records=[]
 for ref,k in ids.items():
  key='PCB1:'+ref;r=next(a for a in y if a['uid']==key)
  if ref in pairs:
   assert key not in trace and pairs[ref][1] in price[k]
   detail=dict(choices=pairs[ref],fixed_ME=mx[key],ME_X0_delta=delta.get(ref,'NO_NAMED_DELTA'),symbol_pin_net=U,missing='No instance at this reference in fixed staging. No pin-level K2 schematic established.')
  else:
   j=int(ref[-1]);tr=trace[key];assert tr['crosscheck']=='MATCH'
   detail=dict(choices=[tr['values_pcb_sch_net'][0],['11.5k','49.9k'][j-1]],symbol_pin_net=tr,model_lines=[67,85+j,88,92])
  records.append(dict(id=ref,uid=key,variants=['OD-367','PP-363'],status='CONFLICT_OPEN',Y0_verbatim=r['exact_mpn_or_unknown'],Y0_parameters=r['net_or_params'],legacy_bom_id=k,legacy_string=price[k],evidence=detail,disposition=conclusions[ref],selected_MPN=U,selected_value=U,owners=['00 electrical authority','04 body/side and tolerance','05 orderable identity','central pin required']))
 assert trace['PCB1:U19']['pin_net_function_type']['2'][0]=='VREF_1V25' and trace['PCB1:U19']['pin_net_function_type']['3'][0]=='VSYS_SNS'
 def ratio(v,r1,r2):return round(v*(1+r1/r2),7)
 return dict(task=task,groups=records,part_comparison=design,documents=T,source_map=dict(Y0=pins[5],ME_X0=a['source_blob'],ME_Z1=blob(aux(10,'Z1_DFM_CLEARANCE_AND_THERMAL_DELTA.json')),raw95=raw,formal='FACT_01_SOURCE_INDEX.json / board_files / PCB1',library=dict(blob=blob(L),lines=st),deck=dict(blob=blob(D),lines=case)),
 divider=dict(equation='Ideal unloaded crossing Vref*(1+Rtop/Rbottom). Comparison of documented pairings only. Ignores hysteresis, input bias, tolerance and dynamic filtering. No simulated or guaranteed threshold.',board_U19=trace['PCB1:U19'],board_hysteresis=trace['PCB1:R_SHED_HYS']['values_pcb_sch_net'],board_nominal_net_label_V=1.25,model_2V5_input_V=2.50,board_pair_kOhm=[20,13.7],model_pair_kOhm=[11.5,49.9],board_ideal_V=ratio(1.25,20,13.7),model_ideal_V=ratio(2.5,11.5,49.9),mixed_board_pair_2V5_V=ratio(2.5,20,13.7),mixed_model_pair_1V25_V=ratio(1.25,11.5,49.9),root='Two distinct reference domains explain the near match in ideal crossings. Historical names and similar target do not prove the populated pair. Freeze the U19 input net and resistor pair together.'),
 authority='No substitutions, no released netlist. Device pin maps are alternatives, never transferred to an unknown board instance.')
