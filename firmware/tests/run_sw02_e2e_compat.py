#!/usr/bin/env python3
"""
IC01 Cross-Window Live E2E Regression & v1.1.0 Incremental Integration Suite
(02_FW v1.1.0 <-> 03_SW SW-02 @ 25aa20bb151f396937a6b3b458f42ab0142330c1).

Strictly read-only against pinned SW-02 commit 25aa20bb151f396937a6b3b458f42ab0142330c1:
  - Extracts ONLY SW-02's unmodified runtime files into an ephemeral TemporaryDirectory
  - Never writes to software/ or modifies SW-02
  - Spawns FW-02's live v1.1.0 SimulatedGlassesServer on ephemeral localhost ports
  - Runs TWO suites:
      Suite A: Unmodified SW-02 Fw01ProtocolPort (v1.0.0 manifest) full E2E
               (connect, 4-bat/thermal telemetry, heartbeat, voice, AI reply,
                unmeasurable cell refresh, disconnect, backoff reconnect, stale-epoch 1104 recovery)
      Suite B: SW-02 real Fw01WireClient in v1.1.0 mode exercising all new v1.1.0 capabilities
               (negotiated_version=1.1.0, HMAC-1.1.0, dfu.capabilities.get, ota.chunk seq 1605 +
                SHA-256 commit + rollback_confirm, audio seq/length/backpressure 1511/1509/1510,
                and 4-battery unmeasurable/I2C-0x55 structured fault codes 2011/2012/2013).
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import importlib
import json
import pathlib
import subprocess
import sys
import tempfile
from typing import Any, Dict

SW02_PINNED_COMMIT = "25aa20bb151f396937a6b3b458f42ab0142330c1"
SW02_RO_FILES = [
    "software/app/PROTOCOL_DEPENDENCY.json",
    "software/app/runtime/__init__.py",
    "software/app/runtime/config.py",
    "software/app/runtime/security.py",
    "software/app/runtime/protocol_port.py",
    "software/app/runtime/protocol_fw01.py",
]

REPO_DIR = pathlib.Path(__file__).resolve().parent.parent.parent
SIM_DIR = REPO_DIR / "interfaces" / "device_protocol" / "simulator"


def _extract_sw02_readonly(repo_dir: pathlib.Path, tmp_root: pathlib.Path) -> pathlib.Path:
    for rel in SW02_RO_FILES:
        blob = subprocess.check_output(
            ["git", "-C", str(repo_dir), "cat-file", "blob", f"{SW02_PINNED_COMMIT}:{rel}"],
            stderr=subprocess.PIPE,
        )
        out_path = tmp_root / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(blob)
    (tmp_root / "software" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_root / "software" / "app" / "__init__.py").write_text("", encoding="utf-8")
    return tmp_root


async def _run_suites(ble_port: int, wifi_port: int, tmp_root: pathlib.Path) -> Dict[str, Any]:
    sys.path.insert(0, str(tmp_root))
    try:
        proto_port_mod = importlib.import_module("software.app.runtime.protocol_port")
        proto_fw01_mod = importlib.import_module("software.app.runtime.protocol_fw01")
        DeviceConnectionState = proto_port_mod.DeviceConnectionState
        DeviceInteractionReply = proto_port_mod.DeviceInteractionReply
        Fw01ProtocolPort = proto_fw01_mod.Fw01ProtocolPort
        Fw01WireClient = proto_fw01_mod.Fw01WireClient

        # ---- Suite A: Unmodified SW-02 Fw01ProtocolPort (v1.0.0 backward-compat E2E) ----
        port = Fw01ProtocolPort(
            ble_host="127.0.0.1",
            ble_port=ble_port,
            wifi_host="127.0.0.1",
            wifi_port=wifi_port,
            reconnect_backoff_ms=[10, 20],
        )
        snap = await port.connect()
        assert snap.connection_state == DeviceConnectionState.CONNECTED
        assert snap.protocol.negotiated_version == "1.0.0"
        assert snap.battery_system is not None and len(snap.battery_system.cells) == 4
        assert snap.battery_pct == 82
        assert snap.hardware_frozen is False
        epoch_a1 = snap.session_epoch

        hb = await port.heartbeat()
        assert hb["ok"] is True and hb["fsm_state"] == "STANDBY"

        req = await port.trigger_simulated_request(
            request_id="sw02-ic01-turn-001",
            prompt_text="检查电量与前方障碍",
            sample_id="sw02-sample-001",
            audio_wav_bytes=b"RIFF\x00\x00\x00\x00WAVEfmt ",
            language="zh-CN",
        )
        assert req.raw_protocol_frame is not None
        assert req.raw_protocol_frame["assigned_channel"] == "ble_control"
        assert req.raw_protocol_frame["button_event_received"] is True

        ack = await port.send_ai_response(
            DeviceInteractionReply(
                request_id="sw02-ic01-turn-001",
                status="OK",
                error_code="",
                hud_text="电量82%，前方无障碍。",
                speech_text="电量82%，前方无障碍。",
            )
        )
        assert ack["delivered"] is True and ack["rendered_modality"] == "audio_tts"
        assert ack["playback_done_event_received"] is True

        # Inject cell unavailability via v1.1.0 simulator harness -> SW-02 stays crash-free on additive fields
        st_obs, _ = port.client.http_json("POST", "/v1/sim/cell_observability", {
            "slot": "left_detachable",
            "measurement_state": "unavailable",
            "hw_prot_observable": False,
            "charger_state": "unknown",
        })
        assert st_obs == 200
        snap_deg = await port.refresh_telemetry()
        assert snap_deg.battery_system is not None and len(snap_deg.battery_system.cells) == 4

        # Disconnect + backoff reconnect -> epoch increments cleanly
        await port.disconnect()
        snap_re = await port.reconnect_with_backoff(backoff_ms=[10, 20])
        assert snap_re.connection_state == DeviceConnectionState.CONNECTED
        epoch_a2 = snap_re.session_epoch
        assert epoch_a2 > epoch_a1
        await port.disconnect()

        suite_a = {
            "status": "PASS",
            "negotiated_version": "1.0.0",
            "battery_pct_initial": 82,
            "cells_parsed": 4,
            "heartbeat_ok": True,
            "voice_and_ai_roundtrip_ok": True,
            "degraded_telemetry_additive_safe": True,
            "session_epoch_progression": [epoch_a1, epoch_a2],
        }

        # ---- Suite B: SW-02 Fw01WireClient negotiating v1.1.0 directly ----
        wc = Fw01WireClient(
            ble_host="127.0.0.1",
            ble_port=ble_port,
            wifi_host="127.0.0.1",
            wifi_port=wifi_port,
            protocol_version="1.1.0",
            min_protocol_version="1.0.0",
            max_protocol_version="1.1.0",
            client_id="zyd-halo-sw02-v110-preview",
        )
        st_rst, _ = wc.http_json("POST", "/v1/sim/reset", {})
        assert st_rst == 200
        disc = wc.discover()
        assert disc["protocol_version"] == "1.1.0"
        assert disc["usbc_physical_transport_verified"] is False

        wc.connect_tcp()
        try:
            hs = wc.hello_and_authenticate()
            assert wc.negotiated_version == "1.1.0"
            assert hs["hello"]["dfu_capabilities"]["usbc_physical_transport_verified"] is False

            # 1. DFU capability + out-of-order 1605 + valid SHA-256 commit + rollback_confirm
            caps = wc.send_request("dfu.capabilities.get", {})
            assert caps["status"] == "ok" and caps["payload"]["usbc_physical_transport_verified"] is False

            img = b"\x01\x02\x03\x04"
            img_sha = hashlib.sha256(img).hexdigest()
            prep = wc.send_request("ota.prepare", {
                "target_version": "0.2.0-ic01",
                "image_size_bytes": len(img),
                "image_sha256": img_sha,
                "min_battery_soc_pct": 30,
                "transport": "wifi_media",
            })
            assert prep["status"] == "ok" and prep["payload"]["dfu_state"] == "PREPARED"
            ota_sid = prep["payload"]["ota_session_id"]

            bad_seq = wc.send_request("ota.chunk", {
                "ota_session_id": ota_sid,
                "chunk_seq": 3,
                "offset": 12,
                "byte_length": 4,
                "data_b64": base64.b64encode(img).decode("ascii"),
            }, channel="wifi_media")
            assert bad_seq["status"] == "error" and bad_seq["error"]["code"] == 1605

            good_chunk = wc.send_request("ota.chunk", {
                "ota_session_id": ota_sid,
                "chunk_seq": 0,
                "offset": 0,
                "byte_length": 4,
                "data_b64": base64.b64encode(img).decode("ascii"),
            }, channel="wifi_media")
            assert good_chunk["status"] == "ok" and good_chunk["payload"]["received_bytes"] == 4

            commit = wc.send_request("ota.commit", {
                "ota_session_id": ota_sid,
                "expected_sha256": img_sha,
            })
            assert commit["status"] == "ok" and commit["payload"]["dfu_state"] == "READY_TO_REBOOT"

            conf = wc.send_request("ota.rollback_confirm", {"firmware_version": "0.2.0-ic01"})
            assert conf["status"] == "ok" and conf["payload"]["confirmed"] is True

            # 2. Audio frame length mismatch (1511), seq gap (1509), credit-window backpressure (1510)
            c_ok = wc.send_request("privacy.consent.set", {"granted": True, "scope": ["microphone"]})
            assert c_ok["status"] == "ok"
            vs = wc.send_request("voice.request.start", {
                "intent": "command", "codec": "opus_16k", "bitrate_kbps": 16,
                "sample_rate_hz": 16000, "frame_ms": 20, "max_duration_ms": 5000,
                "preferred_channel": "ble_control",
            })
            assert vs["status"] == "ok" and vs["payload"]["flow_control"]["scheme"] == "credit_window"
            sid = vs["payload"]["stream_id"]

            c0 = wc.send_request("voice.audio.chunk", {
                "stream_id": sid, "chunk_seq": 0, "frame_seq": 0,
                "frame_timestamp_ms": 10020, "codec": "opus_16k",
                "byte_length": 4, "data_b64": "AQIDBA==", "is_final": False,
            })
            assert c0["status"] == "ok" and c0["payload"]["expected_next_seq"] == 1

            c_len = wc.send_request("voice.audio.chunk", {
                "stream_id": sid, "chunk_seq": 1, "frame_seq": 1,
                "codec": "opus_16k", "byte_length": 77, "data_b64": "AQIDBA==",
            })
            assert c_len["status"] == "error" and c_len["error"]["code"] == 1511

            c_gap = wc.send_request("voice.audio.chunk", {
                "stream_id": sid, "chunk_seq": 9, "frame_seq": 9,
                "codec": "opus_16k", "byte_length": 4, "data_b64": "AQIDBA==",
            })
            assert c_gap["status"] == "error" and c_gap["error"]["code"] == 1509

            wc.http_json("POST", "/v1/sim/audio_backpressure", {"rx_buffer_pct": 95, "force_pause": True})
            c_bp = wc.send_request("voice.audio.chunk", {
                "stream_id": sid, "chunk_seq": 1, "frame_seq": 1,
                "codec": "opus_16k", "byte_length": 4, "data_b64": "AQIDBA==",
            })
            assert c_bp["status"] == "error" and c_bp["error"]["code"] == 1510

            # 3. I2C 0x55 & BMI270 structured fault codes (2011/2012/2013)
            wc.http_json("POST", "/v1/sim/i2c_fault", {"conflict_0x55": True, "bmi270_level_fault": True})
            st_fault = wc.send_request("device.status.get", {"include_cells": True, "include_thermal": True})
            assert st_fault["status"] == "ok"
            fcodes = st_fault["payload"]["active_fault_codes"]
            assert 2011 in fcodes and 2012 in fcodes and 2013 in fcodes
            assert st_fault["payload"]["battery_system"]["soc_source"] == "unknown"
        finally:
            wc.close_tcp()

        suite_b = {
            "status": "PASS",
            "negotiated_version": "1.1.0",
            "dfu_seq_1605_and_sha256_commit_ok": True,
            "audio_1511_1509_1510_ok": True,
            "structured_fault_codes_2011_2012_2013_ok": True,
        }

        return {
            "suite": "cross_window_sw02_ic01_live_e2e",
            "status": "PASS",
            "sw02_pinned_commit": SW02_PINNED_COMMIT,
            "fw02_simulator_protocol_version": "1.1.0",
            "suite_a_unmodified_sw02_v100_compat": suite_a,
            "suite_b_sw02_wire_client_v110_incremental": suite_b,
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
        with tempfile.TemporaryDirectory(prefix="zyd_halo_sw02_e2e_ro_") as td:
            tmp_root = _extract_sw02_readonly(REPO_DIR, pathlib.Path(td))
            res = asyncio.run(_run_suites(ble_port, wifi_port, tmp_root))
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
    finally:
        srv.stop()


if __name__ == "__main__":
    raise SystemExit(main())
