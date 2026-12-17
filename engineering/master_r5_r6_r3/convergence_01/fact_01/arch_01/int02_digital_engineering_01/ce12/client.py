"""Explicit local CLI session only. No unrelated project access. No PCB route calls."""
from cli import *
from merge import Q,walk
def ids(final=False):
 from link import V
 target=(V/'Joint12.eprj3') if final else Q/'HALO12.eprj3'
 info=get(session);assert info['headless'] and P(info['path']).resolve()==target.resolve()
 fact=get(J/('log/cli_identity_ready.json' if final else 'log/cli_identity.json'))['response']['value'];lock=get(J/'N_lock.json')
 assert fact['p']==sha(str(target.parent.absolute()))
 for name in ['boards','schemas','pcbs']:assert set(fact[name])==set(lock['project']['schematics' if name=='schemas' else name])
 return fact['p'],lock
def op(i,pcb,action='pre'):
 project,a=ids(action=='final');kind='P' if pcb else 'S';nm=f'{kind}{i}_{action}';n=a['project']
 board,=[k for k,b in n['boards'].items() if b['title']==('B%d'%i if i!=4 else 'Mobile12')]
 schema,=[k for k,b in n['schematics'].items() if b['board']==board]
 doc,=[k for k,b in n['pcbs'].items() if b['board']==board] if pcb else [k for k,b in n['sheets'].items() if b['schematic_uuid']==schema]
 js="""const id=%s, tab=await eda.dmt_EditorControl.openDocument(id);
 if(!tab||!await eda.dmt_EditorControl.waitForDocumentReady(id,22000))throw Error('not ready');
 const dd=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(dd?.uuid!==id||dd.parentProjectUuid!==p.uuid||dd.documentType!==EDMT_EditorDocumentType.%s)throw Error('scope '+dd?.uuid);
 let receipt={board:%s,doc:id,parent:p.uuid,type:dd.documentType};"""%(json.dumps(doc),'PCB' if pcb else 'SCHEMATIC_PAGE',json.dumps(board))
 if pcb:
  js+="""const spec=%s;
  async function poses(){const out={}; for(const [r,o] of Object.entries(spec)){
   const c=await eda.pcb_PrimitiveComponent.get(o.id);
   if(!c||c.getState_PrimitiveId()!==o.id||c.getState_Designator()!==r)throw Error('bad binding '+r+' '+c?.getState_Designator());
   out[r]=[c.getState_X(),c.getState_Y(),c.getState_Layer()];}return out;}
  receipt.poses=await poses();receipt.nets=await eda.pcb_Net.getAllNetsName();
  receipt.lines=await eda.pcb_PrimitiveLine.getAllPrimitiveId();
  """%json.dumps(a['changes'][str(i)])
  if action=='edit':
   assert i in (1,2)
   js+="""const r='MK%d',o=spec[r];
   if(receipt.lines.length||Math.abs(receipt.poses[r][0]-o.before[0])>.001||Math.abs(receipt.poses[r][1]-o.before[1])>.001)throw Error('unapproved baseline');
   const c=await eda.pcb_PrimitiveComponent.modify(o.id,{x:o.after[0],y:o.after[1]});
   if(!c)throw Error('modify failed');
   receipt.after=await poses();receipt.saved=await eda.pcb_Document.save();
   """%i
  js+="""receipt.pads={};for (const [r,o] of Object.entries(spec)) {
  const pads=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(o.id);
  receipt.pads[r]=pads?.map(q=>[q.getState_PadNumber(),q.getState_Net(),q.getState_X(),q.getState_Y(),q.getState_Layer()]);}
  receipt.drc=await eda.pcb_Drc.check(true,false,true);"""
 else:
  if action=='edit':
   assert i==4 and a['changes']['4']['R1203.1']['after']==[1310,510]
   doc4=Q/'sch/J12_Audio12/P1.esch2'
   assert sha(doc4.read_bytes())==a['baseline'][doc4.relative_to(Q).as_posix()]
   ids4={t['value']:t['parentId'] for dm,x,t in walk(doc4) if t and dm=='SCH_PAGE' and x['type']=='ATTR' and t['key']=='Designator'}
   m=get(J/'native4.json')
   assert set(ids4)==set(m)
   app=[dict(r=r,id=x,mpn=m[r]['mpn'],name=m[r]['value']) for r,x in ids4.items() if r.startswith(('U','R','C','MK')) and r!='U1148' and not any(k in m[r]['mpn'] for k in ['HOLD','UNPROVED','STD_'])]
   dump(J/'N_mpn_lock.json',app)
   js+="""receipt.fields=[];for(const a of %s){
    const t=await eda.sch_PrimitiveComponent.get(a.id);
    if(t?.getState_Designator()!==a.r)throw Error('field guard '+a.r);
    const v=await eda.sch_PrimitiveComponent.modify(a.id,{name:a.name,manufacturerId:a.mpn});
    receipt.fields.push([a.r,!!v]);
   }
   """%json.dumps(app)
   js+="""const w=await eda.sch_PrimitiveWire.create([1280,510,1310,510],'ADI');
   if(!w)throw Error('wire undefined');
   receipt.wire=w.getState_PrimitiveId();receipt.saved=await eda.sch_Document.save();
   """
  js+="""receipt.net=JSON.parse(await eda.sch_Netlist.getNetlist());
  receipt.drc=await eda.sch_Drc.check(true,false,true);"""
 js+='return receipt;'
 r=call(nm,js,project,False)
 if not r.get('ok'):print(nm,tidy(str(r))[:330]);return
 result=r['value'];print(nm,result.get('poses',list(result['net'])[:3] if 'net' in result else []),str(result.get('drc'))[:110],result.get('saved'),flush=True)
 return result

