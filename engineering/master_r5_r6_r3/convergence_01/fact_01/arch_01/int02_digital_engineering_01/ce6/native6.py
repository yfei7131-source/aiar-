from basis import *
def k10(*a):
 z=C['linux']+'/ce6/_run/'
 return linux('env','LD_LIBRARY_PATH='+':'.join(z+p for p in ['k10/usr/lib/x86_64-linux-gnu','localdep/sys/usr/lib/x86_64-linux-gnu','localdep/sys/usr/lib']),z+'k10/usr/bin/kicad-cli',*a)
def tenproof():
 p=tmp/'kicad10.deb';q=info(p.read_bytes());assert q['sha256']=='38721bf8c584e9191e4f2738a4a7204f0062e4cc2c47e17c7614384d55b87e48'
 r=native('ten',k10('version'));assert r['stdout'].strip()=='10.0.8'
 files=[u for u in (tmp/'localdep').glob('*.deb') if not (u.parent/(u.stem+'-full.deb')).exists()]
 record('KiCad10.json',dict(release='https://launchpad.net/~kicad/+archive/ubuntu/kicad-10.0-releases/+build/33885162/+files/'+ 'kicad_10.0.8~ubuntu24.04.1_amd64.deb',deb=q,local_only=True,license='GPL-3.0-or-later (KiCad). Ubuntu noble shared libraries via apt-cache SHA256. No binaries redistributed.',libraries={u.name:sha(u.read_bytes()) for u in files}))
def reports(stage):
 check()
 if stage=="tenpre":tenproof()
 for i in (1,2,3):
  f=rel(board(i,'kicad_sch'));net=board(i,'net')
  if stage=='post' and info(board(i,'kicad_sch').read_bytes())!=obj('ce6/T0.json')['inputs'][f]:
   old=netdict(load(net))
   native('net%d'%i,linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o',rel(net),f))
   assert old==netdict(load(net))
  for k in ('erc','drc'):
   tag=stage+k+str(i);opts=['sch','erc'] if k=='erc' else ['pcb','drc','--schematic-parity','--all-track-errors']
   invoke=k10 if stage.startswith('ten') else lambda *args:linux('kicad-cli',*args)
   native(tag,invoke(*opts,'--format','json','--severity-all','--exit-code-violations','-o','ce6/'+tag+'.json',f if k=='erc'else rel(board(i))),ok=(0,5))
   a=obj('ce6/'+tag+'.json');print(i,Counter(x['type']for h in a.get('sheets',[a])for x in h['violations']),len(a.get('unconnected_items',[])),len(a.get('schematic_parity',[])))

if __name__=='__main__':reports(sys.argv[1])
