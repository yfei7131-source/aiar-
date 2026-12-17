"""Detail B variant only. Feed from the limited store, never connect to a bare cell."""
from iso7 import *
from bank import slow
def boost():
 note(10,10,'ZYD HALO   /   CR07   |   B2  -  BUSINESS CONVERTER INSERT FOR X206    /   TEST ONLY',2.3)
 note(10,17,'Replaces X206 only for B2. Requires a separate supervised enable, three-stage guard trials and protected RAW storage. No physical release.')
 note(10,26,'01    RAW reservoir boundary                 02    Regulated business output                 03    Mode straps and start-up')
 passive('J401','from B_RAW',45,46,'B_RAW','B_RET','B2')
 passive('C401','22u effective >=5u',45,67,'B_RAW','B_RET','B2')
 passive('J402','supervisor RUN',45,89,'B2_RUN','B_RET','B2')
 passive('R401','100k default OFF',45,109,'B2_RUN','B_RET','B2')
 ports2=ports('EN:input SEL:input CFG1:input CFG2:input CFG3:input VOUT:power_out LX2:passive GND:power_in LX1:passive VIN:power_in EP:power_in')
 add('U401','TPS63900DSKR',155,60,'TPS63900',ports2,'B2_RUN B_RET CFG1 CFG2 CFG3 B_3V3 LX2 B_RET LX1 B_RAW B_RET'.split(),'B2')
 passive('L401','2.2uH / Isat HOLD',155,86,'LX1','LX2','B2')
 passive('C402','22u effective >=10u',155,109,'B_3V3','B_RET','B2')
 passive('J403','3V3 rail',155,129,'B_3V3','B_RET','B2')
 for j,val in enumerate(['36.5k 1pct','0R','16.2k 1pct']):
  passive(f'R{402+j}',val,265,47+21*j,'CFG'+str(j+1),'B_RET','B2')
 add('X401','3.0 / 2.7 V test only',265,117,'UVLO',ports('SENSE:input AON:power_in RET:power_in RUN:output'),['B_RAW','B_AON','B_RET','B2_RUN'],'B2')
 passive('J404','from B_AON',265,138,'B_AON','B_RET','B2')
 note(10,152,'04    Series isolation detail for one X201..204 branch    /    Repeat independently, no common MCU dependency allowed.')
 for j in range(3):
  a=['CELL','MID1','MID2'][j];b=['MID1','MID2','B_RAW'][j]
  add('X'+str(410+j),['7.5mA primary','8.5mA secondary','8.5mA tertiary'][j],50+105*j,170,'CutCell',ports('IN:passive RTN:passive OUT:passive'),[a,'B_RET',b],'B2')
  passive('C'+str(410+j),'stray 100p stress',50+105*j,192,a,b,'B2')
 note(10,210,'SEL low, both voltage codes 3.3 V. Converter ICL code unlimited at the isolated buffer only. No claim for cell peak, converter startup or SOA.',1.45)
 note(10,218,'B2_RUN is hypothetical. No substitution of historical UV thresholds. Series field coupling, stuck barriers, shared bypass paths and failure timing need evidence.',1.45)
 def library(pfx):return '\n'.join(f'(symbol "{pfx}{k}" {s}'for k,s in lib.items())
 emit('iso/Boost.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "CR07")\n'+library('')+')\n')
 f=B/'iso/sym-lib-table';s=f.read_text().strip()
 emit('iso/sym-lib-table',s[:-1]+'\n (lib (name "Boost")(type "KiCad")(uri "\u0024{KIPRJMOD}/Boost.kicad_sym")(options "")(descr "CR07 B2 isolated insert")))\n')
 sch=f'(kicad_sch (version 20231120) (generator "CR07") (uuid "{sid}") (paper "User" 330 230) (lib_symbols\n'+library('Boost:')+')\n'+'\n'.join(body)+f'\n(sheet_instances (path "/" (page "1"))))\n'
 emit('iso/Boost.kicad_sch',sch.replace('"Study:', '"Boost:').replace('project "Study"', 'project "Boost"'))
 emit('iso/Boost.kicad_pro','{}\n');tab('iso/boost.csv',parts);put('iso/boost_nodes.json',{r+'.'+p:n for (r,p),n in expected.items()})
 shutil.copytree(B/'iso',temp/'upgrade')
 runnative('boost',1,temp/'upgrade/Boost.kicad_sch',False)
 assert {r+'.'+p:n.removeprefix('/') for (r,p),n in net(load(B/'check/boost1.net')).items()}==read('iso/boost_nodes.json')
if __name__=='__main__':
 boost()
 ans=[]
 for g,k in [('W','cold'),('G05','cold'),('G09','mid')]:
  for h in [100,50]:
   ans.extend(slow(g,h,k,True));tab('boost.csv',ans)
