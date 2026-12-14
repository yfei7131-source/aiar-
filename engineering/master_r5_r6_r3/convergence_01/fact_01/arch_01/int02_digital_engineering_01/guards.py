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
