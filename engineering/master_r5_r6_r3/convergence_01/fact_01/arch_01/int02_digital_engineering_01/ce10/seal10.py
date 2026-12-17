"""Seal HALO-INT02-JOINT-10 double-ZIP archives at payload C and verify offline."""
import sys, os, io, json, zipfile
from pathlib import Path, PureWindowsPath
sys.path.insert(0, 'ce10')
from base10 import *

DELIVER = 'deliveries/JOINT-10'
DEST = D / DELIVER
STEM = TASK.replace('-', '_')
INN = STEM + '_ENGINEERING.zip'
OUTER = STEM + '_DELIVERY.zip'
NAMES = ['MANIFEST.json', 'SHA256SUMS.txt', 'VERSION_INDEX.json', 'HANDOFF.md']

def safe_path(a):
    assert a and not a.startswith('/') and not PureWindowsPath(a).drive and '\\' not in a and ':' not in a, a
    assert all(w not in ('', '.', '..') and not w.endswith((' ', '.')) and not PureWindowsPath(w).is_reserved() for w in a.split('/')), a

def inventory(z):
    n = z.namelist()
    for w in n:
        safe_path(w)
    assert len(n) == len(set(v0.casefold() for v0 in n)), 'Case-insensitive duplicate in ZIP'
    assert z.testzip() is None, 'ZIP CRC error'
    assert all(not t.is_dir() and ((t.external_attr >> 16) & 0o170000) != 0o120000 and not (t.flag_bits & 1) for t in z.infolist())
    return set(n)

def sums_line(k, b):
    return (sha(b) + '  ' + k + '\n').encode('utf8')

def write_zip(fn, entries):
    with zipfile.ZipFile(fn, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for k in sorted(entries):
            b = entries[k]
            safe_path(k)
            ctype = zipfile.ZIP_STORED if k.endswith(('.xz', '.zip', '.FCStd')) else zipfile.ZIP_DEFLATED
            z.writestr(k, b, compress_type=ctype)

def verify_dir(dd):
    dd = Path(dd)
    b = (dd / INN).read_bytes()
    o = (dd / OUTER).read_bytes()
    for k, w in [(INN, b), (OUTER, o)]:
        assert (dd / (k + '.sha256')).read_bytes() == sums_line(k, w), k
    with zipfile.ZipFile(io.BytesIO(o)) as z:
        assert inventory(z) == {INN, INN + '.sha256', 'DELIVERY_RECEIPT.json'}
        assert z.read(INN) == b and z.read(INN + '.sha256') == sums_line(INN, b)
        r = json.loads(z.read('DELIVERY_RECEIPT.json'))
        assert r['inner'] == info(b)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        n = inventory(z)
        idx = json.loads(z.read(NAMES[2]))
        m = json.loads(z.read(NAMES[0]))['members']
        assert set(m) == n - set(NAMES[:2])
        assert r['payload'] == idx['C'] and idx['P'] == P and r['parent'] == P and idx['task'] == TASK
        assert z.read('HANDOFF.md') == z.read('ce10/HANDOFF.md')
        assert all(info(z.read(k)) == f for k, f in m.items())
        assert z.read(NAMES[1]) == b''.join(sums_line(k, z.read(k)) for k in sorted(n - {NAMES[1]}))
    return dict(
        task=TASK, P=P, C=r['payload'],
        outer_members=3, inner_members=len(n), manifest_members=len(m), sha_entries=len(n) - 1,
        crc=True, paths=True, exact=True, outer=info(o), inner=info(b),
    )

def seal(c):
    assert git('rev-parse', 'HEAD').decode().strip() == c
    assert git('rev-parse', c + '^').decode().strip() == P
    assert git('branch', '--show-current').decode().strip() == branch
    assert not git('status', '--porcelain', '-uall'), 'Worktree must be clean at payload C'
    assert not DEST.exists(), f'{DEST} already exists'

    # Fixed dependencies from P needed to reproduce/audit JOINT-10 offline (no previous ZIPs repackaged!)
    extras = [
        'ed.py', 'geo.py', 'joint.py', 'T0.json', 'cad_ref.py',
        'mechanical/HALO.FCStd',
        'ce6/partitions.json', 'ce6/reconciliation.csv',
        'ce7/battery.csv', 'ce7/budgets.csv', 'ce7/curves.csv', 'ce7/slots.csv', 'ce7/net_hold.csv',
        'ce8/services.csv', 'ce8/facts.json', 'ce8/cost.json', 'ce8/families.csv',
        'ce9/port.csv', 'ce9/erc25.csv', 'ce9/HANDOFF.md', 'ce9/parity159.csv', 'ce9/HF.csv', 'ce9/six.csv',
        'ce9/admission.csv', 'ce9/trace.csv', 'ce9/probe.csv', 'ce9/iso/Mobile09.kicad_sch', 'ce9/iso/parts.csv', 'ce9/iso/ball.json',
        'ce9/iso/Mic.pretty/DMM_09_MK1_ECN_ONLY.kicad_mod',
    ]
    files = {}
    for line in git('ls-tree', '-r', c + ':' + scope).decode().splitlines():
        head, k = line.split('\t')
        if k.startswith(('ecad/', 'ce10/')) or k in extras:
            assert head.startswith('100644 blob ') and not k.startswith('ce10/_run/'), k
            b = (D / k).read_bytes()
            assert blob(b) == head.split()[2], k
            files[k] = b
    assert set(extras) <= files.keys(), set(extras) - set(files.keys())

    fixed = {}
    for k in extras:
        repo_rel = (D / k).resolve().relative_to(root).as_posix()
        bb = (D / k).read_bytes()
        assert git('rev-parse', P + ':' + repo_rel).decode().strip() == blob(bb), k
        fixed[repo_rel] = info(bb)

    v = dict(
        task=TASK,
        repo='yfei7131-source/aiar-',
        branch=branch,
        P=P,
        P_tree=P_TREE,
        C=c,
        C_tree=git('rev-parse', c + '^{tree}').decode().strip(),
        central=Z,
        scope=scope,
        relative_base='extract into a clean directory; do not overwrite any checkout',
        requirements=read('T0.json')[0]['bindings'],
        immutable_P_dependencies=fixed,
        retained_history='Full P tree. Earlier failures referenced; zero previous delivery ZIPs repackaged.',
        technical='FAIL / REWORK_SCOPED',
        acceptance='PENDING_CENTRAL',
    )
    files[NAMES[2]] = enc(v)
    files[NAMES[3]] = files['ce10/HANDOFF.md']
    files[NAMES[0]] = enc(dict(exclude=NAMES[:2], members={k: info(b) for k, b in sorted(files.items())}))
    files[NAMES[1]] = b''.join(sums_line(k, files[k]) for k in sorted(files))

    DEST.mkdir(parents=True)
    write_zip(DEST / INN, files)
    inner_bytes = (DEST / INN).read_bytes()
    (DEST / (INN + '.sha256')).write_bytes(sums_line(INN, inner_bytes))
    with zipfile.ZipFile(DEST / INN) as z:
        assert inventory(z) == set(files) and all(z.read(k) == b for k, b in files.items())

    atC = read('_run/C_remote.json')
    assert atC['commit'] == c
    receipt = dict(
        task=TASK,
        parent=P,
        payload=c,
        payload_tree=v['C_tree'],
        payload_remote_verified=atC['verified'],
        branch=branch,
        scope=scope,
        inner_name=INN,
        inner=info(inner_bytes),
        technical=v['technical'],
        seal_utc=now(),
        state_at_seal='PARTIAL' if atC['verified'] else 'LOCAL_ONLY',
        archive_at_seal='not committed yet (no self-reference to A)',
        acceptance='PENDING_CENTRAL',
        route_authorized='NO',
    )
    write_zip(DEST / OUTER, {
        INN: inner_bytes,
        INN + '.sha256': sums_line(INN, inner_bytes),
        'DELIVERY_RECEIPT.json': enc(receipt),
    })
    outer_bytes = (DEST / OUTER).read_bytes()
    (DEST / (OUTER + '.sha256')).write_bytes(sums_line(OUTER, outer_bytes))

    audit = verify_dir(DEST)
    idx_out = dict(
        receipt=receipt,
        validation=audit,
        payload_delta=atC['files'],
        payload_file_count=len(atC['files']),
        artifact_fingerprints={k: info((DEST / k).read_bytes()) for k in [INN, OUTER, INN + '.sha256', OUTER + '.sha256']},
        resume=scope + '/ce10/_run/',
        limits='No archive self-reference; final archive commit A and remote readback recorded in external receipt. NOT FOR FAB.',
    )
    (DEST / 'ENGINEERING_INDEX.json').write_bytes(enc(idx_out))
    print('SEAL10 COMPLETE:', json.dumps(audit, indent=2))

if __name__ == '__main__':
    if sys.argv[1] == 'check':
        print(json.dumps(verify_dir(sys.argv[2] if len(sys.argv) > 2 else DEST), indent=2))
    elif sys.argv[1] == 'seal':
        seal(sys.argv[2])
    else:
        raise SystemExit('Usage: seal10.py seal <C> | check [dir]')
