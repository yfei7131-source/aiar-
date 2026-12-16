from base7 import *
def trace():
 t=obj('../req_conv_01/REQ_TRACE.json')['chronological_approval_chain']
 a=[]; sub='research/INT-02/CR01-R5-R6-R3/'
 def add(k,ref,path,j,sense,note,expected=None):
  b=git('show',ref+':'+path)
  if expected:assert blob(b)==expected
  line=b.decode('utf8').splitlines()[j-1]
  a.append(dict(event=k,commit=ref,path=path,line=j,blob=blob(b),source_line=line,scope=sense,review=note))
 for q in t:
  k=q['stage_id'];sense=q['measurement_node']+' / '+q['current_direction']+' / '+q['time_window']
  add(k,q['commit'],q['path'],q['line_no'],sense,q['operating_condition_and_limit']+' | '+q['sampling_bw_uncertainty'],q['blob'])
 for key,name,pat,comment in [
 ('J_first','IC01-R1-J/TASK_PLAN_AND_PROMPTS.md','10mA','首次可核中央快速反向绝对值采用。fe696d3 早于后续验收快照。'),
 ('K','IC01-R1-K/TASK_PLAN_AND_PROMPTS.md','10mA','明确 TB6 四支路反向，电荷取代无效。'),
 ('L','IC01-R1-L/TASK_PLAN_AND_PROMPTS.md','10mA','扩展偏差、寄生与温度。'),
 ('N','IC01-R1-N/TASK_PLAN_AND_PROMPTS.md','40/100/250','正向负载与反向压力分别定义。'),
 ('V','IC01-R1-V/TASK_PLAN_AND_PROMPTS.md','10mA','反向口径保持。'),
 ('W','IC01-R1-W/TASK_PLAN_AND_PROMPTS.md','10mA','仍有反向限定。'),
 ('X','IC01-R1-X/TASK_PLAN_AND_PROMPTS.md','10mA','早于旧追溯第7项的 Y 已省略反向限定。省略不构成安全批准记录。'),
 ('Z','IC01-R1-Z/TASK_PLAN_AND_PROMPTS.md','10mA','全向失败保留，不能沿用负半轴算法。'),
 ('CONV04','IC01-CONV-04/CENTRAL_REVIEW_DEC188_189.md','SC-01～04草案','四个分离口径未批准。'),
 ('EA04','HALO-INT02-ENERGY-ARCH-04/EXECUTION.md','双向绝对峰','明确双向全部支路。'),
 ('EA05','HALO-INT02-ENERGY-ARCH-05/EXECUTION.md','双向绝对峰','保持。'),
 ('CR06','HALO-INT02-CIRCUIT-ROUTING-06/EXECUTION.md','双向绝对峰','保持。'),
 ('CR07','HALO-INT02-CIRCUIT-COMPLETION-07/EXECUTION.md','双向绝对峰','唯一现行合同。保留旧窗和超限，不做方向扣减。')]:
  path=sub+name
  z=git('log','--reverse','--format=%H','-G',pat,Z,'--',path).decode().splitlines()
  if not z:
   names=git('ls-tree','-r','--name-only',Z,'--',path.rsplit('/',1)[0]).decode().splitlines()
   path=next(n for n in names if n.endswith('.md')and ('TASK' in n or 'CONTRACT' in n)and pat in git('show',Z+':'+n).decode())
   z=git('log','--reverse','--format=%H','-G',pat,Z,'--',path).decode().splitlines()
  ref=z[0];line=next(i for i,l in enumerate(git('show',ref+':'+path).decode().splitlines(),1)if pat in l)
  add(key,ref,path,line,'central wording; actual probe bandwidth/owner safety derivation UNKNOWN',comment)
 tab('trace.csv',a)
 p=[]
 for k,direction,point,when,fn,typ,exit0 in [
 ('R','reverse only historical','Q_REV leg vs source','-15mV DC / 24,50mV/us historical recovery','hot attach and pack blocking','definition','retain old windows separately. H05 is not sustained service approval'),
 ('F','positive','each RB RR LB LR cell source','cold through continuous and active RF, all samples','G01..11, A0 and final separately','logical conflict','same-load periodic energy + rail minimum and measured current needed'),
 ('C','negative','cell, not USB IN or charger setting','insertion/precharge/CC/CV/NTC/reset/termination','independent charging','design','KISET and NTC faults, return through PCM, load subtraction simultaneous only'),
 ('D','both','source BEFORE local bypass and sense','both single removals, both absent, bounce and restore','AON, safe-off and business continuity','model mismatch','ce3/measurement.csv shows shunt != source. retain both, no sensor bandwidth proof'),
 ('S','both','each source including parasitic branches','loss of monitor, stuck, short, reverse and low SOC','fault isolation','measurement','max abs over entire run and old stress, no averaging or allowed blanking'),
 ('U','both','physical terminal, shunt and fixture transfer UNKNOWN','bandwidth, sampling, uncertainty, trigger UNKNOWN','safety basis','missing evidence','cell SOA, signed rationale, probe plane and traceable calibrated limits UNKNOWN')]:
  p.append(dict(id=k,current=direction,point=point,window=when,function=fn,classification=typ,exit=exit0,current_gate='CR07 strict max abs <10mA each, no exclusions',actual='UNKNOWN',evidence='trace.csv + ../ce3/measurement.csv + ../ce6/energy.json + ../ce6/HANDOFF.md @P'))
 tab('applicability.csv',p)
if __name__=='__main__':trace()
