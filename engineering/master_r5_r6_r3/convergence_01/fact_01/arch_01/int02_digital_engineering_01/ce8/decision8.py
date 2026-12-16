from budget8 import *
def decision():
 models=rows('ce8/services.csv')
 # necessary floor keeps packet time, CPU wait, startup and rails. Remove all compute current, an intentionally optimistic sensitivity.
 bank=[];n=rows('ce8/ABCD.csv');aa=rows('ce8/E_boundary.csv')
 for m in models:
  if m['mode']!='phone_plus':continue
  ph=m['phase'];g=m['id']
  b=next(t for t in rows('ce7/budgets.csv') if t['phase']==ph and t['id']==g)
  cur=float(b['base_mA']);t=float(m['period_ms'])
  p=float(m['mean_mW']);cpu=3.3*cur*float(m['compute_ms'])/t
  cost=p-cpu;peak=float(m['peak_mW'])
  mm=[v for v in n if v['phase']==ph and v['id']==g and v['mode']=='phone_plus']
  for r in 'ABCD':
   q=[v for v in mm if v['route']==r]
   a=next(j for j in q if j['state']=='four'and j['corner']=='mid')
   lim=p+float(a['margin_mW'])
   peakstore=max(0,peak-lim)*float(m['width_ms'])/1000
   bank.append(dict(phase=ph,id=g,route=r,required=p,after_free_compute_mW=cost,nominal_perfect_balance_ceiling_mW=lim,nominal_loss_mW=a['loss_mW'],worst_slot_mA=a['worst_share_mean_mA'],conditional_h=a['conditional_h'],capacity_150pct_h=1.5*float(a['conditional_h'])if a['conditional_h']!='NA'else 'NA',nominal_period_net_mJ=a['margin_mJ_per_period'],nominal_even_with_free_compute_mW=lim-cost,ideal_full_171mW_margin=171-p,ideal_equal_cell_minimum_V=p/40,minimum_peak_energy_mJ=peakstore,usable_cap_at_3p6_to3V_min_uF=2000*peakstore/(3.6**2-9),negative_of20=sum(float(v['margin_mW'])<=0 for v in q),reason='energy necessary only. RF peaks, hardware and thermal open'))
 tab('conditions.csv',bank)
 print([(x['id'],round(x['after_free_compute_mW'],2),x['negative_of20'])for x in bank if x['phase']=='A0' and x['id'] in six and x['route']=='A'])
 arms=rows('ce7/trade.csv')
 for b in arms:b['result']='REJECT AS FULL SOLUTION. '+b['result']
 for r in ['E1','E2']:
  a=next(t for t in aa if t['corner']=='mid' and t['state']=='four'and t['variant']==r)
  arms.append(dict(route=r,design='USB supply, guarded PACK to AON, independent cuts. '+r[-1]+' x 620 ohm per source, low corner 607.6 each',startup='state.csv AON proxy. Business only USB, no battery fallback.',TB6='tb6.csv stray FAIL, short '+('FAIL'if r=='E1'else 'below only model'),fault='common false-good listener rail stuck 4.703V. Even ideal mid rail '+str(a['rail_at85_mW'])+' mW from battery at .85.',area='46 simultaneous reservation boxes E2. E1 less four 620. Not realized parts.',assembly='assembly.csv no satisfactory set, no actual layout',cost='UNKNOWN, iso/BOM.csv',result='REJECT'))
 for b in arms:
  b.update(temperature='thermal.csv hypothetical if delivered',mass='UNKNOWN. cost.json anchors',functional_qualified=0,release='NO')
 tab('architecture.csv',arms)
 f=rows('ce7/faults.csv');assert len(f)==36
 for x in f:x['evidence']='P/ce7/ '+x['evidence'];x['scope']='P evidence only. New service parity via ABCD.csv, no changed supply parts in main.'
 for r in ['E1','E2']:
  for x,test in zip(f[:9],['L spread and detach sequence','L hot/cold/spread. DCIR + OCV only','F empty and stagger RR/LR','F short, stray','F reverse and L open','L blind, common','F prematch + empty, L charge and weld','L hot + blind. No TS transfer model','L common and EA04 inherited']):
   f.append(dict(route=r,fault=x['fault'],comparison='E_boundary same rail energy, strict signed abs each source, forced error at port',evidence=test,scope='lab/F and L'+r[-1]+' series. No integrated IC or approval. L charge forces 4.221V /20mA all slots as fault, not RR/LR regulation.',native_new='ngspice 42 reduced boundary',fail_closed='UNPROVEN',exit=x['exit']))
 tab('faults.csv',f)
if __name__=='__main__':decision()
