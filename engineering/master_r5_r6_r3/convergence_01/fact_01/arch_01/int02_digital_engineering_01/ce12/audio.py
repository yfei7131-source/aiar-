"""Synthetic rising-edge serial link test. No acoustic samples, no MCU execution."""
from j import *
import random
from collections import Counter
D=I/'rx'
N=netlist(J/'raw/S3.net')
nets={'.'.join(k):q[0].removeprefix('/') for k,q in N.items() if q[0].startswith('/')}
eda=get(J/'log/cli_S5_readback.json')['response']['value']['net']['components']
observed={z['props']['Designator']+'.'+p:q['net'] for z in eda.values() for p,q in z['pinInfoMap'].items()}
def link(net,points):
 for pin in points.split():assert nets[pin]==observed[pin]==net,(net,pin)
for net,pts in [('BCLK','U91.17 U69.1'),('WS','U91.18 U69.2'),('SDI','U91.27 U69.4 R1213.1'),('SDO','U91.38 U69.3 R1214.1'),('ACK','U69.12 MK1.6 MK2.6 J19.3'),('AWS','U69.11 MK1.5 MK2.5 J19.4'),('ADI','U69.9 R1201.2 R1202.2 R1203.1 J19.5'),('SD_L','MK2.7 R1202.1'),('SD_R','MK1.7 R1201.1'),('RET','MK1.2 MK1.4 MK2.1 MK2.2 MK2.4 U1156.2 U69.6 U69.8 C51.2 C52.2 R1203.2 J19.9'),('AUD33','U1156.6 U1156.5 U69.13 MK1.1 MK1.3 MK2.3 C51.1 C52.1'),('HS33','U69.14 U69.15 U69.16 U69.5 U1156.1 U91.2 C1205.1 R1204.1'),('AUD_OE_N','R1204.2 U1204.4 U69.7'),('PLAY','U90.T23 U1154.1 R1207.1'),('MUTE','J8.3 U1154.2 U90.U24 R1208.1'),('AUD_EN','U1154.4 U1156.3 U1204.2'),('AON','U1204.5 U1154.5')]:link(net,pts)
rng=random.Random(279288)
pairs=[(-131072,131071),(-1,0),(1,-2),(0x15555,-0x15555)]+[(rng.randrange(-131072,131072),rng.randrange(-131072,131072)) for i in range(60)]
expect=[q for a in pairs for q in a];tab(D/'expected.csv',[dict(frame=i,left=x,right=y) for i,(x,y) in enumerate(pairs)])
clk=3072000.;period=1e9/clk
exe=W/'receive'
run('gcc',['wsl.exe','-d','Ubuntu-24.04','--exec','gcc','-std=c11','-O2','-Wall','-Wextra','-Werror','ce12/receive.c','-o',exe.as_posix()])
data=[]
for case in 'normal lr_swap collision missing_L open_return early no_play no_permit hs_off clk_lost ws_glitch one_bit_late stuck_low data_hiZ rail_loss'.split():
 b=[];pwr=case!='hs_off';play=case!='no_play';permission=case!='no_permit'
 en=pwr and play and permission
 # Settling policy: wait 25 ms of clocks after all rails valid; never interpret cold data.
 for j,(l,r) in enumerate(pairs):
  for slot in [0,1]:
   for phase in range(32):
    k=64*j+32*slot+phase;ts=25e6+(k+.5)*period
    if case=='clk_lost' and k==34:continue
    valid=en and not(case=='rail_loss' and k>=64*4)
    ws=1-slot if case=='ws_glitch' and k==42 else slot
    sh=phase-(2 if case=='one_bit_late' else 1)
    drivers=[]
    for side,val in enumerate((l,r)):
     sel=(1-side if case=='lr_swap' else 0 if case=='collision' else side)
     if case=='missing_L' and not side:continue
     if valid and sel==slot and 0<=sh<24:drivers.append(((val&0x3ffff)<<6)>>(23-sh)&1)
    # Z outside valid window is discharged by 100k only in the logic model.
    bit=drivers[0] if len(drivers)==1 else -1 if drivers else 0
    if case=='stuck_low':bit=0
    if case in ['open_return','data_hiZ'] or (case=='early' and j<10):bit=-1
    b.append(f'{ts:.6f} {int(valid)} {ws} {bit}\n')
 # no edges on a truly inactive source. Rows with permit=0 are monitor ticks only
 vec=''.join(b);put(D/(case+'.edges'),vec)
 start=time.time()
 z=sp.run(['wsl.exe','-d','Ubuntu-24.04','--exec',exe.as_posix()],input=vec.encode(),capture_output=True,timeout=20)
 put(D/(case+'.csv'),z.stdout)
 actual=list(csv.DictReader(io.StringIO(z.stdout.decode())))
 match=sum(a==int(q['signed18']) and int(q['slot'])==i%2 and int(q['raw24'],16)==((a&0x3ffff)<<6) for i,(q,a) in enumerate(zip(actual,expect)))
 ok=z.returncode==0 and match==len(actual)==len(expect)
 passed=ok if case=='normal' else (not en and not actual and z.returncode==0) if not en else not ok
 data.append(dict(case=case,source_sha256=sha(vec),read_sha256=sha(z.stdout),expect_words=128 if en else 0,actual=len(actual),matched=match,receiver_rc=z.returncode,complete=ok,verdict='PASS_SCOPED' if passed else 'FAIL',stderr=tidy(z.stderr).strip(),s=time.time()-start))
 print(case,z.returncode,len(actual),match,passed)
tab(J/'B_receive.csv',data);assert all(t['verdict']=='PASS_SCOPED' for t in data)
# Threshold sensitivity. Not a claim of VOH for this transducer. Output strength and harness load not measured.
t=[]
for cap,R,dly,duty,su in itertools.product([20,70,140,200],[25,100],[6,20],[.45,.5],[10,20]):
 tau=(33+R)*cap*.001
 rise=math.log(4)*tau
 settle=period*duty-18-2*dly-rise-su
 t.append(dict(load_pF=cap,assumed_driver_ohm=R,axc_one_way_ns=dly,duty=duty,assumed_setup_ns=su,RC_to75_ns=rise,remaining_ns=settle,sd_margin_high_if_VOH_0p8VDD_mV=165,sd_margin_low_if_VOL_0p2VDD_mV=165,pulldown_to25_ns=cap*100*math.log(4),idle7clocks_ns=period*7,boundary='outside load data' if cap>140 else 'sensitivity only'))
tab(J/'B_timing.csv',t)
# X60 attachment is *conditional*, not a port-controller safety decision.
ctrl=[]
for req,dry,hs,play,consent in itertools.product([0,1],repeat=5):
 permit=req and dry;adu=play and consent
 ctrl.append(dict(req=req,dry=dry,hs=hs,play=play,MUTE_legacy_run=consent,PERMIT=permit,USB_EN=permit and dry,USB_OE_N=(1-permit) if hs else 'unpowered',AUD_EN=adu,AUD_OE_N=1-adu if hs else 'unpowered',AUD33_assuming_rails=adu and hs,fault='stuck req permits with no valid attach' if permit else 'not proof of absence of backfeed'))
tab(J/'B_control.csv',ctrl)

