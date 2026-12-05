"""End-to-end integration and v1.1.0/v1.0.0 regression tests for ZYD HALO SW-02 (IC01)
against Window 02_FW's live simulated glasses device:
  - Primary: `agent/fw-02` v1.1.0 @ `9220772352e0f7f7c3b9caadd58e714fa74ac4a1`
  - Legacy compat: `agent/fw-01` v1.0.0 @ `d1ba1449fa435f36ee101dd908352f36471622d5`

Covers:
  1. All 18/18 FW-02 v1.1.0 shared protocol vectors (`TV-01..TV-12` legacy + `TV-13..TV-18` v1.1.0).
  2. Complete normal AI + WAV audio loop with v1.1.0 audio frame metadata, credit-window flow control,
     4-battery/6-zone thermal telemetry, and DFU capability negotiation.
  3. 4-battery hot-swap, v1.1.0 `cell_observability` unavailable/unmeasurable masking, and
     I2C 0x55 conflict / BMI270 fault-code observability (`2011`, `2012`, `2013`).
  4. Flow control backpressure (`1202`, `1204`, `ai.result.cancel`) + v1.1.0 audio transport error codes
     (`1510` pause backpressure, `1511` byte_length mismatch, `1509` seq gap).
  5. Heartbeat miss detection, forced disconnect, exponential-backoff reconnect, and `1104` auto-recovery.
  6. Permission denial, silent WAV, provider error, timeout (`1205`), and live cloud AI `BLOCKED`.
  7. v1.1.0 DFU lifecycle: capability check (`usbc_physical_transport_verified=false`), safety lockout (`1604`),
     out-of-order chunk (`1605`) & digest mismatch (`1603` -> `FAILED_RECOVERED` + `rollback_armed=true`),
     and valid multi-chunk SHA-256 commit + `ota.rollback_confirm`.
  8. Full FastAPI HTTP API E2E (47 error codes + 16 fault codes, raw WAV upload, TTS playback, DFU routes, purge).
  9. Backward compatibility regression against pinned `agent/fw-01` v1.0.0 simulator (auto-downgrade to 1.0.0).
"""

from __future__ import annotations

import asyncio
import base64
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
from runtime.protocol_port import CellObservabilityState, DeviceConnectionState, DeviceTransportError
from runtime.server import create_app


def _get_nested(obj: Dict[str, Any], dotted_key: str) -> Any:
    cur: Any = obj
    for part in dotted_key.split("."):
        cur = cur[part]
    return cur


def _has_nested(obj: Dict[str, Any], dotted_key: str) -> bool:
    cur: Any = obj
    for part in dotted_key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False
        cur = cur[part]
    return True


class ManagedAgent2Simulator:
    """Starts Window 02_FW's unmodified `mock_glasses_device.py` on ephemeral localhost ports."""

    def __init__(self, *, use_legacy_v1_0_0: bool = False) -> None:
        self.use_legacy_v1_0_0 = use_legacy_v1_0_0
        self._temp_dir = None
        self.proto_dir: Optional[Path] = None
        self.proc: Optional[subprocess.Popen[str]] = None
        self.ble_port: int = 0
        self.wifi_port: int = 0

    def start(self) -> None:
        self.proto_dir, self._temp_dir = resolve_agent2_protocol_dir(
            allow_git_extract=True,
            use_legacy_v1_0_0=self.use_legacy_v1_0_0,
        )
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
        cls.sim = ManagedAgent2Simulator(use_legacy_v1_0_0=False)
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

    def test_01_fw02_v1_1_0_all_18_shared_protocol_vectors(self) -> None:
        """Execute all 18 FW-02 v1.1.0 shared protocol vectors (TV-01..TV-12 + TV-13..TV-18)."""
        assert self.sim.proto_dir is not None
        vec_file = self.sim.proto_dir / "test_vectors" / "protocol_vectors.json"
        vec_doc = json.loads(vec_file.read_text(encoding="utf-8"))
        manifest = load_protocol_dependency_manifest()
        self.assertEqual(vec_doc["protocol_version"], manifest["protocol_version"])
        self.assertEqual(len(vec_doc["vectors"]), 18)

        executed_ids = []
        for vec in vec_doc["vectors"]:
            vid = vec["vector_id"]
            pre = vec.get("preconditions") or {}
            client = Fw01WireClient(
                ble_port=self.sim.ble_port,
                wifi_port=self.sim.wifi_port,
                shared_secret=vec_doc["shared_secret"],
                protocol_version="1.1.0",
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
                            "client_version": "0.2.1-sw02-ic01",
                            "min_protocol_version": "1.0.0",
                            "max_protocol_version": "1.9.0",
                            "requested_features": ["a0_voice", "a0_4bat_telemetry", "a0_dfu_v1_1"],
                        },
                        session_id=None,
                        session_epoch=0,
                        use_explicit_session_id=True,
                    )
                    self.assertEqual(h["status"], "ok")
                    client.negotiated_version = str(h["payload"]["negotiated_version"])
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
                        ch = step.get("channel", "ble_control")
                        resp = client.send_request(
                            step["op"],
                            payload,
                            channel=ch,
                            request_id=step.get("request_id"),
                            enforce_ble_envelope_cap=(ch == "ble_control"),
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
                    elif act == "sim_cell_observability":
                        st, _ = client.http_json("POST", "/v1/sim/cell_observability", step["obs_payload"])
                        self.assertEqual(st, 200)
                    elif act == "sim_i2c_fault":
                        st, _ = client.http_json("POST", "/v1/sim/i2c_fault", step["i2c_payload"])
                        self.assertEqual(st, 200)
                    elif act == "sim_audio_backpressure":
                        st, _ = client.http_json("POST", "/v1/sim/audio_backpressure", step["bp_payload"])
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
                                self.assertTrue(_has_nested(resp["payload"], req_key), f"{vid}:{req_key}")
                            for list_k, expected_len in (expect.get("payload_list_len") or {}).items():
                                self.assertEqual(len(_get_nested(resp["payload"], list_k)), expected_len, f"{vid}:{list_k}")
                executed_ids.append(vid)
            finally:
                client.close_tcp()

        self.assertEqual(len(executed_ids), 18)

    async def test_02_normal_e2e_ai_audio_loop_with_v110_4bat_and_audio_flow_control(self) -> None:
        """Full E2E: v1.1.0 connect -> DFU caps -> 4-bat/thermal -> v1.1.0 audio frame -> AI -> TTS -> ACK."""
        self._reset_sim()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=self._new_port())
        orch.privacy.update_permissions({"device_link": True, "microphone": True})

        snap = await orch.connect_device()
        self.assertEqual(snap["connection_state"], "CONNECTED")
        self.assertEqual(snap["protocol"]["negotiated_version"], "1.1.0")
        self.assertFalse(snap["hardware_frozen"])
        self.assertFalse(snap["privacy_hw_interlock_verified"])
        self.assertEqual(len(snap["battery_system"]["cells"]), 4)
        self.assertEqual(snap["battery_system"]["telemetry_capability"], "full_measured")
        self.assertEqual(snap["battery_system"]["unknown_channel_mask"], 0)
        self.assertEqual(snap["battery_system"]["sw_cutoff_mv"], 3200)
        self.assertEqual(snap["thermal"]["governor_state"], "NORMAL")
        self.assertIsNotNone(snap["dfu_capabilities"])
        self.assertFalse(snap["dfu_capabilities"]["usbc_physical_transport_verified"])
        self.assertTrue(snap["dfu_capabilities"]["rollback_supported"])
        self.assertIsNotNone(snap["dfu_status"])
        self.assertEqual(snap["dfu_status"]["dfu_state"], "IDLE")

        trace = await orch.run_interaction(
            source="simulated_device",
            sample_id="status_query_zh",
            provider="mock_deterministic",
        )
        self.assertEqual(trace.status, "OK", f"Expected OK trace, got: {trace.to_dict()}")
        self.assertEqual(trace.error_code, "OK")
        self.assertEqual(trace.protocol_error_code, 0)
        self.assertEqual(trace.device_request_frame["protocol_version"], "1.1.0")
        self.assertEqual(trace.device_request_frame["frame_seq"], 0)
        self.assertEqual(trace.device_request_frame["expected_next_seq"], 1)
        self.assertEqual(trace.device_request_frame["backpressure"], "none")
        self.assertTrue(trace.device_request_frame["button_event_received"])
        self.assertTrue(trace.device_delivery_ack["delivered"])
        self.assertTrue(trace.device_delivery_ack["playback_done_event_received"])
        self.assertEqual(trace.tts_result["playback_url"], f"/api/audio/playback/{trace.request_id}")
        self.assertTrue(trace.ephemeral_audio_wiped)
        await orch.disconnect_device()

    async def test_03_four_battery_hotswap_unmeasurable_i2c_conflict_and_fault_codes(self) -> None:
        """Verify hot-swap absent cells, v1.1.0 unavailable cell_observability, and 2011/2012/2013 fault codes."""
        self._reset_sim()
        port = self._new_port()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
        orch.privacy.update_permissions({"device_link": True, "microphone": True})
        await orch.connect_device()

        # 1. Mark left_detachable unavailable + hw_prot_observable=False (TV-14 scenario)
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
        obs_snap = await orch.refresh_device_telemetry()
        self.assertEqual(obs_snap["battery_system"]["telemetry_capability"], "degraded_partial")
        self.assertEqual(obs_snap["battery_system"]["soc_source"], "estimated")
        self.assertGreater(obs_snap["battery_system"]["unknown_channel_mask"], 0)
        self.assertIn(2012, obs_snap["active_fault_codes"])
        cells_obs = {c["slot"]: c for c in obs_snap["battery_system"]["cells"]}
        self.assertEqual(
            cells_obs["left_detachable"]["observability"],
            CellObservabilityState.UNKNOWN_UNMEASURABLE.value,
        )
        self.assertIsNone(cells_obs["left_detachable"]["voltage_mv"])
        self.assertIsNone(cells_obs["left_detachable"]["soc_pct"])
        self.assertFalse(cells_obs["left_detachable"]["hw_prot_observable"])

        # 2. Inject dual-BQ27427 0x55 I2C conflict + BMI270 level fault (TV-17 scenario)
        port.client.http_json(
            "POST",
            "/v1/sim/i2c_fault",
            {"conflict_0x55": True, "bmi270_level_fault": True},
        )
        i2c_snap = await orch.refresh_device_telemetry()
        self.assertIn(2011, i2c_snap["active_fault_codes"])
        self.assertIn(2013, i2c_snap["active_fault_codes"])
        decoded_names = [d["code"] for d in i2c_snap["active_fault_details"]]
        self.assertIn("F_I2C_BUS_CONFLICT_OR_ERROR", decoded_names)
        self.assertIn("F_IMU_LEVEL_OR_INIT_FAULT", decoded_names)
        self.assertIsNone(i2c_snap["battery_system"]["aggregate_soc_pct"])  # soc_source=unknown -> never fake!

        # 3. Reset and verify hot-swap BASE_ONLY_DERATED (2016) + thermal critical (2009) + wet cutoff (2001)
        self._reset_sim()
        await orch.reconnect_device(backoff_ms=[10, 20])
        port.client.http_json("POST", "/v1/sim/battery", {"slot": "left_detachable", "present": False})
        port.client.http_json("POST", "/v1/sim/battery", {"slot": "right_detachable", "present": False})
        snap = await orch.refresh_device_telemetry()
        bs = snap["battery_system"]
        self.assertTrue(bs["hotswap_in_progress"])
        self.assertEqual(bs["active_discharge_priority"], "BASE_ONLY_DERATED")
        self.assertIn(2016, snap["active_fault_codes"])
        cells = {c["slot"]: c for c in bs["cells"]}
        self.assertEqual(cells["left_detachable"]["observability"], CellObservabilityState.ABSENT_UNMEASURABLE.value)
        self.assertIsNone(cells["left_detachable"]["voltage_mv"])

        port.client.http_json("POST", "/v1/sim/thermal", {"skin_left_c_x10": 412, "skin_right_c_x10": 408})
        port.client.http_json("POST", "/v1/sim/fault", {"wet_left": True})
        fault_snap = await orch.refresh_device_telemetry()
        self.assertEqual(fault_snap["fsm_state"], "FAULT")
        self.assertEqual(fault_snap["thermal"]["governor_state"], "CRITICAL_THROTTLE")
        self.assertIn(2001, fault_snap["active_fault_codes"])
        self.assertIn(2009, fault_snap["active_fault_codes"])
        await orch.disconnect_device()

    async def test_04_flow_control_backpressure_audio_errors_and_queue_full_recovery(self) -> None:
        """Verify 1202 busy, 1510 audio pause, 1511 length mismatch, 1509 seq gap, 1204 queue-full, and cancel."""
        self._reset_sim()
        port = self._new_port()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
        orch.privacy.update_permissions({"device_link": True, "microphone": True})
        await orch.connect_device()

        # 1. Concurrent turn -> 1202 ERR_DEVICE_BUSY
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

        # 2. v1.1.0 audio credit-window backpressure pause (1510)
        port.client.http_json("POST", "/v1/sim/audio_backpressure", {"rx_buffer_pct": 95, "force_pause": True})
        bp_trace = await orch.run_interaction(source="simulated_device", sample_id="status_query_zh")
        self.assertEqual(bp_trace.status, "ERROR")
        self.assertEqual(bp_trace.error_code, "ERR_AUDIO_FLOW_CONTROL_PAUSE")
        self.assertEqual(bp_trace.protocol_error_code, 1510)
        self.assertTrue(bp_trace.retryable)
        self.assertEqual(port.status().flow_control.audio_backpressure, "pause")

        # Release backpressure and confirm recovery + direct 1511 / 1509 checks
        port.client.http_json("POST", "/v1/sim/audio_backpressure", {"rx_buffer_pct": 10, "force_pause": False})
        v_start = port.client.send_request(
            "voice.request.start",
            {
                "intent": "command",
                "codec": "opus_16k",
                "bitrate_kbps": 16,
                "sample_rate_hz": 16000,
                "frame_ms": 20,
                "max_duration_ms": 5000,
                "preferred_channel": "ble_control",
            },
        )
        sid = v_start["payload"]["stream_id"]
        bad_len = port.client.send_request(
            "voice.audio.chunk",
            {
                "stream_id": sid,
                "chunk_seq": 0,
                "frame_seq": 0,
                "codec": "opus_16k",
                "byte_length": 99,
                "data_b64": base64.b64encode(b"\x01\x02\x03\x04").decode("ascii"),
                "is_final": False,
            },
        )
        self.assertEqual(bad_len["error"]["code"], 1511)
        bad_seq = port.client.send_request(
            "voice.audio.chunk",
            {
                "stream_id": sid,
                "chunk_seq": 4,
                "frame_seq": 4,
                "codec": "opus_16k",
                "byte_length": 4,
                "data_b64": base64.b64encode(b"\x01\x02\x03\x04").decode("ascii"),
                "is_final": False,
            },
        )
        self.assertEqual(bad_seq["error"]["code"], 1509)
        port.client.send_request("voice.request.cancel", {"stream_id": sid})

        # 3. Saturate simulator AI queue (capacity 8) -> verify 1204 interrupt recovery & cancel
        for idx in range(8):
            r = await orch.run_interaction(source="simulated_device", prompt_text=f"Queue item {idx}")
            self.assertEqual(r.status, "OK")
        self.assertGreaterEqual(port.status().flow_control.backpressure_events, 3)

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

        st, body = port.client.http_json("POST", "/v1/sim/disconnect", {})
        self.assertEqual(st, 200)
        self.assertGreaterEqual(body["dropped_clients"], 1)

        hb_fail = await orch.heartbeat_device()
        self.assertFalse(hb_fail["ok"])
        self.assertEqual(port.status().connection_state, DeviceConnectionState.DISCONNECTED)

        reconn = await orch.reconnect_device(backoff_ms=[10, 20])
        self.assertEqual(reconn["connection_state"], "CONNECTED")
        self.assertGreater(reconn["session_epoch"], epoch1)
        self.assertGreaterEqual(reconn["flow_control"]["reconnect_successes"], 1)

        stale_resp = await asyncio.to_thread(
            port._send_with_stale_epoch_recovery_sync,
            "device.status.get",
            {"include_cells": True, "include_thermal": True},
            session_epoch_override=epoch1,
        )
        self.assertEqual(stale_resp["status"], "ok")
        self.assertEqual(port.status().flow_control.stale_epoch_recoveries, 1)

        ok_after = await orch.run_interaction(
            source="simulated_device",
            sample_id="todo_summary_zh",
            provider="mock_deterministic",
        )
        self.assertEqual(ok_after.status, "OK")
        await orch.disconnect_device()

    async def test_06_failures_timeout_and_live_blocked(self) -> None:
        """Verify permission denial, silent WAV, provider error, timeout (1205), and live BLOCKED."""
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

    async def test_07_dfu_v1_1_0_capabilities_failure_recovery_and_valid_commit(self) -> None:
        """Verify DFU capabilities, 1604 safety lockout, 1605/1603 FAILED_RECOVERED, and valid commit+rollback."""
        self._reset_sim()
        port = self._new_port()
        orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
        orch.privacy.update_permissions({"device_link": True, "microphone": True})
        await orch.connect_device()

        caps = await orch.get_dfu_capabilities()
        self.assertEqual(caps["dfu_protocol_version"], "1.1.0")
        self.assertFalse(caps["usbc_physical_transport_verified"])
        self.assertTrue(caps["rollback_supported"])
        self.assertFalse(caps["hardware_frozen"])

        # 1. Safety lockout on I2C 0x55 fault -> 1604 ERR_OTA_LOW_BATTERY
        port.client.http_json("POST", "/v1/sim/i2c_fault", {"conflict_0x55": True})
        with self.assertRaises(DeviceTransportError) as ctx_lock:
            await orch.run_dfu_stage(
                image_bytes=b"HALO-FW02-TEST-IMAGE-0123456789",
                target_version="0.2.1-fw02-sim",
                transport="wifi_media",
            )
        self.assertEqual(ctx_lock.exception.protocol_code, 1604)

        # Clear I2C fault
        port.client.http_json("POST", "/v1/sim/i2c_fault", {"conflict_0x55": False})

        # 2. Out-of-order chunk (1605) + bad SHA-256 digest (1603) -> FAILED_RECOVERED & rollback_armed=True
        fail_res = await orch.run_dfu_stage(
            image_bytes=b"HALO-FW02-BAD-DIGEST-PAYLOAD",
            target_version="0.2.1-fw02-sim",
            transport="usbc_maintenance",
            chunk_size=12,
            confirm_rollback=False,
            expected_sha256_override="0" * 64,
            inject_out_of_order=True,
        )
        self.assertEqual(fail_res["status"], "FAILED_RECOVERED")
        self.assertFalse(fail_res["usbc_physical_transport_verified"])
        self.assertEqual(fail_res["out_of_order_probe_error"]["code"], 1605)
        self.assertEqual(fail_res["commit_error"]["code"], 1603)
        self.assertEqual(fail_res["dfu_status"]["dfu_state"], "FAILED_RECOVERED")
        self.assertTrue(fail_res["dfu_status"]["rollback_armed"])
        self.assertEqual(fail_res["dfu_status"]["last_error_code"], 1603)

        # 3. Valid multi-chunk SHA-256 commit + rollback confirm on wifi_media
        valid_img = b"ZYD-HALO-A0-FW02-V1.1.0-SIM-IMAGE-" * 4
        ok_res = await orch.run_dfu_stage(
            image_bytes=valid_img,
            target_version="0.2.1-fw02-sim",
            transport="wifi_media",
            chunk_size=32,
            confirm_rollback=True,
        )
        self.assertEqual(ok_res["status"], "OK")
        self.assertGreaterEqual(ok_res["chunks_acked"], 4)
        self.assertTrue(ok_res["commit"]["verified"])
        self.assertTrue(ok_res["commit"]["rollback_armed"])
        self.assertEqual(ok_res["commit"]["dfu_state"], "READY_TO_REBOOT")
        self.assertTrue(ok_res["rollback_confirm"]["confirmed"])
        self.assertEqual(ok_res["dfu_status"]["dfu_state"], "IDLE")
        await orch.disconnect_device()

    def test_08_fastapi_audio_upload_playback_dfu_and_purge_e2e(self) -> None:
        """Full HTTP API E2E: 47 error codes + 16 fault codes, WAV upload, TTS, DFU stage, purge."""
        self._reset_sim()
        app = create_app(protocol_port=self._new_port())
        client = TestClient(app)

        errs = client.get("/api/protocol/errors").json()
        self.assertEqual(errs["protocol_version"], "1.1.0")
        self.assertEqual(len(errs["error_codes"]), 47)
        self.assertEqual(len(errs["fault_code_registry"]), 16)
        self.assertIn("1510", errs["error_codes"])
        self.assertIn("1605", errs["error_codes"])
        self.assertIn("2011", errs["fault_code_registry"])

        client.put("/api/permissions", json={"permissions": {"device_link": True, "microphone": True}})
        conn = client.post("/api/device/connect", json={})
        self.assertEqual(conn.status_code, 200)
        self.assertEqual(conn.json()["protocol"]["negotiated_version"], "1.1.0")
        self.assertEqual(len(conn.json()["battery_system"]["cells"]), 4)

        hb = client.post("/api/device/heartbeat")
        self.assertEqual(hb.status_code, 200)
        self.assertTrue(hb.json()["ok"])

        # DFU HTTP endpoints
        dfu_caps = client.get("/api/device/dfu/capabilities")
        self.assertEqual(dfu_caps.status_code, 200)
        self.assertFalse(dfu_caps.json()["usbc_physical_transport_verified"])

        dfu_stage = client.post(
            "/api/device/dfu/stage",
            json={
                "target_version": "0.2.1-fw02-sim",
                "transport": "wifi_media",
                "image_b64": base64.b64encode(b"HALO-HTTP-DFU-TEST").decode("ascii"),
                "confirm_rollback": True,
            },
        )
        self.assertEqual(dfu_stage.status_code, 200)
        self.assertEqual(dfu_stage.json()["status"], "OK")
        self.assertFalse(dfu_stage.json()["usbc_physical_transport_verified"])

        dfu_st = client.get("/api/device/dfu/status")
        self.assertEqual(dfu_st.status_code, 200)
        self.assertEqual(dfu_st.json()["dfu_state"], "IDLE")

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

    async def test_09_legacy_fw01_v1_0_0_backward_compat_regression(self) -> None:
        """Verify SW-02 v1.1.0 client downgrades cleanly to 1.0.0 against pinned FW-01 simulator."""
        legacy_sim = ManagedAgent2Simulator(use_legacy_v1_0_0=True)
        legacy_sim.start()
        try:
            port = Fw01ProtocolPort(
                ble_host="127.0.0.1",
                ble_port=legacy_sim.ble_port,
                wifi_host="127.0.0.1",
                wifi_port=legacy_sim.wifi_port,
                shared_secret=DEFAULT_SIM_SHARED_SECRET,
                reconnect_backoff_ms=[10, 20],
            )
            orch = HaloAppOrchestrator(config=RuntimeConfig.from_env({}), protocol_port=port)
            orch.privacy.update_permissions({"device_link": True, "microphone": True})

            snap = await orch.connect_device()
            self.assertEqual(snap["connection_state"], "CONNECTED")
            self.assertEqual(snap["protocol"]["negotiated_version"], "1.0.0")
            self.assertIsNone(snap["dfu_status"])

            trace = await orch.run_interaction(
                source="simulated_device",
                sample_id="status_query_zh",
                provider="mock_deterministic",
            )
            self.assertEqual(trace.status, "OK", f"Legacy v1.0.0 compat failed: {trace.to_dict()}")
            self.assertEqual(trace.device_request_frame["protocol_version"], "1.0.0")
            self.assertTrue(trace.device_delivery_ack["delivered"])
            await orch.disconnect_device()
        finally:
            legacy_sim.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
