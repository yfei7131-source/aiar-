"""Run with Python 3.8+ after checking out archive/halo-engineering."""
from pathlib import Path
import hashlib,shutil,zipfile
root=Path(__file__).resolve().parent
for line in (root/'SHA256SUMS').read_text().splitlines():
    expected,name=line.split('  ',1)
    p=(root/name).resolve()
    if root not in p.parents or p.suffix!='.zip':
        raise ValueError(name)
    if not p.exists():
        parts=sorted(p.parent.glob(p.name+'.part[0-9][0-9]'))
        if not parts: raise FileNotFoundError(name)
        tmp=p.with_suffix('.zip.tmp')
        with tmp.open('xb') as out:
            for a in parts:
                with a.open('rb') as src: shutil.copyfileobj(src,out)
        if hashlib.sha256(tmp.read_bytes()).hexdigest()!=expected:
            tmp.unlink()
            raise ValueError(name)
        tmp.rename(p)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=expected or zipfile.ZipFile(p).testzip() is not None:
        raise ValueError(name)
    print('OK',name)
