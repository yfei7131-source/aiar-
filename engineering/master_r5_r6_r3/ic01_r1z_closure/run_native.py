"""Generate only incremental, fixed-object decks. Execute ngspice in WSL. No production tree access."""
from preflight import *
assert window==0 and obj('PREFLIGHT.json')['task']==task
y=oldjson(0,'Y1_PREFAULT_POWER_BOUNDARY.json')
cases={int(t[3:5]):a for key in ('part_a_system_boundary_cases','part_b_cloc_extreme_dcbias_cases') for t,a in y[key].items()}
def source(i):
 a=cases[i];data=prev(0,a['netlist_rel'])
 assert sha(data)==a['netlist_sha256'] and sha(prev(0,a['log_rel']))==a['log_sha256']
 return data.decode()
lib=here/'native/lib'; decks=here/'native/decks'
for d in (lib,decks):d.mkdir(parents=True,exist_ok=True)
for f in ls(0,parent,old+'/power_validation/lib'):
 (lib/Path(f).name).write_bytes(raw(0,f))
results=[]
prior={v['id']:v for v in obj('NATIVE_RUNS.json')} if Path('NATIVE_RUNS.json').exists() else {}
def solve(key,source_id,deck,extra,required):
 deckname=key+'.cir';log=key+'.log'
 content='* '+task+' | '+key+' | MODEL ONLY. Parent deck follows with documented deltas.\n'+deck
 if key in prior and (decks/deckname).read_text().strip()==content.strip() and not prior[key]['missing']:
  run=prior[key]['execution']
 else:
  write(decks/deckname,content)
  run=cmd(['wsl.exe','-e','ngspice','-b','-o',log,deckname],decks)
 out=(decks/log).read_text(encoding='utf8',errors='replace')
 ms={k:float(v) for k,v in re.findall(r'^(\w+)\s+=\s+([-+0-9.eE]+)',out,re.M)}
 fail=[k for k in required if k not in ms]
 row=dict(id=key,input=cases[source_id]['case_id'],delta=extra,execution=run,measured_SI=ms,missing=fail)
 results.append(row);dump('NATIVE_RUNS.json',results)
 assert run['rc']==0 and not fail and 'ngspice-42 done' in out and not re.search('aborted|measure.*failed|fatal|timestep too small',out,re.I) and ('stepping failed' not in out or 'Transient op finished successfully' in out),(key,fail,out[-800:])
 print(key,{k:v for k,v in ms.items() if k in ['v3_min','v1_min','e3_evt','fwd_lr','q_lr','i2t_lr','pk_lb','vp_pre']},flush=True)
# 4 -> 2, no FW. Force same B_l3 135 mW idle, 35 mW 1V8 on both. Include 1 us ramps WITHIN the 400 us event.
for event,cold in [(307,False),(617,False),(580.8,False),(307,True)]:
 for src,route in [(7,'A'),(6,'B')]:
  d=source(src)
  if cold:
   # Match the separate R1Y 0 C resistance corner, plus 3.10 V as a combined low-OCV challenge.
   for a,b in [('.temp 60.0','.temp 0.0'),('1.1323','1.742'),('1.0478','1.612'),('3.200','3.100')]:
    assert a in d; d=d.replace(a,b)
  assert 'V_p3 np3 0 DC 0.155000' in d and 'V_p1 np1 0 DC 0.035000' in d
  d=d.replace('V_p3 np3 0 DC 0.155000',f'V_p3 np3 0 PWL(0 0.135 30m 0.135 30.001m {event/1000} 30.399m {event/1000} 30.400m 0.135 80m 0.135)')
  d=d.replace('quit',"""meas tran v1_min MIN v(v1v8) FROM=30m TO=80m
meas tran vp_pre AVG v(v3v3) FROM=29.6m TO=29.95m
meas tran e3_evt INTEG p_3v3_load FROM=30m TO=30.4m
meas tran e1_evt INTEG p_1v8_load FROM=30m TO=30.4m
meas tran epa_evt INTEG p_plane_a FROM=30m TO=30.4m
meas tran eterm_evt INTEG p_batt_term FROM=30m TO=30.4m
meas tran esrc_evt INTEG p_batt_ideal_src FROM=30m TO=30.4m
quit""")
  solve(f'{route}_OD_{event}_'+('combined' if cold else 'aged'),src,d,dict(route=route,branch='OD',ocv_V=3.10 if cold else 3.20,temp_C=0 if cold else 60,base_removable_DCR_ohm=[1.742,1.612] if cold else [1.1323,1.0478],idle3_mW=135,load1_mW=35,peak3_command_mW=event,window_us=400,ramp_each_us=1,FW=False),['e3_evt','e1_evt','epa_evt','eterm_evt','esrc_evt','v3_min','v1_min','vp_pre','v3_ss'])
# Hold both bus banks at 131 uF per side. C_LOC varies independently. Retain original open/close sequence and input R.
for src in [19,20]:
 for cap in [1.0,1.5]:
  d=source(src)
  assert d.count(' 1.0u\n')==2 and d.count(' 131.0u')==2
  d=d.replace(' 1.0u\n',f' {cap}u\n').replace('.tran 25n 0.900m 0.295m 25n','.tran 5n 0.900m 0.295m 5n')
  add=[];need=[]
  for side in ('rb','rr','lb','lr'):
   add.extend([f'let pos_{side} = (abs(i_{side}) + i_{side})/2',f'let sq_{side} = pos_{side}*pos_{side}'])
   if side!='lr':add.append(f'meas tran fwd_{side} MAX i_{side} FROM=0.295m TO=0.900m')
   for v,x in [('q','pos'),('i2t','sq')]:
    add.append(f'meas tran {v}_{side} INTEG {x}_{side} FROM=0.295m TO=0.900m')
   need+=['pk_'+side,'fwd_'+side,'q_'+side,'i2t_'+side]
  d=d.replace('quit','\n'.join(add)+'\nquit')
  solve(('OD' if src==19 else 'PP')+'_bounce_'+str(cap).replace('.','p'),src,d,dict(C_loc_uF=cap,bus_each_uF=131,dt_max_ns=5,gate_ns_assumption=600,pogo_nH=10),need)
