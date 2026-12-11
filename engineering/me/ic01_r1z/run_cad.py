from preflight import *
assert window==2 and obj('KICAD_WITNESS.json')['refs']==183
data=csvread(prev(2,'X1_K2_FULL_PLACEMENT_AND_CLEARANCE.csv'))
rows=[dict(ref=r['ref'],layer=r['layer'],rot=int(r['rot_deg']),box=[float(r[z+'_mm']) for z in ['x0','y0','x1','y1']]) for r in data if r['case_id']=='K2_OD_RECON_367_PCB1_PRIMARY']
assert len(rows)==207
dump('OD_PCB1_LOCAL.json',rows)
logs=obj('NATIVE_ME.json')
t=cmd(['wsl.exe','-e',freecad,'-c',"exec(open('cad_witness.py').read())"])
logs.append(t);dump('NATIVE_ME.json',logs);print(t['stdout'],t['stderr'][-400:]);assert t['rc']==0 and Path('OCC_WITNESS.json').exists()
