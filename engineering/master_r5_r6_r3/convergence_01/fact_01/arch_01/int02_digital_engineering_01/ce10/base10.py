"""Shared constants and native execution helpers for HALO-INT02-JOINT-10."""
import sys, os, shutil, uuid, ast, tempfile, math, csv, io, json, re, time, zipfile, lzma
from pathlib import Path
from collections import Counter
sys.path.insert(0, '.')
from joint import *

TASK = 'HALO-INT02-JOINT-10'
P = '346f5820bedd0898a1c6f5fecb73bf934fb37f1c'
P_TREE = 'a47e6a0c1217ac6ab45b3473394d786abba1f01a'
Z = '83bff7bb17523ef295e87185f3effdb6f42cf27f'
Z_PARENT = 'c2de5d3dc7a1849dfde250c566b97120716f5c19'
Z_PARENT_TREE = '14520571d190506e29c76cfcb261ebf66b92521d'
G = '0fed0ab903af0a1ec535cde73a9c005a573ead43'
B = D / 'ce10'
temp = B / '_run'
KICAD_DIR = Path(os.getenv('KICAD10_BIN', r'C:\Users\Admin（无密码）\AppData\Local\Programs\KiCad\10.0\bin'))
K = os.getenv('KICAD_CLI', str(KICAD_DIR / 'kicad-cli.exe'))
KPY = os.getenv('KICAD_PY', str(KICAD_DIR / 'python.exe'))
FC_WRAPPER = [
    'wsl.exe', '-d', 'Ubuntu-24.04', '--exec', 'env',
    'LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib',
    'PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib',
    'QT_QPA_PLATFORM=offscreen',
    'PYTHONDONTWRITEBYTECODE=1',
    'OPENBLAS_NUM_THREADS=1', 'OMP_NUM_THREADS=1',
    '/mnt/d/ZYD-Toolchain/freecad/bin/python',
]

def rows(n):
    return list(csv.DictReader((D / n).read_text(encoding='utf-8-sig').splitlines()))

def tab(n, t):
    table('ce10/' + n, t)

def emit(n, x):
    out('ce10/' + n, x)

def put(n, x):
    dump('ce10/' + n, x)

def read(n):
    return obj('ce10/' + n)

def info(b):
    return dict(blob=blob(b), sha256=sha(b), bytes=len(b))

def old(n):
    return git('show', P + ':' + scope + '/' + n)

def clean_text(b):
    if isinstance(b, bytes):
        if b.startswith(b'w\x00'):
            head, _, tail = b.partition(b'\n\0')
            s = head.decode('utf-16le', 'replace')[:120] + '\n' + tail.decode('utf-8', 'replace')
        else:
            s = b.decode('utf-8', 'replace')
    else:
        s = str(b)
    return (
        s.replace(str(root), '$ROOT')
         .replace(str(Path.home()), '$HOME')
         .replace(str(D).replace('\\', '/'), '$D')
    )

def execute10(label, argv, cwd=D, rc=(0,), group='P0', mod='ECAD', limit=240, overwrite=False):
    t = time.time()
    tt = now()
    p = sp.run(argv, cwd=cwd, capture_output=True, timeout=limit)
    d = dict(
        start=tt,
        s=round(time.time() - t, 4),
        argv=[clean_text(str(k)) for k in argv],
        cwd=rel(cwd) if Path(cwd).is_relative_to(D) else clean_text(str(cwd)),
        rc=p.returncode,
        task_priority=group,
        module=mod,
        stdout=clean_text(p.stdout),
        stderr=clean_text(p.stderr),
    )
    pth = B / f'log/{label}.json'
    if not overwrite:
        assert not pth.exists(), f'log already exists: {label}'
    put('log/' + label + '.json', d)
    if p.returncode not in rc:
        raise ValueError((label, p.returncode, d['stdout'][-240:], d['stderr'][-240:]))
    return d

def net(e):
    return {k: n for k, n in netdict(e).items() if not n.startswith('unconnected-')}

def runnative10(tag, i, p, pcb=True, group='P0', mod='ECAD', overwrite=False):
    u = f'{tag}{i}'
    a = B / 'check' / u
    (B / 'check').mkdir(parents=True, exist_ok=True)
    p = Path(p)
    p_arg = rel(p) if p.is_relative_to(D) else str(p)
    execute10(u + 'net', [K, 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', rel(a) + '.net', p_arg], group=group, mod=mod, overwrite=overwrite)
    res = {}
    tasks = [('sch', 'erc', []), ('pcb', 'drc', ['--schematic-parity', '--all-track-errors'])][:2 if pcb else 1]
    for mode, task_name, args in tasks:
        target = p.with_suffix('.kicad_' + mode)
        t_arg = rel(target) if target.is_relative_to(D) else str(target)
        execute10(
            u + task_name,
            [K, mode, task_name, *args, '--format', 'json', '--severity-all', '--exit-code-violations', '-o', rel(a) + task_name + '.json', t_arg],
            rc=(0, 5),
            group=group,
            mod=mod,
            overwrite=overwrite,
        )
        j = obj(str(a) + task_name + '.json')
        res[task_name] = j
    return res

def scope10():
    assert Path.cwd() == D, Path.cwd()
    assert git('rev-parse', 'HEAD').decode().strip() == P
    assert git('branch', '--show-current').decode().strip() == branch
    for w in git('status', '--porcelain', '-uall').decode().splitlines():
        path_part = w[3:]
        assert path_part.startswith((scope + '/ce10/', scope + '/ecad/', scope + '/deliveries/JOINT-10/')), w

def extract(s, start):
    level = 0
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]', s[start:]):
        level += (m[0] == '(') - (m[0] == ')')
        if not level:
            return s[start:start + m.end()]
    raise AssertionError(start)

def blocks(s, tag):
    return [extract(s, m.start()) for m in re.finditer(r'\(' + tag + r'(?=\s)', s)]

def uid10(x):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'ZYD/HALO/10/' + str(x)))

def pbparts(s):
    return {props(parse(m))['Reference']: m for m in blocks(s, 'footprint') if m.startswith('(footprint "')}
