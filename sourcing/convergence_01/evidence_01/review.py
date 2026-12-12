"""Internal E02-E03 only. No mail or network clients. Validate E01 export on import."""
from evidence import *
from decimal import Decimal
X=ax(13,'X2_RFQ_EVIDENCE.json')['rfq_groups']
groups=Z['rfq']['groups']
legacy=src(13)
sections=re.split(br'(?m)(?=^## <a id="rfq-\d\d">)',legacy)[1:]
assert len(sections)==len(groups)==len(X)==5
contact=[
 ('Grepow','info@grepow.com','RFQ-01','Published general contact. Exact product engineering contact unverified.'),
 ('EEMB Asia','EEMBAsia@eemb.com','RFQ-02','Published regional email. No proof this company produces or stocks the selected LP400718. Polybattery listing is separate.'),
 ('CFE','cfe@cfeconn.com','Pogo','Published product-page contact only. Exact 8-contact match and engineering desk unverified.'),
 ('JLC3DP / JLCPCB','support@jlcpcb.com','RFQ-04','JLC3DP general support. Keep two briefs separate. PCB process and quotation authority unverified. No portal upload.'),
 ('Soberton','info@soberton.com','RFQ-05','Published contact only. No confirmation of exact 0712 rectangular part, domestic origin or quotation authority.')]
drafts=[
 ['请按 GRP220535（31 mAh，4.35 V，2C）4 只报价，另确认 3 只起订可行性。备选 GRP220550（47 mAh，4.35 V）2 只请单列。含折弯极耳及 PCM 的长、宽、厚上限分别为 39.2 × 5.75 × 2.50 mm 和 51.5 × 5.75 × 2.75 mm。请提供原厂盖章的含 PCM 实称质量及 SOC 100/50/20/5% 与 0/25/45/60℃ 各组合实测 DCIR、3–10 ms 和 50–200 ms 放电脉冲 SOA 限值、137 mA 级压降和寿命影响。请确认公模零开模费、含 13% 增值税人民币样品单价、交期和国内合规危品运费。'],
 ['请按 LP400718（40 mAh，4.20 V，1C）国内样品 5 只报价，同时确认能否 3 只起订。含 PCM 与折弯极耳后长、高、厚分别不超过 19.5、7.60、4.10 mm。请提供原厂盖章的 SOC 与温度对应 DCIR、3–10 ms 和 50–200 ms 脉冲 SOA 曲线、内部 PCM 阈值及与外部 BQ29700 的兼容性确认、实称质量。请列含 13% 增值税人民币价格、交期和国内合规运费。'],
 ['请确认 2×4、间距 1.27 mm 的低高度 SMT Pogo 排针与沉金平面靶材能否装入 4.80 × 5.50 × 6.40 mm 载具。第 7 针缩进 0.18 ± 0.05 mm，行程 0.48 mm，接触电阻 ≤50 mΩ。请确认一万次寿命和 IPX4 防汗适用性，并提供精确料号、厂家 STEP 及两套含税人民币报价。'],
 ['镜腿采用黑色 3201PA-F SLS，HDT 147℃，最小壁厚 0.90 mm，内腔高度 8.10 ± 0.10 mm。请分列一套、两套含税价，另报 JLC Black SLA 前框及双槽充电座一套含税价。',
 '请书面确认 0.80 mm FR-4 沉金两块六层、一块四层的普通通孔能力，另报不超过 50 × 50 mm 的六层三合一拼板价。五颗 0.50/0.65 mm 间距 WSON-8/6，DSG0008A 外铜 2.45 × 1.75 mm、EPAD 0.90 × 1.60 mm，DRV0006A 外铜 2.40 × 1.60 mm，激光钢网 0.125 mm。请确认 0.40/0.20 mm 焊盘与孔径、0.10 mm 孔环的扇出能力、EPAD 下塞孔与阻焊开窗规范、双面贴装反面焊盘最小间隙。仅比较六层局部 POFV 价差及交期，不投板。'],
 ['请提供 0712 超薄矩形开放式微盒扬声器，Y、Z、X 分别不超过 12.0、7.0、2.00 mm，8 Ω，0.5 W，不接受圆形。请提供盖章规格书（阻抗、SPL 频响、厚度公差）、厂家 STEP、实称单颗质量和 2 至 4 只含税人民币报价。']]
internal=[
 'Exact HV SKU and lot, end-of-life cold DCIR and sub-ms hot-plug stress with actual polarity, pulse train, duty, charge, I²t, recovery, contact and PCM limits. Avoid assuming a measured terminal current.',
 'Protected LP400718 source and assembly revision. Fresh vs aged, cold and hot limits under signed waveforms at the terminals and protection path. Separate from published cycle retention.',
 'Bounce time distribution, mating skew vs DET, contact R vs wear and force, per-contact pulse limits and repeated events. A static resistance bound does not supply a transient curve.',
 'Any location-specific artwork, spacing exception, or paid process choice requires separate review. No private file, no stack change or POFV authorization.',
 'No expanded technical scope proposed. Any change in body, rated power, sample quantity or disclosure needs review.']
refs=[items[0]['uid_links'],items[1]['uid_links'],items[4]['uid_links'],items[6]['uid_links'],links(refs=['J_SPK_R','J_SPK_L'])]
rfqs=[];terms=[]
for i,(old,z,raw) in enumerate(zip(X,groups,sections)):
 r=z['rfq_id']
 assert r==old['rfq_id']=='RFQ-%02d'%(i+1) and r.lower().encode() in raw[:35]
 assert not z['sent'] and not z['reply_in_evidence'] and z['firm_offer']==U
 vendor,mail,k,limit=contact[i]
 if catalog[k]['local_raw_verified']:assert live[k]['hits'][mail]
 rfqs.append(dict(id=r,prior_section=z['dispatch_pack_section'],raw_section_sha256=sha(raw),authorization_source='I13',target_class=old['target_vendors_public'],candidate_organization=vendor,public_mailbox=mail,public_source=k,page=catalog[k]['url'],published='PUBLIC_PAGE_CHECKED' if catalog[k]['local_raw_verified'] else 'WEB_ONLY',recipient_scope=limit,technical_recipient_and_delivery='UNVERIFIED',sender_authorization='UNVERIFIED',lawful_outbound_account='UNVERIFIED',review_text_only=drafts[i],private_files=[],pending_internal_only=internal[i],status='WAIT_SEND',sent_in_this_run=False,receipt=U,reply=U,firm_quote=U,bom_ids=z['bom_ids'],associated_gates=z['associated_gates'],uid_context=refs[i]))
 terms.append(dict(rfq=r,applicable=V,source='I12 + I13 + RFQ_01_05_READINESS.json',bom_ids=z['bom_ids'],requested_reference=z['qty'],breaks=['4 and possible 3, separate 2 alternate','5 and possible 3','2 sets','1/2 SLS sets + 1 SLA set, board process and alternate panel only','2–4 pcs'][i],supplier_with_valid_offer=U,valid_from=U,valid_until=U,currency=U,vat_included=U,vat_rate=U,freight=U,hazardous_fee=U,MOQ=U,pack_step=U,order_quantity_for_cash=U,unit_price=U,payable_CNY=U,quote_id=U,order_receipt=U,orders_this_run=0,status='WAIT_EVIDENCE'))
mail_read=obj('CHANNEL_CHECK.json')
dump('RFQ_01_05_READINESS.json',dict(task=task,status='WAIT_SEND',old_authority=Z['rfq']['authorization'],current='DEC-159 review only. No outgoing mail, draft object, supplier portal, private data upload or purchase. Only review_text_only is candidate text. Everything else is internal. One possible published contact per group, no delivery test.',channel_evidence='CHANNEL_CHECK.json',coverage='Only the connected profile and recorded searches. No matching sent messages or vendor replies found by those searches. No inference about other mailboxes. Authenticated reading confers no project sender role.',unapproved_requirements='EVIDENCE_01_REGISTER.json stress_gap and DCIR_required. 137 mA and 3–10 / 50–200 ms leave sub-ms multiple closures uncovered. Do not transmit stress, proprietary waveforms, CAD or any expanded request. Comparator PVT MAX and exact-code MLCC C(V,T,age) remain internal, no new RFQ.',uid_scope='Interface and WSON context only. External cells, enclosure, speakers, contacts and PCB work cannot be bought as these reference designators. See separate BOM lines.',groups=rfqs))
baseline=[{k:t[k] for k in ['variant_index','model_Lab','gap_lab_2000','gap_lab_1500','lab_verdict','same_version_reprice_delta','true_cash']} for t in rows(aux(11,'CONDITIONAL_SCENARIOS.csv')) if t['scenario']=='S3_freight_retained_remove_unproven_L08' and t['lever_case']=='opt']
assert {r['variant_index']:r['model_Lab'] for r in baseline}==dict(zip(V,['2636.89','2660.19']))
cases=ax(11,'SAME_VERSION_CASH_GATE.json')['cases']
policy=ax(11,'CASH_BRIDGE.json')['policy']
assert len(cases)==8 and all(r['missing']==r['total_price_groups'] and r['verified_payable_CNY']==U for r in cases)
tiers=[(10,'10.00'),(50,'6.00'),(100,'2.90')]
listing=dict(source='BAT02',vendor='Polybattery',MPN='LP400718',observed_local_date='2026-12-12',evidence='Web page quantity table only. Local HTTP 202 body excluded. No signed offer. Supplier and protected revision not matched to the RFQ-02 addressee.',display_currency='$',settlement_currency=U,tier_unit_price=[dict(from_pcs=n,unit_display=p)for n,p in tiers],example_goods_only_at_first_tier=str(Decimal(tiers[0][1])*tiers[0][0]),MOQ=U,quote_validity=U,vat_included=U,freight=U,order=U,price_at_5=U,price_at_3=U,admitted_to_cash=False,reason='10+ price does not document five- or three-piece sample terms. No FX, tax, hazard, domestic fulfilment, or purchase inference. No automatic MOQ change.')
dump('CASH_EVIDENCE_DELTA.json',dict(task=task,status='BLOCKED / WAIT_EVIDENCE',cash_CNY=U,hard_CNY=2000,goal_CNY=1500,policy=policy,conditional_reference_only=baseline,reference='R1-Z CONDITIONAL_SCENARIOS.csv / S3_freight_retained_remove_unproven_L08, lever_case opt. Preserve original model only. Sign of current delta unknown.',same_version_cases=cases,cells=Z['cell_evidence']['sets'],rfq_terms=terms,new_price_evidence=[listing],binding_changes=[],reprice_delta_CNY=U,orders_placed=0,payments=0,case_rule='One variant, one pack, one inspection mode per case. No shared stock, resale credit or approved alternative. Eight cases remain blocked. 240 consumables and 150 reserve each counted once.'))
print('E02',len(rfqs),'review groups',Counter(r['published'] for r in rfqs),'outbound 0, WAIT_SEND')
print('E03',len(cases),'fixed cases, 0 accepted quotes. Conditional Lab proxy preserved.',listing['example_goods_only_at_first_tier'],'display currency at 10 pcs excluded, payable UNKNOWN')

# Bind local documents to role manifests and exact parent:path records. Do not update any Git refs.
old_access=ax(11,'ME44_SOURCE.json')
checks=[]
for k in [7,10,11,13]:
 commit,path,h=pins[k];folder=path.rsplit('/',1)[0]+'/'
 m=ax(k,'MANIFEST.json')
 expected={x.get('path',x.get('rel_path')):x for x in m['files']}
 for v in inputs.values():
  if v['commit']!=commit or not v['path'].startswith(folder):continue
  n=v['path'][len(folder):]
  if n=='MANIFEST.json':continue
  assert n in expected and v['sha256']==expected[n]['sha256'],n
  checks.append(dict(object_blob=v['blob'],manifest=folder+'MANIFEST.json',commit=commit,matches=True))
catalog['ESD-TI']['fixed_raw_blob']=next(x['blob'] for x in inputs.values() if x['sha256']==catalog['ESD-TI']['raw_sha256'])
for k,o in catalog.items():
 o['checked_Asia_Shanghai']='2026-12-12'
 if o['raw_sha256']==U:o['limitation']='Web-index/page evidence only. No source binary digest. Never use the hash of a refusal, challenge or redirected body as document evidence.'
anchors={'I%02d'%k:dict(commit=v[0],path=v[1],blob=v[2],source='https://github.com/yfei7131-source/aiar-/blob/'+v[0]+'/'+v[1],opened_for_this_delta=v[2] in inputs) for k,v in pins.items()}
idx=dict(task=task,fixed=anchors,governance=access['preflight_reuse']['governance'],basis='ADMISSION.json reuses prior 14/14. Only objects below were needed for this analysis. Inputs keyed by Git blob. Analysis uses no current-round peer results.',objects=inputs,manifest_checks=checks,public=catalog,inherited_cell_sources=[dict(part=t['part'],url=t['source'],pointer='I12 cell_evidence.specs',independent_raw_sha256=U) for t in Z['cell_evidence']['specs']],historical_exact_MLCC_access=old_access,locators=dict(model='I07 profiles_3v3_description_mW_ms_limit / I08 bounce, surges, old_Y1_max_forward_mA. Metadata only.',dimensions='I10 X1_z_mm vs vendor body drawing limits keyed by I11 variant and uid. See DRAWING_RUN.json and PUBLIC_ACCESS_LOG.json. No solder or collision signoff.',RFQ='I12 rfq.groups, I13 sections and fixed parent X2_RFQ_EVIDENCE.json (target_vendors_public only). CHANNEL_CHECK.json stores targeted connector checks, no account details.',cash='I11 sibling R1-Z bridge, scenario and gate files. Tier prices are informational only.'),raw_scope='No publisher file repackaging. Content hashes refer only to direct verified raw responses or fixed repo objects. Control and access logs distinguish PDF, HTML, web-index and rejection. ESD-TI is a log key for the TLV90x2 document, not a component classification.')
dump('EVIDENCE_01_SOURCE_INDEX.json',idx)
print('Fixed object manifest matches',len(checks),'Git records',len(inputs),'public keys',len(catalog))
