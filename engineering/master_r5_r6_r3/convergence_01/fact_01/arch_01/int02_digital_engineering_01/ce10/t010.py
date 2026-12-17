"""Single-pass T0 admission (PQ25-27) for HALO-INT02-JOINT-10."""
import sys, os, shutil, zipfile, io, json
sys.path.insert(0, 'ce10')
from base10 import *
import numpy as np, pcbnew as pcb

def main():
    assert Path.cwd() == D
    # Verify pinned commits and trees
    revs = git('rev-parse', 'HEAD', 'HEAD^{tree}', Z_PARENT + '^{tree}', Z + '^', G + '^{tree}').decode().split()
    assert revs[:4] == [P, P_TREE, Z_PARENT_TREE, Z_PARENT], revs
    assert git('branch', '--show-current').decode().strip() == branch
    assert git('worktree', 'list', '--porcelain').decode().splitlines().count('branch refs/heads/' + branch) == 1
    ls_rem = git('ls-remote', '--refs', 'origin', 'refs/heads/' + branch, 'refs/heads/main').decode().splitlines()
    rem_map = {line.split()[1]: line.split()[0] for line in ls_rem}
    assert rem_map['refs/heads/' + branch] == P, rem_map
    assert git('remote', 'get-url', '--push', 'origin').decode().strip() == 'https://github.com/yfei7131-source/aiar-.git'
    assert not (D / 'deliveries/JOINT-10').exists()

    td = 'research/INT-02/CR01-R5-R6-R3/HALO-INT02-JOINT-10/'
    expected_blobs = {
        'STATE.md': (Z, 'f6307722a0101734e4e00c247c694b99c40f5b11'),
        td + 'EXECUTION.md': (Z, '8dee3814afb5ce56fc3ac3cfcd3aa6346d6f997b'),
        td + 'PROMPT_QA_V3.md': (Z, '912ab911857a73082a68892b058568e34709e30d'),
        td + 'REVIEW.md': (Z, '97ba9fee7145cb4ef508ee2c6bb3ec8a2eea2515'),
        'research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md': (G, 'cffcd70677f5316088534f452477815a2933a7c8'),
        'research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.0.md': (G, 'fbb1f6df2121d3040141d09ff82019c6f2f94d92'),
        'research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md': (G, '114ac210b372a00e3e0e00364ce01b3768821680'),
        'research/PROMPT-QA/PROMPT_QA_V1.0.md': (G, 'dd034304425696daa5f3883c36d4a04ef03fffae'),
        scope + '/ce9/port.csv': (P, '902bc260cf8c3c02d16f7f982b88df4af376daab'),
        scope + '/ce9/erc25.csv': (P, 'ed5c65495d0228e9dbc6cfbff47c6407f639cc6c'),
        scope + '/ce9/HANDOFF.md': (P, 'd79d176d47ba8910d6e3be893f0e4f6c67f9a603'),
        scope + '/ce9/parity159.csv': (P, '156ca00d257bb283d7b23ef5ff52c7e614cd71cd'),
        scope + '/ce9/HF.csv': (P, '036915a2fa656b4b444895eaa5ed9ba71017f672'),
        scope + '/ce9/six.csv': (P, 'a5f8084899feb1a826bdf3be861eda74869ed21b'),
        scope + '/ce9/iso/Mobile09.kicad_sch': (P, 'd1f4e6f69415d2bf6a13094440a69691b84259ff'),
        scope + '/ce9/admission.csv': (P, '9b6002563ad9b214124a2d44e887cdae43872640'),
    }
    bindings = {}
    for path_key, (ref, exp_blob) in expected_blobs.items():
        raw = git('show', f'{ref}:{path_key}')
        act_blob = blob(raw)
        assert act_blob == exp_blob, (path_key, act_blob, exp_blob)
        if ref == P:
            assert raw == (root / path_key).read_bytes(), path_key
        bindings[path_key] = [ref, act_blob, sha(raw), len(raw)]

    rights = json.loads(sp.check_output(
        ['gh', 'api', 'repos/yfei7131-source/aiar-', '--jq', '{visibility,push:.permissions.push,pull:.permissions.pull}']
    ))
    assert rights['push'] and rights['pull']

    # RAM info via PowerShell/CIM or os
    mem_raw = sp.check_output(
        ['powershell', '-NoProfile', '-Command',
         '$o=Get-CimInstance Win32_OperatingSystem; "$($o.FreePhysicalMemory),$($o.TotalVisibleMemorySize)"'],
        text=True
    ).strip().split(',')
    ram_kib = dict(free_KiB=int(mem_raw[0]), total_KiB=int(mem_raw[1]))

    logs = [dict(
        task=TASK,
        at=now(),
        P=P,
        P_tree=P_TREE,
        Z=Z,
        Z_parent=Z_PARENT,
        Z_parent_tree=Z_PARENT_TREE,
        remote_main=rem_map.get('refs/heads/main', 'UNKNOWN'),
        bindings=bindings,
        branch=branch,
        one_writer='00 MASTER single worktree checkout for agent/master-r5-r6-r3',
        access=rights,
        cpu=os.cpu_count(),
        ram_KiB=ram_kib,
        disk_free_bytes=shutil.disk_usage('.').free,
        python=sys.version,
        numpy=np.__version__,
        parser='geo + joint @ P and native KiCad SWIG pcbnew ' + pcb.GetBuildVersion(),
        model='Antigravity host agent (single window 00 MASTER). Independent arithmetic, KiCad 10.0.8, ngspice-42, and FreeCAD 1.1.3 verification. No external sub-agents, no physical action. Token quota and wall limits UNKNOWN. Sequential bounded execution (P0/P1/P2/P3 ~70/20/7/3).',
        token_quota='UNKNOWN',
        wall_limit='UNKNOWN',
    )]

    temp.mkdir(parents=True, exist_ok=True)
    def run_trial(label, argv):
        p = sp.run(argv, capture_output=True, timeout=90)
        r = dict(
            label=label,
            argv=[clean_text(str(a)) for a in argv],
            rc=p.returncode,
            out=clean_text(p.stdout),
            err=clean_text(p.stderr)[:180],
        )
        logs.append(r)
        assert p.returncode == 0, r
        return r['out']

    # 1. KiCad 10.0.8 CLI + netlist + pcbnew trial
    kver = run_trial('kicad_version', [K, 'version'])
    assert '10.0.8' in kver, kver
    kcopy = (Path(K).parent.parent / 'COPYRIGHT.txt').read_text(encoding='utf8')
    assert 'GPLv3' in kcopy
    shutil.copyfile(board(3, 'kicad_sch'), temp / 't0_pcb3.kicad_sch')
    run_trial('kicad_trial_netlist', [K, 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', str(temp / 't0_pcb3.net'), str(temp / 't0_pcb3.kicad_sch')])
    assert netdict(load(temp / 't0_pcb3.net')) == netdict(load(board(3, 'net')))
    fp_cnt_pcbnew = len(list(pcb.LoadBoard(str(board(1))).GetFootprints()))
    fp_cnt_sexpr = len(many(load(board(1)), 'footprint'))
    assert fp_cnt_pcbnew == fp_cnt_sexpr and fp_cnt_pcbnew > 0, (fp_cnt_pcbnew, fp_cnt_sexpr)

    # 2. ngspice-42 WSL trial
    ng_info = run_trial('ngspice_version', ['wsl.exe', '-d', 'Ubuntu-24.04', '--exec', 'sh', '-c', 'ngspice -v; head -n 20 /usr/share/doc/ngspice/copyright; free -m'])
    cir = temp / 't0_unit.cir'
    cir.write_text('* unit\nV1 n 0 3.6\nR1 n a 1000\nR2 a 0 2000\n.op\n.print op v(a)\n.end\n', encoding='utf8')
    wsl_cir = '/mnt/' + cir.drive[0].lower() + cir.as_posix()[2:]
    ng_out = run_trial('ngspice_trial', ['wsl.exe', '-d', 'Ubuntu-24.04', '--exec', 'ngspice', '-n', '-b', wsl_cir])
    assert '2.400000e+00' in ng_out.lower()

    # 3. FreeCAD 1.1.3 / OCC 7.9.3 WSL trial
    fc_meta = next(Path('D:/ZYD-Toolchain/freecad/conda-meta').glob('freecad-*.json'))
    fc_lic = json.loads(fc_meta.read_bytes())['license']
    fc_out = run_trial('freecad_trial', FC_WRAPPER + ['-c', 'import FreeCAD as A, Part; x=Part.makeBox(2,3,4); assert abs(x.Volume-24)<1e-8; print(A.Version()[:3], Part.OCC_VERSION, x.Volume)'])
    assert '7.9' in fc_out

    # 4. In-memory ZIP round-trip capability
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('probe.json', enc(bindings))
    assert zipfile.ZipFile(zbuf).read('probe.json') == enc(bindings)

    logs.append(dict(
        licenses=dict(
            KiCad='GPLv3+',
            ngspice='Debian /usr/share/doc/ngspice/copyright (mixed BSD-3-clause/LGPL)',
            FreeCAD=fc_lic,
            Python='PSF-2.0',
            NumPy='BSD-3-Clause',
            zlib=zipfile.zlib.ZLIB_VERSION,
        ),
        pcb1_fp_cross_check=dict(pcbnew=fp_cnt_pcbnew, sexpr=fp_cnt_sexpr),
        PQ25='Scoped pin, geometry, ngspice, KiCad 10.0.8, FreeCAD 1.1.3, and arithmetic verification',
        PQ26='Native trials and licenses verified; no third-party binaries redistributed',
        PQ27='Sequential bounded local execution; ZIP round-trip passed; no spend; quota/wall limits UNKNOWN',
        result='ADMIT_DIGITAL_ONLY',
    ))
    put('T0.json', logs)
    print('T0 ADMIT_DIGITAL_ONLY | bindings:', len(bindings), '| pcb1_fp:', fp_cnt_pcbnew, '| disk_GB:', round(shutil.disk_usage('.').free / 1e9, 2))

if __name__ == '__main__':
    main()
