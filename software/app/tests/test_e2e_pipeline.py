"""End-to-end integration and v1.0.0 regression tests for ZYD HALO SW-02 against Agent 2's
simulated glasses device (`agent/fw-01` @ `d1ba1449fa435f36ee101dd908352f36471622d5`).

Covers:
  1. Legacy v1.0.0 regression: all 12 Agent 2 shared protocol vectors (TV-01..TV-12).
  2. Complete normal AI + audio capture -> ASR -> AI -> TTS WAV feedback -> glasses ACK loop.
  3. 4-battery hot-swap & explicit unmeasurable/absent cell telemetry + low-battery / thermal /
     wet-state safety fault observability.
  4. Flow control backpressure (`ERR_DEVICE_BUSY` / 1202 on concurrent turn), BLE 2048B/512B
     limits, queue-full (1204) interrupt recovery, and `ai.result.cancel`.
  5. Heartbeat miss detection, forced disconnect, exponential-backoff reconnect, and
     `1104 ERR_STALE_SESSION_EPOCH` automatic recovery.
  6. Request failures, model timeout + recovery, and live model BLOCKED without credentials.
  7. Full FastAPI HTTP API E2E (raw WAV upload -> TTS playback -> privacy purge -> 404 after purge).
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import io
import json
import subprocess
import sys
import time
import unittest
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi.testclient import TestClient

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from runtime.audio import get_reproducible_sample_wav, inspect_wav_bytes
from runtime.config import RuntimeConfig
from runtime.orchestrator import HaloAppOrchestrator
from runtime.privacy import PermissionScope
from runtime.protocol_fw01 import (
    DEFAULT_SIM_SHARED_SECRET,
    Fw01ProtocolPort,
    Fw01WireClient,
    load_protocol_dependency_manifest,
    resolve_agent2_protocol_dir,
)
from runtime.protocol_port import CellObservabilityState, DeviceConnectionState
from runtime.server import create_app


def _get_nested(obj: Dict[str, Any], dotted_key: str) -> Any:
    cur: Any = obj
    for part in dotted_key.split("."):
        cur = cur[part]
    return cur


class ManagedAgent2Simulator:
    """Starts Agent 2's unmodified `mock_glasses_device.py` on ephemeral localhost ports."""

    def __init__(self) -> None:
        self._temp_dir = None
        self.proto_dir: Optional[Path] = None
        self.proc: Optional[subprocess.Popen[str]] = None
        self.ble_port: int = 0
        self.wifi_port: int = 0

    def start(self) -> None:
        self.proto_dir, self._temp_dir = resolve_agent2_protocol_dir(allow_git_extract=True)
        sim_script = self.proto_dir / "simulator" / "mock_glasses_device.py"
        self.proc = subprocess.Popen(
            [
                sys.executable,
                str(sim_script),
                "--ble-host",
                "127.0.0.1",
                "--ble-port",
                "0",
                "--wifi-host",
                "127.0.0.1",
                "--wifi-port",
                "0",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert self.proc.stdout is not None
        deadline = time.monotonic() + 8.0
        line = ""
        while time.monotonic() < deadline:
            line = self.proc.stdout.readline().strip()
            if line:
                break
            time.sleep(0.05)
        if not line:
            stderr = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"Agent 2 simulator failed to start: {stderr}")
        startup = json.loads(line)
        self.ble_port = int(startup["ble_control_tcp"].rsplit(":", 1)[1])
        self.wifi_port = int(startup["wifi_media_http"].rsplit(":", 1)[1])

    def stop(self) -> None:
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            if self.proc.stdout is not None:
                self.proc.stdout.close()
            if self.proc.stderr is not None:
                self.proc.stderr.close()
            self.proc = None
        if self._temp_dir is not None:
            self._temp_dir.cleanup()
            self._temp_dir = None


class Sw02Agent2EndToEndTests(unittest.IsolatedAsyncioTestCase):
    sim: ManagedAgent2Simulator

    @classmethod
    def setUpClass(cls) -> None:
        cls.sim = ManagedAgent2Simulator()
        cls.sim.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.sim.stop()

    def _new_port(self, backoff_ms: Optional[list[int]] = None) -> Fw01ProtocolPort:
        return Fw01ProtocolPort(
            ble_host="127.0.0.1",
            ble_port=self.sim.ble_port,
            wifi_host="127.0.0.1",
            wifi_port=self.sim.wifi_port,
            shared_secret=DEFAULT_SIM_SHARED_SECRET,
            reconnect_backoff_ms=backoff_ms or [10, 20, 40],
        )

    def _reset_sim(self) -> None:
        c = Fw01WireClient(ble_port=self.sim.ble_port, wifi_port=self.sim.wifi_port)
        status, body = c.http_json("POST", "/v1/sim/reset", {})
        self.assertEqual(status, 200)
        self.assertTrue(body.get("ok"))

    def test_01_legacy_v1_0_0_shared_protocol_vectors_regression(self) -> None:
        """Regress all 12 Agent 2 v1.0.0 shared protocol vectors (TV-01..TV-12)."""
        assert self.sim.proto_dir is not None
        vec_file = self.sim.proto_dir / "test_vectors" / "protocol_vectors.json"
        vec_doc = json.loads(vec_file.read_text(encoding="utf-8"))
        manifest = load_protocol_dependency_manifest()
        self.assertEqual(vec_doc["protocol_version"], manifest["protocol_version"])
        self.assertEqual(len(vec_doc["vectors"]), 12)

        executed_ids = []
        for vec in vec_doc["vectors"]:
            vid = vec["vector_id"]
            pre = vec.get("preconditions") or {}
            client = Fw01WireClient(
                ble_port=self.sim.ble_port,
                wifi_port=self.sim.wifi_port,
                shared_secret=vec_doc["shared_secret"],
            )
            try:
                if pre.get("reset"):
                    st, _ = client.http_json("POST", "/v1/sim/reset", {})
                    self.assertEqual(st, 200)
                client.connect_tcp()
                if pre.get("authenticate"):
                    client.hello_and_authenticate()
                elif pre.get("do_hello"):
                    h = client.send_request(
                        "hello",
                        {
                            "client_id": "sw02-vec",
                            "client_version": "0.2.0",
                            "min_protocol_version": "1.0.0",
                            "max_protocol_version": "1.9.0",
                            "requested_features": ["a0_voice"],
                        },
                        session_id=None,
                        session_epoch=0,
                        use_explicit_session_id=True,
                    )
                    self.assertEqual(h["status"], "ok")
                    client.session_epoch = int(h["payload"]["session_epoch"])
                if pre.get("grant_consent"):
                    c_resp = client.send_request(
                        "privacy.consent.set", {"granted": True, "scope": pre["grant_consent"]}
                    )
                    self.assertEqual(c_resp["status"], "ok")

                captured: Dict[str, Any] = {}
                last_nonce: Optional[str] = None
                prev_epoch = client.session_epoch

                for step in vec["steps"]:
                    act = step["action"]
                    resp: Optional[Dict[str, Any]] = None

                    if act == "send":
                        raw_req = json.dumps(step["request"], separators=(",", ":")).encode("utf-8") + b"\n"
                        resp = client.send_raw_line(raw_req)
                    elif act == "send_raw":
                        resp = client.send_raw_line(step["raw"].encode("utf-8"))
                    elif act == "auth_challenge":
                        resp = client.send_request(
                            "auth.challenge",
                            {"client_id": step["client_id"]},
                            session_id=None,
                            session_epoch=client.session_epoch,
                            use_explicit_session_id=True,
                        )
                        if resp.get("status") == "ok":
                            last_nonce = resp["payload"]["nonce"]
                    elif act == "auth_verify_bad_hmac":
                        resp = client.send_request(
                            "auth.verify",
                            {
                                "client_id": step["client_id"],
                                "nonce": last_nonce,
                                "proof_hmac": "0" * 64,
                            },
                            session_id=None,
                            session_epoch=client.session_epoch,
                            use_explicit_session_id=True,
                        )
                    elif act == "auth_verify_valid":
                        assert last_nonce is not None
                        proof = hmac.new(
                            client.shared_secret.encode("utf-8"),
                            f"{last_nonce}|{step['client_id']}|{client.negotiated_version}".encode("utf-8"),
                            hashlib.sha256,
                        ).hexdigest()
                        resp = client.send_request(
                            "auth.verify",
                            {
                                "client_id": step["client_id"],
                                "nonce": last_nonce,
                                "proof_hmac": proof,
                            },
                            session_id=None,
                            session_epoch=client.session_epoch,
                            use_explicit_session_id=True,
                        )
                        if resp.get("status") == "ok":
                            client.session_id = resp["payload"]["session_id"]
                            client.session_epoch = int(resp["payload"]["session_epoch"])
                    elif act == "auth_verify_replay_last_nonce":
                        assert last_nonce is not None
                        proof = hmac.new(
                            client.shared_secret.encode("utf-8"),
                            f"{last_nonce}|{step['client_id']}|{client.negotiated_version}".encode("utf-8"),
                            hashlib.sha256,
                        ).hexdigest()
                        resp = client.send_request(
                            "auth.verify",
                            {
                                "client_id": step["client_id"],
                                "nonce": last_nonce,
                                "proof_hmac": proof,
                            },
                            session_id=None,
                            session_epoch=client.session_epoch,
                            use_explicit_session_id=True,
                        )
                    elif act == "send_authed":
                        payload = json.loads(json.dumps(step["payload"]))
                        for k, v in list(payload.items()):
                            if isinstance(v, str) and v.startswith("$"):
                                payload[k] = captured[v[1:]]
                        resp = client.send_request(
                            step["op"], payload, request_id=step.get("request_id")
                        )
                    elif act == "sim_button":
                        st, _ = client.http_json("POST", "/v1/sim/button", {"action": step["button_action"]})
                        self.assertEqual(st, 200)
                    elif act == "sim_fault":
                        st, _ = client.http_json("POST", "/v1/sim/fault", step["fault_payload"])
                        self.assertEqual(st, 200)
                    elif act == "sim_battery":
                        st, _ = client.http_json("POST", "/v1/sim/battery", step["battery_payload"])
                        self.assertEqual(st, 200)
                    elif act == "sim_thermal":
                        st, _ = client.http_json("POST", "/v1/sim/thermal", step["thermal_payload"])
                        self.assertEqual(st, 200)
                    elif act == "disconnect_and_reconnect":
                        prev_epoch = client.session_epoch
                        st, _ = client.http_json("POST", "/v1/sim/disconnect", {})
                        self.assertEqual(st, 200)
                        client.close_tcp()
                        client.connect_tcp()
                        client.hello_and_authenticate()
                        if step.get("expect_epoch_increment"):
                            self.assertGreater(client.session_epoch, prev_epoch)
                    elif act == "send_with_stale_epoch":
                        resp = client.send_request(
                            step["op"], step["payload"], session_epoch=prev_epoch
                        )
                    else:
                        self.fail(f"Unhandled vector action: {act}")

                    if "capture_field" in step and resp is not None:
                        for var_name, path_expr in step["capture_field"].items():
                            captured[var_name] = _get_nested(resp, path_expr)

                    expect = step.get("expect")
                    if expect and resp is not None:
                        self.assertEqual(resp["status"], expect["status"], f"{vid} step failed: {resp}")
                        if expect["status"] == "error":
                            self.assertEqual(resp["error"]["code"], expect["error_code"], f"{vid}: {resp}")
                            if "error_name" in expect:
                                self.assertEqual(resp["error"]["name"], expect["error_name"], f"{vid}: {resp}")
                        else:
                            for k, expected_v in (expect.get("payload_equals") or {}).items():
                                self.assertEqual(_get_nested(resp["payload"], k), expected_v, f"{vid}:{k}")
                            for req_key in expect.get("payload_has_keys") or []:
                                self.assertIn(req_key, resp["payload"], f"{vid}:{req_key}")
                            for list_k, expected_len in (expect.get("payload_list_len") or {}).items():
                                self.assertEqual(len(_get_nested(resp["payload"], list_k)), expected_len, f"{vid}:{list_k}")
                executed_ids.append(vid)
            finally:
                client.close_tcp()

        self.assertEqual(len(executed_ids), 12)

    async def test_02_normal_e2e_ai_audio_loop_with_4bat_telemetry(self) -> None:
        """Full E2E: connect -> 4-battery/thermal telemetry -> audio -> AI -> TTS -> glasses ACK."""
        self._reset_sim()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=self._new_port())
        orch.privacy.update_permissions({"device_link": True, "microphone": True})

        snap = await orch.connect_device()
        self.assertEqual(snap["connection_state"], "CONNECTED")
        self.assertFalse(snap["hardware_frozen"])
        self.assertFalse(snap["privacy_hw_interlock_verified"])
        self.assertEqual(len(snap["battery_system"]["cells"]), 4)
        self.assertEqual(snap["battery_system"]["sw_cutoff_mv"], 3200)
        self.assertEqual(snap["thermal"]["governor_state"], "NORMAL")
        self.assertTrue(len(snap["unmeasurable_fields"]) >= 2)

        trace = await orch.run_interaction(
            source="simulated_device",
            sample_id="status_query_zh",
            provider="mock_deterministic",
        )
        self.assertEqual(trace.status, "OK", f"Expected OK trace, got: {trace.to_dict()}")
        self.assertEqual(trace.error_code, "OK")
        self.assertEqual(trace.protocol_error_code, 0)
        self.assertTrue(trace.device_request_frame["button_event_received"])
        self.assertTrue(trace.device_delivery_ack["delivered"])
        self.assertTrue(trace.device_delivery_ack["playback_done_event_received"])
        self.assertEqual(trace.tts_result["playback_url"], f"/api/audio/playback/{trace.request_id}")
        self.assertTrue(trace.ephemeral_audio_wiped)
        await orch.disconnect_device()

    async def test_03_four_battery_hotswap_unmeasurable_and_safety_faults(self) -> None:
        """Verify 4-battery hot-swap absent cells marked unmeasurable + thermal/wet safety faults."""
        self._reset_sim()
        port = self._new_port()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
        orch.privacy.update_permissions({"device_link": True, "microphone": True})
        await orch.connect_device()

        # Remove both detachable batteries (hot-swap) -> BASE_ONLY_DERATED + ABSENT_UNMEASURABLE
        port.client.http_json("POST", "/v1/sim/battery", {"slot": "left_detachable", "present": False})
        port.client.http_json("POST", "/v1/sim/battery", {"slot": "right_detachable", "present": False})
        snap = await orch.refresh_device_telemetry()
        bs = snap["battery_system"]
        self.assertTrue(bs["hotswap_in_progress"])
        self.assertEqual(bs["active_discharge_priority"], "BASE_ONLY_DERATED")
        cells = {c["slot"]: c for c in bs["cells"]}
        self.assertEqual(cells["left_detachable"]["observability"], CellObservabilityState.ABSENT_UNMEASURABLE.value)
        self.assertIsNone(cells["left_detachable"]["voltage_mv"])
        self.assertIsNone(cells["right_detachable"]["soc_pct"])
        self.assertEqual(cells["right_base"]["observability"], CellObservabilityState.SIMULATOR_TELEMETRY.value)

        # Inject thermal critical + wet-state left cutoff -> verify active_faults & thermal governor
        port.client.http_json("POST", "/v1/sim/thermal", {"skin_left_c_x10": 412, "skin_right_c_x10": 408})
        port.client.http_json("POST", "/v1/sim/fault", {"wet_left": True})
        fault_snap = await orch.refresh_device_telemetry()
        self.assertEqual(fault_snap["fsm_state"], "FAULT")
        self.assertEqual(fault_snap["thermal"]["governor_state"], "CRITICAL_THROTTLE")
        self.assertEqual(fault_snap["thermal"]["skin_left_c"], 41.2)
        self.assertIn("WET_CUTOFF_LEFT", fault_snap["active_faults"])
        self.assertIn("THERMAL_CRITICAL", fault_snap["active_faults"])
        self.assertTrue(fault_snap["battery_system"]["wet_cutoff_left"])

        await orch.disconnect_device()

    async def test_04_flow_control_backpressure_and_queue_full_recovery(self) -> None:
        """Verify concurrent turn backpressure (1202) and AI queue-full (1204) interrupt recovery."""
        self._reset_sim()
        port = self._new_port()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
        orch.privacy.update_permissions({"device_link": True, "microphone": True})
        await orch.connect_device()

        # 1. Start a slow turn and immediately fire a concurrent turn -> expect 1202 ERR_DEVICE_BUSY
        t1 = asyncio.create_task(
            orch.run_interaction(
                source="simulated_device",
                sample_id="status_query_zh",
                inject_fault="slow_ms:250",
            )
        )
        await asyncio.sleep(0.05)
        t2 = await orch.run_interaction(
            source="simulated_device",
            sample_id="quick_ping_en",
            reject_if_busy=True,
        )
        res1 = await t1
        self.assertEqual(res1.status, "OK")
        self.assertEqual(t2.status, "ERROR")
        self.assertEqual(t2.error_code, "ERR_DEVICE_BUSY")
        self.assertEqual(t2.protocol_error_code, 1202)
        self.assertTrue(t2.retryable)
        self.assertGreaterEqual(port.status().flow_control.backpressure_events, 1)

        # 2. Saturate simulator AI queue (capacity 8) -> verify SW-02 handles 1204 via interrupt priority
        for idx in range(8):
            r = await orch.run_interaction(
                source="simulated_device",
                prompt_text=f"Queue item {idx}",
            )
            self.assertEqual(r.status, "OK")
        self.assertGreaterEqual(port.status().flow_control.backpressure_events, 2)

        # 3. Verify ai.result.cancel clears an active queued turn cleanly
        cancel_res = await orch.cancel_request(r.request_id)
        self.assertTrue(cancel_res["device_cancel"]["cancelled"])
        await orch.disconnect_device()

    async def test_05_heartbeat_disconnect_backoff_reconnect_and_stale_epoch_recovery(self) -> None:
        """Verify heartbeat, forced disconnect, exponential backoff reconnect, and 1104 auto-recovery."""
        self._reset_sim()
        port = self._new_port(backoff_ms=[10, 20, 40])
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
        orch.privacy.update_permissions({"device_link": True, "microphone": True})

        await orch.connect_device()
        epoch1 = port.client.session_epoch

        hb_ok = await orch.heartbeat_device()
        self.assertTrue(hb_ok["ok"])
        self.assertEqual(hb_ok["session_epoch"], epoch1)

        # Force simulator to drop BLE TCP clients
        st, body = port.client.http_json("POST", "/v1/sim/disconnect", {})
        self.assertEqual(st, 200)
        self.assertGreaterEqual(body["dropped_clients"], 1)

        # Heartbeat detects dropped socket cleanly
        hb_fail = await orch.heartbeat_device()
        self.assertFalse(hb_fail["ok"])
        self.assertEqual(port.status().connection_state, DeviceConnectionState.DISCONNECTED)

        # Backoff reconnect restores session with incremented session_epoch
        reconn = await orch.reconnect_device(backoff_ms=[10, 20])
        self.assertEqual(reconn["connection_state"], "CONNECTED")
        self.assertGreater(reconn["session_epoch"], epoch1)
        self.assertGreaterEqual(reconn["flow_control"]["reconnect_successes"], 1)

        # Explicitly exercise 1104 ERR_STALE_SESSION_EPOCH auto-recovery path
        stale_resp = await asyncio.to_thread(
            port._send_with_stale_epoch_recovery_sync,
            "device.status.get",
            {"include_cells": True, "include_thermal": True},
            session_epoch_override=epoch1,
        )
        self.assertEqual(stale_resp["status"], "ok")
        self.assertEqual(port.status().flow_control.stale_epoch_recoveries, 1)

        # Fresh loop succeeds cleanly after recovery
        ok_after = await orch.run_interaction(
            source="simulated_device",
            sample_id="todo_summary_zh",
            provider="mock_deterministic",
        )
        self.assertEqual(ok_after.status, "OK")
        await orch.disconnect_device()

    async def test_06_failures_timeout_and_live_blocked(self) -> None:
        """Verify permission denial, silent WAV, provider error, timeout, and live BLOCKED."""
        self._reset_sim()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=self._new_port())

        denied = await orch.run_interaction(source="simulated_device", sample_id="status_query_zh")
        self.assertEqual(denied.status, "ERROR")
        self.assertEqual(denied.error_code, "PERMISSION_DENIED")
        self.assertEqual(denied.protocol_error_code, 1301)

        orch.privacy.update_permissions({"device_link": True, "microphone": True})
        await orch.connect_device()

        silent = await orch.run_interaction(source="simulated_device", sample_id="silence_negative")
        self.assertEqual(silent.status, "ERROR")
        self.assertEqual(silent.error_code, "SILENT_OR_EMPTY")

        prov_err = await orch.run_interaction(
            source="simulated_device",
            sample_id="status_query_zh",
            inject_fault="provider_error",
        )
        self.assertEqual(prov_err.status, "ERROR")
        self.assertEqual(prov_err.error_code, "PROVIDER_ERROR")
        self.assertTrue(prov_err.device_delivery_ack["delivered"])

        timed_out = await orch.run_interaction(
            source="simulated_device",
            sample_id="status_query_zh",
            timeout_sec=0.15,
            inject_fault="timeout",
        )
        self.assertEqual(timed_out.status, "TIMEOUT")
        self.assertEqual(timed_out.error_code, "TIMEOUT")
        self.assertEqual(timed_out.protocol_error_code, 1205)
        self.assertTrue(timed_out.device_delivery_ack["delivered"])

        orch.privacy.set_permission(PermissionScope.CLOUD_AI, True)
        blocked = await orch.run_interaction(
            source="simulated_device",
            sample_id="status_query_zh",
            provider="gemini",
        )
        if not RuntimeConfig.secret_status()["GEMINI_API_KEY"]:
            self.assertEqual(blocked.status, "BLOCKED")
            self.assertEqual(blocked.error_code, "BLOCKED_MISSING_CREDENTIALS")
            self.assertEqual(blocked.ai_response["full_text"], "")

        await orch.disconnect_device()

    def test_07_fastapi_audio_upload_playback_telemetry_and_purge_e2e(self) -> None:
        """Full HTTP API E2E: raw WAV upload -> ASR -> AI -> TTS WAV playback -> privacy purge."""
        self._reset_sim()
        app = create_app(protocol_port=self._new_port())
        client = TestClient(app)

        errs = client.get("/api/protocol/errors").json()
        self.assertIn("1501", errs["error_codes"])
        self.assertIn("1104", errs["error_codes"])

        client.put("/api/permissions", json={"permissions": {"device_link": True, "microphone": True}})
        conn = client.post("/api/device/connect", json={})
        self.assertEqual(conn.status_code, 200)
        self.assertEqual(len(conn.json()["battery_system"]["cells"]), 4)

        hb = client.post("/api/device/heartbeat")
        self.assertEqual(hb.status_code, 200)
        self.assertTrue(hb.json()["ok"])

        # Upload real 16kHz PCM WAV bytes directly (audio capture path)
        _, wav_bytes = get_reproducible_sample_wav("todo_summary_zh")
        upload = client.post(
            "/api/audio/upload",
            files={"file": ("capture.wav", io.BytesIO(wav_bytes), "audio/wav")},
            data={"source": "simulated_device", "language": "zh-CN", "provider": "mock_deterministic"},
        )
        self.assertEqual(upload.status_code, 200)
        trace = upload.json()
        self.assertEqual(trace["status"], "OK")
        self.assertTrue(trace["device_delivery_ack"]["delivered"])

        # Fetch ephemeral TTS WAV voice feedback and verify valid 16kHz WAV header
        pb = client.get(trace["tts_result"]["playback_url"])
        self.assertEqual(pb.status_code, 200)
        self.assertEqual(pb.headers.get("cache-control"), "no-store")
        pb_meta = inspect_wav_bytes(pb.content)
        self.assertEqual(pb_meta.sample_rate_hz, 16000)

        # Purge wipes both record AND ephemeral TTS playback WAV
        purge = client.delete("/api/privacy/purge")
        self.assertEqual(purge.status_code, 200)
        self.assertEqual(purge.json()["records_cleared"], 1)
        pb_after = client.get(trace["tts_result"]["playback_url"])
        self.assertEqual(pb_after.status_code, 404)

        disc = client.post("/api/device/disconnect")
        self.assertEqual(disc.status_code, 200)
        self.assertEqual(disc.json()["connection_state"], "DISCONNECTED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
