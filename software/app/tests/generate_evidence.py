"""Run reproducible SW-02 verification checks and write sanitized evidence JSON files."""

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

    # 1. Normal AI + WAV audio loop
    ok_trace = await orch.run_interaction(
        source="simulated_device",
        sample_id="status_query_zh",
        provider="mock_deterministic",
        include_audio_b64=False,
    )

    # 2. 4-battery hot-swap & safety fault telemetry capture
    port.client.http_json("POST", "/v1/sim/battery", {"slot": "left_detachable", "present": False})
    port.client.http_json("POST", "/v1/sim/battery", {"slot": "right_detachable", "present": False})
    hotswap_snap = await orch.refresh_device_telemetry()

    port.client.http_json("POST", "/v1/sim/thermal", {"skin_left_c_x10": 412, "skin_right_c_x10": 408})
    port.client.http_json("POST", "/v1/sim/fault", {"wet_left": True})
    fault_snap = await orch.refresh_device_telemetry()

    # Reset simulator back to clean state for timeout/error/reconnect checks
    port.client.http_json("POST", "/v1/sim/reset", {})
    reconn_after_reset = await orch.reconnect_device(backoff_ms=[10, 20])

    # 3. Timeout & provider error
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

    # 4. Forced disconnect -> heartbeat drop -> backoff reconnect
    port.client.http_json("POST", "/v1/sim/disconnect", {})
    hb_after_drop = await orch.heartbeat_device()
    reconn_after_drop = await orch.reconnect_device(backoff_ms=[10, 20])

    disconnect_snap = await orch.disconnect_device()
    purge_receipt = orch.privacy.purge_all_user_data()

    return sanitize_obj(
        {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "app_version": "0.2.0-sw02",
            "protocol_dependency": load_protocol_dependency_manifest(),
            "connect_snapshot": connect_snap,
            "heartbeat_ok": heartbeat_ok,
            "normal_loop_trace": ok_trace.to_dict(),
            "four_battery_hotswap_snapshot": {
                "battery_system": hotswap_snap["battery_system"],
                "unmeasurable_fields": hotswap_snap["unmeasurable_fields"],
            },
            "thermal_and_wet_fault_snapshot": {
                "fsm_state": fault_snap["fsm_state"],
                "active_faults": fault_snap["active_faults"],
                "thermal": fault_snap["thermal"],
                "wet_cutoff_left": fault_snap["battery_system"]["wet_cutoff_left"],
            },
            "reconnect_after_reset_epoch": reconn_after_reset["session_epoch"],
            "timeout_loop_trace": timeout_trace.to_dict(),
            "provider_error_trace": provider_err_trace.to_dict(),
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

    # 1. Run full Python unittest suite (unit + Agent 2 v1.0.0 regression/SW-02 E2E + live-model check)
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

    # 2. Capture sanitized SW-02 E2E trace against Agent 2's live simulator
    sim = ManagedAgent2Simulator()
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
    print(f"Wrote SW-02 E2E evidence to {evidence_dir / 'sw02_e2e_trace.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
