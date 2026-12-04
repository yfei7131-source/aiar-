"""Run reproducible SW-02 (IC01) verification checks against FW-02 v1.1.0 and write sanitized evidence JSON files."""

from __future__ import annotations

import asyncio
import json
import platform
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from runtime.config import RuntimeConfig
from runtime.orchestrator import HaloAppOrchestrator
from runtime.protocol_fw01 import (
    DEFAULT_SIM_SHARED_SECRET,
    Fw01ProtocolPort,
    load_protocol_dependency_manifest,
)
from runtime.security import sanitize_obj
from tests.check_ios_android_symmetry import run_static_check
from tests.test_e2e_pipeline import ManagedAgent2Simulator
from tests.test_live_model import run_and_export_report


async def _capture_sw02_e2e_trace(sim: ManagedAgent2Simulator) -> dict:
    port = Fw01ProtocolPort(
        ble_host="127.0.0.1",
        ble_port=sim.ble_port,
        wifi_host="127.0.0.1",
        wifi_port=sim.wifi_port,
        shared_secret=DEFAULT_SIM_SHARED_SECRET,
        reconnect_backoff_ms=[10, 20, 40],
    )
    orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
    orch.privacy.update_permissions({"device_link": True, "microphone": True})

    connect_snap = await orch.connect_device()
    heartbeat_ok = await orch.heartbeat_device()

    # 1. Normal AI + WAV audio loop (v1.1.0 credit-window + frame_seq/byte_length)
    ok_trace = await orch.run_interaction(
        source="simulated_device",
        sample_id="status_query_zh",
        provider="mock_deterministic",
        include_audio_b64=False,
    )

    # 2. v1.1.0 cell_observability unavailable + I2C 0x55 & BMI270 structured fault codes (2011/2012/2013)
    port.client.http_json(
        "POST",
        "/v1/sim/cell_observability",
        {
            "slot": "left_detachable",
            "measurement_state": "unavailable",
            "hw_prot_observable": False,
            "charger_state": "unknown",
        },
    )
    port.client.http_json(
        "POST",
        "/v1/sim/i2c_fault",
        {"conflict_0x55": True, "bmi270_level_fault": True},
    )
    v110_fault_obs_snap = await orch.refresh_device_telemetry()

    # 3. Reset -> 4-battery hot-swap & thermal/wet safety fault capture
    port.client.http_json("POST", "/v1/sim/reset", {})
    await orch.reconnect_device(backoff_ms=[10, 20])
    port.client.http_json("POST", "/v1/sim/battery", {"slot": "left_detachable", "present": False})
    port.client.http_json("POST", "/v1/sim/battery", {"slot": "right_detachable", "present": False})
    hotswap_snap = await orch.refresh_device_telemetry()

    port.client.http_json("POST", "/v1/sim/thermal", {"skin_left_c_x10": 412, "skin_right_c_x10": 408})
    port.client.http_json("POST", "/v1/sim/fault", {"wet_left": True})
    fault_snap = await orch.refresh_device_telemetry()

    # 4. Reset -> v1.1.0 audio backpressure pause (1510) -> clear -> timeout & provider error
    port.client.http_json("POST", "/v1/sim/reset", {})
    reconn_after_reset = await orch.reconnect_device(backoff_ms=[10, 20])

    port.client.http_json("POST", "/v1/sim/audio_backpressure", {"rx_buffer_pct": 95, "force_pause": True})
    audio_bp_trace = await orch.run_interaction(
        source="simulated_device",
        sample_id="status_query_zh",
        provider="mock_deterministic",
        include_audio_b64=False,
    )
    port.client.http_json("POST", "/v1/sim/audio_backpressure", {"rx_buffer_pct": 10, "force_pause": False})

    timeout_trace = await orch.run_interaction(
        source="simulated_device",
        sample_id="status_query_zh",
        provider="mock_deterministic",
        timeout_sec=0.15,
        inject_fault="timeout",
        include_audio_b64=False,
    )
    provider_err_trace = await orch.run_interaction(
        source="simulated_device",
        sample_id="status_query_zh",
        provider="mock_deterministic",
        inject_fault="provider_error",
        include_audio_b64=False,
    )

    # 5. v1.1.0 DFU failure recovery (1605 + 1603 -> FAILED_RECOVERED) + valid commit & rollback confirm
    dfu_fail_recovery = await orch.run_dfu_stage(
        image_bytes=b"HALO-FW02-DIGEST-MISMATCH-TEST",
        target_version="0.2.1-fw02-sim",
        transport="usbc_maintenance",
        chunk_size=16,
        confirm_rollback=False,
        expected_sha256_override="0" * 64,
        inject_out_of_order=True,
    )
    dfu_valid_commit = await orch.run_dfu_stage(
        image_bytes=b"ZYD-HALO-A0-FW02-V1.1.0-SIM-IMG-" * 2,
        target_version="0.2.1-fw02-sim",
        transport="wifi_media",
        chunk_size=32,
        confirm_rollback=True,
    )

    # 6. Forced disconnect -> heartbeat drop -> backoff reconnect
    port.client.http_json("POST", "/v1/sim/disconnect", {})
    hb_after_drop = await orch.heartbeat_device()
    reconn_after_drop = await orch.reconnect_device(backoff_ms=[10, 20])

    disconnect_snap = await orch.disconnect_device()
    purge_receipt = orch.privacy.purge_all_user_data()

    return sanitize_obj(
        {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "app_version": "0.2.1-sw02-ic01",
            "protocol_dependency": load_protocol_dependency_manifest(),
            "connect_snapshot": connect_snap,
            "heartbeat_ok": heartbeat_ok,
            "normal_loop_trace": ok_trace.to_dict(),
            "v110_unmeasurable_and_i2c_fault_snapshot": {
                "active_faults": v110_fault_obs_snap["active_faults"],
                "active_fault_codes": v110_fault_obs_snap["active_fault_codes"],
                "active_fault_details": v110_fault_obs_snap["active_fault_details"],
                "battery_system": v110_fault_obs_snap["battery_system"],
                "unmeasurable_fields": v110_fault_obs_snap["unmeasurable_fields"],
            },
            "four_battery_hotswap_snapshot": {
                "active_fault_codes": hotswap_snap["active_fault_codes"],
                "battery_system": hotswap_snap["battery_system"],
                "unmeasurable_fields": hotswap_snap["unmeasurable_fields"],
            },
            "thermal_and_wet_fault_snapshot": {
                "fsm_state": fault_snap["fsm_state"],
                "active_faults": fault_snap["active_faults"],
                "active_fault_codes": fault_snap["active_fault_codes"],
                "thermal": fault_snap["thermal"],
                "wet_cutoff_left": fault_snap["battery_system"]["wet_cutoff_left"],
            },
            "reconnect_after_reset_epoch": reconn_after_reset["session_epoch"],
            "v110_audio_backpressure_1510_trace": audio_bp_trace.to_dict(),
            "timeout_loop_trace": timeout_trace.to_dict(),
            "provider_error_trace": provider_err_trace.to_dict(),
            "v110_dfu_failure_recovery": dfu_fail_recovery,
            "v110_dfu_valid_commit_and_rollback_confirm": dfu_valid_commit,
            "heartbeat_after_forced_disconnect": hb_after_drop,
            "reconnect_after_drop": {
                "connection_state": reconn_after_drop["connection_state"],
                "session_epoch": reconn_after_drop["session_epoch"],
                "flow_control": reconn_after_drop["flow_control"],
            },
            "disconnect_snapshot": disconnect_snap,
            "privacy_purge_receipt": purge_receipt.to_dict(),
        }
    )


def _capture_tool_versions() -> dict:
    def _cmd(args: list[str]) -> str:
        try:
            out = subprocess.check_output(args, stderr=subprocess.STDOUT, text=True, timeout=10)
            return out.strip().splitlines()[0] if out.strip() else ""
        except Exception as exc:
            return f"UNAVAILABLE ({exc})"

    return {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "git": _cmd(["git", "--version"]),
        "flutter": _cmd(["C:\\codex-tools\\flutter\\bin\\flutter.bat", "--no-version-check", "--version"]),
        "dart": _cmd(["C:\\codex-tools\\flutter\\bin\\cache\\dart-sdk\\bin\\dart.exe", "--version"]),
        "java": _cmd(["C:\\codex-tools\\jdk-17.0.21+9\\bin\\java.exe", "-version"]),
        "adb": _cmd(["C:\\codex-tools\\android-sdk\\platform-tools\\adb.exe", "--version"]),
    }


def main() -> int:
    evidence_dir = APP_ROOT / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    # 1. Run full Python unittest suite (unit + FW-02 v1.1.0 18-vector & E2E/DFU + FW-01 v1.0.0 compat + live-model check)
    loader = unittest.TestLoader()
    suite = unittest.TestSuite(
        [
            loader.loadTestsFromName("tests.test_unit_core"),
            loader.loadTestsFromName("tests.test_e2e_pipeline"),
            loader.loadTestsFromName("tests.test_live_model"),
        ]
    )
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        return 1

    # 2. Capture sanitized SW-02 IC01 E2E trace against FW-02 v1.1.0 live simulator
    sim = ManagedAgent2Simulator(use_legacy_v1_0_0=False)
    sim.start()
    try:
        e2e_evidence = asyncio.run(_capture_sw02_e2e_trace(sim))
    finally:
        sim.stop()
    (evidence_dir / "sw02_e2e_trace.json").write_text(
        json.dumps(e2e_evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. Export sanitized live model verification report (BLOCKED if no API keys)
    live_report = sanitize_obj(run_and_export_report(evidence_dir / "live_model_report.json"))
    (evidence_dir / "live_model_report.json").write_text(
        json.dumps(live_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 4. Run single incremental iOS static & platform channel symmetry check
    sym_report = run_static_check()
    (evidence_dir / "ios_static_symmetry_check.json").write_text(
        json.dumps(sym_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if sym_report["static_check_status"] != "PASS":
        return 1

    # 5. Record tool versions
    (evidence_dir / "tool_versions.json").write_text(
        json.dumps(_capture_tool_versions(), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"Live model status: {live_report['overall_status']}")
    print(f"iOS static symmetry status: {sym_report['static_check_status']}")
    print(f"Wrote SW-02 IC01 E2E evidence to {evidence_dir / 'sw02_e2e_trace.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
