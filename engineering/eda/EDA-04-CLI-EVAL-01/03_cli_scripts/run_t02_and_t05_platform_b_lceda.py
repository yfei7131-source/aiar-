#!/usr/bin/env python3
"""T02 + T05 Platform B: End-to-end JLCEDA Pro 4.1.126 Official CLI + Official Skill benchmark (HALO_AB_BENCH_V1).

Tests:
- T02A: Project creation (.eprj3), session binding, concurrent multi-session isolation, clean --destroy teardown.
- T02B: Real LCSC device lookup (getByLcscIds), SCH_SourcePrimitiveComponent.add, SCH_SourcePin.getGeometry,
        SCH_SourcePrimitiveWire.add, SCH_SourcePrimitiveAttribute.addNetLabel, waitForPersistReady,
        waitForAllDocsConsistent, SCH_Drc.check, SCH_Netlist.getNetlist.
- T02C/D: PCB creation, importChanges, 20.0 x 10.0 mm board outline, placement + rotation, tracks + regular TH vias,
          deliberate DRC violation detection -> fix -> DRC 0 verification.
- T02E: Disk-verified Gerber ZIP, BOM XLSX, Pick&Place CPL XLSX, Netlist (.enet), 3D STEP, IPC-D-356A exports.
- T02F: Save, waitForPersistReady, format validate, close --destroy, fresh reopen & readback consistency check.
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
    r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_t05_ab\platform_b_lceda"
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class CliRecorder:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def run(self, step: str, args: list[str], timeout: int = 120) -> dict:
        t0 = time.time()
        cp = subprocess.run([EXE] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        dt = round(time.time() - t0, 3)
        out = cp.stdout.strip()
        try:
            j = json.loads(out)
        except Exception:
            j = {"raw_stdout": out[:600], "raw_stderr": cp.stderr.strip()[:600]}
        rec = {
            "step": step,
            "cmd": "lceda-pro " + " ".join(args[:6]) + (" ..." if len(args) > 6 else ""),
            "rc": cp.returncode,
            "elapsed_s": dt,
            "ok": j.get("ok") if isinstance(j, dict) else None,
        }
        self.calls.append(rec)
        return {"rc": cp.returncode, "elapsed_s": dt, "json": j}


def main() -> int:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR, ignore_errors=True)
    OUT_DIR.mkdir(parents=True)
    t_total_0 = time.time()
    rec = CliRecorder()

    work = APP_PROJ_ROOT / "_eda04_t02_work"
    proj_a_name = "eda04-t05-bench-b"
    proj_iso_name = "eda04-t02-iso-peer"
    proj_a_dir = APP_PROJ_ROOT / proj_a_name
    proj_iso_dir = APP_PROJ_ROOT / proj_iso_name
    for d in (work, proj_a_dir, proj_iso_dir):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    work.mkdir(parents=True)
    seed = work / "seed_proj"
    shutil.copytree(PUB_DEMO, seed)

    report: dict = {
        "schema": "eda04_t02_and_t05_platform_b_lceda_v1",
        "platform": "JLCEDA Pro 4.1.126.e878aa07 Official CLI + Official Skill (Windows 11)",
        "manual_interventions": 0,
        "token_usage": "UNKNOWN",
    }
    report["doctor"] = rec.run("doctor", ["doctor"])["json"]
    report["mode_query"] = rec.run("mode_query", ["mode", "query"])["json"]

    sid_seed = None
    sid_main = None
    sid_iso = None
    try:
        # 1. Create two fresh local .eprj3 projects (main benchmark + peer for multi-session isolation)
        s0 = rec.run("open_seed", ["open", "--path", (seed / "prompt-badge-4layer.eprj3").as_posix(), "--headless", "true"])
        sid_seed = (s0["json"].get("value") or {}).get("sessionId")
        js_create = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
for (let i = 0; i < 12; i++) {
  if ((await eda.dmt_Project.getReadyState()) === 'ready') break;
  await sleep(1000);
}
const uMain = await eda.dmt_Project.createProject(__CLI__.args.pMain, __CLI__.args.pMain, undefined, undefined, 'HALO AB Bench V1', undefined, 'eprj3');
await sleep(800);
const uIso = await eda.dmt_Project.createProject(__CLI__.args.pIso, __CLI__.args.pIso, undefined, undefined, 'Multi-session isolation peer', undefined, 'eprj3');
await sleep(1000);
return { uMain, uIso };
"""
        f_create = work / "create_projs.js"
        f_create.write_text(js_create, encoding="utf-8", newline="\n")
        report["create_projects"] = rec.run(
            "create_projects",
            ["invoke", "--session", str(sid_seed), "--code-file", f_create.as_posix(),
             "--args", json.dumps({"pMain": proj_a_name, "pIso": proj_iso_name}), "--timeout", "90000"],
        )["json"]
        rec.run("close_seed", ["session", "close", "--session", str(sid_seed), "--destroy", "true"])
        sid_seed = None

        eprj_main = proj_a_dir / f"{proj_a_name}.eprj3"
        eprj_iso = proj_iso_dir / f"{proj_iso_name}.eprj3"

        # 2. T02A Multi-session isolation: open BOTH projects simultaneously in 2 separate headless sessions!
        sm = rec.run("open_main", ["open", "--path", eprj_main.as_posix(), "--headless", "true"])
        si = rec.run("open_iso_peer", ["open", "--path", eprj_iso.as_posix(), "--headless", "true"])
        sid_main = (sm["json"].get("value") or {}).get("sessionId")
        sid_iso = (si["json"].get("value") or {}).get("sessionId")

        js_id = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
for (let i = 0; i < 12; i++) {
  const rs = await eda.dmt_Project.getReadyState();
  const p = await eda.dmt_Project.getCurrentProjectInfo();
  if (rs === 'ready' && p && p.uuid) return { uuid: p.uuid, name: p.name, friendlyName: p.friendlyName };
  await sleep(800);
}
return { err: 'not_ready' };
"""
        f_id = work / "check_id.js"
        f_id.write_text(js_id, encoding="utf-8", newline="\n")
        id_main = rec.run("bind_main_session", ["invoke", "--session", str(sid_main), "--code-file", f_id.as_posix(), "--timeout", "60000"])["json"]
        id_iso = rec.run("bind_iso_session", ["invoke", "--session", str(sid_iso), "--code-file", f_id.as_posix(), "--timeout", "60000"])["json"]
        slist_concurrent = rec.run("session_list_concurrent", ["session", "list"])["json"]
        report["t02a_session_isolation"] = {
            "sid_main": sid_main,
            "sid_iso": sid_iso,
            "distinct_session_ids": (sid_main != sid_iso),
            "main_proj": id_main.get("value"),
            "iso_proj": id_iso.get("value"),
            "distinct_project_uuids": ((id_main.get("value") or {}).get("uuid") != (id_iso.get("value") or {}).get("uuid")),
            "concurrent_sessions_count": len(slist_concurrent.get("value") or []),
        }
        rec.run("close_iso_peer", ["session", "close", "--session", str(sid_iso), "--destroy", "true"])
        sid_iso = None

        # 3. T02B: Schematic Source APIs + Real LCSC library + SCH_SourcePin.getGeometry + Wiring + DRC + Netlist!
        js_sch = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const projectId = proj.uuid;
let schs = await eda.dmt_Schematic.getAllSchematicsInfo();
if (!schs || schs.length === 0) {
  const schUuid = await eda.dmt_Schematic.createSchematic('BenchBoard');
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

// Lookup real LCSC parts via LIB_Device.getByLcscIds!
async function getPart(cid) {
  const r = await eda.lib_Device.getByLcscIds(cid);
  const item = Array.isArray(r) ? r[0] : r;
  if (!item) throw new Error('LCSC part not found: ' + cid);
  return item;
}
const pJ1 = await getPart('C492401'); // 1x2 2.54mm header
const pU1 = await getPart('C82942');  // ME6211C33M5G-N 3.3V LDO (SOT-23-5)
const pC = await getPart('C1525');    // 0402 100nF MLCC
const pR = await getPart('C25744');   // 0402 10k resistor

async function addPart(dev, des, x, y, rot = 0) {
  const r = await eda.sch_SourcePrimitiveComponent.add({
    ...ident,
    libraryUuid: dev.libraryUuid,
    name: dev.name,
    designator: des,
    x, y, rotation: rot,
  });
  if (!r || !r.ok) throw new Error('addPart failed ' + des + ': ' + JSON.stringify(r));
  return r.value;
}

const added = {
  J1: await addPart(pJ1, 'J1', 200, 400, 0),
  C1: await addPart(pC, 'C1', 420, 400, 90),
  U1: await addPart(pU1, 'U1', 650, 400, 0),
  C2: await addPart(pC, 'C2', 900, 400, 90),
  R1: await addPart(pR, 'R1', 1100, 460, 90),
  R2: await addPart(pR, 'R2', 1100, 320, 90),
};

// Use SCH_SourcePin.getGeometry() to read EXACT live pin positions (zero guessing!)
const pinGeoms = {};
for (const [des, val] of Object.entries(added)) {
  const pid = val.primitiveId || val.id;
  const g = await eda.sch_SourcePin.getGeometry({ ...ident, primitiveId: pid });
  if (!g || !g.ok) throw new Error('getGeometry failed ' + des + ': ' + JSON.stringify(g));
  pinGeoms[des] = { pid, pins: Array.isArray(g.value) ? g.value : (g.value.pins || []) };
}

// Helper to draw a short lead wire out from a pin along its side direction and attach a net label!
async function stubAndLabel(pin, netName) {
  const x = pin.x;
  const y = pin.y;
  const side = String(pin.side || 'right').toLowerCase();
  let dx = 0, dy = 0;
  if (side === 'left') dx = -30;
  else if (side === 'right') dx = 30;
  else if (side === 'top') dy = 30;
  else if (side === 'bottom') dy = -30;
  else dx = 30;
  const ex = x + dx;
  const ey = y + dy;
  const wr = await eda.sch_SourcePrimitiveWire.add({ ...ident, line: [[x, y], [ex, ey]], net: netName });
  if (!wr || !wr.ok) throw new Error('wire failed ' + netName + ': ' + JSON.stringify(wr));
  const lr = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...ident, net: netName, x: ex, y: ey });
  if (!lr || !lr.ok) throw new Error('label failed ' + netName + ': ' + JSON.stringify(lr));
}

// Wire J1 (pin1=VCC_5V, pin2=GND)
const j1Pins = pinGeoms.J1.pins || pinGeoms.J1;
await stubAndLabel(j1Pins[0], 'VCC_5V');
await stubAndLabel(j1Pins[1], 'GND');

// Wire C1 (pin1=VCC_5V, pin2=GND)
const c1Pins = pinGeoms.C1.pins || pinGeoms.C1;
await stubAndLabel(c1Pins[0], 'VCC_5V');
await stubAndLabel(c1Pins[1], 'GND');

// Wire U1 (ME6211: map dynamically by pin name/number: VIN/IN/1->VCC_5V, VSS/GND/2->GND, CE/EN/3->VCC_5V, VOUT/OUT/5->V_3V3, NC/4->noConnect)
const u1Pins = pinGeoms.U1.pins;
const u1Pid = pinGeoms.U1.pid;
const u1MapLog = [];
for (const p of u1Pins) {
  const nm = String(p.pinName || p.name || '').toUpperCase();
  const num = String(p.pinNumber || p.number || '');
  if (nm.includes('NC') || num === '4') {
    const ncRes = await eda.sch_SourcePin.setNoConnect({ ...ident, primitiveId: u1Pid, pinId: p.pinId || p.primitiveId || p.id, noConnect: true });
    u1MapLog.push([num, nm, 'NC', ncRes?.ok]);
  } else if (nm.includes('OUT') || nm.includes('VO') || num === '5') {
    await stubAndLabel(p, 'V_3V3');
    u1MapLog.push([num, nm, 'V_3V3']);
  } else if (nm.includes('GND') || nm.includes('VSS') || num === '2') {
    await stubAndLabel(p, 'GND');
    u1MapLog.push([num, nm, 'GND']);
  } else {
    await stubAndLabel(p, 'VCC_5V');
    u1MapLog.push([num, nm, 'VCC_5V']);
  }
}

// Wire C2 (pin1=V_3V3, pin2=GND)
const c2Pins = pinGeoms.C2.pins || pinGeoms.C2;
await stubAndLabel(c2Pins[0], 'V_3V3');
await stubAndLabel(c2Pins[1], 'GND');

// Wire R1 (pin1=V_3V3, pin2=V_FB) & R2 (pin1=V_FB, pin2=GND)
const r1Pins = pinGeoms.R1.pins || pinGeoms.R1;
await stubAndLabel(r1Pins[0], 'V_3V3');
await stubAndLabel(r1Pins[1], 'V_FB');
const r2Pins = pinGeoms.R2.pins || pinGeoms.R2;
await stubAndLabel(r2Pins[0], 'V_FB');
await stubAndLabel(r2Pins[1], 'GND');

// Wait for disk flush AND open schematic tab -> waitForAllDocsConsistent -> DRC & Netlist!
const persistSch = await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 30000 });
const tabSch = await eda.dmt_EditorControl.openDocument(page.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabSch, 30000);
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 });
await sleep(1000);
const schSaved = await eda.sch_Document.save();
const schDrc = await eda.sch_Drc.check(false, false, true);
const schNet = await eda.sch_Netlist.getNetlist();

return {
  ident,
  lcscParts: { J1: pJ1.name, U1: pU1.name, C1_C2: pC.name, R1_R2: pR.name },
  u1MapLog,
  persistSch,
  consistent,
  schSaved,
  schDrc,
  schNetlistLen: typeof schNet === 'string' ? schNet.length : 0,
  schNetlistPreview: typeof schNet === 'string' ? schNet.slice(0, 600) : schNet,
};
"""
        f_sch = work / "build_sch.js"
        f_sch.write_text(js_sch, encoding="utf-8", newline="\n")
        r_sch = rec.run("build_schematic_source_api", ["invoke", "--session", str(sid_main), "--code-file", f_sch.as_posix(), "--timeout", "120000"], timeout=150)
        report["t02b_schematic"] = r_sch["json"]

        # 4. T02C/D/E: Create PCB + Board -> importChanges -> 20x10mm outline -> place/rotate -> route + regular TH vias
        #             -> intentional DRC check (unrouted) -> route final segment -> DRC 0 -> export Gerber/BOM/CPL/Netlist/STEP/IPC-D-356A!
        js_pcb = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const projectId = proj.uuid;
const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
let pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
if (!pcbs || pcbs.length === 0) {
  await eda.dmt_Pcb.createPcb('BenchBoard');
  await eda.dmt_Project.waitForReady(projectId, 30000);
  await sleep(800);
  pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
}
let boards = await eda.dmt_Board.getAllBoardsInfo();
if (!boards || boards.length === 0) {
  await eda.dmt_Board.createBoard(schs[0].uuid, pcbs[0].uuid);
  await eda.dmt_Project.waitForReady(projectId, 30000);
  await sleep(800);
}
const pcbUuid = pcbs[0].uuid;
const tabPcb = await eda.dmt_EditorControl.openDocument(pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabPcb, 30000);
await sleep(1000);

// Set 2 copper layers & import changes from schematic (force=true for non-interactive CLI!)
await eda.pcb_Layer.setTheNumberOfCopperLayers(2);
const impOk = await eda.pcb_Document.importChanges(schs[0].uuid, true);
await sleep(1500);

// Draw 20.0 x 10.0 mm board outline on BOARD_OUTLINE (Layer 11) via PCB_PrimitivePolyline (required by API!)
const MM = 1 / 0.0254; // 39.3700787 mil per mm
const W = 20.0 * MM;
const H = 10.0 * MM;
const outlinePoly = eda.pcb_MathPolygon.createPolygon([0, 0, 'L', W, 0, W, H, 0, H, 0, 0]);
await eda.pcb_PrimitivePolyline.create('', 11, outlinePoly, 4, false);

// Place all 6 components cleanly inside 20 x 10 mm (with explicit rotations!)
// Step 1: initial placement so we can inspect exact pin/pad Y polarity of U1, C1, C2, R1, R2, J1!
const comps = await eda.pcb_PrimitiveComponent.getAll();
const placements = {
  J1: { x: 3.0 * MM, y: 5.0 * MM, rotation: 0 },
  C1: { x: 6.2 * MM, y: 5.0 * MM, rotation: 90 },
  U1: { x: 10.5 * MM, y: 5.0 * MM, rotation: 0 },
  C2: { x: 14.2 * MM, y: 5.0 * MM, rotation: 90 },
  R1: { x: 17.4 * MM, y: 6.8 * MM, rotation: 90 },
  R2: { x: 17.4 * MM, y: 3.2 * MM, rotation: 90 },
};
const placedLog = [];
for (const c of (comps || [])) {
  const des = c.getState_Designator();
  const pid = c.getState_PrimitiveId();
  const pl = placements[des];
  if (pl) {
    await eda.pcb_PrimitiveComponent.modify(pid, { x: pl.x, y: pl.y, rotation: pl.rotation });
    placedLog.push({ des, pid, ...pl });
  }
}
await sleep(600);

// Inspect live pad coordinates and orient 2-pin passives (C1, C2, R1, R2) cleanly so their pins face their target buses without crossing!
async function readPadsByCompAndNet() {
  const compsNow = await eda.pcb_PrimitiveComponent.getAll();
  const byComp = {};
  const byNet = {};
  for (const c of (compsNow || [])) {
    const des = c.getState_Designator();
    const pid = c.getState_PrimitiveId();
    byComp[des] = { pid, pads: [] };
    const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(pid);
    for (const p of (pins || [])) {
      const net = p.getState_Net ? p.getState_Net() : '';
      const px = p.getState_X ? p.getState_X() : null;
      const py = p.getState_Y ? p.getState_Y() : null;
      const pnum = p.getState_PadNumber ? p.getState_PadNumber() : '';
      if (typeof px === 'number' && typeof py === 'number') {
        const rec = { des, pnum, net, x: px, y: py };
        byComp[des].pads.push(rec);
        if (net) {
          if (!byNet[net]) byNet[net] = [];
          byNet[net].push(rec);
        }
      }
    }
  }
  return { compsNow, byComp, byNet };
}

let snap = await readPadsByCompAndNet();
// Determine which Y-side of U1 carries VCC_5V vs V_3V3!
const u1V5 = snap.byComp.U1.pads.filter(p => p.net === 'VCC_5V');
const u1V3 = snap.byComp.U1.pads.filter(p => p.net === 'V_3V3');
const v5IsLower = (u1V5.reduce((s, p) => s + p.y, 0) / Math.max(1, u1V5.length)) < (u1V3[0]?.y ?? (5 * MM));
// Put VCC_5V bus on the SAME Y-side as U1's VCC_5V pins, and V_3V3 bus on the SAME Y-side as U1's V_3V3 pin!
const v5BusYmm = v5IsLower ? 1.5 : 8.5;
const v3BusYmm = v5IsLower ? 8.5 : 1.5;

// Orient C1 so VCC_5V pad faces v5BusYmm; orient C2 so V_3V3 pad faces v3BusYmm;
// orient R1 (at y=6.8mm if v3BusYmm>5 else y=3.2mm) & R2 so R1.V_3V3 faces v3BusYmm, R1.V_FB faces R2.V_FB directly, and R2.GND faces the outer edge!
const r1Ymm = v3BusYmm > 5 ? 6.8 : 3.2;
const r2Ymm = v3BusYmm > 5 ? 3.2 : 6.8;
await eda.pcb_PrimitiveComponent.modify(snap.byComp.R1.pid, { x: 17.4 * MM, y: r1Ymm * MM, rotation: 90 });
await eda.pcb_PrimitiveComponent.modify(snap.byComp.R2.pid, { x: 17.4 * MM, y: r2Ymm * MM, rotation: 90 });
await sleep(400);
snap = await readPadsByCompAndNet();

async function ensureFacing(des, targetNet, wantHigherY) {
  const pads = snap.byComp[des].pads;
  const tp = pads.find(p => p.net === targetNet);
  const op = pads.find(p => p.net !== targetNet);
  if (!tp || !op) return;
  const isHigher = tp.y > op.y;
  if (isHigher !== wantHigherY) {
    const curX = (tp.x + op.x) / 2;
    const curY = (tp.y + op.y) / 2;
    await eda.pcb_PrimitiveComponent.modify(snap.byComp[des].pid, { x: curX, y: curY, rotation: 270 });
  }
}
await ensureFacing('C1', 'VCC_5V', !v5IsLower);
await ensureFacing('C2', 'V_3V3', v5IsLower);
await ensureFacing('R1', 'V_3V3', v5IsLower);
await ensureFacing('R2', 'V_FB', v5IsLower);
// Also orient J1 if vertical so VCC_5V pad faces v5BusYmm cleanly (no vertical trace passing through GND pad!)
{
  const jp = snap.byComp.J1?.pads || [];
  const jv5 = jp.find(p => p.net === 'VCC_5V');
  const jg = jp.find(p => p.net === 'GND');
  if (jv5 && jg && Math.abs(jv5.y - jg.y) > 10) {
    const isHigher = jv5.y > jg.y;
    if (isHigher !== !v5IsLower) {
      await eda.pcb_PrimitiveComponent.modify(snap.byComp.J1.pid, { x: 3.0 * MM, y: 5.0 * MM, rotation: 180 });
    }
  }
}
await sleep(600);

snap = await readPadsByCompAndNet();
const compsAfter = snap.compsNow;
const padsByNet = snap.byNet;

// Clean non-crossing orthogonal routing:
// - VCC_5V on Top (Layer 1) along v5BusYmm (zero crossings with U1/C1/J1!)
// - V_3V3 on Top (Layer 1) along v3BusYmm (zero crossings with U1/C2/R1!)
// - GND routed on Bottom (Layer 2) via regular TH vias (drill 0.25mm, OD 0.55mm — NO POFV!) placed cleanly offset from every SMD GND pad!
// - First leave V_FB unrouted AND add a deliberate short-clearance probe segment to verify DRC catches BOTH violations, then fix both to achieve DRC = 0!
async function routeNetBusTop(netName, busYmm, widthMm) {
  const pts = (padsByNet[netName] || []).slice().sort((a, b) => a.x - b.x);
  if (pts.length < 2) return 0;
  const by = busYmm * MM;
  const w = widthMm * MM;
  let segs = 0;
  for (const p of pts) {
    if (Math.abs(p.y - by) > 0.5) {
      await eda.pcb_PrimitiveLine.create(netName, 1, p.x, p.y, p.x, by, w);
      segs++;
    }
  }
  await eda.pcb_PrimitiveLine.create(netName, 1, pts[0].x, by, pts[pts.length - 1].x, by, w);
  segs++;
  return segs;
}

async function routeGndBottomWithRegularVias() {
  const pts = (padsByNet['GND'] || []).slice().sort((a, b) => a.x - b.x);
  if (pts.length < 2) return { segs: 0, vias: 0 };
  const botBusY = 5.0 * MM; // Bottom Layer 2 center trunk (completely clear of Top Layer 1!)
  const w = 0.25 * MM;
  const holeMil = 0.305 * MM; // regular TH via drill 0.305mm (12 mil, passes JLCEDA default viaSize rule)
  const odMil = 0.61 * MM;    // regular TH via OD 0.61mm (24 mil, annular ring 0.1525mm)
  let segs = 0, vias = 0;
  const botPts = [];
  for (const p of pts) {
    if (p.des === 'J1') {
      // J1 is through-hole — connect directly on Bottom Layer 2!
      await eda.pcb_PrimitiveLine.create('GND', 2, p.x, p.y, p.x, botBusY, w);
      segs++;
      botPts.push({ x: p.x, y: botBusY });
    } else if (p.des === 'U1') {
      // U1 pin 2 (GND) sits between pin 1 & pin 3 (VCC_5V). Fan out slightly INWARD toward U1 body center (y = 5.0mm) on Layer 1, drop regular TH via at y = 5.0mm (right at U1 body center, > 0.7mm clear of all pads)!
      const vx = p.x;
      const vy = 5.0 * MM;
      await eda.pcb_PrimitiveLine.create('GND', 1, p.x, p.y, vx, vy, 0.20 * MM);
      await eda.pcb_PrimitiveVia.create('GND', vx, vy, holeMil, odMil);
      segs++; vias++;
      botPts.push({ x: vx, y: botBusY });
    } else {
      // C1, C2, R2 GND pads: fan out 1.1mm outward away from center (or horizontally +1.1mm for R2) to a regular TH via, then connect on Bottom Layer 2!
      let vx = p.x, vy = p.y;
      if (p.des === 'R2') {
        vx = p.x + 1.1 * MM;
      } else {
        vy = p.y + (p.y > 5.0 * MM ? 1.1 * MM : -1.1 * MM);
      }
      await eda.pcb_PrimitiveLine.create('GND', 1, p.x, p.y, vx, vy, w);
      await eda.pcb_PrimitiveVia.create('GND', vx, vy, holeMil, odMil);
      await eda.pcb_PrimitiveLine.create('GND', 2, vx, vy, vx, botBusY, w);
      segs += 2; vias++;
      botPts.push({ x: vx, y: botBusY });
    }
  }
  botPts.sort((a, b) => a.x - b.x);
  await eda.pcb_PrimitiveLine.create('GND', 2, botPts[0].x, botBusY, botPts[botPts.length - 1].x, botBusY, w);
  segs++;
  return { segs, vias };
}

const s5 = await routeNetBusTop('VCC_5V', v5BusYmm, 0.25);
const s3 = await routeNetBusTop('V_3V3', v3BusYmm, 0.25);
const sg = await routeGndBottomWithRegularVias();
// Deliberate DRC probe: leave V_FB unrouted AND inject a deliberate spacing-violating copper stub near VCC_5V bus
const dummyBad = await eda.pcb_PrimitiveLine.create('V_3V3', 1, 7.0 * MM, (v5BusYmm + 0.05) * MM, 8.5 * MM, (v5BusYmm + 0.05) * MM, 0.25 * MM);
await sleep(800);

// Deliberate DRC probe BEFORE fix -> must catch BOTH Safe Spacing (dummyBad) AND No Connection (V_FB)!
const drcBeforeFix = await eda.pcb_Drc.checkDetailed({ strict: true });
const ratlinesBefore = await eda.pcb_Document.getRatlines();

// Fix 1: delete deliberate bad trace; Fix 2: route V_FB straight between R1.pin2 and R2.pin1!
if (dummyBad && dummyBad.getState_PrimitiveId) {
  await eda.pcb_PrimitiveLine.delete(dummyBad.getState_PrimitiveId());
}
const vfbPts = (padsByNet['V_FB'] || []).slice().sort((a, b) => a.y - b.y);
let sfb = 0;
if (vfbPts.length >= 2) {
  const w = 0.20 * MM;
  if (Math.abs(vfbPts[0].x - vfbPts[1].x) < 1.0) {
    await eda.pcb_PrimitiveLine.create('V_FB', 1, vfbPts[0].x, vfbPts[0].y, vfbPts[1].x, vfbPts[1].y, w);
    sfb = 1;
  } else {
    const rx = Math.max(...vfbPts.map(p => p.x)) + 0.8 * MM;
    for (const p of vfbPts) {
      await eda.pcb_PrimitiveLine.create('V_FB', 1, p.x, p.y, rx, p.y, w);
      sfb++;
    }
    await eda.pcb_PrimitiveLine.create('V_FB', 1, rx, vfbPts[0].y, rx, vfbPts[vfbPts.length - 1].y, w);
    sfb++;
  }
}
await sleep(1000);
const drcAfterFix = await eda.pcb_Drc.checkDetailed({ strict: true });
const ratlinesAfter = await eda.pcb_Document.getRatlines();
const pcbSaved = await eda.pcb_Document.save();
const waitPersist = await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 30000 });

// Export manufacturing artifacts as base64 so Python saves & verifies real files on disk!
async function blobToB64(f) {
  if (!f) return null;
  const b64 = await new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
    reader.readAsDataURL(f);
  });
  return { name: f.name, size: f.size, type: f.type, b64 };
}
const exportsObj = {};
try { exportsObj.gerber = await blobToB64(await eda.pcb_ManufactureData.getGerberFile('bench_b_gerber')); } catch (e) { exportsObj.gerberErr = String(e); }
try { exportsObj.bom = await blobToB64(await eda.pcb_ManufactureData.getBomFile('bench_b_bom')); } catch (e) { exportsObj.bomErr = String(e); }
try { exportsObj.cpl = await blobToB64(await eda.pcb_ManufactureData.getPickAndPlaceFile('bench_b_cpl')); } catch (e) { exportsObj.cplErr = String(e); }
try { exportsObj.netlist = await blobToB64(await eda.pcb_ManufactureData.getNetlistFile('bench_b_net')); } catch (e) { exportsObj.netlistErr = String(e); }
try { exportsObj.step = await blobToB64(await eda.pcb_ManufactureData.get3DFile('bench_b_3d', 'step')); } catch (e) { exportsObj.stepErr = String(e); }
try { exportsObj.ipc356 = await blobToB64(await eda.pcb_ManufactureData.getIpcD356AFile('bench_b_ipc356')); } catch (e) { exportsObj.ipc356Err = String(e); }

const finalLines = await eda.pcb_PrimitiveLine.getAll();
const finalVias = await eda.pcb_PrimitiveVia.getAll();

return {
  impOk,
  placedCount: placedLog.length,
  padsByNetSummary: Object.fromEntries(Object.entries(padsByNet).map(([k, v]) => [k, v.length])),
  routedSegs: { VCC_5V: s5, V_3V3: s3, V_FB: sfb, GND: sg },
  drcBeforeFix: { state: drcBeforeFix?.state, totalCount: drcBeforeFix?.totalCount, failedItems: drcBeforeFix?.failedItems, sampleTypes: (drcBeforeFix?.violations || []).slice(0, 6).map(v => v.errorType) },
  ratlinesBeforeCount: Array.isArray(ratlinesBefore) ? ratlinesBefore.length : ratlinesBefore,
  drcAfterFix: { state: drcAfterFix?.state, totalCount: drcAfterFix?.totalCount, failedItems: drcAfterFix?.failedItems, violations: (drcAfterFix?.violations || []).slice(0, 10) },
  ratlinesAfterCount: Array.isArray(ratlinesAfter) ? ratlinesAfter.length : ratlinesAfter,
  finalCounts: { comps: (compsAfter || []).length, linesTotal: (finalLines || []).length, vias: (finalVias || []).length },
  pcbSaved,
  waitPersist,
  exportsObj,
};
"""
        f_pcb = work / "build_pcb.js"
        f_pcb.write_text(js_pcb, encoding="utf-8", newline="\n")
        r_pcb = rec.run("build_pcb_route_drc_export", ["invoke", "--session", str(sid_main), "--code-file", f_pcb.as_posix(), "--timeout", "180000"], timeout=210)
        pcb_val = (r_pcb["json"].get("value") or {}) if isinstance(r_pcb["json"], dict) else {}
        exp_map = pcb_val.pop("exportsObj", {}) if isinstance(pcb_val, dict) else {}
        saved_artifacts = {}
        ext_map = {"gerber": ".zip", "bom": ".xlsx", "cpl": ".xlsx", "netlist": ".enet", "step": ".step", "ipc356": ".ipc"}
        for k, meta in (exp_map or {}).items():
            if isinstance(meta, dict) and meta.get("b64"):
                raw = base64.b64decode(meta["b64"])
                ext = ext_map.get(k, ".bin")
                ap = OUT_DIR / f"halo_ab_bench_v1_lceda_{k}{ext}"
                ap.write_bytes(raw)
                saved_artifacts[k] = {"file": ap.name, "path": str(ap), "bytes": len(raw), "sha256": sha256_bytes(raw)}
            else:
                saved_artifacts[k] = meta
        pcb_val["saved_artifacts"] = saved_artifacts
        report["t02c_to_e_pcb_drc_exports"] = r_pcb["json"]

        # 5. T02F: Close --destroy -> hash & format validate disk files -> reopen in fresh headless session -> verify readback!
        rec.run("close_main_before_reopen", ["session", "close", "--session", str(sid_main), "--destroy", "true"])
        sid_main = None

        # Copy the created local .eprj3 project to OUT_DIR/minimal_eprj3_project for deliverable evidence!
        proj_copy = OUT_DIR / "minimal_eprj3_project"
        shutil.copytree(proj_a_dir, proj_copy)
        disk_hashes_before = {}
        fval_results = {}
        for p in sorted(proj_a_dir.rglob("*")):
            if p.is_file() and p.suffix in (".eprj3", ".esch2", ".epcb2"):
                rel = p.relative_to(proj_a_dir).as_posix()
                disk_hashes_before[rel] = {"bytes": p.stat().st_size, "sha256": sha256_bytes(p.read_bytes())}
                if p.suffix in (".esch2", ".epcb2"):
                    vr = rec.run(f"format_validate_{p.name}", ["format", "validate", "--file", p.as_posix(), "--max-problems", "10"])
                    vv = (vr["json"].get("value") or {}) if isinstance(vr["json"], dict) else {}
                    fval_results[rel] = {"ok": vv.get("ok"), "summary": vv.get("summary")}

        sr = rec.run("reopen_main_fresh", ["open", "--path", eprj_main.as_posix(), "--headless", "true"])
        sid_main = (sr["json"].get("value") or {}).get("sessionId")
        js_re = """
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
let targetPcbUuid = null;
for (let i = 0; i < 20; i++) {
  const rs = await eda.dmt_Project.getReadyState();
  const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
  const bs = await eda.dmt_Board.getAllBoardsInfo();
  if (rs === 'ready' && pcbs && pcbs.length > 0 && pcbs[0]?.uuid) {
    targetPcbUuid = pcbs[0].uuid;
    break;
  }
  if (rs === 'ready' && bs && bs.length > 0 && bs[0]?.pcb) {
    targetPcbUuid = typeof bs[0].pcb === 'string' ? bs[0].pcb : bs[0].pcb.uuid;
    if (targetPcbUuid) break;
  }
  await sleep(800);
}
if (!targetPcbUuid) throw new Error('Reopen: no PCB found after wait');
const tab = await eda.dmt_EditorControl.openDocument(targetPcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 30000);
await sleep(800);
const comps = await eda.pcb_PrimitiveComponent.getAll();
const lines = await eda.pcb_PrimitiveLine.getAll();
const vias = await eda.pcb_PrimitiveVia.getAll();
const drc = await eda.pcb_Drc.checkDetailed({ strict: true });
const ratlines = await eda.pcb_Document.getRatlines();
return {
  targetPcbUuid,
  compsCount: (comps || []).length,
  designators: (comps || []).map(c => c.getState_Designator()).sort(),
  linesCount: (lines || []).length,
  viasCount: (vias || []).length,
  drcTotal: drc?.totalCount,
  ratlinesTotal: ratlines?.total ?? (Array.isArray(ratlines) ? ratlines.length : null),
};
"""
        f_re = work / "reopen_verify.js"
        f_re.write_text(js_re, encoding="utf-8", newline="\n")
        re_res = rec.run("reopen_readback_verify", ["invoke", "--session", str(sid_main), "--code-file", f_re.as_posix(), "--timeout", "90000"])
        rec.run("close_main_final", ["session", "close", "--session", str(sid_main), "--destroy", "true"])
        sid_main = None

        report["t02f_persistence_and_reopen"] = {
            "disk_files_after_save": disk_hashes_before,
            "format_validate": fval_results,
            "reopen_readback": re_res["json"],
        }
    finally:
        for s_rem in (sid_seed, sid_main, sid_iso):
            if s_rem:
                rec.run("cleanup_close", ["session", "close", "--session", str(s_rem), "--destroy", "true"])
        for d in (work, proj_a_dir, proj_iso_dir):
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)

    report["total_elapsed_s"] = round(time.time() - t_total_0, 3)
    report["cli_invocation_count"] = len(rec.calls)
    report["cli_calls"] = rec.calls
    report["sessions_after"] = rec.run("sessions_after", ["session", "list"])["json"]

    (OUT_DIR / "platform_b_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    pv = ((report.get("t02c_to_e_pcb_drc_exports") or {}).get("value") or {})
    print(json.dumps({
        "total_elapsed_s": report["total_elapsed_s"],
        "cli_calls": report["cli_invocation_count"],
        "session_iso": report.get("t02a_session_isolation"),
        "sch_ok": (report.get("t02b_schematic") or {}).get("ok"),
        "sch_drc": ((report.get("t02b_schematic") or {}).get("value") or {}).get("schDrc"),
        "pcb_ok": (report.get("t02c_to_e_pcb_drc_exports") or {}).get("ok"),
        "drc_before_fix": pv.get("drcBeforeFix"),
        "drc_after_fix": pv.get("drcAfterFix"),
        "final_counts": pv.get("finalCounts"),
        "artifacts": pv.get("saved_artifacts"),
        "reopen": ((report.get("t02f_persistence_and_reopen") or {}).get("reopen_readback") or {}).get("value"),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
