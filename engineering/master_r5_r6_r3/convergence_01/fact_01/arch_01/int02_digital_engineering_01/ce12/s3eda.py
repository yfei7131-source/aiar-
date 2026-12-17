from recheck import *
from merge import compile_docs,compact,walk
U=I/'native/S3RX12'
def prep():
 src=I/'_stage/NC5';d=get(src/'HALO12_5.eprj3');d['name']='S3RX12'
 pr=d['profile'];next(iter(pr['boards'].values()))['title']='RX12';next(iter(pr['schematics'].values()))['name']='J12_S3RX'
 assert not U.exists()
 compile_docs(5,src,U);dump(U/'S3RX12.eprj3',d)
 file=U/'sch/J12_S3RX/P1.esch2';lines=list(walk(file))
 binds={t['value']:h0 for dm,a,t in lines if t and dm=='SCH_PAGE' and a['type']=='ATTR' and t['key']=='Designator' for h0 in [t['parentId']]}
 refs=get(J/'native5.json');assert set(binds)==set(refs)
 terminal={'17':[650,930,590,930],'18':[830,930,890,930],'27':[650,980,590,980],'38':[830,1030,890,1030]}
 own={};action=[]
 for pin,pt in terminal.items():
  w,=[t['lineGroup'] for dm,h,t in lines if dm=='SCH_PAGE' and h['type']=='LINE' and [t.get(k) for k in ['startX','startY','endX','endY']]==pt]
  own[w]=pin;action.append(dict(pin=pin,line=pt,net=refs['U91']['pins'][pin]))
 text=[];ids=[]
 for dm,h,t in lines:
  if dm=='SCH_PAGE' and (h.get('id') in own or t and (t.get('lineGroup') in own or t.get('parentId') in own)):
   ids.append(h['id']);continue
  text.append(compact(h)+'||'+(compact(t) if t is not None else '')+'|\n')
 put(file,''.join(text));dump(J/'N5_lock.json',dict(board=next(iter(pr['boards'])),doc=next(iter(pr['sheets'])),schematic=next(iter(pr['schematics'])),baseline=sha(file.read_bytes()),device=binds,fromKiCad=sha((I/'s3/S3RX12.kicad_sch').read_bytes()),assign=action,fields=[dict(id=binds[r],r=r,value=v0['value'],mpn=v0['mpn']) for r,v0 in refs.items() if not r.startswith('J')]))
 assert verify('s3_seed',U)
def connect(tag):
 start(U/'S3RX12.eprj3');time.sleep(8)
 project=sha(str(U.absolute()))
 assert call('rx_wait_'+tag,'return await eda.dmt_Project.waitForReady('+json.dumps(project)+',30000);').get('value') is True
 identify('rxid_'+tag);q=get(J/('log/cli_rxid_'+tag+'.json'))['response']['value'];lock=get(J/'N5_lock.json')
 assert q['p']==project and q['boards']==[lock['board']] and q['schemas']==[lock['schematic']] and not q['pcbs']
def check5(tag):
 project=sha(str(U.absolute()));h=get(session)
 assert h['headless'] and P(h['path']).resolve()==(U/'S3RX12.eprj3').resolve()
 a=get(J/'N5_lock.json')
 code="""const id=%s;
 const tab=await eda.dmt_EditorControl.openDocument(id);
 if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(id,22000))throw Error('not ready');
 const dd=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(dd?.uuid!==id||dd.parentProjectUuid!==p.uuid||dd.documentType!==EDMT_EditorDocumentType.SCHEMATIC_PAGE)throw Error('scope');
 let receipt={doc:id,parent:p.uuid,type:dd.documentType};
 """%json.dumps(a['doc'])
 if tag=='write':
  assert sha((U/'sch/J12_S3RX/P1.esch2').read_bytes())==a['baseline']
  code+="""const pins=%s,parts=%s;
  const src=JSON.parse(await eda.sch_Netlist.getNetlist());
  const u=Object.values(src.components).find(q=>q.props.Designator==='U91');
  if(!u||pins.some(q=>u.pinInfoMap[q.pin]?.net!==''))throw Error('precondition');
  receipt.before=pins.map(q=>[q.pin,u.pinInfoMap[q.pin].net]);
  receipt.props=[];receipt.wires=[];
  for(const o of parts){
   const c=await eda.sch_PrimitiveComponent.get(o.id);
   if(c?.getState_Designator()!==o.r)throw Error('binding');
   const b=await eda.sch_PrimitiveComponent.modify(o.id,{name:o.value,manufacturerId:o.mpn});receipt.props.push([o.r,!!b]);
  }
  for(const q of pins){
   const w=await eda.sch_PrimitiveWire.create(q.line,q.net);
   if(!w)throw Error('wire '+q.pin);receipt.wires.push([q.pin,w.getState_PrimitiveId(),q.net]);
  }
  receipt.saved=await eda.sch_Document.save();"""%(json.dumps(a['assign']),json.dumps(a['fields']))
 else:code+="receipt.net=JSON.parse(await eda.sch_Netlist.getNetlist());receipt.drc=await eda.sch_Drc.check(true,false,true);"
 r=call('S5_'+tag,code+'return receipt;',project,False);assert r['ok'],str(r)[:370]
 v0=r['value'];print(tag,v0.get('wires'),v0.get('saved'),Counter(u.get('rule') for u in v0.get('drc',[])))
 if tag=='write':assert v0['saved'] and len(v0['wires'])==4
 else:
  nets={q['props']['Designator']:q for q in v0['net']['components'].values()}
  bad=[(r,p,k) for r,w in get(J/'native5.json').items() for p,k in w['pins'].items() if nets[r]['pinInfoMap'][p]['net']!=k]
  print('mismatches',bad[:7]);assert not bad
if __name__=='__main__':
 prep();connect('s3');check5('write');time.sleep(5);check5('final');close_own('s3')

