"""DEC231 design review by actual board and net after joining full endpoints, domains, gaps, component map and physical witnesses."""
from graph6 import *
# Function-specific vetoes. Pin-level direction, identity and local missing loop are joined below.
criteria={}
def define(names,fn,limit,close,circuit,grade='C'):
 for k in names.split():
  assert k not in criteria
  criteria[k]=(fn,limit,close,circuit,grade)
def process():
 define('XTAL_N XTAL_P','U1.53/54 oscillator to Y1, 10pF shunts','Verify CL incl pad/trace, ESR, drive, startup vs ramp. C_X1/C_X2 space','Y1 drawing and load margin, spatial correction, quiet guard without common SW return','local','B')
 define('U0TXD U0RXD','U1.49 TX to TP or TP to U1.50 RX','Probe-only pad. No external drive defined or permitted','Prove TP access, ESD, high-Z off, level and no boot contention','local','B')
 define('IMU_INT1','U3.4 IRQ to U1.38 GPIO33','Firmware-selected mode and bias, local 3V3','Confirm BMI270 identity, polarity, edge and reset high impedance','local','B')
 define('BOOT0','R_BOOT0_PU 10k to U1.5 GPIO0 and test pad','Local strap bias only. TP must be unloaded','Verify VIH, RC and reset sampling across VCC ramps, TP leakage','local','B')
 define('EN_RST','R_EN_PU 10k to U1.4 with C_EN_RST 1u','10 ms nominal RC has no supply proof on slow or interrupted ramp','Resolve rail dropout, supervisor and reset release under bounce','rails')
 define('U2_RESET_N U2_INT_N','U2.1 pulled up or U2.11 open drain to GPIO34','P5 can fight U27 on restart, expander is not a safety veto','Ensure P5 defaults, watchdog, IRQ response and independent inhibit','wet')
 define('RF_50OHM RF_ANT','U1.1 matching network to ANT1','50 ohm target only. Discrete RF values unspecified, ANT1 overlaps wall','Confirm RF parts, stack, bonded reference, no metal window, isolation and enclosure detuning','rf')
 define('I2C_SCL I2C_SDA I2C1_SDA I2C1_SCL','U1 I2C0 to U2 U3 U6 and R1 or I2C1 via R1/L1 to U21','2k2 vs 4k7 separate pullups. Gauge power is independent. Verify stuck line and phantom power','Prove actual pin pairing, pull aggregate, bus capacitance, addressing, isolation and stuck recovery','flex')
 define('I2S_DIN','MK1.5 MK2.5 toward U1.44 on different boards','Straps differ. Verify inactive slot tri-state and powered-off bus','Resolve channel timing, common clock, return, emitter conflicts and port sealing','mic')
 define('I2S_DOUT I2S_LRCLK I2S_BCLK','U1 audio output or clock, U11/U20/mics only where shown','R2 to L1 not index-compatible. Audio switching transient could exceed budget','Physical fanout, skew, supply-off injection and load-shed proof','mic')
 define('SPK_R_P SPK_R_N SPK_L_P SPK_L_N','MAX98357A OUTP/OUTN floating BTL pair to J_SPK','Return through opposite output. Do not ground either pin','Match actual load, EMI loop, connector and worst pulse current, independent mute','amp')
 define('SDMODE_R SDMODE_L','Q_SHED and R_SDMODE to U11/U20.4','220k right vs 47k left. Opposing drive and audio startup under partial power','Check channel thresholds and default mute with 3V3 missing and VSYS present','amp')
 define('SPI_OPT_CS_L SPI_OPT_CS_R SPI_OPT_CLK SPI_OPT_MOSI OPT_DET VSYS_OPT_EN_MCU VSYS_OPT_EN','Dormant optical extension on R1 or U2.7 to series enable','A0 no display. No assured module mate or rail veto','Keep dormant. Resolve future off isolation, external GPIO direction, load and owner interface','flex')
 define('CAM_HREF CAM_VSYNC CAM_PCLK PRIVACY_LED_SENSE BTN_MAIN','R2 camera timing, LED feedback or external button input','No complete camera path. Clock and TX trial reverse direction. No hard common veto','Signed pin and data direction contract, privacy power-off and timing proof before any reuse','camera')
 define('DET_L_REM DET_R_REM N_DET_OR N_DET_OR_B','DET contact input or diode-summed shed request','Contact-first assumptions unproven, DET can float during bounce','Keyed adapter and independent contact-order evidence, break-before power, remove false detect','detach')
 define('WET_INT WET_PAD_L WET_PAD_R VTH_1V65 WET_EN_L WET_EN_R','TLV7031 pad compare, enable or diode return to GPIO13','Right threshold VSYS/2, left 3V3/2. P5 and U27 push-pull contention possible','Verify ON low at brownout, saline leakage, comparator rail and independent dry interlock','wet')
 define('V5_POGO_L V5_POGO_R','TPS22919 OUT and QOD to detachable pad 1','Wet lockout does not disconnect other battery pins, QOD path on loss','Independent shutoff and discharge, prove all 84 sequence rules with signed tolerance','detach')
 define('USB_DP USB_DM','USB-C to clamp IO, TAIL and U1.25/26','Unverified mirror and impedance, D2 can inject to VBUS','Paired return path, 90 ohm differential target, skew, ESD loop and actual tail mate','usb')
 define('CC1 CC2 TUSB_VBUS_DET VBUS_DET','U35 UFP, external VBUS sense or U2.9 divider','No host indication wiring. VBUS can arrive before VSYS and VCCP','CC role and default input budget, divider tolerance, fail-safe I/O and fault proof','usb')
 define('GND VBUS_5V VSYS 3V3 1V8 VDD_SPI_U1 VSYS_SRC_R VSYS_SRC_L SW_3V3 FB_3V3','Power distribution or local conversion','Cross-feed, floating returns and dropout. Buck LC and U5 bypass absent or unsupported','Prove local caps and ESR, EN reset and switched state table, source limits and return impedance','rails')
 define('FG_BIN_R FG_BIN_L FG_GPOUT_R FG_GPOUT_L FG_VDD_R FG_VDD_L','BQ27427 bias, regulator or IRQ','GPOUT pull only. BIN tied by 10k. B3 4.7u vs specified 2.2u','Resolve actual VDD capacitor, battery detection, sense direction and missing interrupt receiver','gauge')
 define('N_SHED_DRV N_SHED_DRVL N_SHED_PB N_SHED_PBL N_SHED_NB N_SHED_NBL HW_SHED_N VSYS_SNS VREF_L VREF_1V25','U19 shed chain or REF3312 analog reference','Open-drain pullup on dependent 3V3, divider identity and partial power state','Verify threshold plus hysteresis, startup direction, analog ground, bounded shutoff with no MCU','sense')
 define('ADC_SKIN_R ADC_SKIN_L','TH_SKIN and divider toward U1 ADC','Sensor coupling, AFE accuracy and independent veto unknown','NTC curve and location, shutdown with sensor open/short, coupled heat at G26','sense')
 for s in slots:
  for types,fn,lim,ret in [
   ('VBAT_SW NTC ISET VSET','Cell-side BQ25170 charge path, current, voltage or TS programming','15k/19k1 current exceeds TB6 in CC. BAT cap has inrush. No independently proved TS/veto','charge'),
   ('BQ_BAT BQ_VM G_CHG G_DSG PROT_MID','BQ2970 filter, detection or CSD85301Q2 gates and common drain','Body diode conduction and VM reference during PCM open. REG vs OVP and UVP unresolved','pcm'),
   ('ADC_VBAT','Cell divider and sampled RC','ADC injection when host is off, possible off-state bypass. Validate divider and acquisition timing','sense'),
   ('CSA_IN CSA ERR_INP ERR_INM OP_OUT GATE HP_NODE HP_B1 HP_B2','Shunt plus SGM8199 to error servo and series PMOS gate','Shunt code placeholder. Identity holds and error-loop startup. Gate bypass transient','branch'),
   ('DRAIN GATE_REV CMP_INM CMP_INP CMP_OUT VCC_CMP N_DPD N_QPC N_CN N_BP N_BN','Reverse comparator, diode bias, cross-control or opposed FET drain','D_SUP no forced DC, Q_REV biased to VSYS, powered downstream, reverse injection, contact feedthrough','branch')]:
   define(' '.join(t+'_'+s for t in types.split()),s+' '+fn,lim,'Verify '+s+' signed KCL, identity, component corners, Kelvin return, bounce, weld and independent veto',ret)
  define('BAT_'+s+'_N',s+' cell negative before PCM','May float when either FET opens. External return path unknown','Verify separate NTC return, reverse diode and welded PCM combinations','pcm')
 e,cu=audit();facts=obj('ce6/FACT.json');bom={h['uid']:h for h in rows('ce6/BOM.csv')};p=facts['physical'];d={(r['board'],r['net']):r for r in rows('ce6/ERC25.csv')}
 fit=obj('ce6/fit.json');ic=obj('ce6/ICD.json');assert ic['dual_fault']==63 and fit['rf'][13]['wall'][1]>0
 assert obj('ce6/lab/all20.json')['strict_sampled']==False
 domains=dict(local='3V3 / GND local. Global rail qualification pending',amp='VSYS, 3V3 / GND logic, differential speaker',pcm='VBAT_SW / cell VSS vs GND via low-side FET pair',charge='VBUS_5V and cell / PCM and USB GND',branch='VBAT_SW and VSYS_SRC / local GND through PCM',sense='VSYS reference or ADC 3V3 / local analog return',gauge='VSYS_SRC C3 through C2 to VSYS / B2 and C1',rf='3V3 VDDA / adjacent RF ground reference',detach='VBUS or cell / pogo GND vs BAT_N, sequenced',wet='3V3 left or VSYS right / local and pad return',usb='VBUS_5V, VSYS and host 3V3 / cable GND and shield',mic='3V3 mic or VSYS amplifier / FPC reference',camera='3V3 host / R2.25, module supply not assigned',flex='3V3 / R1 or R2 to L1 ground path not proven',rails='paths.json + ERC25.csv / USB return or cell PCM, distinct grounds')
 areas={'rf':'ANT1 1.224mm3 intrusion, keep entire zone blocked','detach':'Pogo radial loss at 2deg and no stroke signoff','mic':'vent projection 0.008 mm corner and unverified acoustic path','camera':'R2 expose receiver and hinge bend keepout, no camera substrate','flex':'R1/R2/L1 pinout and 0.16856444mm FPC-to-board at one corner','usb':'TAIL facing and shield fit, antenna/vent check at shared envelope'}
 ledger=[];rejected=[];updated=[];groups=defaultdict(list)
 for r in e:groups[r['board'],r['net']].append(r)
 assert len(groups)==234
 for (i,n),rs in sorted(groups.items(),key=lambda t:(t[1][0]['provisional_class']!='B',t[0])):
  fn,lim,act,fam,grade=criteria[n]
  orig={r['provisional_class']for r in rs};assert len(orig)==1
  was=orig.pop();objrefs=cu[i][n];ends=sorted({z['endpoint']for ts in objrefs.values()for z in ts if not z['endpoint'].startswith('track.')})
  prefix='PCB'+i+':';refs=sorted({t.split('.')[0]for t in ends});ids=[prefix+r for r in refs]
  assert all(p[prefix+s.split('.')[0]]['nets'][s.split('.')[1]]==n for s in ends)
  dirs={s:'/'.join(p[prefix+s.split('.')[0]]['pins'].get(s.split('.')[1],['NC','unknown']))for s in ends}
  parts={r:[bom[r]['pcb_MPN'],bom[r]['OD_ledger_MPN'],bom[r]['native_land'],bom[r]['state']]for r in ids}
  dr=obj(f'ce6/tenpostdrc{i}.json')
  lib=[z['items'][0]['description'].split()[1]for z in dr['violations']if 'mismatch'in z['type'] and z['items'][0]['description'].split()[1]in refs]
  gap=[a for a in facts['boards'][int(i)-1]['gap_screen']if any(t in refs for t in a[1:])]
  plugs=[r for r in refs if r.startswith('J')]
  if (i,n)in d:
   v0=d[i,n];fn=v0['root'];lim=v0['loss_or_reverse'];act=v0['real_block_reopen']
  if i=='2'and n in ('WET_PAD_L','WET_EN_L','V5_POGO_L','DET_L_REM','VTH_1V65','VBUS_5V','GND','3V3'):
   assert obj('ce6/clamp.json')['wet5000']['points'][1]['persists_if_off']
   lim+=' | D1.1/6 and .3/4 to .5, U28.5 QOD. Wet low can persist on drying. See clamp.json'
   act+=' + prove clamp I-V, DET and off-state recovery without sacrificing ESD or wet veto'
  if grade=='B':assert was=='B'and not plugs and not lib and not (i,n)in d and not any(bom[r]['state']=='IDENTITY_HOLD'for r in ids)
  env=areas.get(fam,'Unproved component body and solder tolerances')
  if any('POGO'in s for s in plugs):env+=' | '+areas['detach']
  if any('FPC'in s for s in plugs):env+=' | '+areas['flex']
  if any('TAIL'in s for s in plugs):env+=' | '+areas['usb']
  if 'ANT1' in refs:env+=' | '+areas['rf']
  if set(refs)&{'MK1','MK2'}:env+=' | '+areas['mic']
  if gap:act+=' + recover listed space conflicts'
  if lib:act+=' + reconcile footprint with signed drawing'
  if any('UNKNOWN'in z[:2] for z in parts.values()):act+=' + complete unknown MPN and tolerances'
  if 'IDENTITY_HOLD'in [z[-1]for z in parts.values()]:act+=' + resolve identity hold'
  basis='Local checks outstanding. Not immune to board-wide veto.'if grade=='B'else 'Major dependency. '+lim
  r0=dict(board=i,net=n,family=fam,function=fn,domain_return=domains[fam],direction_by_end=dirs,component_board_ledger_land_state=parts,connector=plugs,safety_signal=lim,mechanical_keepout=env,negative_screen_mm=gap,library_mismatch=lib,process=('4'if i=='3'else '6')+'L 0.8 mm nominal, stack unqualified. Verify 01005 floor, ordinary through vias, annular ring/escape, creepage, mask and assembly.',power_review=d.get((i,n),{}).get('uid','indirect'),raw='tenpostdrc'+i+'.json, partitions.json, FACT.json and ERC25.csv',dependent='ICD.json, fit.json, paths.json, energy.json, BOM.csv',verification='paired native exports, five spanning trees and unchanged Cu partition. Independent cross.py. Electrical signoff absent',islands=len(objrefs),rows=len(rs),initial=was,grade=grade,basis=basis,reopen=act,future='local rescreen after rail clearance and independent review' if grade=='B'else 'hold for system clearance and independent review',nominate='NO',route_authorized='NO')
  ledger.append(r0);rejected.append({q:r0[q]for q in ['board','net','initial','grade','basis','reopen','future','route_authorized']})
  for t in rs:updated.append({**t,'class':grade,'review':i+'/'+n,'reason':basis,'nominate':'NO'})
 tab('admission.csv',ledger);tab('blocked.csv',rejected);tab('reconciliation.csv',sorted(updated,key=lambda h:(h['board'],int(h['source_row']))))
 emit('nominees.csv','board,net,grade,evidence,nominate,route_authorized\n')
 print(Counter((h['initial'],h['grade'])for h in ledger),Counter((h['provisional_class'],h['class'])for h in updated))
if __name__=='__main__':process()
