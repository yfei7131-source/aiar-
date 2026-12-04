"""End-to-end integration tests for ZYD HALO SW-01 against Agent 2's simulated glasses device.

Tests executed against Agent 2's exact `mock_glasses_device.py` & `protocol_vectors.json`
(pinned to `agent/fw-01` commit `17ef1b41818a57d1440b8a3f7b60c5cddb3b4615`):
  1. All 12 shared protocol vectors (TV-01 through TV-12) executed by SW-01's wire client.
  2. Complete normal AI interaction loop:
     Simulated Glasses Button/Voice Request -> APP Reception -> WAV/ASR -> AI Model ->
     TTS WAV Synthesis -> Result Delivered Back to Simulated Glasses (`event.ai.playback_done`).
  3. BLE channel bandwidth separation (`1501 ERR_CHANNEL_BANDWIDTH_EXCEEDED`) and A0 fallback.
  4. Forced simulator disconnect, rejection while disconnected, reconnect with epoch bump,
     stale-epoch rejection (`1104 ERR_STALE_SESSION_EPOCH`), and post-reconnect recovery.
  5. Request failures: permission denied, silent/invalid WAV, AI provider 503 failure.
  6. Model timeout (`TIMEOUT`) with timeout feedback delivered to device and clean recovery.
  7. Live model without API credentials honestly marked `BLOCKED` (no fake success).
  8. Full FastAPI companion server HTTP API E2E test + ephemeral privacy purge verification.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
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
from runtime.protocol_port import DeviceConnectionState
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


class Sw01Agent2EndToEndTests(unittest.IsolatedAsyncioTestCase):
    sim: ManagedAgent2Simulator

    @classmethod
    def setUpClass(cls) -> None:
        cls.sim = ManagedAgent2Simulator()
        cls.sim.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.sim.stop()

    def _new_port(self) -> Fw01ProtocolPort:
        return Fw01ProtocolPort(
            ble_host="127.0.0.1",
            ble_port=self.sim.ble_port,
            wifi_host="127.0.0.1",
            wifi_port=self.sim.wifi_port,
            shared_secret=DEFAULT_SIM_SHARED_SECRET,
        )

    def _reset_sim(self) -> None:
        c = Fw01WireClient(ble_port=self.sim.ble_port, wifi_port=self.sim.wifi_port)
        status, body = c.http_json("POST", "/v1/sim/reset", {})
        self.assertEqual(status, 200)
        self.assertTrue(body.get("ok"))

    def test_01_execute_all_agent2_shared_protocol_vectors(self) -> None:
        """Execute all 12 Agent 2 shared protocol vectors (TV-01..TV-12) using SW-01's wire client."""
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
                            "client_id": "sw01-vec",
                            "client_version": "0.1.0",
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
                            f"{last_nonce}|{step['client_id']}|{client.protocol_version}".encode("utf-8"),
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
                            f"{last_nonce}|{step['client_id']}|{client.protocol_version}".encode("utf-8"),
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

    async def test_02_normal_e2e_ai_audio_loop_with_agent2_simulator(self) -> None:
        """Full E2E: Agent 2 simulated glasses request -> APP -> WAV/ASR -> AI -> TTS -> glasses ACK."""
        self._reset_sim()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=self._new_port())
        orch.privacy.update_permissions({"device_link": True, "microphone": True})

        snap = await orch.connect_device()
        self.assertEqual(snap["connection_state"], "CONNECTED")
        self.assertEqual(snap["protocol"]["protocol_version"], "1.0.0")
        self.assertTrue(snap["protocol"]["bound"])
        self.assertIsNotNone(snap["battery_pct"])

        trace = await orch.run_interaction(
            source="simulated_device",
            sample_id="status_query_zh",
            provider="mock_deterministic",
        )
        self.assertEqual(trace.status, "OK", f"Expected OK trace, got: {trace.to_dict()}")
        self.assertEqual(trace.error_code, "OK")
        self.assertEqual(trace.transcript, "当前眼镜连接状态和电量如何？")
        self.assertIsNotNone(trace.asr_result)
        self.assertIsNotNone(trace.tts_result)
        self.assertEqual(trace.tts_result["wav_metadata"]["sample_rate_hz"], 16000)
        self.assertIsNotNone(trace.device_request_frame)
        self.assertTrue(trace.device_request_frame["button_event_received"])
        self.assertEqual(trace.device_request_frame["assigned_channel"], "ble_control")
        self.assertIsNotNone(trace.device_delivery_ack)
        self.assertTrue(trace.device_delivery_ack["delivered"])
        self.assertTrue(trace.device_delivery_ack["accepted"])
        self.assertEqual(trace.device_delivery_ack["rendered_modality"], "audio_tts")
        self.assertTrue(trace.device_delivery_ack["playback_done_event_received"])
        self.assertTrue(trace.ephemeral_audio_wiped)
        self.assertEqual(orch.privacy.privacy_status()["active_transient_audio_buffers"], 0)
        await orch.disconnect_device()

    async def test_03_disconnect_reject_reconnect_and_recovery(self) -> None:
        """Verify forced simulator disconnect, rejection when disconnected, and clean reconnect."""
        self._reset_sim()
        port = self._new_port()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
        orch.privacy.update_permissions({"device_link": True, "microphone": True})

        await orch.connect_device()
        epoch_before = port.client.session_epoch

        # Force simulator to drop BLE TCP clients
        st, body = port.client.http_json("POST", "/v1/sim/disconnect", {})
        self.assertEqual(st, 200)
        self.assertGreaterEqual(body["dropped_clients"], 1)

        # Next interaction detects dead link cleanly and transitions to DISCONNECTED
        dropped_trace = await orch.run_interaction(
            source="simulated_device",
            sample_id="quick_ping_en",
            provider="mock_deterministic",
        )
        self.assertEqual(dropped_trace.status, "ERROR")
        self.assertEqual(dropped_trace.error_code, "DEVICE_DISCONNECTED")
        self.assertEqual(port.status().connection_state, DeviceConnectionState.DISCONNECTED)

        # While disconnected, further device requests are rejected immediately
        still_disc = await orch.run_interaction(
            source="simulated_device",
            prompt_text="Still disconnected?",
            provider="mock_deterministic",
        )
        self.assertEqual(still_disc.status, "ERROR")
        self.assertEqual(still_disc.error_code, "DEVICE_DISCONNECTED")

        # Reconnect -> session_epoch increments -> normal loop succeeds
        await orch.connect_device()
        self.assertGreater(port.client.session_epoch, epoch_before)
        recovered = await orch.run_interaction(
            source="simulated_device",
            sample_id="todo_summary_zh",
            provider="mock_deterministic",
        )
        self.assertEqual(recovered.status, "OK")
        self.assertTrue(recovered.device_delivery_ack["delivered"])
        await orch.disconnect_device()

    async def test_04_request_failures_and_model_timeout_with_recovery(self) -> None:
        """Verify permission denial, silent audio rejection, provider error, and model timeout."""
        self._reset_sim()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=self._new_port())

        # 1. Permission denied when device_link/microphone not granted
        denied = await orch.run_interaction(source="simulated_device", sample_id="status_query_zh")
        self.assertEqual(denied.status, "ERROR")
        self.assertEqual(denied.error_code, "PERMISSION_DENIED")

        orch.privacy.update_permissions({"device_link": True, "microphone": True})
        await orch.connect_device()

        # 2. Silent WAV rejected cleanly by ASR
        silent = await orch.run_interaction(source="simulated_device", sample_id="silence_negative")
        self.assertEqual(silent.status, "ERROR")
        self.assertEqual(silent.error_code, "SILENT_OR_EMPTY")
        self.assertTrue(silent.ephemeral_audio_wiped)

        # 3. AI provider error handled cleanly & error cue delivered to glasses
        prov_err = await orch.run_interaction(
            source="simulated_device",
            sample_id="status_query_zh",
            inject_fault="provider_error",
        )
        self.assertEqual(prov_err.status, "ERROR")
        self.assertEqual(prov_err.error_code, "PROVIDER_ERROR")
        self.assertTrue(prov_err.device_delivery_ack["delivered"])

        # 4. Model timeout enforced strictly & timeout cue delivered to glasses
        timed_out = await orch.run_interaction(
            source="simulated_device",
            sample_id="status_query_zh",
            timeout_sec=0.15,
            inject_fault="timeout",
        )
        self.assertEqual(timed_out.status, "TIMEOUT")
        self.assertEqual(timed_out.error_code, "TIMEOUT")
        self.assertTrue(timed_out.device_delivery_ack["delivered"])
        self.assertEqual(orch.privacy.privacy_status()["active_transient_audio_buffers"], 0)

        # 5. Live model without API key returns BLOCKED (never fake success)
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

        # 6. Immediate recovery on normal request after failures & timeout
        ok_after = await orch.run_interaction(
            source="simulated_device",
            sample_id="quick_ping_en",
            provider="mock_deterministic",
        )
        self.assertEqual(ok_after.status, "OK")
        await orch.disconnect_device()

    def test_05_fastapi_companion_http_e2e_and_privacy_purge(self) -> None:
        """Exercise real HTTP API consumed by Flutter app end-to-end against Agent 2 simulator."""
        self._reset_sim()
        app = create_app(protocol_port=self._new_port())
        client = TestClient(app)

        health = client.get("/api/health").json()
        self.assertTrue(health["ok"])
        self.assertTrue(health["device"]["protocol"]["bound"])
        self.assertEqual(health["device"]["protocol"]["protocol_version"], "1.0.0")
        self.assertEqual(len(health["extensions"]), 6)

        # Grant explicit permissions via REST API
        perms = client.put(
            "/api/permissions", json={"permissions": {"device_link": True, "microphone": True}}
        )
        self.assertEqual(perms.status_code, 200)

        # Connect to Agent 2 simulated glasses
        conn = client.post("/api/device/connect", json={})
        self.assertEqual(conn.status_code, 200)
        self.assertEqual(conn.json()["connection_state"], "CONNECTED")

        # Execute full AI + audio loop via REST API
        run = client.post(
            "/api/interaction/run",
            json={
                "source": "simulated_device",
                "sample_id": "status_query_zh",
                "provider": "mock_deterministic",
                "include_audio_b64": False,
            },
        )
        self.assertEqual(run.status_code, 200)
        trace = run.json()
        self.assertEqual(trace["status"], "OK")
        self.assertTrue(trace["device_delivery_ack"]["delivered"])

        # Verify live model endpoint honestly returns BLOCKED without credentials
        live = client.post("/api/models/live-check", json={"provider": "gemini"})
        self.assertEqual(live.status_code, 200)
        if not RuntimeConfig.secret_status()["GEMINI_API_KEY"]:
            self.assertEqual(live.json()["status"], "BLOCKED")

        # Verify reserved extension returns RESERVED_NOT_IMPLEMENTED
        ext = client.post("/api/extensions/vision/invoke", json={"payload": {"test": True}})
        self.assertEqual(ext.status_code, 200)
        self.assertEqual(ext.json()["status"], "RESERVED_NOT_IMPLEMENTED")

        # Verify privacy purge clears all ephemeral records and returns receipt
        purge = client.delete("/api/privacy/purge")
        self.assertEqual(purge.status_code, 200)
        self.assertEqual(purge.json()["records_cleared"], 1)
        self.assertFalse(purge.json()["disk_persistence_enabled"])

        recs = client.get("/api/privacy/records").json()
        self.assertEqual(recs["records"], [])

        # Disconnect cleanly
        disc = client.post("/api/device/disconnect")
        self.assertEqual(disc.status_code, 200)
        self.assertEqual(disc.json()["connection_state"], "DISCONNECTED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
