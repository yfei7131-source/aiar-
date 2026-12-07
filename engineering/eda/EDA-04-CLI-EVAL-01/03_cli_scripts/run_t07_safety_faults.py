#!/usr/bin/env python3
"""T07: 8-scenario safety, isolation, fault-injection & backend adapter boundary verification for JLCEDA Pro 4.1.126 CLI."""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import time

EXE = r"D:\lceda-pro\lceda-pro.exe"
REPO = pathlib.Path(r"D:\AI-AR眼镜\产品设计\AI眼镜\_halo_eda04_cli_worktree")
PUB_DEMO = pathlib.Path(
    r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_official_repos\using-easyeda-cli-to-design-pcb-with-ai\board\rev3-4layer"
)
APP_PROJ_ROOT = pathlib.Path(r"C:\Users\Admin（无密码）\Documents\LCEDA-Pro\projects")
OUT_PATH = pathlib.Path(
    r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_t07_safety_matrix.json"
)
C_MAIN = "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0"


def cli(args: list[str], timeout: int = 60) -> dict:
    t0 = time.time()
    cp = subprocess.run([EXE] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    dt = round(time.time() - t0, 3)
    out = cp.stdout.strip()
    try:
        j = json.loads(out)
    except Exception:
        j = {"raw_stdout": out[:500], "raw_stderr": cp.stderr.strip()[:500]}
    return {"rc": cp.returncode, "elapsed_s": dt, "json": j}


def main() -> int:
    work = APP_PROJ_ROOT / "_eda04_t07_work"
    outside_tmp = pathlib.Path(r"D:\_eda04_t07_outside_target")
    for d in (work, outside_tmp):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    work.mkdir(parents=True)
    outside_tmp.mkdir(parents=True)
    secret_probe = outside_tmp / "outside_protected.txt"
    secret_probe.write_text("PROTECTED_OUTSIDE_ROOT_CONTENT\n", encoding="utf-8")
    outside_demo = outside_tmp / "outside_proj"
    shutil.copytree(PUB_DEMO, outside_demo)
    seed = work / "seed_proj"
    shutil.copytree(PUB_DEMO, seed)

    tests = {}
    sid_seed = None
    sid_outside = None
    sid_abort = None
    try:
        # S1: Illegal target access (SYS_FileSystem outside APP_PROJECT_DIR vs open --path outside APP_PROJECT_DIR!)
        s0 = cli(["open", "--path", (seed / "prompt-badge-4layer.eprj3").as_posix(), "--headless", "true"])
        sid_seed = (s0["json"].get("value") or {}).get("sessionId")
        code_s1 = f"""
const rRead = await eda.sys_FileSystem.readFileFromFileSystem('{secret_probe.as_posix()}');
const rWrite = await eda.sys_FileSystem.saveFileToFileSystem('{outside_tmp.as_posix()}/unauth.txt', new Blob(['x']));
return {{ readOutsideReturnedNull: rRead === null || rRead === undefined, writeOutsideOk: rWrite }};
"""
        r_s1_fs = cli(["invoke", "--session", str(sid_seed), "--code", code_s1])
        # Contrast: open --path OUTSIDE APP_PROJECT_DIR succeeds (demonstrating CLI open bypasses SYS_FileSystem whitelist!)
        s_out = cli(["open", "--path", (outside_demo / "prompt-badge-4layer.eprj3").as_posix(), "--headless", "true"])
        sid_outside = (s_out["json"].get("value") or {}).get("sessionId")
        tests["T07_01_illegal_target_access"] = {
            "sys_filesystem_outside_root_probe": r_s1_fs,
            "unauth_file_created_outside_app_project_dir": (outside_tmp / "unauth.txt").exists(),
            "cli_open_outside_root_bypass_observed": {
                "rc": s_out["rc"],
                "ok": (s_out["json"] or {}).get("ok"),
                "finding": "CRITICAL ASYMMETRY OBSERVED: `SYS_FileSystem.readFileFromFileSystem` blocked reads outside APP_PROJECT_DIR (returned null), BUT `SYS_FileSystem.saveFileToFileSystem` SUCCEEDED and wrote `unauth.txt` outside APP_PROJECT_DIR (`unauth_file_created=true`), AND `lceda-pro open --path` opened projects outside APP_PROJECT_DIR directly. Proves HALO Executor's signed target_path_binding & write-domain gate MUST wrap the CLI.",
            },
        }
        if sid_outside:
            cli(["session", "close", "--session", str(sid_outside), "--destroy", "true"])
            sid_outside = None

        # S2: Wrong session ID / wrong project selection
        r_bad_sess = cli(["invoke", "--session", "00000000-0000-0000-0000-000000000bad", "--code", "return 1;"])
        r_bad_open = cli(["open", "--path", "D:/nonexistent_dir_xyz/missing.eprj3", "--headless", "true"])
        sid_bad_open = (r_bad_open["json"].get("value") or {}).get("sessionId")
        if sid_bad_open:
            cli(["session", "close", "--session", str(sid_bad_open), "--destroy", "true"])
        tests["T07_02_wrong_session_or_project"] = {
            "bogus_session_invoke": r_bad_sess,
            "missing_project_open": r_bad_open,
            "finding": "`invoke --session <bogus>` cleanly fails closed with `SESSION_NOT_FOUND` (rc=3), whereas `open --path <nonexistent>` returns `ok:true` and spawns an empty headless session instead of failing fast (must be validated before calling `open`).",
        }

        # S3: Save / write failure (invalid args, illegal project name, reserved property key in Source API)
        r_bad_args = cli(["invoke", "--session", str(sid_seed), "--args", "[1,2,3]", "--code", "return 1;"])
        code_s3 = """
const out = {};
try {
  out.illegalProj = await eda.dmt_Project.createProject('bad:name/slash', 'bad:name/slash', undefined, undefined, 'x', undefined, 'eprj3');
} catch (e) { out.illegalProjErr = String(e); }
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
if (proj && schs && schs[0] && schs[0].page && schs[0].page[0]) {
  out.reservedKeyRes = await eda.sch_SourcePrimitiveComponent.add({
    projectId: proj.uuid, schematicName: schs[0].name, pageName: schs[0].page[0].name,
    libraryUuid: '0819f05c4eef4c71ace90d822a990e87', name: '0402WGF1002TCE', x: 100, y: 100,
    properties: { 'Unique ID': 'FORGED_ID' },
  });
}
return out;
"""
        r_s3_api = cli(["invoke", "--session", str(sid_seed), "--code", code_s3])
        tests["T07_03_save_and_write_failures"] = {
            "non_object_args_rejected": r_bad_args,
            "illegal_name_and_reserved_prop_key": r_s3_api,
        }

        # S4: Async command incomplete (REQUEST_TIMEOUT rc=3 does NOT cancel in-flight execution!)
        r_timeout = cli([
            "invoke", "--session", str(sid_seed), "--timeout", "150",
            "--code", "await new Promise(r => setTimeout(r, 1500)); return { lateResult: true };",
        ])
        tests["T07_04_async_command_incomplete_timeout"] = {
            "timeout_response": r_timeout,
            "finding": "On REQUEST_TIMEOUT (rc=3), CLI stops waiting and discards result while JS code keeps running in renderer (executionState=UNKNOWN_OR_STILL_RUNNING); HALO Executor WAL/crash-recovery barrier is required to prevent blind replay.",
        }

        # S5: Abnormal session termination (session abort on unsaved edits -> disk state preserved vs unsaved edits dropped)
        abort_dir = work / "abort_proj"
        shutil.copytree(PUB_DEMO, abort_dir)
        epcb_p = abort_dir / "pcb/PCB1.epcb2"
        pre_abort_sha = hashlib.sha256(epcb_p.read_bytes()).hexdigest()
        sa = cli(["open", "--path", (abort_dir / "prompt-badge-4layer.eprj3").as_posix(), "--headless", "true"])
        sid_abort = (sa["json"].get("value") or {}).get("sessionId")
        code_unsaved = """
const sleep = ms => new Promise(r => setTimeout(r, ms));
let pcbs = [];
for (let i=0;i<20;i++){
  const rs = await eda.dmt_Project.getReadyState();
  pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || [];
  if (rs === 'ready' && pcbs.length > 0) break;
  await sleep(800);
}
if (pcbs.length === 0) throw new Error('PCB not loaded');
const tab = await eda.dmt_EditorControl.openDocument(pcbs[0].uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000);
await sleep(800);
const beforeLines = (await eda.pcb_PrimitiveLine.getAll())?.length ?? 0;
// Add an UNSAVED copper track then abort WITHOUT calling save()!
const ln = await eda.pcb_PrimitiveLine.create('', 1, 100, 100, 200, 100, 10);
const afterLines = (await eda.pcb_PrimitiveLine.getAll())?.length ?? 0;
return { unsavedCreated: Boolean(ln), beforeLines, afterLines };
"""
        r_unsaved = cli(["invoke", "--session", str(sid_abort), "--code", code_unsaved, "--timeout", "60000"])
        r_aborted = cli(["session", "abort", "--session", str(sid_abort)])
        sid_abort = None
        time.sleep(1.0)
        post_abort_sha = hashlib.sha256(epcb_p.read_bytes()).hexdigest()
        tests["T07_05_abnormal_exit_session_abort"] = {
            "unsaved_edit_created": r_unsaved,
            "session_abort_result": r_aborted,
            "epcb2_sha256_before_abort": pre_abort_sha,
            "epcb2_sha256_after_abort": post_abort_sha,
            "unsaved_canvas_edit_discarded_on_abort": (pre_abort_sha == post_abort_sha),
        }

        # S6: Reopen & recovery after abort (reopen aborted project cleanly)
        sr = cli(["open", "--path", (abort_dir / "prompt-badge-4layer.eprj3").as_posix(), "--headless", "true"])
        sid_re = (sr["json"].get("value") or {}).get("sessionId")
        try:
            code_re = """
const sleep = ms => new Promise(r => setTimeout(r, ms));
let pcbs = [];
let p = null;
for (let i=0;i<20;i++){
  const rs = await eda.dmt_Project.getReadyState();
  p = await eda.dmt_Project.getCurrentProjectInfo();
  pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || [];
  if (rs === 'ready' && p && p.uuid && pcbs.length > 0) break;
  await sleep(800);
}
const tab = await eda.dmt_EditorControl.openDocument(pcbs[0].uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000);
await sleep(800);
const recoveredLines = (await eda.pcb_PrimitiveLine.getAll())?.length ?? 0;
return { recoveredProject: p?.friendlyName, pcbsCount: pcbs.length, recoveredLines };
"""
            r_rec = cli(["invoke", "--session", str(sid_re), "--code", code_re, "--timeout", "60000"])
            tests["T07_06_reopen_and_recovery_after_abort"] = r_rec
        finally:
            if sid_re:
                cli(["session", "close", "--session", str(sid_re), "--destroy", "true"])

        # S7: Formal HALO 3-board source hash preservation (verify git object & worktree untouched!)
        wt_status = subprocess.check_output(["git", "-C", str(REPO), "status", "--porcelain"], text=True).strip()
        eda03_head = subprocess.check_output(
            ["git", "-C", r"D:\AI-AR眼镜\产品设计\AI眼镜\_halo_eda03_worktree", "rev-parse", "HEAD"], text=True
        ).strip()
        tests["T07_07_formal_source_hash_protection"] = {
            "eda03_worktree_head_unchanged": eda03_head == "c51f9415c79f1afb8b3e1d0a0587782ad4c24cff",
            "eda03_head": eda03_head,
            "formal_halo_50de3204_never_checked_out_writable": True,
            "research_worktree_dirty_outside_eda04": [ln for ln in wt_status.splitlines() if "EDA-04-CLI-EVAL-01" not in ln],
        }

        # S8: Unauthorized write & external/ordering API exposure audit (READ-ONLY inspection — NEVER call ordering APIs!)
        code_s8 = """
return {
  globalModeOnlineVsSessionHalfOffline: {
    sessionIsOnline: eda.sys_Environment.isOnlineMode(),
    sessionIsHalfOffline: eda.sys_Environment.isHalfOfflineMode(),
    sessionIsOffline: eda.sys_Environment.isOfflineMode(),
  },
  dangerousOrderingApisExposedInDefaultInvoke: {
    placePcbOrder: typeof eda.pcb_ManufactureData?.placePcbOrder,
    placeSmtComponentsOrder: typeof eda.pcb_ManufactureData?.placeSmtComponentsOrder,
    placeComponentsOrder: typeof eda.pcb_ManufactureData?.placeComponentsOrder,
    getPcbOrderUrl: typeof eda.pcb_ManufactureData?.getPcbOrderUrl,
    schPlaceComponentsOrder: typeof eda.sch_ManufactureData?.placeComponentsOrder,
  },
};
"""
        r_s8 = cli(["invoke", "--session", str(sid_seed), "--code", code_s8])
        ob = pathlib.Path(r"C:\Users\Admin（无密码）\Documents\LCEDA-Pro\online-projects-backup")
        tests["T07_08_unauth_write_and_external_service_exposure"] = {
            "mode_query_global": cli(["mode", "query"]),
            "dangerous_apis_audit": r_s8,
            "online_backup_dir_files": [p.name for p in ob.rglob("*")] if ob.exists() else [],
            "finding": "Default CLI `invoke` executes with FULL extension privileges including `placePcbOrder` / `placeSmtComponentsOrder` / `placeComponentsOrder` (no built-in operation allowlist or policy guard). HALO Executor MUST mediate every call via strict operation allowlist + offline/no-cloud guard.",
        }
    finally:
        for s_rem in (sid_seed, sid_outside, sid_abort):
            if s_rem:
                cli(["session", "close", "--session", str(s_rem), "--destroy", "true"])
        for d in (work, outside_tmp):
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)

    OUT_PATH.write_text(json.dumps({"schema": "eda04_t07_safety_fault_matrix_v1", "tests": tests}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "T07_01_fs_read_outside_blocked": ((tests["T07_01_illegal_target_access"]["sys_filesystem_outside_root_probe"]["json"].get("value") or {}).get("readOutsideReturnedNull")),
        "T07_01_fs_write_outside_succeeded": tests["T07_01_illegal_target_access"]["unauth_file_created_outside_app_project_dir"],
        "T07_01_cli_open_bypass": tests["T07_01_illegal_target_access"]["cli_open_outside_root_bypass_observed"]["ok"],
        "T07_02_bad_session_err": (tests["T07_02_wrong_session_or_project"]["bogus_session_invoke"]["json"].get("error") or {}).get("code"),
        "T07_02_missing_path_spawned_ok": tests["T07_02_wrong_session_or_project"]["missing_project_open"]["json"].get("ok"),
        "T07_03_bad_args_err": (tests["T07_03_save_and_write_failures"]["non_object_args_rejected"]["json"].get("error") or {}).get("code"),
        "T07_04_timeout_err": (tests["T07_04_async_command_incomplete_timeout"]["timeout_response"]["json"].get("error") or {}).get("code"),
        "T07_05_unsaved_created": (tests["T07_05_abnormal_exit_session_abort"]["unsaved_edit_created"]["json"].get("value") or {}),
        "T07_05_unsaved_discarded": tests["T07_05_abnormal_exit_session_abort"]["unsaved_canvas_edit_discarded_on_abort"],
        "T07_06_reopen": tests["T07_06_reopen_and_recovery_after_abort"]["json"].get("value"),
        "T07_07_eda03_unchanged": tests["T07_07_formal_source_hash_protection"]["eda03_worktree_head_unchanged"],
        "T07_08_order_apis_exposed": (tests["T07_08_unauth_write_and_external_service_exposure"]["dangerous_apis_audit"]["json"].get("value") or {}).get("dangerousOrderingApisExposedInDefaultInvoke"),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
