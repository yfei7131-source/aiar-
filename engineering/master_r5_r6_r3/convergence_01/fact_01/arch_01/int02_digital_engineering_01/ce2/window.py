"""Compare (i) strictly passive precharge and (ii) bounded workload at admitted pulse widths."""
from core import *
import gzip
from charge import simulate
def windows():
 check()
 bench='* Passive four-branch cold-start counterexample with reverse isolation\n.model block D(is=2n n=1.15 rs=1)\n'
 for j,E in enumerate([3.2,3.35,3.8,4.35]):
  bench+=f'V{j} cell{j} 0 {E}\nR{j} cell{j} a{j} 560\nD{j} a{j} bus block\n'
 bench+='C1 bus 0 262u IC=0\nRbleed bus 0 1Meg\nVrun permit 0 PWL(0 0 300m 0 300.01m 1)\nB1 bus 0 I=v(permit)*0.030/max(v(bus),2.5)\n.tran 10u 400m 0 10u uic\n.control\nset numdgt=12\nset wr_vecnames\nset wr_singlescale\nrun\nwrdata delivery/ce2/passive.dat v(bus) i(v0) i(v1) i(v2) i(v3)\n'
 z=simulate('passive',bench)
 q=dict(branch_peak_mA=[1000*max(abs(x[j]) for x in z)for j in range(2,6)],startup_3p07_ms=next((a[0]*1000 for a in z if a[1]>3.07),None),end_V=z[-1][1],worst_4p35_1pct_R_mA=4350/(560*.99))
 assert z[-1][0]>=.399999 and max(q['branch_peak_mA'])<10 and q['end_V']<3.07
 r=[];h=(B/'c1/shed.cir').read_text()
 for dur,cap in [(100,131),(300,262),(400,262)]:
  name=f'pulse{dur}'
  deck=h.split('quit')[0].replace('shed.dat',name+'.dat').replace('262u ic',str(cap)+'u ic').replace('1.005m .3345984 1.006m',f'{500+dur}u .3345984 {501+dur}u')
  z=simulate(name,deck)
  pk=1000*max(max(map(abs,x[4:]))for x in z)
  assert z[-1][0]>=.0079999
  r.append(dict(width_us=dur,C_uF=cap,peak_mA=pk,Vmin=min(x[1] for x in z),V_end=z[-1][1],pulse_start_us=500,rail_floor_for_study=3.07,model_envelope_only=pk<10 and min(x[1] for x in z)>3.07))
 record('load_window.json',dict(passive=q,preauthorized_pulse_study=r,meaning='No authorization inferred. Same ideal 8mA limit model, no high load allowed after removal. Current bound constructed, voltage illustration only. Distinct passive circuit has diode model and high R, no sensing, finite start-up and cannot supply the 30mW floor. Decks in c2 are isolated fixtures.'))
 print(q,r)
if __name__=='__main__':windows()
