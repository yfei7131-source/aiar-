"""Passive allocation and geometry only. No IO, frame or sensor implementation."""
from base3 import *
from bind import checked
def run():
 check();p=checked()['physical'];c=obj('ce2/ICD.json')
 cap={v0['ref']:v0 for v0 in p.values()if v0['ref'] in c['connector_facts']}
 for r,j in c['connector_facts'].items():
  b=mapf(load(board(int(j['board'][-1]))))[r];pads0={s[1]:s for s in many(b,'pad')if s[1]}
  for n,net,xy in j['pin_net_xy']:
   assert net==cap[r]['nets'][n] and math.dist(xy,world(b,pos(pads0[n],'at')))<1e-5
 gpio={int(s['gpio']):s for s in rows('ce2/GPIO.csv') if s['gpio']};chip=p['PCB1:U1']
 assert chip['value']=='ESP32-S3FH4R2' and all(x['net']==chip['nets'][x['pad']]for x in gpio.values())
 allow={n for n,v0 in gpio.items()if v0['category']=='REVIEW_ONLY' or v0['net'].startswith('CAM_')}
 assert allow=={14,15,16,36,37} and not allow&{0,3,45,46,26,27,28,29,30,31,32}
 u2=p['PCB1:U2'];assert u2['value']=='TCA6408ARSVR' and u2['nets']['10']=='' and u2['nets']['4']=='PRIVACY_LED_SENSE'
 r2=cap['J_FPC_R2']['nets']
 option=[('CLK',14,1,'out'),('TX',15,2,'out'),('RX',16,3,'in'),('CS_N',36,12,'out'),('REQUEST',37,13,'out'),('FAULT_N','P7',14,'in'),('SENSE','P2',10,'in')]
 proposed=[]
 for name,n,land,way in option:
  a=type(n)==int
  pad=gpio[n]['pad'] if a else {'P7':'10','P2':'4'}[n]
  t=chip if a else u2
  assert t['nets'][pad]==r2[str(land)]
  proposed.append(dict(signal=name,host=t['uid'],pad=pad,IO=n,direction=way,native_net=t['nets'][pad] or 'NO_CONNECTION',R2_test_conductor=land,trial='continued monitor'if n=='P2'else 'requires new conductor and assignment'if not t['nets'][pad]else 'requires function change',authorized=False))
 tab('serial.csv',proposed)
 # No SPI device code. Size + timing bounds are deliberately independent of content.
 data=[]
 for fmt,payload in [('320x240x16',153600),('640x480x16',614400),('JPEG_cap_32KiB',32768),('JPEG_cap_96KiB',98304),('2048x1536x16',6291456)]:
  for f in [4e6,8e6]:
   for retry in [0,1]:
    chunks=math.ceil(payload/256)
    dt=((payload+chunks*4)*8/f+chunks*.000025)*(1+retry)+.005
    data.append(dict(test=fmt,Hz=f,repeat_full=retry,read_ms=dt*1e3,limit_fps=1/dt,link_meets_15fps=dt<=1/15,double_bytes=payload*2,within_2MiB_before_RAM_reservation=2*payload<2**21,full_active_136mA_read_energy_mJ=dt*136*3.3,approval=False))
 tab('link_budget.csv',data)
 # Data rejection and independent power-loss requirements. No sensor-side CRC guarantee.
 failures=[]
 for fault in ['no_authority','boot_reset','brownout','detach','LED_dark','LED_short','occluded','revoked','stuck_request','lost_monitor_bus','bad_length','partial_frame','sensor_CRC_unknown','throttle','backfeed','switchA_weld','switchB_weld','dual_weld','clock_path_stuck','drain_open']:
  a=fault in ['switchA_weld','dual_weld'];b=fault in ['switchB_weld','dual_weld']
  failures.append(dict(event=fault,primary_weld=a,second_weld=b,energy_even_on_cut_request=a and b or fault=='backfeed',required='both breaks open + clock stop + tristate bus + discard all data + latched off. Maintain visible status through discharge.',check_mandatory='independent indicator and OFF witness at module. Stored consent not reusable. No captured data.',hardware='UNVERIFIED',permit=0))
 tab('privacy.csv',failures)
 # Orientation-fit search on actual pad coordinates. Translation by centroids. No cable inference.
 a,b=(c['connector_facts'][x]['pin_net_xy']for x in ['J_TAIL_1','J_TAIL_3'])
 assert all(x[:2]==y[:2] for x,y in zip(a,b))
 def center(rows):
  return [[x[i]-sum(y[2][i] for y in rows)/len(rows)for i in (0,1)] for n,t,x in rows]
 A=center(a);B1=center(b);trials=[]
 for flip in [-1,1]:
  for deg in range(0,360,90):
   s=math.sin(math.radians(deg));z=math.cos(math.radians(deg))
   T=[[z*x-s*y*flip,s*x+z*y*flip]for x,y in A]
   idx=[min(range(10),key=lambda i:math.dist(r,B1[i]))for r in T]
   trials.append(dict(reflect_y=flip<0,deg=deg,same_number_max_mm=max(math.dist(x,y) for x,y in zip(T,B1)),nearest_mm=max(math.dist(x,B1[i])for x,i in zip(T,idx)),seated_mismatches=sum(n!=i for n,i in enumerate(idx)),nearest_pin=[i+1 for i in idx]))
 assert sum(t['same_number_max_mm']<1e-5 for t in trials)==1
 mat=[]
 for side in 'LR':
  q=c['pogo'][side]['XY_mm'][2];nets=cap['J_POGO_'+side]['nets']
  for x,y in itertools.product([1,-1],repeat=2):
   to=[q.index([round(1.905+x*(u-1.905),2),round(.635+y*(v-.635),2)])+1 for u,v in q]
   assert len(set(to))==8
   for n,j in enumerate(to,1):
    mat.append(dict(side=side,flipX=x,flipY=y,spring=n,target_if_same_grid=j,logical_if_identity=nets[str(j)],recessed=n==7,DET_recess_matches=n==7 and j==5,qualified=False))
 tab('pogo.csv',mat)
 # Distance including pin assignment and tip diameter. Only a trial at the proposed 2x4 interface.
 tol=[]
 for a in rows('ce2/contact84.csv'):
  q=c['pogo'][a['side']]['XY_mm'][2];m,n=int(a['a']),int(a['b'])
  # Compare make-early and break-late. Recession on 7 per sketch, not DET5.
  for deg in [0,1,2]:
   gap0=(int(n==7)-int(m==7))*.18*(1 if a['event']=='make' else -1)
   skew=math.dist(q[m-1],q[n-1])*math.tan(math.radians(deg))
   rem=gap0-skew-.05
   tol.append(dict(side=a['side'],event=a['event'],a=m,b=n,angle_deg=deg,ideal_lead_mm=gap0,adverse_pair_error_mm=.05,lower_bound_mm=rem,passes_assumption=rem>0,physical=False))
 tab('order.csv',tol)
 # Passive RC release bound valid only if all sources isolated. Hold indicator while any uncertainty remains.
 ic=dict(version=version,allocation_counts=dict(preexisting_cam_conductors=3,additional_for_four_plus_request_and_fault=3,study_host_assignments=math.factorial(5),approved=0),tail_transform=trials,rows_84_meeting_condition={str(a):sum(r['angle_deg']==a and r['passes_assumption'] for r in tol)for a in [0,1,2]},physical_verified=0,privacy_inherited=c['privacy'],capture=False,reference=c['serial'],held='All assignments passive hypotheses requiring new mating drawings and authorization. P7 slow diagnostics only. P2 does not prove emitted light. Do not displace I2C1 gauge, straps, flash or PSRAM. External SPI CS, return plane, off-state isolation, level translators, independent supply pair, hardwired local revocation and status/energy comparators remain unimplemented. P7 is not the safety path.',serial_budget='8 MHz reference vs 4 MHz sensitivity, 256 byte blocks plus assumed four overhead bytes and 25 us gap, 5 ms stall, one full retry. No upper bound on frame size, latency, sensor ready, CRC, DMA, clock turnaround, lens volume or RAM availability. Reject overflow, timeout, truncation and unsupported integrity. Assumed 3.3V. 136 mA alone exceeds even four-source input bound. No always-on camera.',half_cycle_8MHz_ns=62.5,timing='Need sensor clock-to-data plus two flight delays plus level shifting, host setup and skew below half cycle. Margins, IO, ESD, rail sequencing and waveform unknown.',decay_3V3_to_50mV_ms_for_10u_1k=10*math.log(3.3/.05),leak_uA_for_50mV_1k=50,off='Example after loss of drive. No finite guarantee with 50uA leakage or open bleed. Physical gate and indication require signoff.',mechanical='Two B faces. Check actual tail reflections against mating and fold drawings. 1x8 0.70 pitch cannot rigidly mate to 2x4 1.27. Flip table is for separate unassigned 2x4 endpoints only. Trial .18 recess and .05 combined axial uncertainty. No pin assignment or ground priority assumed valid.',witness_radial_limit_for_0p24tip_0p60pad_mm=.18,radial_error_example_mm=.1+math.hypot(1.905,.635)*math.sin(math.radians(2))+.03,mating='Drawings, contact height, wipe, compression and wear limits UNKNOWN. Test radial proxy adds .10 datum shift, 2 degree yaw and .03 tip eccentricity.')
 record('ICD.json',ic)
 print(min(trials,key=lambda t:t['same_number_max_mm']),ic['rows_84_meeting_condition'],[x['read_ms']for x in data if x['test']=='JPEG_cap_32KiB'])
if __name__=='__main__':run()

