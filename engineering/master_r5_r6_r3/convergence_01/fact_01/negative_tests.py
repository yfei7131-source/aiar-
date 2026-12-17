from fixed import *
F='FACT_01_LEDGER.json';raw=Path(F).read_bytes();tests=[]
def test(ref,path,value,err):
 d=json.loads(raw);r=d['records']
 i=next(i for i,row in enumerate(r) if row['refdes']==ref)
 if path==['COPY']:r.append(r[i])
 else:
  leaf=r[i]
  for key in path[:-1]:leaf=leaf[key]
  leaf[path[-1]]=value
 execute(enc(d),dict(index=i,original_key=[r[i]['variant'],r[i]['uid']],path=path,value=value),err)
def execute(buf,mutation=None,code=None):
 cmd=['python','-B','validate_fact_ledger.py']+(['-'] if code else [])
 pr=sp.run(cmd,input=buf if code else None,capture_output=True)
 stderr=pr.stderr.decode().strip()
 ok=(pr.returncode==2 and stderr=='REJECT '+code) if code else (pr.returncode==0 and pr.stdout.startswith(b'PASS'))
 tests.append(dict(mutation=mutation,input_sha256=sha(buf),argv=cmd,expected=code or 'PASS',rc=pr.returncode,stdout=pr.stdout.decode(),stderr=pr.stderr.decode(),ok=ok))
 print(code or 'positive',pr.returncode,stderr,ok)
execute(raw)
test('U19',['COPY'],None,'DUPLICATE_KEY')
test('U19',['uid'],'','MISSING_UID')
test('U_CMP_R',['exact_MPN'],'TLV9032DSGR','CROSS_VARIANT')
test('C_BP_RR',['entity'],'VIRTUAL_PARASITIC','VIRTUAL_BUY')
test('H_MK1_ACOUSTIC',['procurement','order_qty'],1,'VIRTUAL_BUY')
test('C_BP_RR',['exact_MPN'],'100nF','PARAM_AS_MPN')
test('C_BP_RR',['geometry','body_max_XYZ',0],'HALO_R6R3_REAL:PASSIVE_0201_0603M_IPC','LIBRARY_AS_XYZ')
test('U38',['classification'],'CONFIRMED','UNSUPPORTED_CONFIRMED')
test('U19',['drawing','source_key'],'UNKNOWN','UNSUPPORTED_CONFIRMED')
test('U19',['design_qty'],-1,'BAD_QTY')
test('U19',['design_qty'],True,'BAD_QTY')
test('U19',['unit'],'reels','BAD_UNIT')
test('U19',['geometry','unit'],'mil','BAD_UNIT')
test('R_SHED_V1',['electrical','conflict_group'],'NONE','CONFLICT_OVERRIDE')
test('U19',['source_rows','Y0_zero_index'],999,'SOURCE_BINDING')
assert raw==Path(F).read_bytes()
dump('VALIDATION_RESULTS.json',dict(task=task,base_file=F,base_sha256=sha(raw),reconstruction='negative_tests.py creates single-mutation UTF-8 JSON payloads via stdin. No persistent corrupt copies. Positive reads base file. Exit 2 is expected only for precise rejection.',tests=tests,all_expected=all(t['ok'] for t in tests)))
assert all(t['ok'] for t in tests)
