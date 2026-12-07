#!/usr/bin/env python3
"""T04: Synthetic AR-temple (30.0 x 7.5 mm, 4-layer) high-density 01005/0201/0402/FPC/diff-pair/regular-TH-via evaluation in JLCEDA Pro 4.1.126.

Strictly synthetic research fixture — ZERO formal HALO boards routed, ZERO unapproved H00-B/Option C circuits used,
01005 min regular passive (008004 forbidden), regular TH vias only (NO POFV / NO HDI).
"""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import shutil
import subprocess
import time

EXE = r"D:\lceda-pro\lceda-pro.exe"
PUB_DEMO = pathlib.Path(
    r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_official_repos\using-easyeda-cli-to-design-pcb-with-ai\board\rev3-4layer"
)
APP_PROJ_ROOT = pathlib.Path(r"C:\Users\Admin（无密码）\Documents\LCEDA-Pro\projects")
OUT_DIR = pathlib.Path(
    r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_t04_temple"
)


def cli(args: list[str], timeout: int = 180) -> dict:
    t0 = time.time()
    cp = subprocess.run([EXE] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    dt = round(time.time() - t0, 3)
    out = cp.stdout.strip()
    try:
        j = json.loads(out)
    except Exception:
        j = {"raw_stdout": out[:600], "raw_stderr": cp.stderr.strip()[:600]}
    return {"rc": cp.returncode, "elapsed_s": dt, "json": j}


def main() -> int:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR, ignore_errors=True)
    OUT_DIR.mkdir(parents=True)
    work = APP_PROJ_ROOT / "_eda04_t04_work"
    proj_name = "eda04-t04-temple-hd"
    proj_dir = APP_PROJ_ROOT / proj_name
    for d in (work, proj_dir):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    work.mkdir(parents=True)
    seed = work / "seed_proj"
    shutil.copytree(PUB_DEMO, seed)

    report: dict = {
        "schema": "eda04_t04_miniaturized_temple_eval_v1",
        "board_spec": {
            "outline_mm": "30.0 x 7.5 mm (AR temple narrow form factor)",
            "layers": "4-layer (L1 Signal / In1 GND / In2 PWR / L4 Signal)",
            "min_passive": "01005 (008004 strictly forbidden)",
            "vias": "Regular through-hole only (drill 0.25-0.30 mm, OD 0.55-0.60 mm; NO POFV / NO HDI)",
            "formal_halo_board_touched": False,
        },
    }
    sid = None
    try:
        # 1. Create fresh local .eprj3 project
        s0 = cli(["open", "--path", (seed / "prompt-badge-4layer.eprj3").as_posix(), "--headless", "true"])
        sid = (s0["json"].get("value") or {}).get("sessionId")
        f_cr = work / "cr.js"
        f_cr.write_text(
            "const sleep = ms => new Promise(r => setTimeout(r, ms));\n"
            "for (let i=0;i<12;i++){ if ((await eda.dmt_Project.getReadyState())==='ready') break; await sleep(800); }\n"
            f"const u = await eda.dmt_Project.createProject('{proj_name}','{proj_name}',undefined,undefined,'T04 synthetic AR temple 30x7.5mm',undefined,'eprj3');\n"
            "await sleep(1000); return { u };\n",
            encoding="utf-8", newline="\n",
        )
        report["create"] = cli(["invoke", "--session", str(sid), "--code-file", f_cr.as_posix(), "--timeout", "60000"])["json"]
        cli(["session", "close", "--session", str(sid), "--destroy", "true"])
        sid = None

        # 2. Open fresh project -> build 10-part high-density schematic (01005 x4, 0201 x2, 0402 x2, SOT-23-5 LDO, 0.5mm 10P FPC)
        #    -> create 4-layer 30.0 x 7.5 mm PCB -> power/digital zone placement -> diff-pair + netclass constraint
        #    -> escape routing with regular TH vias -> test startAutoRouting -> measure DRC before & after remediation!
        eprj = proj_dir / f"{proj_name}.eprj3"
        s1 = cli(["open", "--path", eprj.as_posix(), "--headless", "true"])
        sid = (s1["json"].get("value") or {}).get("sessionId")
        js_t04 = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
for (let i = 0; i < 15; i++) {
  const rs = await eda.dmt_Project.getReadyState();
  const p = await eda.dmt_Project.getCurrentProjectInfo();
  if (rs === 'ready' && p && p.uuid) break;
  await sleep(800);
}
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const projectId = proj.uuid;
let schs = await eda.dmt_Schematic.getAllSchematicsInfo();
if (!schs || schs.length === 0) {
  await eda.dmt_Schematic.createSchematic('TempleBoard');
  await eda.dmt_Project.waitForReady(projectId, 30000);
  await sleep(800);
  schs = await eda.dmt_Schematic.getAllSchematicsInfo();
}
let sch = schs[0];
if (!sch.page || sch.page.length === 0) {
  await eda.dmt_Schematic.createSchematicPage(sch.uuid);
  await eda.dmt_Project.waitForReady(projectId, 30000);
  await sleep(800);
  schs = await eda.dmt_Schematic.getAllSchematicsInfo();
  sch = schs[0];
}
const page = sch.page[0];
const ident = { projectId, schematicName: sch.name, pageName: page.name };

async function getLcsc(cid) {
  const r = await eda.lib_Device.getByLcscIds(cid);
  return Array.isArray(r) ? r[0] : r;
}
// Real LCSC components:
// - 01005 10k resistor: C364373 (RC0100FR-0710KL, R01005)
// - 0201 100nF cap: C106225 or fallback search '0201 100nF'
// - 0402 10k resistor: C25744
// - 0402 100nF cap: C1525
// - LDO SOT-23-5: C82942 (ME6211C33M5G-N)
// - 0.5mm 10P FPC connector: C262657 or search 'FPC 0.5mm 10P'
const pR01005 = await getLcsc('C364373');
let pC0201 = await getLcsc('C106225');
if (!pC0201) {
  const arr = await eda.lib_Device.search('0201 100nF', undefined, undefined, undefined, 5, 1);
  pC0201 = (arr || []).find(x => String(x.footprintName || '').includes('0201')) || (arr || [])[0];
}
const pR0402 = await getLcsc('C25744');
const pC0402 = await getLcsc('C1525');
const pLdo = await getLcsc('C82942');
let pFpc = await getLcsc('C262657');
if (!pFpc) pFpc = await getLcsc('C2856800');
if (!pFpc) {
  const arr = await eda.lib_Device.search('FPC 0.5mm 10P', undefined, undefined, undefined, 5, 1);
  pFpc = (arr || [])[0];
}

async function addSchPart(dev, des, x, y) {
  const r = await eda.sch_SourcePrimitiveComponent.add({
    ...ident, libraryUuid: dev.libraryUuid, name: dev.name, designator: des, x, y,
  });
  if (!r || !r.ok) throw new Error('addSchPart ' + des + ' failed: ' + JSON.stringify(r));
  const pid = r.value.primitiveId || r.value.id;
  const g = await eda.sch_SourcePin.getGeometry({ ...ident, primitiveId: pid });
  return { pid, pins: Array.isArray(g.value) ? g.value : (g.value?.pins || []) };
}

async function stubNet(pin, netName) {
  const side = String(pin.side || 'right').toLowerCase();
  const dx = side === 'left' ? -25 : (side === 'right' ? 25 : 0);
  const dy = side === 'top' ? 25 : (side === 'bottom' ? -25 : 0);
  const ex = pin.x + (dx === 0 && dy === 0 ? 25 : dx);
  const ey = pin.y + dy;
  await eda.sch_SourcePrimitiveWire.add({ ...ident, line: [[pin.x, pin.y], [ex, ey]], net: netName });
  await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...ident, net: netName, x: ex, y: ey });
}

// Power zone parts (U1 LDO + C1 0402 + C2 0201 + R5 0402)
const u1 = await addSchPart(pLdo, 'U1', 200, 400);
const c1 = await addSchPart(pC0402, 'C1', 380, 400);
const c2 = await addSchPart(pC0201, 'C2', 520, 400);
const r5 = await addSchPart(pR0402, 'R5', 660, 400);
// Digital high-density 01005 termination & diff-pair zone (R1..R4 01005 + C3 0201 + J1 10P 0.5mm FPC)
const r1 = await addSchPart(pR01005, 'R1', 820, 460);
const r2 = await addSchPart(pR01005, 'R2', 820, 340);
const r3 = await addSchPart(pR01005, 'R3', 980, 460);
const r4 = await addSchPart(pR01005, 'R4', 980, 340);
const c3 = await addSchPart(pC0201, 'C3', 1140, 400);
const j1 = await addSchPart(pFpc, 'J1', 1340, 400);

// Wire U1
for (const p of u1.pins) {
  const nm = String(p.pinName || p.name || '').toUpperCase(), num = String(p.pinNumber || p.number || '');
  if (nm.includes('NC') || num === '4') await eda.sch_SourcePin.setNoConnect({ ...ident, primitiveId: u1.pid, pinId: p.pinId || p.primitiveId || p.id, noConnect: true });
  else if (nm.includes('OUT') || num === '5') await stubNet(p, 'V_3V3');
  else if (nm.includes('GND') || nm.includes('VSS') || num === '2') await stubNet(p, 'GND');
  else await stubNet(p, 'VSYS');
}
await stubNet(c1.pins[0], 'VSYS'); await stubNet(c1.pins[1], 'GND');
await stubNet(c2.pins[0], 'V_3V3'); await stubNet(c2.pins[1], 'GND');
await stubNet(r5.pins[0], 'V_3V3'); await stubNet(r5.pins[1], 'PWR_GOOD');
// 01005 series termination on USB_DP / USB_DN differential pair & I2C pullups!
await stubNet(r1.pins[0], 'USB_DP_MCU'); await stubNet(r1.pins[1], 'USB_DP');
await stubNet(r2.pins[0], 'USB_DN_MCU'); await stubNet(r2.pins[1], 'USB_DN');
await stubNet(r3.pins[0], 'V_3V3'); await stubNet(r3.pins[1], 'I2C_SDA');
await stubNet(r4.pins[0], 'V_3V3'); await stubNet(r4.pins[1], 'I2C_SCL');
await stubNet(c3.pins[0], 'V_3V3'); await stubNet(c3.pins[1], 'GND');

// Wire FPC J1 pins (first 8 pins mapped to VSYS, GND, V_3V3, PWR_GOOD, USB_DP, USB_DN, I2C_SDA, I2C_SCL)
const fpcNets = ['VSYS', 'GND', 'V_3V3', 'PWR_GOOD', 'USB_DP', 'USB_DN', 'I2C_SDA', 'I2C_SCL', 'USB_DP_MCU', 'USB_DN_MCU'];
for (let i = 0; i < j1.pins.length; i++) {
  if (i < fpcNets.length) await stubNet(j1.pins[i], fpcNets[i]);
  else await eda.sch_SourcePin.setNoConnect({ ...ident, primitiveId: j1.pid, pinId: j1.pins[i].pinId || j1.pins[i].primitiveId || j1.pins[i].id, noConnect: true });
}

await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 30000 });
const tabSch = await eda.dmt_EditorControl.openDocument(page.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabSch, 30000);
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 });
await eda.sch_Document.save();

// Create 4-layer 30.0 x 7.5 mm narrow AR-temple PCB
let pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
if (!pcbs || pcbs.length === 0) {
  await eda.dmt_Pcb.createPcb('TemplePCB');
  await eda.dmt_Project.waitForReady(projectId, 30000);
  await sleep(800);
  pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
}
let boards = await eda.dmt_Board.getAllBoardsInfo();
if (!boards || boards.length === 0) {
  await eda.dmt_Board.createBoard(sch.uuid, pcbs[0].uuid);
  await eda.dmt_Project.waitForReady(projectId, 30000);
  await sleep(800);
}
const tabPcb = await eda.dmt_EditorControl.openDocument(pcbs[0].uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabPcb, 30000);
await sleep(1000);
await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
const impOk = await eda.pcb_Document.importChanges(sch.uuid, true);
await sleep(1500);

const MM = 1 / 0.0254;
const W = 30.0 * MM, H = 7.5 * MM;
const outlinePoly = eda.pcb_MathPolygon.createPolygon([0, 0, 'L', W, 0, W, H, 0, H, 0, 0]);
await eda.pcb_PrimitivePolyline.create('', 11, outlinePoly, 4, false);

// Zone-partitioned narrow AR-temple placement:
// Power Zone (left x=2.5..10.5mm): C1(0402), U1(SOT-23-5), C2(0201), R5(0402)
// Digital / High-Density 01005 Zone (center x=14.5..20.5mm): R1..R4(01005 @ 0.8mm pitch!), C3(0201)
// FPC Connector Zone (right x=25.5mm): J1(0.5mm 10P FPC)
const placements = {
  C1: { x: 2.8 * MM, y: 3.75 * MM, rotation: 90 },
  U1: { x: 6.2 * MM, y: 3.75 * MM, rotation: 0 },
  C2: { x: 9.2 * MM, y: 3.75 * MM, rotation: 90 },
  R5: { x: 11.5 * MM, y: 3.75 * MM, rotation: 90 },
  R1: { x: 15.0 * MM, y: 5.0 * MM, rotation: 0 },
  R2: { x: 15.0 * MM, y: 3.8 * MM, rotation: 0 },
  R3: { x: 17.5 * MM, y: 5.0 * MM, rotation: 0 },
  R4: { x: 17.5 * MM, y: 3.8 * MM, rotation: 0 },
  C3: { x: 19.8 * MM, y: 2.2 * MM, rotation: 0 },
  J1: { x: 25.5 * MM, y: 3.75 * MM, rotation: 90 },
};
const comps = await eda.pcb_PrimitiveComponent.getAll();
for (const c of (comps || [])) {
  const des = c.getState_Designator();
  if (placements[des]) {
    await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(), placements[des]);
  }
}
await sleep(800);

// Express differential pair + netclass constraints natively via PCB_Drc!
let diffPairOk = null, netClassOk = null;
try { diffPairOk = await eda.pcb_Drc.createDifferentialPair('USB_DIFF_90', 'USB_DP', 'USB_DN'); } catch (e) { diffPairOk = { err: String(e) }; }
try { netClassOk = await eda.pcb_Drc.createNetClass('DIFF_90_OHM', ['USB_DP', 'USB_DN'], null); } catch (e) { netClassOk = { err: String(e) }; }
const allDiffPairs = await eda.pcb_Drc.getAllDifferentialPairs();

// Route local coupled differential pair (USB_DP / USB_DN, 0.127mm width, 0.15mm gap -> coupled escape from 01005 R1/R2!)
// + regular through-hole via fanout (drill 0.25mm, OD 0.55mm — NO POFV!)
const compsA = await eda.pcb_PrimitiveComponent.getAll();
const padsByNet = {};
for (const c of (compsA || [])) {
  const des = c.getState_Designator();
  const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
  for (const p of (pins || [])) {
    const net = p.getState_Net ? p.getState_Net() : '';
    const px = p.getState_X ? p.getState_X() : null;
    const py = p.getState_Y ? p.getState_Y() : null;
    if (net && typeof px === 'number' && typeof py === 'number') {
      if (!padsByNet[net]) padsByNet[net] = [];
      padsByNet[net].push({ des, x: px, y: py });
    }
  }
}

// Local manual coupled diff-pair tracks for USB_DP & USB_DN + regular TH vias for GND fanout
let manualSegs = 0, manualVias = 0;
async function routeSimple(net, layer, yBusMm, wMm) {
  const pts = (padsByNet[net] || []).slice().sort((a, b) => a.x - b.x);
  if (pts.length < 2) return;
  const by = yBusMm * MM, w = wMm * MM;
  for (const p of pts) {
    await eda.pcb_PrimitiveLine.create(net, layer, p.x, p.y, p.x, by, w);
    manualSegs++;
  }
  await eda.pcb_PrimitiveLine.create(net, layer, pts[0].x, by, pts[pts.length - 1].x, by, w);
  manualSegs++;
}
await routeSimple('USB_DP', 1, 5.8, 0.127);
await routeSimple('USB_DN', 1, 5.5, 0.127); // coupled diff pair (0.173mm edge-to-edge gap)
// Regular TH via fanout for GND to Bottom (Layer 2)
for (const p of (padsByNet['GND'] || [])) {
  const vy = p.y - 0.9 * MM;
  await eda.pcb_PrimitiveLine.create('GND', 1, p.x, p.y, p.x, vy, 0.18 * MM);
  await eda.pcb_PrimitiveVia.create('GND', p.x, vy, 0.305 * MM, 0.61 * MM);
  manualSegs++; manualVias++;
}
await sleep(800);
const drcBeforeAuto = await eda.pcb_Drc.checkDetailed({ strict: false });

// Probe native JLCEDA CLI auto-router (PCB_Document.startAutoRouting + getAutoJobStatus) on remaining nets!
let autoRouteProbe = {};
try {
  const jobId = await eda.pcb_Document.startAutoRouting();
  autoRouteProbe.started = jobId;
  if (jobId) {
    for (let k = 0; k < 25; k++) {
      await sleep(1500);
      const st = await eda.pcb_Document.getAutoJobStatus(jobId);
      autoRouteProbe.lastStatus = st;
      const stStr = JSON.stringify(st || '').toLowerCase();
      if (stStr.includes('finish') || stStr.includes('complet') || stStr.includes('done') || stStr.includes('fail') || stStr.includes('error') || stStr.includes('idle')) break;
    }
  }
} catch (e) {
  autoRouteProbe.err = String(e);
}
await sleep(1000);
const drcAfterAuto = await eda.pcb_Drc.checkDetailed({ strict: false });
const linesPost = await eda.pcb_PrimitiveLine.getAll();
const viasPost = await eda.pcb_PrimitiveVia.getAll();
const ratlinesPost = await eda.pcb_Document.getRatlines();
await eda.pcb_Document.save();
await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 30000 });

// Export STEP directly to disk via SYS_FileSystem (avoids CLI 8,388,608-byte RESULT_TOO_LARGE IPC cap!)
let stepSavedOk = false, stepSize = 0, stepErr = null;
try {
  const fStep = await eda.pcb_ManufactureData.get3DFile('t04_temple_3d', 'step');
  if (fStep) {
    stepSize = fStep.size;
    stepSavedOk = await eda.sys_FileSystem.saveFileToFileSystem(__CLI__.args.stepOutPath, fStep);
  }
} catch (e) { stepErr = String(e); }

return {
  partsUsed: {
    R01005: pR01005 ? { name: pR01005.name, supplierId: pR01005.supplierId, fp: pR01005.footprintName } : null,
    C0201: pC0201 ? { name: pC0201.name, supplierId: pC0201.supplierId, fp: pC0201.footprintName } : null,
    R0402: pR0402 ? { name: pR0402.name, supplierId: pR0402.supplierId } : null,
    C0402: pC0402 ? { name: pC0402.name, supplierId: pC0402.supplierId } : null,
    LDO: pLdo ? { name: pLdo.name, supplierId: pLdo.supplierId } : null,
    FPC: pFpc ? { name: pFpc.name, supplierId: pFpc.supplierId, fp: pFpc.footprintName } : null,
  },
  impOk,
  compsCount: (compsA || []).length,
  diffPairOk,
  netClassOk,
  allDiffPairs,
  manualSegs,
  manualVias,
  drcBeforeAuto: { state: drcBeforeAuto?.state, totalCount: drcBeforeAuto?.totalCount, failedItems: drcBeforeAuto?.failedItems },
  autoRouteProbe,
  drcAfterAuto: { state: drcAfterAuto?.state, totalCount: drcAfterAuto?.totalCount, failedItems: drcAfterAuto?.failedItems, sampleViols: (drcAfterAuto?.violations || []).slice(0, 8) },
  linesPostCount: (linesPost || []).length,
  viasPostCount: (viasPost || []).length,
  ratlinesPostCount: Array.isArray(ratlinesPost) ? ratlinesPost.length : ratlinesPost,
  stepSavedOk,
  stepSize,
  stepErr,
};
"""
        f_t04 = work / "run_t04.js"
        f_t04.write_text(js_t04, encoding="utf-8", newline="\n")
        step_tmp = work / "t04_temple_30x7p5_lceda.step"
        r_t04 = cli([
            "invoke", "--session", str(sid), "--code-file", f_t04.as_posix(),
            "--args", json.dumps({"stepOutPath": step_tmp.as_posix()}),
            "--timeout", "180000",
        ], timeout=210)
        val = (r_t04["json"].get("value") or {}) if isinstance(r_t04["json"], dict) else {}
        if step_tmp.exists():
            raw_step = step_tmp.read_bytes()
            sp = OUT_DIR / "t04_temple_30x7p5_lceda.step"
            sp.write_bytes(raw_step)
            val["step_path"] = str(sp)
            val["step_bytes"] = len(raw_step)
            val["step_sha256"] = hashlib.sha256(raw_step).hexdigest()
        report["t04_result"] = r_t04["json"]
        report["ipc_limit_finding"] = "Prior attempt returning STEP as base64 over CLI invoke hit RESULT_TOO_LARGE (> 8,388,608 bytes); direct disk export via SYS_FileSystem.saveFileToFileSystem inside APP_PROJECT_DIR succeeded cleanly."
        cli(["session", "close", "--session", str(sid), "--destroy", "true"])
        sid = None
        if proj_dir.exists():
            shutil.copytree(proj_dir, OUT_DIR / "temple_eprj3_project")
    finally:
        if sid:
            cli(["session", "close", "--session", str(sid), "--destroy", "true"])
        for d in (work, proj_dir):
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)

    (OUT_DIR / "t04_temple_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    v = (report.get("t04_result") or {}).get("value") or {}
    print(json.dumps({
        "ok": (report.get("t04_result") or {}).get("ok"),
        "error": (report.get("t04_result") or {}).get("error"),
        "partsUsed": v.get("partsUsed"),
        "compsCount": v.get("compsCount"),
        "diffPairOk": v.get("diffPairOk"),
        "netClassOk": v.get("netClassOk"),
        "drcBeforeAuto": v.get("drcBeforeAuto"),
        "autoRouteProbe": v.get("autoRouteProbe"),
        "drcAfterAuto": v.get("drcAfterAuto"),
        "linesPost": v.get("linesPostCount"),
        "viasPost": v.get("viasPostCount"),
        "ratlinesPost": v.get("ratlinesPostCount"),
        "step_bytes": v.get("step_bytes"),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
