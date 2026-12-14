"""Port-bound E1 test benches. Programmed CC, TS bias and static OVP crossings only. No manufacturer macro-model claims."""
from ed import *
import itertools
parts=obj('NATIVE.json')['parts'];safety=prev('SAFETY_AND_INTERFACE_DELTA')['A2'];slots=safety['slots']
def resistor(k,ends):
 a=parts[k];assert list(a['nets'].values())==ends,(k,a)
 m=re.match(r'([0-9.]+)([kM])',a['part']);return float(m[1])*dict(k=1000,M=1000000)[m[2]]
def bench(key,deck,names,analysis):
 n='spice/'+key
 deck_text=('* '+key+' DG01 conditional bench only\n'+deck+'\n.control\nset numdgt=12\nset wr_singlescale\nset wr_vecnames\n'+analysis+'\nwrdata '+n+'.dat '+names+'\nquit\n.endc\n.end\n')
 if (D/(n+'.dat')).exists():
  assert (D/(n+'.cir')).read_text()==deck_text
  r=obj('log/ng_'+key+'.json');assert r['rc']==0
 else:
  out(n+'.cir',deck_text)
  r=run('ng_'+key,linux('ngspice','-n','-b',n+'.cir'))
 assert not re.search('aborted|fatal|error:',r['stderr']+r['stdout'],re.I)
 rows=[list(map(float,a.split())) for a in (D/(n+'.dat')).read_text().splitlines()[1:]]
 assert len(rows)>10 and all(len(row)==len(names.split())+1 and all(map(math.isfinite,row)) for row in rows)
 return rows
def charge():
 a='Vbat cell 0 3.2\n';names=[];links={};analytic={}
 for t,r in slots.items():
  k=r['PCB']+':';u=parts[k+r['charger']];p=parts[k+r['protector']];fet=parts[k+r['fets']]
  assert list(u['nets'].get(str(i)) for i in range(1,10))==['VBUS_5V','ISET_'+t,'NTC_'+t,'GND','','','VSET_'+t,'VBAT_SW_'+t,'GND']
  assert p['nets']==r['protector_pins'] and fet['nets']==r['fet_pins']
  assert u['model']=='CC_'+t and p['model']=='OVP_'+t and fet['model']=='PATH_'+t
  rr=resistor(k+'R_ISET_'+t,['ISET_'+t,'GND']);rv=resistor(k+'R_VSET_'+t,['VSET_'+t,'GND'])
  assert [rr,rv]==[r['ISET_kohm']*1000,r['VSET_kohm']*1000]
  links[t]=dict(PCB=k,charger=r['charger'],protector=r['protector'],FET=r['fets'],ISET_ohm=rr,VSET_ohm=rv,identity_hold=r['identity_conflict'],NC=['STAT','PG'],protection=r['by_Value'],disputed_only=r['by_MPN'])
  for j,(gain,mul,reg) in enumerate([(270,1.01,r['charge_V'][0]),(300,1,sum(r['charge_V'])/2),(330,.99,r['charge_V'][1])]):
   # CC scale from unit test voltage and CCCS. Vbat DC sweep is a fixture, no cell dynamics.
   name=t+str(j);a+=f'Vprog{name} x{name} 0 1\nRiset{name} x{name} 0 {rr*mul}\nFcc{name} y{name} 0 Vprog{name} {gain}\nVread{name} y{name} 0 0\nBhead{name} h{name} 0 V={reg}-v(cell)\n'
   names.extend([f'i(Vread{name})',f'v(h{name})'])
   analytic[name]=[gain/(rr*mul),reg]
 for j,ib in enumerate([36.5,39.5]):
  for m,res in enumerate([1,4700,10000,27000,1e8]):
   a+=f'Ib{j}{m} 0 ts{j}{m} {ib}u\nRt{j}{m} ts{j}{m} 0 {res}\n'
   names.append(f'v(ts{j}{m})')
 rows=bench('charger',a,' '.join(names),'dc Vbat 3.2 4.46 .002')
 assert abs(rows[-1][0]-4.46)<1e-6
 errors=[];outcomes={}
 for j,(k,(amp,reg)) in enumerate(analytic.items()):
  errors.append(max(abs(x[1+2*j]-amp)for x in rows));errors.append(max(abs(x[2+2*j]-(reg-x[0])) for x in rows))
  outcomes[k]=dict(program_mA=1000*rows[0][1+2*j],regulation_V=reg,first_grid_at_or_above_V=next(x[0]for x in rows if x[2+2*j]<1e-10),under_50mA=amp<.05,above_TB6_if_delivered=amp>=.010)
 assert max(errors)<1e-7
 ts=[dict(R_ohm=r,V_unclamped=[rows[0][25+j],rows[0][30+j]],observation=o) for j,(r,o) in enumerate(zip([1,4700,10000,27000,1e8],['short proxy, disable','hot limit ambiguous','interior if return intact','cold threshold ambiguous','open proxy, linear current source outside compliance, voltage invalid']))]
 return dict(links=links,cc=outcomes,TS=ts,criteria=safety['limits'],thresholds=prev('DIGITAL_FEASIBILITY')['B1']['TS']['thresholds'],max_formula_difference_SI=max(errors),model='Static only. No cell, time qualification, CV loop, ISET stabilization, NTC return, compliance or PCM macromodel. Vprog branch current is negative, so Vread is positive. Headroom crosses zero at programmed regulation. High-R TS result outside compliance must not be used as pin voltage.',conclusion=safety['critical'],cell_limits=U,NTC_curve=U,pack='PACK142 research 2+2, no PACK149 substitution',release=False)
def shed():
 rt,rb,rh,rp,rd=[resistor(k,l.split()) for k,l in [('PCB1:R_SHED_V1','VSYS VSYS_SNS'),('PCB1:R_SHED_V2','VSYS_SNS GND'),('PCB1:R_SHED_HYS','VSYS_SNS HW_SHED_N'),('PCB1:R_SHED_PU','3V3 HW_SHED_N'),('PCB2:R_SHED_PDL','HW_SHED_N GND')]]
 assert parts['PCB1:U19']['model']=='SHED_SENSE'
 assert parts['PCB1:U19']['nets']==dict(zip('123456789','HW_SHED_N VREF_1V25 VSYS_SNS GND VSYS GND NC VSYS GND'.replace('NC','').split(' ')))
 deck='Vsys sys 0 3\nVpu pu 0 3.3\n';names=[];expect={}
 for j,(load,low) in enumerate(itertools.product(['open','left','stress'],[False,True])):
  # Static resistive brackets. PB base junctions, diode, detector, U1 and FPC impedance are not characterized.
  g=(0 if load=='open' else 1/rd)+(2/47000 if load=='stress' else 0)+(1/45 if low else 0)
  deck+=f'Rt{j} sys s{j} {rt}\nRb{j} s{j} 0 {rb}\nRh{j} s{j} o{j} {rh}\nRp{j} pu o{j} {rp}\nRd{j} o{j} 0 {1/g if g else 1e15}\n'
  names.extend([f'v(s{j})',f'v(o{j})'])
  def th(v,t,b,h):
   vo=(3.3/rp+v/h)/(g+1/rp+1/h)
   return v*(1+t/b)+t*(v-vo)/h,vo
  c=[th(v,rt*t,rb*b,rh*h)[0] for v,t,b,h in itertools.product([1.248,1.252],[.999,1.001],[.999,1.001],[.99,1.01])]
  expect[j]=dict(state='forced_sink' if low else 'open_drain_off',load=load,KCL_sys_out_V=th(1.25,rt,rb,rh),sense_corner_range_V=[min(c),max(c)])
 rows=bench('shed',deck,' '.join(names),'dc Vsys 3.045 3.10 .00005')
 for j,h in expect.items():
  t=next(r for r in rows if r[2*j+1]>=1.25);h.update(cross_V=t[0],output_V=t[2*j+2],grid_error_V=abs(t[0]-h['KCL_sys_out_V'][0]))
  assert h['grid_error_V']<.000051
 return dict(results=expect,load='Open removes left load, left assumes ideal link to PCB2 150k, stress also places both 47k PB factors at 0V. 45 ohm sink is hypothetical. No dynamic or valid logic guarantee. Independent branch delay cases do not model U19 propagation.',delay_max_at_low_overdrive=U,sensitivity='Vs ±2 mV, divider ±0.1%, hysteresis R ±1%. Test perturbations only. Require 3V3, Vref and bias through brownout, diode/detector/base loading, max delay and asynchronous isolation.')
if __name__=='__main__':
 c=charge();h=shed();wave=obj('spice/results.json')
 assert len(wave)==8 and all(x['status']=='FAIL_MODEL'for x in wave.values())
 pk=lambda k,t:wave[k]['peaks'][t]['absolute_mA']
 diff={t:abs(pk('stagger',t)-pk('refine',t)) for t in slots.keys() for t in [t.lower()]}
 dump('POWER.json',dict(version=version,charge=c,comparator=h,transient=dict(refinement_abs_mA=diff,peak_definition='Four independent -I(Vcell) probes. Discharge positive. 290–462 us only. Max absolute, no averaging. All eight cases fail as modeled. No physical inference.',source='spice/inputs.json and results.json. OD Y0 non-vendor behavioral branch after each hypothetical protector. Independent voltage-source cells. Static resistance and terminal voltage proxies, no SOC curve. TS and CC separate benches.',gmin='Retain ng_* stderr for failed intermediate stepping and subsequent solver recovery. Numerical refinement only on stagger. No certified timestep or error bound.',scope='The .33/.215 shunts, K2 OD, delay, capacitance and 82-ohm synthetic load are archived scenarios. Not hardware fits. 328-ohm residual if external ideal early inhibit, 1/2 C and +30% R sensitivity only. DCIR vs SOC/temperature/age, actual services, shunt MPN, hardware transfer, EMI and SOA UNKNOWN.',TB6='FAIL_MODEL / historical 16 of 16 FAIL',observability=prev('DIGITAL_FEASIBILITY')['B1']['observability']),formal_routing_authorized=False))
 print('E1',len(c['cc']),len(h['results']),diff)
