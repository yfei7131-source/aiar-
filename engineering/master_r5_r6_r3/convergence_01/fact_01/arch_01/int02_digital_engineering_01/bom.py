from ed import *
x=obj('NATIVE.json')['parts'];base=doc('FACT')['records'];delta=obj('ECAD_DELTA.json')
fact={r['uid']:r for r in base if r['variant']=='OD-367'}
assert len(base)==730 and len(fact)==367
bodies={};rows=[];missing=[];hold=delta['identity_hold']
for k,t in fact.items():
 y=x.get(k);status=t['electrical']['scope'];mpn=t['exact_MPN']
 if not y:status='ABSENT_IN_NATIVE';missing.append(k)
 elif k in hold:status='IDENTITY_HOLD'
 elif y['part']!=t['original']['part'] and status=='FORMAL_SOURCE_MATCH':status='VALUE_DELTA_HOLD'
 g=t['geometry'];dims=g['body_max_XYZ']
 same=y and status=='FORMAL_SOURCE_MATCH' and y['part']==mpn==y['property_mpn'] and mpn not in ['',U,'NA']
 if same and all(isinstance(q,(float,int)) and q>0 for q in dims):
  bodies[k]=dict(mpn=mpn,mm=dims,source='FACT.body_max_XYZ',tolerance=g['tolerance_intervals_XYZ'],basis=g['evidence'])
 if k=='PCB1:U1' and same:
  bodies[k]=dict(mpn=mpn,mm=[7.,7.,.9],source='S3 v2.2 p78 XY basic, Z max. Not XY limits.',tolerance=prev('FACT_DELTA')['U1_package'])
 rows.append(dict(version=version,uid=k,assembly=t['assembly'],design_qty=t['design_qty'],unit=t['unit'],target=t['original']['part'],scope=status,ledger_exact_MPN=mpn,native_value=y['part'] if y else 'ABSENT',native_MPN=y['property_mpn'] if y else 'ABSENT',native_land=y['land']if y else 'ABSENT',native_model_port=y['model'] if y else 'ABSENT',cad_envelope=k in bodies,group=t['procurement']['group'],history_unconfirmed=t['history_unconfirmed'],procurement='HOLD',order_qty=U,cash_CNY=U))
table('BOM_OD367.csv',rows)
extra=sorted(set(x)-set(fact));assert len(extra)==16 and len(missing)==45
print('status',Counter(r['scope'] for r in rows),'body',len(bodies),'removals held',extra)
s=prev('COST_EVIDENCE_DELTA');c=doc('cash')
focus=Counter(r['ledger_exact_MPN'] for r in rows if r['assembly'].startswith('MOUNTED') and r['ledger_exact_MPN'] not in (U,'NA'))
d=dict(version=version,fixed=pins['FACT'],key='OD-367 + UID only. Historical MPN is not order authority.',scope_counts=Counter(r['scope']for r in rows),target_mounts=sum(r['assembly'].startswith('MOUNTED')for r in rows),not_yet_native=missing,native_legacy_only_keep_out_of_BOM=extra,identity_quarantine=hold,five_conflicts=prev('FACT_DELTA')['legacy_conflicts'],bodies=bodies,documented_counts_before_MOQ=dict(focus),pack=s['pack_qty'],policy=s['policy'],cost_prior=c['conditional_reference_only'],cost_basis=c['reference'],same_version_missing=s['cases'],unit_checks=s['unit_reconcile'],review=s['drafts'],orders=0,sent=0,actual_cash_CNY=U,change='No signed new quote. Recheck paste/tooling for 4 DLV + 5 DSG + 1 EP, mask/via and 6/6/4 board stack. No automatic savings. OD only, PP counts never pooled.',scm_groups=s['versions'],sources=prev('SOURCE_INDEX')['public'],supplier=s['supplier_delta'])
assert d['target_mounts']==357 and len(d['review'])==5
dump('FACT_COST.json',d)
