from ed import *
guard()
assert not (D/'delivery').exists()
out('delivery/.gitignore','*\n','xb')
for n in ('cache','config','tmp'):(D/'delivery/runtime'/n).mkdir(parents=True,exist_ok=True)
r={}
for k,a in [('host',['sh','-c','id -un; pwd; free -m; df -h .; dpkg-query -W kicad ngspice; head -n 12 /usr/share/doc/kicad/copyright; head -n 15 /usr/share/doc/ngspice/copyright; ls /mnt/d/ZYD-Toolchain/freecad/conda-meta/freecad*.json']),('kicad',['kicad-cli','version','--format','about']),('drc_help',['kicad-cli','pcb','drc','--help']),('erc_help',['kicad-cli','sch','erc','--help']),('net_help',['kicad-cli','sch','export','netlist','--help']),('ng',['ngspice','--version']),('ng_help',['ngspice','--help']),('fc_help',[F+'/bin/freecadcmd','--help']),('fc_ver',[F+'/bin/freecadcmd','--version']),('pcbnew',['/usr/bin/python3','-B','-c','import pcbnew as p;print(p.GetBuildVersion(),p.LoadBoard.__doc__);b=p.BOARD();assert p.SaveBoard("delivery/tool_io.kicad_pcb",b);print(p.LoadBoard("delivery/tool_io.kicad_pcb").GetCopperLayerCount())'])]:
 v=run('T0_'+k,linux(*a,cad=k.startswith('fc')),None,45);r[k]=v['rc']
out('delivery/smoke.cir','* admission control only\nV1 p 0 DC 1\nR1 p mid 1k\nR2 mid 0 1k\n.op\n.print op v(mid)\n.end\n')
t=run('T0_op',linux('ngspice','-n','-b','delivery/smoke.cir'),None)
r['op_0p5V']=t['rc']==0 and re.search(r'(?i)\bmid\s+5\.0+e-01',t['stdout']) is not None
out('delivery/fctest.py',"""import FreeCAD as App,Part
print(App.Version(),Part.OCC_VERSION)
d=App.newDocument('Check');q=d.addObject('Part::Box','Test');q.Length=3;q.Width=4;q.Height=2;d.recompute()
d.saveAs(str(__import__('pathlib').Path('delivery/Check.FCStd').resolve()))
App.closeDocument(d.Name)
d=App.openDocument(str(__import__('pathlib').Path('delivery/Check.FCStd').resolve()))
print('reopened',d.Test.Shape.Volume)
assert abs(d.Test.Shape.Volume-24)<1e-5 and d.Test.Shape.isValid()
""")
t=run('T0_fc',linux(F+'/bin/python','-B','delivery/fctest.py',cad=True),None,90);r['fc_roundtrip']=t['rc']
dump('TOOL_ADMISSION.json',r)
print(r)
