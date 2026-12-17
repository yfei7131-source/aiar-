"""Same-version procurement exposure. No mail, client, inventory or price mutation."""
from facts import *
from decimal import Decimal as Dec
from itertools import product
def study():
 a=doc('cash');rq=doc('rfq');m=ledger();fact=obj('FACT_DELTA.json');boms={x['id']:x for x in csv.DictReader(io.StringIO(raw('BOM').decode('utf-8-sig'),newline=''))}
 pub=obj('PUBLIC_READS.json')
 assert (a['cash_CNY'],a['hard_CNY'],a['goal_CNY'],a['orders_placed'],a['payments'])==(U,2000,1500,0,0)
 assert a['policy']['fixed_consumables']==240 and a['policy']['reserve']==150
 overhead=240+150
 cases=a['same_version_cases'];v0,v1='OD-367','PP-363';vs=(v0,v1)
 assert len(cases)==8 and {(x['board'],x['pack'],x['mode']) for x in cases}==set(product(vs,['PACK-142','PACK-149'],['Lab','AXI']))
 assert a['cells']==doc('evidence')['cell_sets']
 assert rq['status']=='WAIT_SEND' and [i['id'] for i in rq['groups']]==['RFQ-0'+str(i) for i in range(1,6)]
 models={t['variant_index']:t for t in a['conditional_reference_only']}
 watched=['BQ25170DSGR','BQ29700DSER','BQ29703DSER','CSD85301Q2','ESP32-S3FH4R2','MMDT3906V-7','GRM155R61A106ME44D','NCP15XH103F03RC','DF40C-10DP-0.4V(51)','DF40C-10DS-0.4V(51)','TLV9022DSGR','TLV9032DSGR','RC0201FR-07220KL']
 idx={};groups={}
 for v in vs:
  z=[x for (w,k),(i,x) in m.items() if w==v and x['assembly'].startswith('MOUNTED')]
  assert all(x['design_qty']==1==x['procurement']['design_qty'] and not x['order_approval'] and x['procurement']['cash_CNY']==U for x in z)
  n=groups[v]=Counter(x['procurement']['group'] for x in z)
  assert len(n)==243 and len(z)==fact['summary'][v]['mounts']
  exposure={}
  for part in watched:
   lines=[x for x in z if x['procurement']['group']==part]
   if not lines:continue
   exposure[part]=dict(design_qty=n[part],uid=[i['uid'] for i in lines],name_rows=sum(x['exact_MPN']==part for x in lines),A5_review_uids=[i['uid'] for i in lines if i['uid'] in fact['shared_findings']])
  assert n['BQ29700DSER']==n['BQ29703DSER']==2 and n['CSD85301Q2']==4
  assert n['BQ25170DSGR']==int(boms['U5-04']['qty_unit'])==4 and int(boms['U5-36']['qty_unit'])==2
  assert n['NCP15XH103F03RC']==2 and int(boms['U5-26']['qty_unit'])==6
  proxy=Dec(models[v]['model_Lab'])
  assert proxy==Dec(doc('ARCH')['inventory']['by_variant'][v]['Lab_conditional_CNY'])
  idx[v]=dict(mounts=len(z),board_procurement_groups=len(n),unknown_MPN_rows=sum(q['exact_MPN']==U for q in z),group_label_but_unknown_exact_rows=sum(q['exact_MPN']==U and q['procurement']['group']!=q['uid'] for q in z),focus=exposure,legacy_Lab_proxy_CNY=str(proxy),unchanged_overhead_excluded_proxy_CNY=str(proxy-overhead),needed_reduction_only_if_proxy_applies_CNY={str(t):str(proxy-t) for t in (2000,1500)},proxy_gate='FAIL_MODEL',actual=U)
 for t in cases:
  assert t['uid_groups']==len(groups[t['board']]) and t['board_mounts']==idx[t['board']]['mounts']
  assert t['verified_payable_CNY']==U and t['total_price_groups']==t['missing'] and t['gate']=='BLOCKED'
 diff={k:groups[v1][k]-groups[v0][k] for k in sorted(set(groups[v0])|set(groups[v1])) if groups[v1][k]!=groups[v0][k]}
 assert diff=={'TLV9022DSGR':-2,'TLV9032DSGR':2,'RC0201FR-07220KL':-4}
 supp={}
 for part in ['BQ29700DSER','BQ29703DSER']:
  r=pub[part];assert r['active_text'] and r['carrier_3k_text'] and r['http']==200
  supp[part]=dict(source='PUBLIC_READS.json#/'+part,locator='TI part details header + Package qty / Carrier',status_at_read='ACTIVE',catalog_reel_qty=3000,lot_price_MOQ_stock=U,interpretation='Catalog only. DSET carrier excluded. No assignment from availability.')
 supp['CSD85301Q2']=dict(source='csd85301q2 SLPS521A p1',catalog_reel_qty=3000,lot_price_MOQ_stock=U,interpretation='Q2T 250 option excluded. Hold land pattern pending D1 review.')
 extra=[
 'GRP220535 四只与备选两只 GRP220550 分项。维持 2+2 槽位约束，备选仅查证。未获得老化低温、端子与 PCM 脉冲边界前停用。',
 'LP400718 五只单列。核对带保护和极耳后的图纸、净重、充电上限及测温回流，不能用高压槽代签。',
 '两套报价限原接口目标。先取得左右两端视图和转换表。第 7 针缩进不能单凭编号推断对应 DET，禁止直接引用十针图。',
 '壳体与板厂分开审阅。预询 DSG EP 0.90 × 1.60，原生 U19 和四颗充电器为 0.80 × 1.50 mm。五颗描述不能代替变体总数，混层拼板报价不可直接代表三板。孔径工艺、反面间隙、阻焊和 EP 路径须先澄清。',
 '按原 0712、8 Ω、0.5 W 矩形微盒边界单列 2 和 4 只。保留实称重量及装配公差要求。']
 review=[]
 for r,x in zip(rq['groups'],extra):
  assert not r['sent_in_this_run'] and r['status']=='WAIT_SEND' and r['firm_quote']==U and not r['private_files']
  review.append(dict(id=r['id'],approved_scope_reference=r['prior_section'],section_sha256=r['raw_section_sha256'],original_review_text_only=r['review_text_only'],internal_review_only_never_append_to_outgoing=x,status='WAIT_SEND',receipt=U,sent=False))
 assert all(s['EP']==[.8,1.5] for s in obj('DIGITAL_FEASIBILITY.json')['D1']['WSON'])
 return dict(level='Conditional proxy and catalog. No quote, order, mail, RFQ transmission or fee.',versions=idx,PP_minus_OD_group_qty=diff,procurement_effect='Same group count. One pull-up SKU disappears but the PP comparator adds one group and U19 still requires the OD type. Same-vendor same-channel tier extension C(part,n) before shared costs. Increment = C(9022,1)+C(9032,2)-C(9022,3)-C(pullup,4). Reprice assembly, freight and MOQ afterwards. Lab proxy difference +23.30 CNY only. Actual sign UNKNOWN.',unit_reconcile=['Legacy U5-07A aggregate four cannot override U10/U25 identity conflict. Do not order four identical protectors from native MPN.','U5-04 four charger rows plus separate U5-36 dock two, total six design only if same approved revision and channel. Count dock once.','U5-26 legacy six versus two explicitly named TH_SKIN parts. Four pack NTC identities and pack inclusion unconfirmed. Do not order difference or double-count.','DF40C-10DS-0.4V(51) group unresolved despite native Value. MPN property repeats the DP side. Two plugs do not prove a mating pair.','GRM155R61A106ME44D group label has no exact approval or lower C(V,T,age). MMDT3906V-7 marked NRND in prior ledger. Do not silently replace either.'],supplier_delta=supp,cases=cases,policy=a['policy'],remaining_spend_cap_excluding_240_150_CNY={str(t):t-overhead for t in (2000,1500)},payable=U,gate='BLOCKED',pack_qty=a['cells'],drafts=review,internal_quotation_check='Verify exact drawing/revision, sales entity, written validity, authorized recipient and sender before any later release. Obtain quantity tiers, sample minimum and order step, taxes, lead, shipping incl hazardous handling, one-time charges, rework and inspection terms. No attachment or private files. Additional questions require separate release. No approval here.',sent_count=0,orders=0,payments=0)
if __name__=='__main__':
 v=study()
 print('PP-OD quantity delta',v['PP_minus_OD_group_qty'])
 for k,t in v['versions'].items():print(k,t['mounts'],t['board_procurement_groups'],t['group_label_but_unknown_exact_rows'],t['needed_reduction_only_if_proxy_applies_CNY'])
 print('missing by case',[(x['board'],x['pack'],x['mode'],x['missing'])for x in v['cases']])
 print('catalog',list(v['supplier_delta']),'RFQ drafts',len(v['drafts']),'sent',v['sent_count'],'payable',v['payable'])
 dump('COST_EVIDENCE_DELTA.json',v)
