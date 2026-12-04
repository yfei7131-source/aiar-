"""Run reproducible SW-01 verification checks and write structured evidence JSON files."""

from __future__ import annotations

import asyncio
import json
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
from tests.test_e2e_pipeline import ManagedAgent2Simulator
from tests.test_live_model import run_and_export_report


async def _capture_e2e_sample_trace(sim: ManagedAgent2Simulator) -> dict:
    port = Fw01ProtocolPort(
        ble_host="127.0.0.1",
        ble_port=sim.ble_port,
        wifi_host="127.0.0.1",
        wifi_port=sim.wifi_port,
        shared_secret=DEFAULT_SIM_SHARED_SECRET,
    )
    orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
    orch.privacy.update_permissions({"device_link": True, "microphone": True})

    connect_snap = await orch.connect_device()
    ok_trace = await orch.run_interaction(
        source="simulated_device",
        sample_id="status_query_zh",
        provider="mock_deterministic",
        include_audio_b64=False,
    )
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
    disconnect_snap = await orch.disconnect_device()
    disconnected_trace = await orch.run_interaction(
        source="simulated_device",
        sample_id="quick_ping_en",
        provider="mock_deterministic",
        include_audio_b64=False,
    )
    purge_receipt = orch.privacy.purge_all_user_data()

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_dependency": load_protocol_dependency_manifest(),
        "connect_snapshot": connect_snap,
        "normal_loop_trace": ok_trace.to_dict(),
        "timeout_loop_trace": timeout_trace.to_dict(),
        "provider_error_trace": provider_err_trace.to_dict(),
        "disconnect_snapshot": disconnect_snap,
        "disconnected_request_trace": disconnected_trace.to_dict(),
        "privacy_purge_receipt": purge_receipt.to_dict(),
    }


def main() -> int:
    evidence_dir = APP_ROOT / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    # 1. Run full Python unittest suite (unit + Agent 2 E2E + live-model check)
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

    # 2. Capture complete structured E2E trace against Agent 2's live simulator
    sim = ManagedAgent2Simulator()
    sim.start()
    try:
        e2e_evidence = asyncio.run(_capture_e2e_sample_trace(sim))
    finally:
        sim.stop()
    (evidence_dir / "e2e_agent2_trace.json").write_text(
        json.dumps(e2e_evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. Export independent live model verification report (BLOCKED if no API keys)
    live_report = run_and_export_report(evidence_dir / "live_model_report.json")
    print(f"Live model status: {live_report['overall_status']}")
    print(f"Wrote E2E evidence to {evidence_dir / 'e2e_agent2_trace.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
