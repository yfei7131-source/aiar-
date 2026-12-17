from fixed import *
import sys
for script in sys.argv[1:]:
 x=call(['python','-B',script]);dump(script.removesuffix('.py')+'.run.json',x);print(x['stdout'],x['stderr'],x['rc']);
 if x['rc']:sys.exit(x['rc'])
