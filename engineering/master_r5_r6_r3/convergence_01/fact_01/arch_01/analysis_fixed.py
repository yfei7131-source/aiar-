"""Offline reductions of pinned data. No solver, schematic generation, part selection, or layout."""
from fixed_arch import *
from decimal import Decimal as Q
assert Path.cwd()==D
F=doc(1);I=doc(3);E=doc(6);cash=doc(8);rfq=doc(9);Z=doc(10);S=doc(11)
y2=json.loads(inherited('Y2_K2_EXCHANGE_CONTRACT.json'))
me=json.loads(inherited('Z1_DFM_CLEARANCE_AND_THERMAL_DELTA.json'))
inherited('TI_BQ25170_SLUSDJ8A.pdf')
for n in ('build.py','negative_tests.py','fixed.py'):aux(n)
M=json.loads(aux('MANIFEST.json'))
for t in M['files']:
 if t['path'] in extra:assert extra[t['path']]['sha256']==t['sha256']
R={v:{r['uid']:r for r in F['records'] if r['variant']==v} for v in V}
od,pp=(R[v] for v in V)
refs=I['electrical_by_uid']
def pad(u):
 assert refs[u]['crosscheck']=='MATCH'
 return dict(refs[u]['pcb_pad_net'])
def net(s):
 return sorted(u+'.'+p for u,d in refs.items()for p,n in d['pcb_pad_net'] if n==s)
def fixedrow(u):
 x=od[u];y=pp[u]
 # X1 placement is OD-only. Never transfer its mechanical label to PP.
 assert x['exact_MPN']==y['exact_MPN'] and all(x['original'][f]==y['original'][f] for f in ('part','parameters','pkg_verbatim','exchange_reason','SCM_string'))
 return x
def rev(uid):return fixedrow(uid)['original']['parameters']
check=obj('VALIDATION_RESULTS.json')
assert check['all_expected'] and check['candidate_sha256']==sha((D/'validate_fact_ledger_candidate.py').read_bytes())
assert check['base_sha256']==sha(raw(1))
assert [r['input_sha256']for r in check['tests'] if r['group']=='original16']==[r['input_sha256']for r in doc(5)['tests']]
# Staging geometry from the indexed drawings, not a native validation.
sizes={}
for v in I['objects'].values():
 if not v['path'].endswith('.kicad_pcb'):continue
 leaf=v['path'].split('/')[-1]
 src=inherited(leaf).decode()
 elements=[q for q in re.findall(r'(?ms)^\s*\(gr_\w+.*?^\t\)',src) if 'Edge.Cuts' in q]
 pts=[tuple(map(float,p)) for e in elements for p in re.findall(r'\((?:start|mid|end) ([-.0-9]+) ([-.0-9]+)\)',e)]
 a,b=zip(*pts)
 bounds=[round(max(a)-min(a),4),round(max(b)-min(b),4)]
 sizes[leaf[:4]]=dict(source=leaf,edge_entities=len(elements),arcs=sum('gr_arc' in e for e in elements),XY_sample_span_mm=bounds)
assert sizes['PCB1']['XY_sample_span_mm']==[42,7.8] and sizes['PCB1']['arcs']==0
def variant(v):
 r=R[v];h=F['summary'][v]
 key=v[:2]
 mass=me['same_version_mass_reference']['K2_'+key+'_RECON_'+str(len(r))+'__A0_NO_DISPLAY']
 proxy=next(x for x in cash['conditional_reference_only'] if x['variant_index']==v)
 buckets=Counter(x['electrical']['scope'] for x in r.values())
 branch={s:[t['uid']for t in r.values() if t['design_qty']==1 and t['refdes'].endswith('_'+s)] for s in ['RB','RR','LB','LR']}
 return dict(mounts=sum(x['design_qty'] for x in r.values()),boards=h['counts'],scope_counts=buckets,exact_name_open_by_board=Counter(x['board']for x in r.values() if x['exact_MPN']==U),known_body_only=h['audit']['three_axis_body_limits'],branch_tagged_mounts={k:len(q)for k,q in branch.items()},branch_tagged_total=sum(map(len,branch.values())),body_model_mass_g_with_legacy_allowance_once=mass['plus8_ONCE_cat_g'],net_model_mass_g=mass['net_cat_g'],Lab_conditional_CNY=proxy['model_Lab'],case_count=sum(t['board']==v for t in cash['same_version_cases']),source_topology=y2['authoritative_exchange_candidates']['primary_candidate' if key=='OD' else 'secondary_candidate']['topology'])
diff=sorted(set(od)-set(pp));swaps=sorted(k for k in set(od)&set(pp) if od[k]['exact_MPN']!=pp[k]['exact_MPN'])
assert not set(pp)-set(od) and len(diff)==4 and all('R_PU_' in k for k in diff)
assert swaps==['PCB1:U_CMP_R','PCB2:U_CMP_L']
stats={v:variant(v)for v in V}
assert all(od[k]['geometry']['body_max_XYZ']==[.63,.33,.26] for k in diff)
assert all(od[k]['geometry']['body_max_XYZ']==pp[k]['geometry']['body_max_XYZ']==[2.1,2.1,.8] for k in swaps)
struct=dict(by_variant=stats,OD_only=diff,replaced_names=swaps,PP_minus_OD=dict(mounted=-4,bodies_only_removed_sum_max_rectangles_mm2=round(sum(od[k]['geometry']['body_max_XYZ'][0]*od[k]['geometry']['body_max_XYZ'][1] for k in diff),6),model_mass_g=round(stats[V[1]]['body_model_mass_g_with_legacy_allowance_once']-stats[V[0]]['body_model_mass_g_with_legacy_allowance_once'],4),Lab_proxy_CNY=str(Q(stats[V[1]]['Lab_conditional_CNY'])-Q(stats[V[0]]['Lab_conditional_CNY']))),evidence='I01 + Y2 + ME + I08. Suffix count only for mounted refs ending _RB/_RR/_LB/_LR. It omits numeric IC names and shared functions. No saving follows from tag counts or bounding rectangles. Equal max comparator body sizes do not certify land or assembly compatibility. Physical mass, released area, actual cash UNKNOWN.')
# Match each set resistor to its own fixed pad net. No inference from reference name alone.
branches=[]
for tag,bno,charger,protect,fet,cs,revq,fg in [('RB',1,7,9,1,13,3,6),('RR',1,8,10,2,16,4,6),('LB',2,22,24,5,29,7,21),('LR',2,23,25,6,32,8,21)]:
 pre='PCB%d:'%bno
 ch,prot,dual,csa,series,gauge=[pre+k+str(n) for k,n in zip('UUQUQU',[charger,protect,fet,cs,revq,fg])]
 assert fixedrow(ch)['exact_MPN']=='BQ25170DSGR'
 p=pad(ch);assert p['8']=='VBAT_SW_'+tag and p['3']=='NTC_'+tag
 assert pad(prot)['2']=='G_CHG_'+tag and pad(prot)['3']=='G_DSG_'+tag
 assert pad(dual)['5']==pad(prot)['3'] and pad(series)['2']==pad(csa)['5']=='CSA_IN_'+tag
 assert pad(gauge)['C3']=='VSYS_SRC_'+tag[0] and pad(gauge)['C2']=='VSYS'
 def setting(k,no):
  r=pre+'R_'+k+'_'+tag
  assert pad(r)['1']==p[no]==k+'_'+tag and pad(r)['2']=='GND'
  m=re.fullmatch(r'formal_val=([.0-9]+)k_1pct',rev(r))
  return r,float(m.group(1)),net(p[no])
 vr,rv,vn=setting('VSET','7');ir,ri,ic=setting('ISET','2')
 vset={27:4.2,24:4.35}[rv]
 bounds=[270/(ri*1.01),300/ri,330/(ri*.99)]
 assert 10<min(bounds)<max(bounds)<800
 branches.append(dict(tag=tag,charger=ch,external_protection=[prot,dual],control_observation=[csa,series,pre+'Q_REV_'+tag,pre+'Q_HP_'+tag,gauge],NTC=p['3'],RVSET_uid=vr,VSET_net=vn,RVSET_kohm=rv,policy_V=vset,regulation_range_if_full_T_accuracy_V=[round(vset*j,5)for j in [.992,1.008]],RISET_uid=ir,ISET_net=ic,RISET_kohm=ri,fast_charge_calc_mA_min_nom_max=[round(x,5) for x in bounds],resistor_exact_MPN=[fixedrow(u)['exact_MPN'] for u in [vr,ir]]))
assert all(len(b['ISET_net'])==2 for b in branches)
charge=dict(channels=branches,evidence='I01/I03 source pin roles + TI SLUSDJ8A pp3,4,6,14. Table 7-1 VSET class. KISET 270/300/330 AΩ at 10<ICHG<800 mA, ±1% resistor string only. mA = KISET / R(kΩ), worst endpoints with 1.01 / 0.99. Voltage regulation ±0.8% at junction −40..125°C under §6.5 conditions. Independent component screens only, never simultaneous system limits.',limit='All four ISET nets in the fixed footprint index have only charger and resistor. All nominal settings <50 mA, p14 suggests added RC for stability in this region. Verify stability, termination with parallel load, cold starts, tolerance including tempco, NTC and PCM limits. Absence in this index alone is no proof of installed hardware. No circuitry or settings changed.',sets=E['cell_sets'],class_count=dict(indexed_4V20=2,indexed_4V35=2,PACK142_required=[2,2],PACK149_required=[1,3]),finding='I06 nominal part families only. PACK-142 class cardinalities match but cells are not locked to slots. PACK-149 needs a third HV position to claim full 4.35 V charge. A 4.20 V position cannot supply that setting. A lower end voltage needs separate factory consent and delivered-energy validation. No capacity credit, interchangeable slots or changed settings authorized. Reverse mismatch of a 4.20 V cell with a 4.35 V position is excluded.',safety='No validation from nominal agreement. Include regulation spread and PCM limits. The 20 mA LP400718 listing in I06 is not a charge ceiling guarantee. Fast-charge currents are not the TB6 waveforms. Keep directional isolation and charge protections independently witnessed.')
# Examine actual shared versus independent interfaces. Names indicate connectivity in the source only.
pogo={}
for u in ['PCB2:J_POGO_L','PCB3:J_POGO_R']:
 p=pad(u);assert p['5'].startswith('DET_') and p['7']=='GND'
 pogo[u]=p
rq=rfq['groups'][2]
assert rq['id']=='RFQ-03' and '7' in rq['review_text_only'][0] and rq['status']=='WAIT_SEND'
tail=pad('PCB1:J_TAIL_1')
assert tail==pad('PCB3:J_TAIL_3') and len(tail)==10
cam=sorted({t for d in refs.values() for _,t in d['pcb_pad_net'] if t.startswith('CAM_')})
assert cam==['CAM_HREF','CAM_PCLK','CAM_VSYNC']
fpc={u:pad(u) for u in ['PCB1:J_FPC_R1','PCB1:J_FPC_R2','PCB2:J_FPC_L1']}
named=lambda d:{n:p for p,n in d.items() if n not in ['GND',U]}
a,b,c=map(named,fpc.values())
matched={n:dict(left=c[n],right=('R1.'+a[n]) if n in a else 'R2.'+b[n]) for n in sorted((set(a)|set(b))&set(c))}
assert {'I2S_BCLK','I2S_LRCLK','I2S_DOUT','I2S_DIN','HW_SHED_N','DET_L_REM','VBUS_5V'}<=set(matched)
ports=dict(source='I03.electrical_by_uid staging PCB pads matched against historical SCH/NET. No continuity or mating claim.',pogo=pogo,RFQ03_source='I09 groups[2] + I06 POGO',issue='Each side has DET on board pad 5, GND on 7. RFQ-03 specifies setback on contact 7, I06 associates DET with setback. Mating face, mirror and vendor numbering UNKNOWN. With identity numbering setback would be on ground. Require signed plug-to-target-to-land map including make/break precedence, tolerances, both orientations and bounce before technical release. No RFQ edit or send.',right_tail_same_number=tail,tail_limit='Both tails share ten labels in pad order including return, NTC and wet interrupt. Mechanical pair numbering, FPC orientation, USB impedance and current loops unproved. Removing the connector moves these obligations.',left_to_right_same_name=matched,fpc_limit='Name matches across two right entries and one left entry, not a straight-through harness. I2S and left DET enter R2 while power, I2C1, sense and HW_SHED_N use R1. Do not remove a flex or repurpose unknown pads.',camera_names=cam,camera_limits='R2.1–3 and U1.19/21/22 show timing only. No CAM_D* payload, XCLK or CAM_PWDN net established under CAM_ naming. Aliases, serial bridge or external flex may exist. Need sensor identity, data lane and clock map, privacy interlock and measured off-state before capture. No proof of a working stream.',safety_pin_nets={k:net(k) for k in ['WET_EN_R','WET_EN_L','HW_SHED_N','PRIVACY_LED_SENSE','DET_R_REM','DET_L_REM','WET_INT']},fault='WET_EN_L includes U2 and U27 via flex and feeds U28. Right WET_EN_R stays on PCB3. Prove safe unpowered levels and noninterference at reset, MCU stuck, wet short and split flex. Wet VBUS switch is not proof of battery isolation. U2 privacy sense is not proof of independent denial.')
print('Fixed branches',[(b['tag'],b['policy_V'],b['fast_charge_calc_mA_min_nom_max']) for b in branches])
print('Interface',[(u,p['5'],p['7']) for u,p in pogo.items()],'RFQ-03 contact 7. Named flex matches',len(matched),'camera',cam)
print('Inventory',[(v,s['mounts'],s['branch_tagged_total'])for v,s in stats.items()],struct['PP_minus_OD'])
