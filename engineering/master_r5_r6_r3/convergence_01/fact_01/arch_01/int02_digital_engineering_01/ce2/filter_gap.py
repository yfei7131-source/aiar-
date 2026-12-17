"""Extract native feedback delay separately; do not pass the OD branch off as a native board."""
from charge import *
check()
p=obj('ce2/native.json')['parts']
s='* CE02 actual R_CSA C_FILT against fixed Y0 OD branch filter; synthetic ideal CSA step, no bypass\n.include spice/od.lib\nVrail rail 0 3.2\nIload 0 input PWL(0 0 1u 0 1.01u 10m 501u 10m 501.01u 0 2m 0 2.00001m 80m 2.008m 80m 2.00801m 0 4m 0 4.00001m 80m 4.8m 80m)\nRslope input 0 1\n'
cols=[];labels=[]
for k in ['RB','RR','LB','LR']:
 a=['PCB1:','PCB2:'][k.startswith('L')]
 r=p[a+'R_CSA_'+k];c=p[a+'C_FILT_'+k]
 assert r['nets']=={'1':'CSA_'+k,'2':'ERR_INP_'+k} and c['nets']=={'1':'ERR_INP_'+k,'2':'GND'}
 assert r['part']=='47k' and c['part']=='4.7nF'
 shunt=.330 if k.endswith('B') else .215
 s+=f'E{k} dv{k} 0 input 0 {shunt}\nX{k} dv{k} 0 csa{k} rail 0 SGM8199A2_V0_TOL PARAMS: GAIN_CSA=100\n'
 # Independent copies of CSA to prevent loading from the comparison circuit.
 s+=f'Xb{k} dv{k} 0 b{k} rail 0 SGM8199A2_V0_TOL PARAMS: GAIN_CSA=100\n'
 for j,d,R,C in [('native','csa',r['part'],c['part'][:-1]),('od','b','4.7k','470p')]:
  node=j+k;cols.append('v('+node+')');labels.append(node)
  s+=f'R{node} {d}{k} {node} {R}\nC{node} {node} 0 {C}\n'
z=simulate('filter',s+'.tran 50n 4.8m 0 50n\n.control\nset numdgt=12\nset wr_singlescale\nset wr_vecnames\nrun\nwrdata delivery/ce2/filter.dat v(input) '+' '.join(cols))
assert z[-1][0]>.00479999
results={}
for j,k in enumerate(labels,2):
 x=[v[j]for v in z if .002<=v[0]<.004]
 results[k]=dict(ten_mA_peak_V=max(v[j]for v in z if v[0]<.002),eight_us_80mA_peak_V=max(x),above_reference_in_short_pulse=max(x)>=1.25,long_step_crossing_us=next(((v[0]-.004)*1e6 for v in z if v[0]>=.004 and v[j]>=1.25),None))
assert all(not r['above_reference_in_short_pulse'] for k,r in results.items() if k.startswith('native'))
record('filter_gap.json',dict(ports=results,reference_V=1.25,ideal_tau_us=[220.9,2.209],scope='Use the same SGM8199A2_V0_TOL macro independently at 3.2 V. R_S1..4 exact values UNKNOWN, shunts from fixed OD only. Open-loop screen; threshold crossing is not a trip. No error amp, FET, PCM or protection-loop guarantees. 10 mA and 80 mA pulses are artificial current tests only.',model_mismatch='All four native R_CSA 47k / C_FILT 4.7n vs OD 4.7k / 470p. Actual R_G 4.7k vs 470 and C_FB 4.7n vs 470p. Do not equate OD simulation to partial native board.'))
print(results)
