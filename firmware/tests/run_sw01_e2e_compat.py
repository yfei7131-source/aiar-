#!/usr/bin/env python3
"""
Cross-Window Backward-Compatibility E2E Regression Test (02_FW v1.1.0 <-> 03_SW SW-01 v1.0.0).

Strictly read-only against pinned SW-01 commit d53a5c2cc24e29cb75b2716b903b74355d57b23a:
  - Extracts ONLY SW-01's unmodified wire client files into an ephemeral TemporaryDirectory
  - Never writes to software/ or modifies SW-01
  - Spawns FW-02's live v1.1.0 SimulatedGlassesServer on ephemeral localhost ports
  - Runs SW-01's real Fw01ProtocolPort E2E (connect -> voice request -> AI reply -> disconnect -> reconnect)
"""

from __future__ import annotations

import asyncio
import importlib
import json
import pathlib
import subprocess
import sys
import tempfile
from typing import Any, Dict

SW01_PINNED_COMMIT = "d53a5c2cc24e29cb75b2716b903b74355d57b23a"
SW01_RO_FILES = [
    "software/app/PROTOCOL_DEPENDENCY.json",
    "software/app/runtime/__init__.py",
    "software/app/runtime/config.py",
    "software/app/runtime/protocol_port.py",
    "software/app/runtime/protocol_fw01.py",
]

REPO_DIR = pathlib.Path(__file__).resolve().parent.parent.parent
SIM_DIR = REPO_DIR / "interfaces" / "device_protocol" / "simulator"


def _extract_sw01_readonly(repo_dir: pathlib.Path, tmp_root: pathlib.Path) -> pathlib.Path:
    for rel in SW01_RO_FILES:
        blob = subprocess.check_output(
            ["git", "-C", str(repo_dir), "cat-file", "blob", f"{SW01_PINNED_COMMIT}:{rel}"],
            stderr=subprocess.PIPE,
        )
        out_path = tmp_root / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(blob)
    # Create empty package markers for clean isolated import
    (tmp_root / "software" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_root / "software" / "app" / "__init__.py").write_text("", encoding="utf-8")
    return tmp_root


async def _run_e2e(ble_port: int, wifi_port: int, tmp_root: pathlib.Path) -> Dict[str, Any]:
    sys.path.insert(0, str(tmp_root))
    try:
        proto_port_mod = importlib.import_module("software.app.runtime.protocol_port")
        proto_fw01_mod = importlib.import_module("software.app.runtime.protocol_fw01")
        DeviceConnectionState = proto_port_mod.DeviceConnectionState
        DeviceInteractionReply = proto_port_mod.DeviceInteractionReply
        Fw01ProtocolPort = proto_fw01_mod.Fw01ProtocolPort

        port = Fw01ProtocolPort(
            ble_host="127.0.0.1",
            ble_port=ble_port,
            wifi_host="127.0.0.1",
            wifi_port=wifi_port,
        )

        # 1. Connect & Authenticate using unmodified SW-01 v1.0.0 HMAC logic against FW-02 v1.1.0 simulator
        snap = await port.connect()
        assert snap.connection_state == DeviceConnectionState.CONNECTED, f"Expected CONNECTED, got {snap}"
        assert snap.battery_pct is not None and snap.battery_pct > 0
        epoch_1 = port.client.session_epoch

        # 2. Trigger full voice request lifecycle (consent + button + voice.start + chunk + stop + status)
        req = await port.trigger_simulated_request(
            request_id="sw01-e2e-turn-001",
            prompt_text="前方路况如何",
            sample_id="sample-001",
            audio_wav_bytes=b"RIFF\x00\x00\x00\x00WAVEfmt ",
            language="zh-CN",
        )
        assert req.raw_protocol_frame is not None
        assert req.raw_protocol_frame["assigned_channel"] == "ble_control"
        assert req.raw_protocol_frame["codec"] == "opus_16k"
        assert req.raw_protocol_frame["button_event_received"] is True

        # 3. Deliver AI response back over BLE control channel
        ack = await port.send_ai_response(
            DeviceInteractionReply(
                request_id="sw01-e2e-turn-001",
                status="OK",
                error_code="",
                hud_text="前方畅通，注意右侧来车。",
                speech_text="前方畅通，注意右侧来车。",
            )
        )
        assert ack["delivered"] is True
        assert ack["accepted"] is True
        assert ack["rendered_modality"] == "audio_tts"
        assert ack["playback_done_event_received"] is True

        # 4. Clean disconnect & reconnect -> verify epoch increments
        snap_disc = await port.disconnect()
        assert snap_disc.connection_state == DeviceConnectionState.DISCONNECTED
        snap_reconn = await port.connect()
        assert snap_reconn.connection_state == DeviceConnectionState.CONNECTED
        epoch_2 = port.client.session_epoch
        assert epoch_2 > epoch_1, f"Expected epoch increment on reconnect: {epoch_2} <= {epoch_1}"
        await port.disconnect()

        return {
            "suite": "cross_window_sw01_v1_0_0_to_fw02_v1_1_0_e2e",
            "status": "PASS",
            "sw01_pinned_commit": SW01_PINNED_COMMIT,
            "fw02_simulator_protocol_version": "1.1.0",
            "sw01_client_protocol_version": port.client.protocol_version,
            "device_id": snap.device_id,
            "firmware_version": snap.firmware_version,
            "battery_pct_observed": snap.battery_pct,
            "voice_assigned_channel": req.raw_protocol_frame["assigned_channel"],
            "voice_acked_bytes": req.raw_protocol_frame["acked_bytes"],
            "ai_rendered_modality": ack["rendered_modality"],
            "button_event_received": req.raw_protocol_frame["button_event_received"],
            "playback_done_event_received": ack["playback_done_event_received"],
            "session_epoch_initial": epoch_1,
            "session_epoch_after_reconnect": epoch_2,
        }
    finally:
        if str(tmp_root) in sys.path:
            sys.path.remove(str(tmp_root))


def main() -> int:
    sys.path.insert(0, str(SIM_DIR))
    from mock_glasses_device import SimulatedGlassesServer

    srv = SimulatedGlassesServer(ble_port=0, wifi_port=0)
    ble_port, wifi_port = srv.start()
    try:
        with tempfile.TemporaryDirectory(prefix="zyd_halo_sw01_e2e_ro_") as td:
            tmp_root = _extract_sw01_readonly(REPO_DIR, pathlib.Path(td))
            res = asyncio.run(_run_e2e(ble_port, wifi_port, tmp_root))
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
    finally:
        srv.stop()


if __name__ == "__main__":
    raise SystemExit(main())
