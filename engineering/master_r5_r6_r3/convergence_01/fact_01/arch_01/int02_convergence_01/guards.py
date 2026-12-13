"""HK-01/02. Candidate only. No production acceptance path or caller-chosen safety authorities."""
from pathlib import Path
import json,hashlib,math,re,os,unicodedata,zipfile,io,stat
from decimal import Decimal
from collections import Counter
def ensure(x,msg):
 if not x:raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def canon(o):return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def nodup(pairs):
 d={}
 for k,v in pairs:
  ensure(k not in d,'duplicate JSON field')
  d[k]=v
 return d
def strict(b):return json.loads(b,object_pairs_hook=nodup,parse_constant=lambda t:ensure(False,'invalid constant'))
def pathkey(n):
 ensure(type(n)is str and n and n==unicodedata.normalize('NFKC',n),'noncanonical name')
 for p in n.split('/'):
  ensure(p not in ('','.','..') and p==p.strip(' .') and not re.search(r'[\\:*?"<>|%]|[\x00-\x1f\x7f]',p),'unsafe path')
  ensure(not re.fullmatch(r'(con|aux|prn|nul|com\d|lpt\d|conin\$|conout\$)',p.split('.')[0].strip(),re.I),'reserved path')
 return n.casefold()
def unique(names):
 keys=[pathkey(n) for n in names]
 ensure(len(keys)==len(set(keys)),'duplicate/alias path')
 nameset=set(keys)
 ensure(not any('/'.join(k.split('/')[:i]) in nameset for k in keys for i in range(1,k.count('/')+1)),'file as directory')
def unzip(data):
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  unique(z.namelist())
  for i in z.infolist():
   ensure(i.orig_filename==i.filename and not i.is_dir() and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) and not i.flag_bits&1,'unsafe zip member')
  ensure(z.testzip() is None,'CRC')
  return {i.filename:z.read(i) for i in z.infolist()}
def filebytes(folder):
 folder=Path(folder)
 def regular(f):ensure(not f.is_symlink() and not (f.lstat().st_file_attributes & 1024 if hasattr(f.lstat(),'st_file_attributes') else False),'reparse link')
 regular(folder);ensure(folder.is_dir(),'missing archive')
 files={}
 def walk(d):
  for f in d.iterdir():
   regular(f);pathkey(f.name)
   if f.is_dir():walk(f)
   else:
    ensure(f.is_file() and f.stat().st_nlink==1,'non-regular member')
    files[f.relative_to(folder).as_posix()]=f.read_bytes()
 walk(folder);unique(files)
 return files
def snapshot_directory_hashes(folder):return {n:digest(b) for n,b in filebytes(folder).items()}
def sha256_file(p):return digest(Path(p).read_bytes())
M='MANIFEST.json';S='SHA256SUMS.txt'
def check_contents(fs):
 unique(fs)
 paths=set(fs)-{M,S}
 ensure(paths and M in fs and S in fs,'required members missing')
 m=strict(fs[M]);items=m['files']
 ensure(type(items)is list and all(type(t)is dict for t in items),'bad manifest')
 names=[t['path'] for t in items];unique(names)
 ensure(set(names)==paths,'manifest coverage')
 for key,val in [('file_count',len(paths)),('total_bytes',sum(len(fs[p])for p in paths))]:
  if key in m:ensure(type(m[key])is int and m[key]==val,'bad '+key)
 errors=[]
 for t in items:
  n=t['path']
  if type(t['bytes'])is not int or len(fs[n])!=t['bytes'] or digest(fs[n])!=t['sha256']:errors.append('manifest mismatch '+n)
 rows=[]
 for line in fs[S].decode('utf-8').splitlines():
  match=re.fullmatch(r'([a-f0-9]{64})  (.+)',line)
  ensure(match,'malformed SUMS')
  h,n=match.groups();rows.append(n)
  if n not in fs or digest(fs[n])!=h:errors.append('checksum mismatch '+n)
 unique(rows);ensure(set(rows)==paths|{M},'sums coverage')
 return errors
def verify_archive_readonly(folder):
 errors=[];stable=False
 try:
  fs=filebytes(folder);pre={n:digest(b)for n,b in fs.items()}
  try:errors.extend(check_contents(fs))
  finally:stable=pre==snapshot_directory_hashes(folder)
 except Exception as exc:errors.append(type(exc).__name__+': '+str(exc))
 return {'pass':not errors and stable,'archive_hashes_unchanged':stable,'errors':errors}
def _is_path_inside(child,parent):return Path(child).resolve().is_relative_to(Path(parent).resolve())
def run_isolated_revalidation(folder,out,check):
 try:
  if _is_path_inside(out,folder) or _is_path_inside(folder,out):return {'verdict':'REJECT_OUTPUT_INSIDE_ARCHIVE','pass':False}
  before=snapshot_directory_hashes(folder)
  ensure(verify_archive_readonly(folder)['pass'],'invalid source')
  out=Path(out);out.mkdir(parents=True,exist_ok=True)
  report=out/'isolated.json'
  data=check(folder)
  with report.open('xb') as w:w.write(canon(data))
  stable=before==snapshot_directory_hashes(folder) and verify_archive_readonly(folder)['pass']
  ok=data.get('pass') is True and stable and report.read_bytes()==canon(data)
  return {'pass':ok,'verdict':'PASS'if ok else 'FAIL','archive_hashes_unchanged':stable,'written_report_path':str(report)}
 except Exception as e:return {'verdict':'BLOCKED','pass':False,'reason':str(e)}
# DEC-191 provides no approved instrument file. Never populate this from request arguments.
APPROVED_MEASUREMENTS=()
def real(v):
 return type(v)in (int,float) and (type(v)is int or math.isfinite(v))
def tb6(fwd,rev,node,window,limit_mA=10,*,evidence=None,fixture=False):
 def result(s,why,h='UNKNOWN'):
  return {'standing_verdict':s,'pass':s=='PASS','historical_reverse_subcheck':h,'reason':why,'release':False,'level':'SYNTHETIC_ONLY' if fixture else 'NO_APPROVED_TRACE'}
 if not all(real(x)for x in (fwd,rev,limit_mA)) or limit_mA!=10 or not -1000000<=rev<=1000000 or not -1000000<=fwd<=1000000:
  return result('REJECT_INVALID_INPUT','fixed <10 mA; bounded signed mA parser, no conversion of unbounded integers')
 if type(node)is not str or type(window)is not str or node not in ('cell_terminal','cell_terminal_LR') or window!='0.295..0.900ms':
  return result('UNKNOWN_REJECT_PASS','unbound node/window')
 if rev>0 or fwd<0:return result('REJECT_INVALID_INPUT','positive discharge and negative reverse required')
 h='PASS' if abs(rev)<10 else 'FAIL'
 if max(fwd,-rev)>=10:return result('FAIL','absolute peak at or over limit',h)
 if type(evidence)is not dict or fixture is not True:
  return result('UNKNOWN_REJECT_PASS','no match to an approved measurement',h)
 try:
  anchor=synthetic_trace()
  if canon(evidence)!=canon(anchor) or node!=anchor['node'] or window!=anchor['window'] or [fwd,rev]!=anchor['peaks_mA']:
   return result('UNKNOWN_REJECT_PASS','trace mismatch',h)
 except Exception:return result('REJECT_INVALID_INPUT','malformed evidence')
 return result('PASS','exact regression fixture only. Never an approved trace.',h)
def synthetic_trace():
 return dict(id='G02_04_SYNTHETIC',origin='cb16f1e10b97c62a7ea46be4d962c5cdbd3277fc',node='cell_terminal',branch='fixture',senses=['forward+','reverse-'],window='0.295..0.900ms',event='boundary_control',temperature_C=25,SOC_pct=50,life='synthetic',unit='mA',peaks_mA=[9.9999,-2.817775])
# Old test includes a placeholder drawing. This independent synthetic witness expands
# that fixture only. No real signed drawings or authority for real mating exist.
STAGES=('board','flex','plug','target')
def synthetic_witness():
 sides={}
 for side,last,orientation in [('left',[1,2,3,4,7,6,5,8],['TOP_LEFT_CHAMFER','MIRROR_TOP_RIGHT_KEY']),('right',[2,1,4,3,7,5,6,8],['TOP_RIGHT_CHAMFER','MIRROR_TOP_LEFT_KEY'])]:
  ids=list(range(1,9));rev=ids[::-1]
  # Per-plane pin label reached from each of the eight board pads. Plug and
  # target views use identical electrical numbers but opposite viewing faces.
  cols=[ids,ids if side=='left' else rev,last,last]
  sides[side]=dict(orientation=orientation,planes=[dict(stage=n,side=side,pins=col,digest=digest(canon([side,n,col,orientation]))) for n,col in zip(STAGES,cols)],groups=[[7,8],[3],[1,2,4,6],[5]],ordered_min_gaps_mm=[.12,.11,.13],break_min_gaps_mm=[.13,.11,.12],max_skew_mm=.08)
 return dict(id='SYNTH-POGO-2X4-REV-A',level='SYNTHETIC_ONLY',sides=sides)
def pogo(spec,*,witness=None):
 def res(state,reason):
  return {'verdict':state,'pass':state=='VERIFIED_SAFE_MATING','scope':'FIXTURE_ONLY' if witness is not None else 'UNSIGNED','reason':reason,'release':False}
 unknown=lambda why:res('UNKNOWN_WAIT_EVIDENCE',why)
 conflict=lambda why:res('CONFLICT_UNSAFE_MATING',why)
 try:
  ensure(type(spec)is dict and set(spec['sides'])=={'left','right'},'both sides')
  signed=spec['signed_vendor_drawing']
  ensure(witness is not None and signed==dict(doc_id='SYNTH-POGO-2X4-REV-A',sha256='a'*64,verified=True) and signed['verified'] is True,'no independent drawing')
  ensure(canon(witness)==canon(synthetic_witness()),'unbound witness')
  for side,data in spec['sides'].items():
   w=witness['sides'][side];mm=data['board_to_vendor_contact_map']
   ensure(type(mm)is dict and all(type(i)is int and type(j)is int for i,j in mm.items()),'strict integer map')
   ensure(set(mm)==set(mm.values())==set(range(1,9)),'incomplete permutation')
   ensure(canon([data['board_det_pad'],data['board_gnd_pads'],data['recessed_vendor_contact']])==b'[5,[7,8],7]','unbound pin roles')
   if mm[5]!=7 or 7 in (mm[7],mm[8]):return conflict('recess role mismatch')
   for n,t in zip(STAGES,w['planes']):
    ensure(t['stage']==n and t['side']==side and sorted(t['pins'])==list(range(1,9)) and t['digest']==digest(canon([side,n,t['pins'],w['orientation']])),'plane evidence')
   ensure([mm[i] for i in range(1,9)]==w['planes'][-1]['pins'],'endpoints do not match witness')
   mirror=data['mirror_orientation']
   ensure(mirror['sagittal_mirror_verified'] is True and [mirror['plug_pin1_index'],mirror['target_pin1_index']]==w['orientation'],'orientation unknown')
   seq=data['contact_sequence'];order=['GND','BAT_N','POWER_SIG','DET']
   ensure(seq==dict(make_order=order,break_order=order[::-1]) and sorted(sum(w['groups'],[]))==list(range(1,9)),'missing contact groups')
   tol=data['tolerance_stack_mm'];r=tol['recess_min_mm'];s=tol['worst_case_skew_coplanarity_mm']
   ensure(all(real(x) and 0<=x<=10 for x in (r,s)),'invalid dimensions')
   if min([r]+w['ordered_min_gaps_mm']+w['break_min_gaps_mm'])<=s:return conflict('nonpositive sequence margin')
   ensure(r==.13 and s==w['max_skew_mm'] and len(tol)==2,'tolerance unbound')
  return res('VERIFIED_SAFE_MATING','synthetic full path only. No product disposition.')
 except Exception as exc:return unknown(type(exc).__name__+' '+str(exc)[:90])
# Screen every mandatory ID in an independent catalog. No scene-based omission.
TEST_RULES={'SYN-PWR-SAFE-01':'power','SYN-USB-SAFE-01':'usb','SYN-MCU-SAFE-01':'mcu'}
REAL_RULES={'TB6':'power','SLOT_PCM':'battery','FPC_DET':'interface','G26':'thermal','M09':'mechanical','T02':'thermal','FIRMWARE':'firmware','CASH':'procurement','CAM_PRIV':'privacy','DFM':'pcb','ELECTRICAL':'electrical'}
def evaluate(rules,*,synthetic=False):
 baseline=TEST_RULES if synthetic is True else REAL_RULES
 seen=set();missing=set(baseline);bad=[];unknown=[]
 try:
  ensure(type(rules)is list,'array')
  for r in rules:
   key=r['id'];ensure(type(key)is str and key not in seen,'duplicate or invalid id')
   seen.add(key)
   if key not in baseline:
    ensure(r['tier']=='ADVISORY','unexpected mandatory id')
    continue
   ensure(r['tier']=='MANDATORY_SAFETY' and r['scene']==baseline[key],'wrong scope or demoted')
   missing.remove(key)
   if r.get('applicability_status')!='PASS':unknown.append(key)
 except Exception as e:bad.append(str(e))
 ok=not (bad or missing or unknown) and synthetic is True
 return {'pass':ok,'verdict':'PASS_SYNTHETIC_CHECK' if ok else 'BLOCKED_UNKNOWN_APPLICABILITY','unknown_mandatory_ids':sorted(unknown+list(missing)),'mandatory_loaded_ids':sorted(set(baseline)-missing),'errors':bad,'release':False}
def suite_status(rows,required):
 ids=[t['id'] for t in rows]
 ensure(len(set(required))==len(required) and len(required)>0,'invalid roster')
 return len(set(ids))==len(ids) and set(ids)==set(required) and all(r['status']=='PASS' and r['pass'] is True for r in rows)
