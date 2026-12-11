from ledger import *
def dec(t):return D(str(t))
def money(t):return str(t.quantize(D('0.01')))
src={a['bom_id']:a for a in legacy};assert len(src)==95
ref=x1['digikey_300_rmb_cart_floor_audit']
core={t['bom_id']:dec(t['opt_cny']) for t in ref['permanent_digikey_core_breakdown']}
assert all(core[k]==dec(src[k]['line_cash_opt_cny']) for k in core)
conflict=['U5-05S','U5-05U','U5-Q03']
deferred=sum(core[k] for k in conflict)
assert deferred==D('106.34') and sum(core.values())==D('237.25')
adj=ref['k2_od_base_s3_minimum_penalty_rebalance']
L={a['lever_id']:a for a in x1['same_version_independent_levers']}
assert len(L)==10
block=next(v for k,v in L.items() if k.startswith('X1-L08'))
deltas=x0['delta_bom_mapping_rows']
asof=x1['executed_vs_conditional_summary']
hist=x1['strict_accounting_layer_separation_k2_od_base_v0_opt_cny']
onepass={'PCB':('29',0),'FPC':('30',0),'assembly_stencil':('31',-60),'rework':('39',0),'validation':('40',0),'domestic_freight':('41',0),'reserve':('42',0)}
assert hist['axi_surcharge_cny']==77.70
bridge=[];scenario_rows=[];order_model={};audit={}
# Qualify mismatches even where a family, pin count or coarse commodity group appears similar.
notes={'02':'RGT vs U2 RSV','07A':'Mixed XB5353A + 29703 line cannot buy BQ29700DSER by aggregate','12':'CW2015 vs U6/U21 BQ27427YZFR','17':'20DP and grouped 19B short names cannot prove tail exact pair','19A':'6x legacy vs 3x named connector on PCB, verify included FPC ends','19B':'No (51) exact pair confirmation, check 17 overlap','21':'RFANT3216120A5T vs 2450AT18A100E','05Q':'11.5k/49.9k vs R_SHED formal_val 20k/13.7k, resolve both before pricing','05S':'REF35250YBHR vs U38 TPS3840DL30DBVR / reference conflict','05U':'TPS3808G25DRVR vs U39 TLV9022DSGR / WSON-6 conflict','Q03':'TPS3808G12DRVR vs U40_G12 TPS3840PL18','05C':'5x legacy, 4x BAT54CT in Y0 plus 2x D_VDD_OR are RB521, price together with 05K only after reconciliation','05K':'Recheck count with 05C','05I':'Pooled, check 8 explicit 4K7 in R_CSA and R_COMP before claiming free reuse','05M':'C_U41_VDD retained, zero X0 delta does not establish coverage','23':'No C_SP_B purchase, pooled reel cash cannot be decomposed','05F':'Superseded X0 16 stage-2 plus other groups 4+2 separate','05R':'Follow variant split only, U39 unresolved','Q01':'Retire RUG price via X0, not an approved ECO','27':'LP400718 sample min 5, binding domestically delivered price absent','28':'GRP220535 sample 4 requested, no bound MOQ or quote','29':'No written acceptance of ordinary through via, no binding fab price','31':'60 of 160 included in consumables','36':'Dock separate from board charge IC count','39':'80 mandatory','40':'100 mandatory','42':'150 retained'}
for a in legacy:
 k=a['bom_id']; hits={t['group'] for t in groups if k+' design ' in t['Y0_legacy_token_matches_only']}
 bridge.append(dict(legacy_id=k,legacy_description=a['mpn'],old_design=a['qty_design'],old_buy_opt=a['buy_qty_opt'],old_buy_base=a['buy_qty_base'],old_cash_opt=a['line_cash_opt_cny'],old_cash_base=a['line_cash_base_cny'],old_type=a['price_type'],match_string_only=' | '.join(sorted(hits)) or UNKNOWN,review=notes.get(k[3:],'No transfer without same scope, demand, MOQ and delivered quote'),new_firm_cash=UNKNOWN,credit_CNY='0.00'))
table('RAW95_RECONCILIATION.csv',bridge)
for var,num,ind in [('OD',367,[0,2,3,4,5,6,8]),('PP',363,[1,2,3,4,5,7,8])]:
 key=var+'-'+str(num)
 budget=x0['k2_same_version_v0_baselines_before_channel_shifts']['K2_'+var+'_BASE_'+str(num-4)]
 stages=x1['k2_'+var.lower()+'_base_scenarios']
 base_cart=dec(budget['opt_digikey_cart_cny'])
 net=base_cart-sum(dec(t['dk_cart_removed_cny']) for t in L.values())
 rebal=net+(dec(adj['dk_added_cny']) if var=='OD' else 0)
 assert (net,rebal)==((D('298.86'),D('303.78')) if var=='OD' else (D('322.61'),D('322.61')))
 # Cart after quarantining conflicts only, not an estimate of the new cart.
 audit[key]=dict(raw=money(base_cart),after_shifts=money(net),with_historical_rebalance=money(rebal),unmapped_three=money(deferred),unverified_remainder=money(rebal-deferred),missing_to_300_even_if_remainder_eligible=money(300-rebal+deferred),new_cart=UNKNOWN)
 board=[t for t in groups if t['variant']==var];counts={t['group']:t['design_pcs'] for t in board}
 assert sum(counts.values())==stats[var]['design']
 assert counts['RC0201FR-074K7L']==8 and counts.get('RC0201FR-07220KL',0)==(4 if var=='OD' else 0)
 assert counts['BAT54CT-7-F']==4 and counts['FH35C-25S-0.3SHW(50)']==3
 assert not any('68KL' in k for k in counts)
 order_model[key]=dict(board_lines_or_unresolved_UIDs=len(board),board_mounts=sum(counts.values()),quoted_lines=0,unpriced_lines=len(board),firm_tax_inclusive_delivered_lab_CNY=UNKNOWN,alternative_AXI_CNY=UNKNOWN,actual_orders=0,paid_CNY=0,
  separate_example_USD_subtotal=stats[var]['partial_tier_USD'],overlap='Board 4 BQ25170, old dock 2 separate. Combine order demand only once after validation. Do not double charge QR sets vs connectors, or cells vs bare pads.',
  historical_X0_adjustments=[{k:deltas[j][k] for k in ['delta_id','bom_id','qty_design','buy_qty_opt','delta_vs_6d603068_rb_opt_cny','delta_vs_6d603068_rb_base_cny']} for j in ind])
 for column in ['opt','base']:
  fee='line_cash_'+column+'_cny'
  raw95=sum(D(t[fee]) for t in legacy)
  shifts=sum(dec(deltas[j]['delta_vs_6d603068_rb_'+column+'_cny']) for j in ind)
  prepaid=raw95+shifts+180
  assert prepaid==dec(budget[column+'_col_plus_180_lab_cny'])
  item={n:D(src['U5-'+k][fee])+w for n,(k,w) in onepass.items()}
  item['SMT_consumables']=D('60')
  item['overseas']=D(180)
  assert item['SMT_consumables']+item['rework']+item['validation']==240 and item['reserve']==150
  item['parts_and_other_incl_shell_dock_cells']=prepaid-sum(item.values())
  if var=='OD' and column=='opt':assert item['parts_and_other_incl_shell_dock_cells']==dec(hist['bom_parts_total_cash_tax_incl_cny'])
  def scenario(name,val,lever,penalty):
   assert val>2000
   scenario_rows.append(dict(variant_index=key,old_index=var+'-'+str(num-4),anchor_column=column if name=='V0' else 'opt',lever_case=column if name!='V0' else 'NA',scenario=name,raw95=money(raw95),X0_delta=money(shifts),overseas_before=180,lever_delta=money(lever),rebalance=money(penalty),model_Lab=money(val),model_AXI_instead=money(val+D('77.70')),gap_lab_2000=money(val-2000),gap_lab_1500=money(val-1500),lab_verdict='FAIL_MODEL',same_version_reprice_delta=UNKNOWN,true_cash=UNKNOWN))
  order_model[key]['legacy_layers_'+column]={k:money(v) for k,v in item.items()}
  scenario('V0',prepaid,D(0),D(0))
  if column=='opt':opt_anchor=(raw95,shifts,prepaid)
  # X1 base and opt are lever sensitivities on the same optimized cart, not V0 raw base.
  raw95,shifts,prepaid=opt_anchor
  for ddp in [False,True]:
   s=next(x for k,x in stages.items() if '_S3_' in k and (('COND_DDP' in k)==ddp))
   assert not s['is_actual_paid_checkout'] and s['consumables_240_retained'] and s['full_150_reserve_retained_no_premature_cut']
   ids=s['lever_ids'];assert len(set(ids))==len(ids) and block['lever_id'] in ids
   j='delta_'+column
   lever=sum(dec(L[i][j]) for i in ids)
   penalty=dec(adj['penalty_'+column+'_cny']) if (var=='OD' and ddp) else D(0)
   val=prepaid+lever+penalty
   assert lever+penalty==dec(s[j+'_cny'])
   assert val==dec(s['projected_lab_'+column+'_cny']),(var,column,val,s)
   assert all(dec(s['projected_lab_'+c+'_cny'])-dec(s['delta_'+c+'_cny'])==prepaid for c in ['opt','base','cons'])
   name='S3_'+('conditional_DDP' if ddp else 'freight_retained')
   scenario(name,val,lever,penalty)
   scenario(name+'_remove_unproven_L08',val-dec(block[j]),lever-dec(block[j]),penalty)
   if var=='OD' and ddp and column=='opt':
    reported=dec(asof['k2_od_base_s3_cond_ddp_rebalanced_opt_cny'])
    assert val-reported==D('5.46')
    err=dict(summary_and_note=money(reported),recomputed_from_95_and_deltas=money(val),gap=money(val-reported),raw=money(raw95),adjust=money(shifts),freight=180,levers=money(lever),rebalance=money(penalty),reject_lower_summary=True)
table('CONDITIONAL_SCENARIOS.csv',scenario_rows)
model=dict(task=task,anchor=anchor,currency='CNY unless explicit',models=order_model,
  policy=dict(cash='One A0 incl dock and unmounted materials. For each verified SKU aggregate same channel once. Order = ceil(max(MOQ, demand + authorized attrition) / pack_step) * pack_step. Charge full tier extension, add nonoverlapping fabrication/assembly, validation, domestic and overseas incl hazardous freight, duties and only unpaid tax, 240 and 150 once. The 100 validation line is inside 240. No existing inventory deduction, no surplus resale credit, no amortization.',fixed_consumables=240,reserve=150,max_rest_hard_CNY=1610,max_rest_goal_CNY=1110,inventory=UNKNOWN,inventory_credit=0,realized_savings=0,excess='QUANTITY_BREAKS_NOT_QUOTES and Z1 cells example excess only. No actual stock created.',alternative='Lab and AXI mutually exclusive. Historical +77.70 reference applies only to legacy model, not guaranteed.',pack149='Separate X2 +75 CNY provisional, no automatic LP400718 MOQ reduction, exclude from PACK-142. No sample ordered.',scope='S3/V0 are conditional legacy proxy subtotals only. Add UNKNOWN signed reprice delta for all current SKU, quantities, MOQs, eligible discounts, assembly, shipping and quotes. No zero assumption. No global lower bound.'),
  cart=dict(public_terms='https://www.digikey.cn/zh/help-support/place-an-order',condition='RMB 300 CN threshold subject to checkout, shipping selection and product eligibility incl partner exclusion. No live carts.',affected_ids=conflict,sensitivity=audit,warning='Quarantining unsupported values in threshold test only. No savings credited to total, no inference of actual cart.',source_price_conflict='Cached CN TLV9022DSGR listings 14.84 vs 16.81 CNY, not adopted. https://www.digikey.cn/zh/products/detail/texas-instruments/TLV9022DSGR/15856746 and https://www.digikey.cn/en/products/detail/texas-instruments/TLV9022DSGR/15856746'),
  discrepancy=err,summary='All 20 finite model rows FAIL. Same-version cash BLOCKED / WAIT_EVIDENCE. No actual landed price and no procurement.')
assert len(scenario_rows)==20
dump('CASH_BRIDGE.json',model)
print('Rows',len(bridge),len(scenario_rows),'old OD discrepancy',err,'cart',audit)
for t in scenario_rows:print(t['variant_index'],t['anchor_column'],t['lever_case'],t['scenario'],t['model_Lab'],t['model_AXI_instead'])
