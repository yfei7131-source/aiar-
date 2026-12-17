from electrical import extract
from conflicts import conflicts
from fixed import *
assert master
variants=['OD-367','PP-363']
y=doc(5)['rows'];exchange=doc(6)['authoritative_exchange_candidates']
trace,boards=extract(y)
cx=conflicts(trace,y)
priority={i['uid'] for i in cx['groups']}
def unique_csv(k):
 r=rows(src(k));out={(t['variant'],t['uid']):(j,t) for j,t in enumerate(r,2)}
 assert len(out)==len(r)==730
 return out
me=unique_csv(10);scm=unique_csv(11)
primary={}
for j,r in enumerate(y):
 for var in variants:
  if r['in_k2_'+var[:2].lower()+'_unified']:
   k=var,r['uid'];assert k not in primary
   primary[k]=j,r
assert set(primary)==set(me)==set(scm)
ti=ax(11,'PRIMARY_DOCUMENT_PROBES.json');ya=ax(11,'YAGEO_VALUES.json');mepdf=ax(10,'VENDOR_PDF_INDEX.json')
sup={r['MPN_or_family']:r for r in rows(aux(11,'MANUFACTURER_DIMENSION_INDEX.csv'))}
manuf={'ti.com':'Texas Instruments','espressif.com':'Espressif','diodes.com':'Diodes Incorporated','onsemi.com':'onsemi','st.com':'STMicroelectronics','analog.com':'Analog Devices','sg-micro.com':'SG Micro','rohm.com':'ROHM','bosch-sensortec.com':'Bosch Sensortec','hirose.com':'Hirose','murata.com':'Murata','yageogroup.com':'Yageo','johansontechnology.com':'Johanson Technology','toshiba.semicon-storage.com':'Toshiba','gct.co':'GCT','puiaudio.com':'PUI Audio'}
docs={};catalog={};cross={}
def maker(code,url):
 if code.startswith('T527'):return 'KEMET (Yageo group)'
 if code.startswith('GRM'):return 'Murata'
 if url.startswith('sourcing/') or '/sourcing/ic01_r1x/evidence_pdfs/TI_' in url:return 'Texas Instruments'
 return next((m for d,m in manuf.items() if '//'+d+'/' in url or '.'+d+'/' in url),U)
def docref(url,h=U):
 k=hashlib.sha256((url+'|'+h).encode()).hexdigest()[:16]
 docs[k]=dict(link=url,raw_sha256=h)
 return k
def interval(s,z=None):
 if '..' in s:return list(map(float,s.split('..')))
 if z and z not in (U,'NA'):return [U,float(z)]
 return [U,U]
def bounds(m,a):
 code=a['candidate']
 out=[interval(m['X_range_mm']),interval(m['Y_range_mm']),interval(m['Z_range_mm'],m['Zmax_mm'])]
 evidence=m['classification']
 if code in ya:
  out=[]
  for axis in 'LWT':
   lo,tol=[float(x) for x in re.findall(r'\d+(?:\.\d+)?',ya[code]['metric'][axis])]
   out.append([round(lo-tol,5),round(lo+tol,5)])
  evidence='SCM_YAGEO_LWT'
 if code in ['TPD1E10B06DPYR','TUSB320LAIRWBR','2450AT18A100E','T527I107M006ATE100']:
  out={'TPD1E10B06DPYR':[[.9,1.1],[.5,.7],[.3,.45]],'TUSB320LAIRWBR':[[1.55,1.65],[1.55,1.65],[U,.40]],'2450AT18A100E':[[3,3.4],[1.4,1.8],[1.1,1.4]],'T527I107M006ATE100':[[3,3.4],[1.4,1.8],[.8,1]]}[code]
  evidence='SCM_BODY_LIMITS_INDEX'
 return dict(unit='mm',body_max_XYZ=[r[1] for r in out],tolerance_intervals_XYZ=out,lead_span_mm=m['lead_span_mm'],evidence=evidence,ME_original=m['classification'])
def makepart(code,a,m):
 url=a['source'];h=U;rev=U;pages=U;detail=a['limits'];match=a['evidence']
 if code in ya:
  h=ya[code]['sha256'];pages='1';assert ya[code]['identical_bytes']
 for name,p in ti.items():
  if not p['orderable_string_pages'].get(code):continue
  h=p['sha256']
  if 'path' in p:
   url='https://github.com/yfei7131-source/aiar-/blob/'+p['commit']+'/'+p['path']
   assert sha(read(3,p['commit'],p['path']))==h
  rev=name.split('_')[-1] if name.startswith('TI_') else U
  full=p['drawings']
  if code in mepdf and mepdf[code].get('sha256')==h:
   for j,jj in mepdf[code]['drawing_pages'].items():
    full.setdefault(j,jj['codes']+jj['drawing_ids'])
  pages=dict(part=p['orderable_string_pages'][code],outline_candidates=full)
  if rev==U and full:rev='drawing IDs per page, document issue UNKNOWN'
 if pages==U:
  ref=re.search(r'\bp\d+(?:/\d+)*|§\d+',detail)
  if ref:pages=ref.group()
 if code=='MMDT3906V-7':
  url='https://www.diodes.com/assets/Quality-Reliability-Docs/Master_CofC.pdf';h=U
  pages='243, printed page of Rev 252';rev='GL-106 Rev 252';match='PRIMARY_LISTING_NRND'
  detail='Exact part listed in SOT563, NRND. Direct web document read, not a guarantee of supply. Local raw GET returned 403 per COFC_CHECK. Earlier indexed Rev 239 is separate.'
 return dict(source=docref(url,h) if url!=U else U,maker=maker(code,url),historical=a['evidence'],level=match,pages=pages,revision=rev,locators=[m['source'],detail],supplier_dimensions=a['xyz_or_unknown'],supply_status='NRND evidence only' if code=='MMDT3906V-7' else U,part=code)
def bucket(a):
 if a['design_qty']=='0':return 'EXCLUDE_NON_COMPONENT'
 if a['evidence']=='PRIMARY_MPN':return 'PRIMARY_NAME_RETAINED'
 if a['classification']=='CONFLICT':return 'CONFLICT_MUST_PIN'
 if a['evidence']=='PRIMARY_BASE_CODE':return 'PACKING_SUFFIX_OPEN'
 if a['evidence']=='PRIMARY_FAMILY':return 'FAMILY_ONLY'
 if a['evidence']=='DISTRIBUTOR_ONLY':return 'DISTRIBUTOR_ONLY'
 if a['candidate']=='MMDT3906V-7':return 'ADDED_MANUFACTURER_NRND_ROW'
 return {'INPUT_STRING':'UNVERIFIED_EXACT_STRING','PARAMETER_OR_GENERIC':'NO_PART_NUMBER','GENERIC_OR_PLACEHOLDER':'PLACEHOLDER'}[a['classification']]
needs={'CONFLICT_MUST_PIN':'00 pin electrical intent with 04/05 concurrence. See same ref in FACT_01_CONFLICTS.','PACKING_SUFFIX_OPEN':'05 verify manufacturer packing suffix against base code. Do not relabel.','FAMILY_ONLY':'05 obtain full order identifier and drawing.','DISTRIBUTOR_ONLY':'05 exact manufacturer characteristic and order sheet.','ADDED_MANUFACTURER_NRND_ROW':'05 lifecycle and stock, primary drawing and lot still needed. No replacement authority.','UNVERIFIED_EXACT_STRING':'05 vendor confirmation of full suffix and marking.','NO_PART_NUMBER':'00 freeze rating and function before 05 binds MPN.','PLACEHOLDER':'00/04 identify fit, value and required interfaces.','EXCLUDE_NON_COMPONENT':'No component procurement.','PRIMARY_NAME_RETAINED':'05 lot, MOQ and firm tax/freight terms not inferred.'}
records=[];summaries={}
for var,label in zip(variants,['primary_candidate','secondary_candidate']):
 expected=exchange[label]['counts_five_categories'];audit=Counter()
 for (variant,uid),(index,r) in primary.items():
  if variant!=var:continue
  l,m=me[(var,uid)];n,a=scm[(var,uid)]
  assert m['board']==a['board']==r['board'] and m['ref']==a['ref']==r['refdes']
  assert m['type']==a['type']==r['entity_type'] and m['mounted_qty']==a['design_qty']
  assert a['Y0_part']==r['exact_mpn_or_unknown']==m['input_part'] and m['Y0_source']==r['source_blob']
  ref=r['refdes'];q=int(a['design_qty']);part=a['candidate'];basepart=a['manufacturer_MPN']
  b=bucket(a);prior=q==1 and basepart==U
  if part not in (U,'NA'):
   if part not in catalog:catalog[part]=makepart(part,a,m)
   pc=catalog[part]
  else:pc={}
  idcode=basepart if part!='MMDT3906V-7' else part
  if idcode not in [U,'NA']:assert pc['maker']!=U and pc['source']!=U,(uid,pc)
  if r['in_formal_338']:
   assert uid in trace
   witness=trace[uid];assert witness['crosscheck']!='CHECK'
   mode='FORMAL_SOURCE_MATCH' if r['net_or_params'].startswith('formal_val=') else 'EXCHANGE_PARAMETER_DELTA'
   cross[uid]=witness
  else:
   assert uid not in trace and not r['in_formal_338']
   mode='ADDED_NO_FORMAL_NETLIST'
  if uid in priority:mode='CONFLICT'
  if not q:mode='BOARD_FEATURE'
  dims=bounds(m,a)
  if uid in priority:assert idcode==U
  if q and all(x!=U for x in dims['body_max_XYZ']):audit['three_axis_body_limits']+=1
  if prior:audit['historical_missing']+=1
  if q and idcode==U:audit['current_missing_name']+=1
  if mode=='EXCHANGE_PARAMETER_DELTA':audit['source_value_changed']+=1
  if uid in cross and cross[uid]['crosscheck']=='MATCH':audit['symbol_net_provenance']+=1
  records.append(dict(variant=var,uid=uid,board=r['board'],refdes=ref,entity=r['entity_type'],assembly=r['assembly_state'],design_qty=q,unit='pcs',
   source_rows=dict(Y0_zero_index=index,ME_csv_line=l,SCM_csv_line=n,Y0_origin_blob=r['source_blob']),
   original=dict(part=r['exact_mpn_or_unknown'],pkg_verbatim=r['native_pkg_xyz_mm_or_unknown'],parameters=r['net_or_params'],exchange_reason=r['change_reason'],ME_X1=m['X1_label'],SCM_string=part),
   electrical=dict(scope=mode,symbol_pin_net_key=uid if uid in cross else U,candidate_symbol_net='SOURCE_ONLY' if mode=='FORMAL_SOURCE_MATCH' else U,conflict_group=ref if uid in priority else 'NONE',decision='NO_PRODUCTION_SELECTION'),
   manufacturer=pc.get('maker',U) if q else 'NA',exact_MPN=idcode,order_approval=False,history_unconfirmed=prior,classification=b,remaining=needs[b],
   drawing=dict(part_index=part if pc else U,source_key=pc.get('source',U),revision=pc.get('revision',U),page_locator=m['source'] if m['source']!=U else (pc.get('pages',U) if isinstance(pc.get('pages',U),str) else 'see part_index' if pc else U)),geometry=dims,
   procurement=dict(mapping=r['scm_procurement_mapping_no_price_commit'] if q else 'NO_BUY',group=a['order_group'] if q else 'NA',design_qty=q,order_qty=a['verified_order_qty'] if q else 0,MOQ=a['firm_MOQ'],cash_CNY=a['order_cash_CNY'] if q else 0,approved=False)))
 rr=[t for t in records if t['variant']==var]
 assert len(rr)==expected['cat1_pcb_footprints']['total'] and sum(t['design_qty'] for t in rr)==expected['cat2_physical_smt']['total']
 assert audit['historical_missing']==221
 summaries[var]=dict(counts={k:dict(Counter(r['board'] for r in rr if r['design_qty']==q)) for k,q in [('mounted',1),('non_component',0)]},audit=dict(audit),historical_missing_breakdown=dict(Counter(t['classification'] for t in rr if t['history_unconfirmed'])),order_releases=0)
assert len(records)==730 and len(cross)==322
for k in (5,10,11):verify_aux(k)
dump('FACT_01_CONFLICTS.json',cx)
from validate_fact_ledger import stamp
binding={v:{t['uid']:stamp(t) for t in records if t['variant']==v} for v in variants}
dump('FACT_01_SOURCE_INDEX.json',dict(task=task,source_binding=binding,anchors=pins,objects=inputs,board_files=boards,part_index=catalog,sources=docs,electrical_by_uid=cross,limits='References point to matched fixed staging rows, not formal K2 release. SHA UNKNOWN for web material without original bytes. CSV record numbers include header. Reconcile manufacturer listing vs exact order and applicable drawing separately. Critical parts cross-referenced in FACT_01_CONFLICTS by ref.',new_document_log=['TI_IDENTITY_PROBES.json','COFC_CHECK.json','WEB_LOCATORS.json']))
dump('FACT_01_LEDGER.json',dict(task=task,scope='K2 exchange candidates only. Inherited part evidence scoped to name; NRND four positions now identified from manufacturer listing, no order release. Historical engineering flags never authorize purchase. UNKNOWN is not zero. Electrical pin/net references and deduplicated drawings resolve through FACT_01_SOURCE_INDEX.',summary=summaries,records=records))
print('F01..03',len(records),'objects',len(inputs),'catalog',len(catalog),'distinct sources',len(docs),'electrical',len(cross))
print(json.dumps(summaries,ensure_ascii=False))
