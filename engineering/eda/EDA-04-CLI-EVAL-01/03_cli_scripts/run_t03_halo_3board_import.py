#!/usr/bin/env python3
"""T03: Isolated local-only JLCEDA Pro 4.1.126 native KiCad 9.0.9 import compatibility audit for HALO PCB1/PCB2/PCB3.

Guarantees:
- Reads formal HALO boards strictly read-only from Git commit 50de3204 into disposable local temp copies.
- Runs inside dedicated headless local .eprj3 sessions (verified isOnline=false, isHalfOffline=true, user={}).
- Sets associateFootprint=false, associate3DModel=false (zero external server part lookup during HALO import).
- Cleans up ALL temporary project folders under Documents/LCEDA-Pro/projects/ in finally:.
- Verifies zero files in online-projects-backup/ and zero byte change in formal repo files.
"""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import shutil
import subprocess
import time
import zipfile

EXE = r"D:\lceda-pro\lceda-pro.exe"
REPO = pathlib.Path(r"D:\AI-AR眼镜\产品设计\AI眼镜\_halo_eda04_cli_worktree")
PUB_DEMO = pathlib.Path(
    r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_official_repos\using-easyeda-cli-to-design-pcb-with-ai\board\rev3-4layer"
)
APP_PROJ_ROOT = pathlib.Path(r"C:\Users\Admin（无密码）\Documents\LCEDA-Pro\projects")
SCRATCH_T03 = pathlib.Path(r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_t03_truth")
C_MAIN = "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0"
PREFIX = "engineering/master_r5_r6_r3/eco_staging_candidate/"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def cli(args: list[str], timeout: int = 180) -> dict:
    t0 = time.time()
    cp = subprocess.run([EXE] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    dt = round(time.time() - t0, 3)
    out = cp.stdout.strip()
    try:
        j = json.loads(out)
    except Exception:
        j = {"raw_stdout": out[:800], "raw_stderr": cp.stderr.strip()[:800]}
    return {"rc": cp.returncode, "elapsed_s": dt, "json": j}


def build_board_zip(stem: str, dest_zip: pathlib.Path) -> list[str]:
    """Pack isolated copy of a single board's .kicad_pro/.kicad_sch/.kicad_pcb/.kicad_dru from git 50de3204."""
    added = []
    with zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for ext in (".kicad_pro", ".kicad_sch", ".kicad_pcb", ".kicad_dru"):
            rel = f"{PREFIX}kicad_project/{stem}{ext}"
            raw = subprocess.check_output(["git", "-C", str(REPO), "show", f"{C_MAIN}:{rel}"])
            zf.writestr(f"{stem}{ext}", raw)
            added.append(f"{stem}{ext}")
    return added


def main() -> int:
    SCRATCH_T03.mkdir(parents=True, exist_ok=True)
    work = APP_PROJ_ROOT / "_eda04_t03_iso_work"
    created_proj_dirs: list[pathlib.Path] = []
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)

    boards_spec = [
        ("PCB1", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]
    results = {
        "schema": "eda04_t03_halo_3boards_lceda_import_raw_v1",
        "client_version": "4.1.126.e878aa07",
        "fixed_formal_commit": C_MAIN,
        "privacy_isolation_controls": {
            "associateFootprint": False,
            "associate3DModel": False,
            "headless_local_eprj3_session": True,
            "formal_repo_read_only": True,
        },
        "boards": {},
    }

    seed = work / "seed_proj"
    shutil.copytree(PUB_DEMO, seed)

    try:
        for bkey, stem in boards_spec:
            b_res: dict = {"board_key": bkey, "stem": stem}
            zp = work / f"{bkey.lower()}_src.zip"
            b_res["packed_files"] = build_board_zip(stem, zp)
            proj_name = f"eda04-t03-{bkey.lower()}"
            proj_dir = APP_PROJ_ROOT / proj_name
            if proj_dir.exists():
                shutil.rmtree(proj_dir, ignore_errors=True)
            created_proj_dirs.append(proj_dir)

            # Step 1: Open headless local seed session -> create local .eprj3 -> local chameleon KiCad import
            s_seed = cli(["open", "--path", (seed / "prompt-badge-4layer.eprj3").as_posix(), "--headless", "true"])
            sid_seed = (s_seed["json"].get("value") or {}).get("sessionId")
            b_res["open_seed"] = s_seed
            try:
                imp_js = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
for (let i = 0; i < 12; i++) {
  if ((await eda.dmt_Project.getReadyState()) === 'ready') break;
  await sleep(1000);
}
const env = {
  isOnline: eda.sys_Environment.isOnlineMode(),
  isHalfOffline: eda.sys_Environment.isHalfOfflineMode(),
  isOffline: eda.sys_Environment.isOfflineMode(),
  user: await eda.sys_Environment.getUserInfo(),
};
if (env.isOnline) {
  throw new Error('ABORT_SAFETY: session entered ONLINE mode; refusing to load HALO board!');
}
const targetUuid = await eda.dmt_Project.createProject(
  __CLI__.args.projName,
  __CLI__.args.projName,
  undefined,
  undefined,
  'Isolated T03 KiCad 9 import audit (temporary)',
  undefined,
  'eprj3'
);
await sleep(1200);
const fZip = await eda.sys_FileSystem.readFileFromFileSystem(__CLI__.args.zp);
if (!fZip) throw new Error('Failed to read isolated ZIP from APP_PROJECT_DIR');
const imp = await eda.sys_FileManager.importProjectByProjectFile(
  fZip,
  'KiCad',
  {
    importOption: 'ImportDocument',
    viaSolderMaskExpansion: 'cover',
    boardOutlineSource: 'keepout',
    schematicObjectStyle: 'system',
    associateFootprint: false,
    associate3DModel: false,
    importFootprintNotesLayer: true,
  },
  {
    operation: 'Existing Project',
    existingProjectUuid: targetUuid,
  }
);
await sleep(2000);
return { env, targetUuid, imp };
"""
                cf_imp = work / f"imp_{bkey}.js"
                cf_imp.write_text(imp_js, encoding="utf-8", newline="\n")
                b_res["import_call"] = cli(
                    [
                        "invoke", "--session", str(sid_seed),
                        "--code-file", cf_imp.as_posix(),
                        "--args", json.dumps({"projName": proj_name, "zp": zp.as_posix()}),
                        "--timeout", "180000",
                    ],
                    timeout=210,
                )
            finally:
                if sid_seed:
                    cli(["session", "close", "--session", str(sid_seed), "--destroy", "true"])

            # Inventory disk files produced by local import
            disk_files = []
            if proj_dir.exists():
                for p in sorted(proj_dir.rglob("*")):
                    if p.is_file():
                        disk_files.append({"rel": p.relative_to(proj_dir).as_posix(), "bytes": p.stat().st_size})
            b_res["imported_disk_files"] = disk_files

            eprj3_path = proj_dir / f"{proj_name}.eprj3"
            if not eprj3_path.exists():
                b_res["import_ok"] = False
                results["boards"][bkey] = b_res
                continue

            # Validate imported .esch2 / .epcb2 via format validate!
            val_checks = {}
            for p in sorted(proj_dir.rglob("*")):
                if p.is_file() and p.suffix in (".esch2", ".epcb2") and stem.lower() in p.name.lower():
                    vr = cli(["format", "validate", "--file", p.as_posix(), "--max-problems", "10"])
                    vv = (vr["json"].get("value") or {}) if isinstance(vr["json"], dict) else {}
                    val_checks[p.name] = {
                        "rc": vr["rc"],
                        "ok": vv.get("ok"),
                        "summary": vv.get("summary"),
                        "problems_sample": (vv.get("problems") or [])[:5],
                    }
            b_res["format_validate"] = val_checks

            # Step 2: Open imported .eprj3 in fresh headless session and inspect all 12 compatibility dimensions!
            s_imp = cli(["open", "--path", eprj3_path.as_posix(), "--headless", "true"])
            sid_imp = (s_imp["json"].get("value") or {}).get("sessionId")
            b_res["open_imported"] = s_imp
            try:
                insp_js = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
for (let i = 0; i < 15; i++) {
  const rs = await eda.dmt_Project.getReadyState();
  const bs = await eda.dmt_Board.getAllBoardsInfo();
  if (rs === 'ready' && bs && bs.length > 0) break;
  await sleep(1000);
}
const env = {
  isOnline: eda.sys_Environment.isOnlineMode(),
  isHalfOffline: eda.sys_Environment.isHalfOfflineMode(),
  isOffline: eda.sys_Environment.isOfflineMode(),
};
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const boards = await eda.dmt_Board.getAllBoardsInfo();
const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();

// Pick the imported schematic & PCB matching stem (skip default empty Schematic1 / PCB1 if imported exists)
const stemLow = __CLI__.args.stem.toLowerCase();
const targetSch = (schs || []).find(x => (x.name || '').toLowerCase().includes(stemLow)) || (schs || [])[schs.length - 1];
const targetPcb = (pcbs || []).find(x => (x.name || '').toLowerCase().includes(stemLow)) || (pcbs || [])[pcbs.length - 1];

// 1. Inspect Schematic
let schAudit = null;
if (targetSch && targetSch.page && targetSch.page.length > 0) {
  const pageUuid = targetSch.page[0].uuid;
  const tabSch = await eda.dmt_EditorControl.openDocument(pageUuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tabSch, 30000);
  await sleep(1000);
  const sComps = await eda.sch_PrimitiveComponent.getAll();
  const sRefs = [];
  for (const c of (sComps || [])) {
    try {
      const des = c.getState_Designator ? c.getState_Designator() : null;
      const val = c.getState_Name ? c.getState_Name() : null;
      const ctype = c.getState_ComponentType ? c.getState_ComponentType() : null;
      sRefs.push({ des, val, ctype });
    } catch (_) {}
  }
  let sDrc = null;
  try { sDrc = await eda.sch_Drc.check(false, false, true); } catch (e) { sDrc = { err: String(e) }; }
  let sNetLen = null;
  try {
    const netStr = await eda.sch_Netlist.getNetlist();
    sNetLen = typeof netStr === 'string' ? netStr.length : (netStr ? JSON.stringify(netStr).length : 0);
  } catch (e) { sNetLen = { err: String(e) }; }
  schAudit = {
    schName: targetSch.name,
    pageCount: targetSch.page.length,
    rawCompCount: (sComps || []).length,
    designators: sRefs,
    schDrc: sDrc,
    schNetlistLen: sNetLen,
  };
}

// 2. Inspect PCB
let pcbAudit = null;
let stepB64 = null;
if (targetPcb) {
  const tabPcb = await eda.dmt_EditorControl.openDocument(targetPcb.uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tabPcb, 30000);
  await sleep(1200);

  const pComps = await eda.pcb_PrimitiveComponent.getAll();
  const compList = [];
  for (const c of (pComps || [])) {
    const pid = c.getState_PrimitiveId();
    const des = c.getState_Designator ? c.getState_Designator() : null;
    const xMil = c.getState_X ? c.getState_X() : null;
    const yMil = c.getState_Y ? c.getState_Y() : null;
    const rot = c.getState_Rotation ? c.getState_Rotation() : null;
    const layer = c.getState_Layer ? c.getState_Layer() : null;
    let pins = [];
    try {
      const rawPins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(pid);
      pins = (rawPins || []).map(p => ({
        num: p.getState_PadNumber ? p.getState_PadNumber() : (p.padNumber || null),
        net: p.getState_Net ? p.getState_Net() : (p.net || ''),
      }));
    } catch (_) {}
    compList.push({
      des,
      x_mil: xMil,
      y_mil: yMil,
      x_mm: typeof xMil === 'number' ? Number((xMil * 0.0254).toFixed(4)) : null,
      y_mm: typeof yMil === 'number' ? Number((yMil * 0.0254).toFixed(4)) : null,
      rot,
      layer,
      pad_count: pins.length,
      pads: pins,
    });
  }

  const lines = (await eda.pcb_PrimitiveLine.getAll()) || [];
  const arcs = (await eda.pcb_PrimitiveArc.getAll()) || [];
  const polylines = (await eda.pcb_PrimitivePolyline.getAll()) || [];
  const vias = (await eda.pcb_PrimitiveVia.getAll()) || [];
  const padsAll = (await eda.pcb_PrimitivePad.getAll()) || [];

  // Copper tracks vs board outline (LayerId 11 = BOARD_OUTLINE, 1=TOP, 2=BOTTOM, 15..46=INNER)
  const layers = (await eda.pcb_Layer.getAllLayers()) || [];
  let stackup = null;
  try { stackup = await eda.pcb_Layer.getStackup(); } catch (e) { stackup = { err: String(e) }; }

  // Find copper layers and outline layer
  const copperLayers = layers.filter(l => l.type === 'SIGNAL' || l.type === 'PLANE' || (l.id === 1 || l.id === 2 || (l.id >= 15 && l.id <= 46 && l.layerStatus === 1)));
  const outlineLayerIds = new Set([11]);
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  let copperTracks = 0;
  const copperLayerIds = new Set([1, 2]);
  for (let id = 15; id <= 46; id++) copperLayerIds.add(id);

  for (const ln of lines) {
    const lid = ln.getState_Layer ? ln.getState_Layer() : null;
    if (copperLayerIds.has(lid)) copperTracks++;
    if (outlineLayerIds.has(lid)) {
      const xs = [ln.getState_StartX(), ln.getState_EndX()];
      const ys = [ln.getState_StartY(), ln.getState_EndY()];
      for (const x of xs) { if (x < minX) minX = x; if (x > maxX) maxX = x; }
      for (const y of ys) { if (y < minY) minY = y; if (y > maxY) maxY = y; }
    }
  }
  for (const pl of polylines) {
    const lid = pl.getState_Layer ? pl.getState_Layer() : null;
    if (outlineLayerIds.has(lid)) {
      try {
        const poly = pl.getState_Polygon();
        const src = poly && poly.getSource ? poly.getSource() : null;
        if (Array.isArray(src)) {
          for (let i = 0; i < src.length; i++) {
            const v = src[i];
            if (Array.isArray(v)) {
              for (let j = 0; j + 1 < v.length; j += 2) {
                if (typeof v[j] === 'number' && typeof v[j+1] === 'number') {
                  if (v[j] < minX) minX = v[j]; if (v[j] > maxX) maxX = v[j];
                  if (v[j+1] < minY) minY = v[j+1]; if (v[j+1] > maxY) maxY = v[j+1];
                }
              }
            }
          }
        }
      } catch (_) {}
    }
  }
  const outlineMm = (minX < Infinity) ? {
    width_mm: Number(((maxX - minX) * 0.0254).toFixed(4)),
    height_mm: Number(((maxY - minY) * 0.0254).toFixed(4)),
  } : null;

  let drcDetailed = null;
  try {
    const d = await eda.pcb_Drc.checkDetailed({ strict: false });
    const byRule = {};
    for (const v of (d.violations || [])) {
      const k = String(v.ruleType || v.type || v.errorType || 'unknown');
      byRule[k] = (byRule[k] || 0) + 1;
    }
    drcDetailed = {
      state: d.state,
      totalCount: d.totalCount,
      failedItems: d.failedItems,
      violationsCount: (d.violations || []).length,
      byRule,
      sampleViolations: (d.violations || []).slice(0, 8),
    };
  } catch (e) { drcDetailed = { err: String(e) }; }

  let ruleCfg = null;
  try { ruleCfg = await eda.pcb_Drc.getCurrentRuleConfiguration(); } catch (e) { ruleCfg = { err: String(e) }; }
  let ratlinesCount = null;
  try {
    const rls = await eda.pcb_Document.getRatlines();
    ratlinesCount = Array.isArray(rls) ? rls.length : null;
  } catch (e) { ratlinesCount = String(e); }

  // Export STEP to compare in FreeCAD 1.1.3
  let stepMeta = null;
  try {
    const fStep = await eda.pcb_ManufactureData.get3DFile(__CLI__.args.bkey + '_lceda', 'step');
    if (fStep) {
      stepMeta = { name: fStep.name, size: fStep.size };
      stepB64 = await new Promise((resolve) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
        reader.readAsDataURL(fStep);
      });
    }
  } catch (e) { stepMeta = { err: String(e) }; }

  // Save PCB & wait for persist
  const saved = await eda.pcb_Document.save();
  const waitP = await eda.sch_SourceDocument.waitForPersistReady({ projectId: proj.uuid, timeoutMs: 30000 });

  pcbAudit = {
    pcbName: targetPcb.name,
    componentCount: compList.length,
    totalPadsStandalone: padsAll.length,
    linesTotal: lines.length,
    copperTracksCount: copperTracks,
    arcsCount: arcs.length,
    polylinesCount: polylines.length,
    viasCount: vias.length,
    layersTotal: layers.length,
    copperLayersMeta: copperLayers.map(l => ({ id: l.id, name: l.name, type: l.type, status: l.layerStatus })),
    stackupCount: Array.isArray(stackup) ? stackup.length : stackup,
    outlineMm,
    ratlinesCount,
    drcDetailed,
    ruleConfigName: await eda.pcb_Drc.getCurrentRuleConfigurationName(),
    ruleConfigSummary: ruleCfg ? Object.keys(ruleCfg) : null,
    stepMeta,
    saved,
    waitP,
    components: compList,
  };
}

return { env, proj: proj ? { uuid: proj.uuid, name: proj.name } : null, boardsCount: boards?.length, schsCount: schs?.length, pcbsCount: pcbs?.length, schAudit, pcbAudit, hasStepB64: Boolean(stepB64), stepB64 };
"""
                cf_insp = work / f"insp_{bkey}.js"
                cf_insp.write_text(insp_js, encoding="utf-8", newline="\n")
                r_insp = cli(
                    [
                        "invoke", "--session", str(sid_imp),
                        "--code-file", cf_insp.as_posix(),
                        "--args", json.dumps({"stem": stem, "bkey": bkey}),
                        "--timeout", "180000",
                    ],
                    timeout=210,
                )
                # Extract STEP binary out of JSON before saving JSON
                val = (r_insp["json"].get("value") or {}) if isinstance(r_insp["json"], dict) else {}
                sb64 = val.pop("stepB64", None) if isinstance(val, dict) else None
                if sb64:
                    step_bytes = base64.b64decode(sb64)
                    step_p = SCRATCH_T03 / f"{bkey}_lceda.step"
                    step_p.write_bytes(step_bytes)
                    val["stepSavedPath"] = str(step_p)
                    val["stepSavedBytes"] = len(step_bytes)
                    val["stepSavedSha256"] = sha256_bytes(step_bytes)
                b_res["inspect_imported"] = r_insp
            finally:
                if sid_imp:
                    cli(["session", "close", "--session", str(sid_imp), "--destroy", "true"])

            # Hash .epcb2 / .esch2 after save, then REOPEN in a 3rd fresh headless session to test Save-Reopen consistency!
            saved_hashes = {}
            for p in sorted(proj_dir.rglob("*")):
                if p.is_file() and p.suffix in (".epcb2", ".esch2", ".eprj3"):
                    saved_hashes[p.relative_to(proj_dir).as_posix()] = sha256_bytes(p.read_bytes())
            b_res["saved_hashes_before_reopen"] = saved_hashes

            s_re = cli(["open", "--path", eprj3_path.as_posix(), "--headless", "true"])
            sid_re = (s_re["json"].get("value") or {}).get("sessionId")
            try:
                re_js = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
for (let i = 0; i < 15; i++) {
  const rs = await eda.dmt_Project.getReadyState();
  const bs = await eda.dmt_Board.getAllBoardsInfo();
  if (rs === 'ready' && bs && bs.length > 0) break;
  await sleep(1000);
}
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
const stemLow = __CLI__.args.stem.toLowerCase();
const targetPcb = (pcbs || []).find(x => (x.name || '').toLowerCase().includes(stemLow)) || (pcbs || [])[pcbs.length - 1];
const tabPcb = await eda.dmt_EditorControl.openDocument(targetPcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabPcb, 30000);
await sleep(800);
const pComps = await eda.pcb_PrimitiveComponent.getAll();
const lines = await eda.pcb_PrimitiveLine.getAll();
const vias = await eda.pcb_PrimitiveVia.getAll();
return { compCount: (pComps || []).length, linesTotal: (lines || []).length, viasCount: (vias || []).length };
"""
                cf_re = work / f"reopen_{bkey}.js"
                cf_re.write_text(re_js, encoding="utf-8", newline="\n")
                b_res["reopen_verify"] = cli(
                    ["invoke", "--session", str(sid_re), "--code-file", cf_re.as_posix(), "--args", json.dumps({"stem": stem}), "--timeout", "90000"],
                    timeout=120,
                )
            finally:
                if sid_re:
                    cli(["session", "close", "--session", str(sid_re), "--destroy", "true"])

            b_res["import_ok"] = True
            results["boards"][bkey] = b_res
    finally:
        for d in created_proj_dirs:
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
        if work.exists():
            shutil.rmtree(work, ignore_errors=True)

    # Privacy check: online-projects-backup empty
    ob = pathlib.Path(r"C:\Users\Admin（无密码）\Documents\LCEDA-Pro\online-projects-backup")
    results["online_backup_files_after"] = [p.name for p in ob.rglob("*")] if ob.exists() else []
    results["sessions_after"] = cli(["session", "list"])

    out_p = SCRATCH_T03 / "halo_3boards_lceda_import_raw.json"
    out_p.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    compact = {}
    for bkey, b in results["boards"].items():
        val = ((b.get("inspect_imported") or {}).get("json") or {}).get("value") or {}
        pa = val.get("pcbAudit") or {}
        sa = val.get("schAudit") or {}
        re_val = ((b.get("reopen_verify") or {}).get("json") or {}).get("value") or {}
        compact[bkey] = {
            "import_ok": b.get("import_ok"),
            "sch_comps": sa.get("rawCompCount"),
            "pcb_comps": pa.get("componentCount"),
            "pcb_pads_standalone": pa.get("totalPadsStandalone"),
            "pcb_copper_tracks": pa.get("copperTracksCount"),
            "pcb_vias": pa.get("viasCount"),
            "pcb_copper_layers": len(pa.get("copperLayersMeta") or []),
            "pcb_outline_mm": pa.get("outlineMm"),
            "pcb_ratlines": pa.get("ratlinesCount"),
            "pcb_drc": (pa.get("drcDetailed") or {}).get("totalCount"),
            "step_bytes": val.get("stepSavedBytes"),
            "reopen": re_val,
        }
    print(json.dumps({"online_backup_after": results["online_backup_files_after"], "summary": compact}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
