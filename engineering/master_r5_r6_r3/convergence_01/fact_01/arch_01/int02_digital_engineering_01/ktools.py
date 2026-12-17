from ed import *
def ki(*args):
 return [x.replace(C['linux'],'/proc/self/cwd') for x in linux('kicad-cli',*args)]
if __name__=='__main__':
 first=obj('TOOL_ADMISSION.json')
 for k,name in [('pcb drc','drc'),('sch erc','erc'),('sch export netlist','net')]:
  x=run('T0_ki_'+name,ki(*k.split(),'--help'))
  first['ki_'+name+'_help']=x['rc']
 q=run('T0_ki_smoke',ki('pcb','drc','-o','delivery/io.rpt','delivery/tool_io.kicad_pcb'))
 assert (D/'delivery/io.rpt').stat().st_size>30
 first.update(kicad_recovery='9.0.9. ASCII alias /proc/self/cwd of the same directory resolves initial wx HOME failure. Empty smoke file tests invocation only.',ngspice='42',FreeCAD='1.1.3 OCC 7.9.3',KiCad='9.0.9',license='Installed local OSS tools only. See dpkg copyright notices, native version logs and T0_licenses. No external licensing service invoked.',initial_RC_retained=True)
 run('T0_licenses',linux('python3','-c',"import glob,json; print([(f,json.load(open(f)).get('license')) for f in glob.glob('/mnt/d/ZYD-Toolchain/freecad/conda-meta/freecad-*.json')]); print([(n,list(dict.fromkeys([r.strip() for r in open('/usr/share/doc/'+n+'/copyright') if r.startswith('License:')]))[:15]) for n in ('kicad','ngspice')])"))
 dump('TOOL_ADMISSION.json',first)
