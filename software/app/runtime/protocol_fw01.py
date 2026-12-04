"""Agent 2 (FW-01) unified device protocol v1.0.0 wire client and port adapter.

Consumes `interfaces/device_protocol/DEVICE_PROTOCOL.json` maintained solely by Agent 2
on `agent/fw-01` (pinned commit recorded in `software/app/PROTOCOL_DEPENDENCY.json`).
Does NOT modify or independently redefine the protocol.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import http.client
import json
import os
import socket
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import RuntimeConfig
from .protocol_port import (
    DeviceConnectionState,
    DeviceInteractionReply,
    DeviceInteractionRequest,
    DeviceProtocolPort,
    DeviceStatusSnapshot,
    DeviceTransportError,
    ProtocolDependencyInfo,
)

DEFAULT_SIM_SHARED_SECRET = "zyd-halo-a0-sim-dev-secret-do-not-use-in-prod"
MAX_BLE_TEXT_UTF8_BYTES = 512
MAX_BLE_INLINE_AUDIO_BYTES = 512


def load_protocol_dependency_manifest() -> Dict[str, Any]:
    manifest_path = RuntimeConfig.app_root() / "PROTOCOL_DEPENDENCY.json"
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def _verify_file_sha256(path: Path, expected_sha256: str) -> None:
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected_sha256:
        raise RuntimeError(
            f"Agent 2 artifact digest mismatch for {path}: expected {expected_sha256}, got {actual}"
        )


def resolve_agent2_protocol_dir(
    *,
    explicit_dir: Optional[str] = None,
    allow_git_extract: bool = True,
) -> Tuple[Path, Optional[tempfile.TemporaryDirectory[str]]]:
    """Locate Agent 2's read-only `interfaces/device_protocol` directory and verify digests.

    Search order:
      1. `explicit_dir` or `HALO_PROTOCOL_DIR` environment variable
      2. `<repo_root>/interfaces/device_protocol` (once `agent/fw-01` is merged into repo)
      3. Read-only extraction from git commit pinned in `PROTOCOL_DEPENDENCY.json`
         (strictly into a temporary runtime directory; never committed into `software/app/`).
    """
    manifest = load_protocol_dependency_manifest()
    verified_files: Dict[str, Dict[str, Any]] = manifest["verified_artifacts"]
    commit = manifest["source_commit"]

    candidates: List[Path] = []
    if explicit_dir:
        candidates.append(Path(explicit_dir))
    env_dir = os.environ.get("HALO_PROTOCOL_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    repo_root = RuntimeConfig.app_root().parent.parent
    candidates.append(repo_root / "interfaces" / "device_protocol")

    for cand in candidates:
        proto_file = cand / "DEVICE_PROTOCOL.json"
        sim_file = cand / "simulator" / "mock_glasses_device.py"
        vec_file = cand / "test_vectors" / "protocol_vectors.json"
        if proto_file.is_file() and sim_file.is_file() and vec_file.is_file():
            for rel_path, meta in verified_files.items():
                sub = Path(rel_path).relative_to("interfaces/device_protocol")
                target = cand / sub
                if target.is_file():
                    _verify_file_sha256(target, meta["sha256"])
            return cand, None

    if not allow_git_extract:
        raise FileNotFoundError(
            "Agent 2 interfaces/device_protocol not found locally and git extraction disabled."
        )

    # Read-only extraction from pinned git commit (must exist in local git objects)
    temp_dir = tempfile.TemporaryDirectory(prefix="zyd_halo_fw01_ro_")
    proto_root = Path(temp_dir.name) / "interfaces" / "device_protocol"
    try:
        for rel_path, meta in verified_files.items():
            blob = subprocess.check_output(
                ["git", "-C", str(repo_root), "cat-file", "blob", f"{commit}:{rel_path}"],
                stderr=subprocess.PIPE,
            )
            actual_sha = hashlib.sha256(blob).hexdigest()
            if actual_sha != meta["sha256"]:
                raise RuntimeError(
                    f"Git blob SHA-256 mismatch for {commit}:{rel_path}: "
                    f"expected {meta['sha256']}, got {actual_sha}"
                )
            out_path = Path(temp_dir.name) / rel_path
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(blob)
        return proto_root, temp_dir
    except Exception as exc:
        temp_dir.cleanup()
        raise FileNotFoundError(
            f"Unable to locate Agent 2 protocol artifacts for commit {commit}: {exc}"
        ) from exc


def truncate_utf8_bytes(text: str, max_bytes: int = MAX_BLE_TEXT_UTF8_BYTES) -> str:
    """Safely truncate a UTF-8 string so its encoded length never exceeds `max_bytes`."""
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text
    ellipsis = "…"
    budget = max(0, max_bytes - len(ellipsis.encode("utf-8")))
    cut = encoded[:budget]
    while cut:
        try:
            return cut.decode("utf-8") + ellipsis
        except UnicodeDecodeError:
            cut = cut[:-1]
    return ellipsis


class Fw01WireClient:
    """Strict wire-level client for Agent 2's `zyd.halo.device_protocol` v1.0.0."""

    def __init__(
        self,
        *,
        ble_host: str = "127.0.0.1",
        ble_port: int = 18761,
        wifi_host: str = "127.0.0.1",
        wifi_port: int = 18762,
        shared_secret: str = DEFAULT_SIM_SHARED_SECRET,
        protocol_version: str = "1.0.0",
        client_id: str = "zyd-halo-sw01-app",
        socket_timeout_sec: float = 3.0,
    ) -> None:
        self.ble_host = ble_host
        self.ble_port = ble_port
        self.wifi_host = wifi_host
        self.wifi_port = wifi_port
        self.shared_secret = shared_secret
        self.protocol_version = protocol_version
        self.client_id = client_id
        self.socket_timeout_sec = socket_timeout_sec

        self._lock = threading.RLock()
        self._sock: Optional[socket.socket] = None
        self._buf = bytearray()
        self._req_id = 0
        self._seq = 0
        self.session_id: Optional[str] = None
        self.session_epoch: int = 0
        self.device_id: Optional[str] = None
        self.firmware_version: Optional[str] = None
        self.events: List[Dict[str, Any]] = []

    @property
    def is_socket_open(self) -> bool:
        return self._sock is not None

    def http_json(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, Any]]:
        conn = http.client.HTTPConnection(
            self.wifi_host, self.wifi_port, timeout=self.socket_timeout_sec
        )
        try:
            req_headers = dict(headers or {})
            raw_body: Optional[bytes] = None
            if body is not None:
                raw_body = json.dumps(body, ensure_ascii=False).encode("utf-8")
                req_headers.setdefault("Content-Type", "application/json")
            conn.request(method, path, body=raw_body, headers=req_headers)
            resp = conn.getresponse()
            data = resp.read()
            parsed = json.loads(data.decode("utf-8")) if data else {}
            return resp.status, parsed
        finally:
            conn.close()

    def discover(self) -> Dict[str, Any]:
        status, body = self.http_json("GET", "/v1/discovery")
        if status != 200:
            raise DeviceTransportError("DISCOVERY_FAILED", f"HTTP {status} from /v1/discovery")
        if body.get("protocol_id") != "zyd.halo.device_protocol":
            raise DeviceTransportError(
                "PROTOCOL_ID_MISMATCH", f"Unexpected protocol_id: {body.get('protocol_id')}"
            )
        return body

    def connect_tcp(self) -> None:
        with self._lock:
            self.close_tcp()
            sock = socket.create_connection(
                (self.ble_host, self.ble_port), timeout=self.socket_timeout_sec
            )
            sock.settimeout(self.socket_timeout_sec)
            self._sock = sock
            self._buf.clear()

    def close_tcp(self) -> None:
        with self._lock:
            if self._sock is not None:
                try:
                    self._sock.close()
                except OSError:
                    pass
                self._sock = None
            self._buf.clear()
            self.session_id = None

    def send_raw_line(self, raw: bytes) -> Dict[str, Any]:
        with self._lock:
            if self._sock is None:
                raise DeviceTransportError("DEVICE_DISCONNECTED", "BLE control TCP socket is closed.")
            try:
                self._sock.sendall(raw)
                return self._read_next_response_locked()
            except (OSError, ConnectionError, socket.timeout) as exc:
                self.close_tcp()
                raise DeviceTransportError("DEVICE_DISCONNECTED", f"BLE control link lost: {exc}") from exc

    def send_request(
        self,
        op: str,
        payload: Dict[str, Any],
        *,
        channel: str = "ble_control",
        request_id: Optional[int] = None,
        protocol_version: Optional[str] = None,
        session_id: Optional[str] = None,
        session_epoch: Optional[int] = None,
        use_explicit_session_id: bool = False,
    ) -> Dict[str, Any]:
        with self._lock:
            self._seq += 1
            if request_id is None:
                self._req_id += 1
                rid = self._req_id
            else:
                rid = request_id
                self._req_id = max(self._req_id, rid)
            env = {
                "protocol_version": protocol_version or self.protocol_version,
                "msg_type": "request",
                "channel": channel,
                "request_id": rid,
                "seq": self._seq,
                "session_id": session_id if use_explicit_session_id else self.session_id,
                "session_epoch": self.session_epoch if session_epoch is None else session_epoch,
                "timestamp_ms": int(time.monotonic() * 1000),
                "op": op,
                "payload": payload,
            }
            raw = (json.dumps(env, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
            return self.send_raw_line(raw)

    def _read_next_response_locked(self) -> Dict[str, Any]:
        assert self._sock is not None
        while True:
            while b"\n" not in self._buf:
                chunk = self._sock.recv(4096)
                if not chunk:
                    raise ConnectionError("Simulated glasses closed BLE control socket.")
                self._buf.extend(chunk)
            nl = self._buf.index(b"\n")
            line = bytes(self._buf[:nl])
            del self._buf[: nl + 1]
            if not line.strip():
                continue
            msg = json.loads(line.decode("utf-8"))
            if msg.get("msg_type") == "event":
                self.events.append(msg)
                continue
            return msg

    def drain_events(self, wait_ms: int = 80) -> List[Dict[str, Any]]:
        """Non-blockingly read any queued async events emitted by the simulated glasses."""
        with self._lock:
            if self._sock is None:
                return []
            prev_timeout = self._sock.gettimeout()
            self._sock.settimeout(max(0.01, wait_ms / 1000.0))
            try:
                while True:
                    try:
                        chunk = self._sock.recv(4096)
                        if not chunk:
                            self.close_tcp()
                            break
                        self._buf.extend(chunk)
                    except socket.timeout:
                        break
                    except OSError:
                        self.close_tcp()
                        break
                while b"\n" in self._buf:
                    nl = self._buf.index(b"\n")
                    line = bytes(self._buf[:nl])
                    del self._buf[: nl + 1]
                    if not line.strip():
                        continue
                    msg = json.loads(line.decode("utf-8"))
                    if msg.get("msg_type") == "event":
                        self.events.append(msg)
            finally:
                if self._sock is not None:
                    self._sock.settimeout(prev_timeout)
            return list(self.events)

    def hello_and_authenticate(self) -> Dict[str, Any]:
        hello = self.send_request(
            "hello",
            {
                "client_id": self.client_id,
                "client_version": "0.1.0-sw01",
                "min_protocol_version": "1.0.0",
                "max_protocol_version": "1.9.0",
                "requested_features": ["a0_voice", "a0_4bat_telemetry"],
            },
            session_id=None,
            session_epoch=0,
            use_explicit_session_id=True,
        )
        if hello.get("status") != "ok":
            err = hello.get("error") or {}
            raise DeviceTransportError(
                err.get("name", "HELLO_FAILED"), err.get("message", f"hello failed: {hello}")
            )
        h_payload = hello["payload"]
        self.device_id = h_payload.get("device_id")
        self.firmware_version = h_payload.get("firmware_version")
        self.session_epoch = int(h_payload["session_epoch"])

        challenge = self.send_request(
            "auth.challenge",
            {"client_id": self.client_id},
            session_id=None,
            session_epoch=self.session_epoch,
            use_explicit_session_id=True,
        )
        if challenge.get("status") != "ok":
            err = challenge.get("error") or {}
            raise DeviceTransportError(
                err.get("name", "AUTH_CHALLENGE_FAILED"),
                err.get("message", f"auth.challenge failed: {challenge}"),
            )
        nonce = challenge["payload"]["nonce"]
        proof = hmac.new(
            self.shared_secret.encode("utf-8"),
            f"{nonce}|{self.client_id}|{self.protocol_version}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        verify = self.send_request(
            "auth.verify",
            {"client_id": self.client_id, "nonce": nonce, "proof_hmac": proof},
            session_id=None,
            session_epoch=self.session_epoch,
            use_explicit_session_id=True,
        )
        if verify.get("status") != "ok":
            err = verify.get("error") or {}
            raise DeviceTransportError(
                err.get("name", "AUTH_VERIFY_FAILED"),
                err.get("message", f"auth.verify failed: {verify}"),
            )
        v_payload = verify["payload"]
        self.session_id = v_payload["session_id"]
        self.session_epoch = int(v_payload["session_epoch"])
        return {"hello": h_payload, "auth": v_payload}


class Fw01ProtocolPort(DeviceProtocolPort):
    """Concrete DeviceProtocolPort bound to Agent 2's v1.0.0 simulated glasses device."""

    def __init__(
        self,
        *,
        ble_host: str = "127.0.0.1",
        ble_port: int = 18761,
        wifi_host: str = "127.0.0.1",
        wifi_port: int = 18762,
        shared_secret: str = DEFAULT_SIM_SHARED_SECRET,
    ) -> None:
        manifest = load_protocol_dependency_manifest()
        proto_meta = manifest["verified_artifacts"]["interfaces/device_protocol/DEVICE_PROTOCOL.json"]
        self._dep = ProtocolDependencyInfo(
            source_branch=manifest["source_branch"],
            source_path="interfaces/device_protocol/DEVICE_PROTOCOL.json",
            source_commit=manifest["source_commit"],
            protocol_version=manifest["protocol_version"],
            protocol_sha256=proto_meta["sha256"],
            bound=True,
            status="BOUND",
            note=f"Bound to Agent 2 protocol v{manifest['protocol_version']} @ {manifest['source_commit'][:12]}",
        )
        self.client = Fw01WireClient(
            ble_host=ble_host,
            ble_port=ble_port,
            wifi_host=wifi_host,
            wifi_port=wifi_port,
            shared_secret=shared_secret,
            protocol_version=manifest["protocol_version"],
        )
        self._snapshot = DeviceStatusSnapshot(
            connection_state=DeviceConnectionState.DISCONNECTED,
            transport_kind=f"fw01_ble_ndjson({ble_host}:{ble_port})",
            protocol=self._dep,
        )
        self._last_device_req_num = 0
        self._logs: List[Dict[str, Any]] = []

    def _log(self, direction: str, op: str, detail: Dict[str, Any]) -> None:
        self._logs.append(
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "direction": direction,
                "op": op,
                "detail": detail,
            }
        )
        if len(self._logs) > 100:
            del self._logs[:-100]

    def status(self) -> DeviceStatusSnapshot:
        if (
            self._snapshot.connection_state == DeviceConnectionState.CONNECTED
            and not self.client.is_socket_open
        ):
            self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
        return self._snapshot

    def _parse_endpoint(self, endpoint: Optional[str]) -> None:
        if not endpoint:
            return
        # Accept formats: "127.0.0.1:18761" or "127.0.0.1:18761,18762"
        parts = endpoint.split(",")
        host_port = parts[0].strip()
        if ":" in host_port:
            host, port_s = host_port.rsplit(":", 1)
            self.client.ble_host = host
            self.client.ble_port = int(port_s)
            self.client.wifi_host = host
        if len(parts) > 1 and parts[1].strip().isdigit():
            self.client.wifi_port = int(parts[1].strip())
        self._snapshot.transport_kind = (
            f"fw01_ble_ndjson({self.client.ble_host}:{self.client.ble_port})"
        )

    async def connect(self, endpoint: Optional[str] = None) -> DeviceStatusSnapshot:
        self._parse_endpoint(endpoint)
        self._snapshot.connection_state = DeviceConnectionState.CONNECTING
        self._snapshot.last_error = None
        try:
            return await asyncio.to_thread(self._connect_sync)
        except Exception as exc:
            self._snapshot.connection_state = DeviceConnectionState.ERROR
            self._snapshot.last_error = str(exc)
            if isinstance(exc, DeviceTransportError):
                raise
            raise DeviceTransportError("CONNECT_FAILED", str(exc)) from exc

    def _connect_sync(self) -> DeviceStatusSnapshot:
        disc = self.client.discover()
        self._log("rx", "discovery", {"device_id": disc.get("device_id"), "version": disc.get("protocol_version")})
        self.client.connect_tcp()
        handshake = self.client.hello_and_authenticate()
        self._log("tx/rx", "hello+auth", {"session_epoch": self.client.session_epoch})

        st = self.client.send_request("device.status.get", {"include_cells": True, "include_thermal": True})
        if st.get("status") != "ok":
            raise DeviceTransportError("STATUS_FAILED", f"device.status.get failed: {st}")
        st_payload = st["payload"]
        battery_pct = (st_payload.get("battery_system") or {}).get("aggregate_soc_pct")
        self._snapshot.connection_state = DeviceConnectionState.CONNECTED
        self._snapshot.device_id = handshake["hello"].get("device_id")
        self._snapshot.firmware_version = handshake["hello"].get("firmware_version")
        self._snapshot.battery_pct = int(battery_pct) if battery_pct is not None else None
        self._snapshot.last_heartbeat_utc = datetime.now(timezone.utc).isoformat()
        self._snapshot.last_error = None
        return self._snapshot

    async def disconnect(self) -> DeviceStatusSnapshot:
        return await asyncio.to_thread(self._disconnect_sync)

    def _disconnect_sync(self) -> DeviceStatusSnapshot:
        if self.client.is_socket_open and self.client.session_id:
            try:
                resp = self.client.send_request("session.disconnect", {"reason": "app_user_disconnect"})
                self._log("tx/rx", "session.disconnect", {"status": resp.get("status")})
            except Exception:
                pass
        self.client.close_tcp()
        self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
        return self._snapshot

    async def trigger_simulated_request(
        self,
        *,
        request_id: str,
        prompt_text: Optional[str] = None,
        sample_id: Optional[str] = None,
        audio_wav_bytes: Optional[bytes] = None,
        language: str = "zh-CN",
    ) -> DeviceInteractionRequest:
        if self.status().connection_state != DeviceConnectionState.CONNECTED:
            raise DeviceTransportError("DEVICE_DISCONNECTED", "Simulated glasses device is not connected.")
        try:
            return await asyncio.to_thread(
                self._trigger_request_sync,
                request_id,
                prompt_text,
                sample_id,
                audio_wav_bytes,
                language,
            )
        except DeviceTransportError:
            self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
            raise

    def _trigger_request_sync(
        self,
        request_id: str,
        prompt_text: Optional[str],
        sample_id: Optional[str],
        audio_wav_bytes: Optional[bytes],
        language: str,
    ) -> DeviceInteractionRequest:
        # 1. Sync explicit microphone consent to simulated device
        consent_resp = self.client.send_request(
            "privacy.consent.set", {"granted": True, "scope": ["microphone"]}
        )
        if consent_resp.get("status") != "ok":
            err = consent_resp.get("error") or {}
            raise DeviceTransportError(
                err.get("name", "CONSENT_SYNC_FAILED"),
                err.get("message", f"privacy.consent.set failed: {consent_resp}"),
            )

        # 2. Trigger simulated glasses physical short-press button via simulator harness
        prev_evt_count = len(self.client.events)
        btn_status, btn_body = self.client.http_json("POST", "/v1/sim/button", {"action": "short_press"})
        if btn_status != 200 or not btn_body.get("ok"):
            raise DeviceTransportError("SIM_BUTTON_FAILED", f"POST /v1/sim/button failed: {btn_status} {btn_body}")

        # 3. Start bounded <=16kbps BLE control voice stream per Agent 2 protocol channel separation
        v_start = self.client.send_request(
            "voice.request.start",
            {
                "intent": "assistant",
                "codec": "opus_16k",
                "bitrate_kbps": 16,
                "sample_rate_hz": 16000,
                "frame_ms": 20,
                "max_duration_ms": 8000,
                "preferred_channel": "ble_control",
            },
        )
        if v_start.get("status") != "ok":
            err = v_start.get("error") or {}
            raise DeviceTransportError(
                err.get("name", "VOICE_START_FAILED"),
                err.get("message", f"voice.request.start failed: {v_start}"),
            )
        stream_id = v_start["payload"]["stream_id"]
        self._last_device_req_num = int(v_start["request_id"])

        # Send a strictly <=512B low-bitrate Opus control packet descriptor (never raw 16kHz PCM over BLE!)
        descriptor_bytes = json.dumps(
            {
                "sw01_req": request_id,
                "sample_id": sample_id,
                "audio_sha256_prefix": hashlib.sha256(audio_wav_bytes).hexdigest()[:16]
                if audio_wav_bytes
                else None,
            },
            separators=(",", ":"),
        ).encode("utf-8")[:MAX_BLE_INLINE_AUDIO_BYTES]
        v_chunk = self.client.send_request(
            "voice.audio.chunk",
            {
                "stream_id": stream_id,
                "chunk_seq": 1,
                "codec": "opus_16k",
                "data_b64": base64.b64encode(descriptor_bytes).decode("ascii"),
                "is_final": True,
            },
        )
        if v_chunk.get("status") != "ok":
            err = v_chunk.get("error") or {}
            raise DeviceTransportError(
                err.get("name", "VOICE_CHUNK_FAILED"),
                err.get("message", f"voice.audio.chunk failed: {v_chunk}"),
            )

        v_stop = self.client.send_request(
            "voice.request.stop", {"stream_id": stream_id, "reason": "user_done"}
        )
        if v_stop.get("status") != "ok":
            err = v_stop.get("error") or {}
            raise DeviceTransportError(
                err.get("name", "VOICE_STOP_FAILED"),
                err.get("message", f"voice.request.stop failed: {v_stop}"),
            )

        # Refresh device battery telemetry and capture async button event
        st = self.client.send_request("device.status.get", {"include_cells": True, "include_thermal": True})
        if st.get("status") == "ok":
            bs = (st["payload"].get("battery_system") or {})
            if bs.get("aggregate_soc_pct") is not None:
                self._snapshot.battery_pct = int(bs["aggregate_soc_pct"])
            self._snapshot.last_heartbeat_utc = datetime.now(timezone.utc).isoformat()

        self.client.drain_events(wait_ms=60)
        new_events = self.client.events[prev_evt_count:]
        btn_events = [e for e in new_events if e.get("op") == "event.button.pressed"]

        self._snapshot.device_events_received += 1
        frame_summary = {
            "protocol_version": self.client.protocol_version,
            "session_epoch": self.client.session_epoch,
            "device_request_id": self._last_device_req_num,
            "stream_id": stream_id,
            "assigned_channel": v_start["payload"]["assigned_channel"],
            "codec": v_start["payload"]["codec"],
            "acked_bytes": v_chunk["payload"]["total_bytes"],
            "button_event_received": bool(btn_events),
            "button_event": btn_events[-1] if btn_events else None,
        }
        self._log("rx", "simulated_voice_request", frame_summary)

        return DeviceInteractionRequest(
            request_id=request_id,
            device_id=self._snapshot.device_id or "zyd-halo-a0-sim-001",
            trigger_source="glasses_button_short_press",
            prompt_text=prompt_text,
            audio_wav_bytes=audio_wav_bytes,
            sample_id=sample_id,
            language=language,
            raw_protocol_frame=frame_summary,
        )

    async def send_ai_response(self, reply: DeviceInteractionReply) -> Dict[str, Any]:
        if self.status().connection_state != DeviceConnectionState.CONNECTED:
            raise DeviceTransportError("DEVICE_DISCONNECTED", "Cannot deliver AI reply; device disconnected.")
        try:
            return await asyncio.to_thread(self._send_ai_response_sync, reply)
        except DeviceTransportError:
            self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
            raise

    def _send_ai_response_sync(self, reply: DeviceInteractionReply) -> Dict[str, Any]:
        prev_evt_count = len(self.client.events)
        text_for_ble = truncate_utf8_bytes(reply.hud_text or reply.speech_text or reply.status, MAX_BLE_TEXT_UTF8_BYTES)
        modality = "text" if reply.status == "OK" else "action_cue"
        a0_fallback = "audio_tts" if reply.status == "OK" else "cue_tone"

        resp = self.client.send_request(
            "ai.result.deliver",
            {
                "turn_id": reply.request_id,
                "in_reply_to_request_id": max(1, self._last_device_req_num),
                "modality": modality,
                "priority": "normal" if reply.status == "OK" else "urgent",
                "language": "zh-CN",
                "text_utf8": text_for_ble,
                "a0_fallback": a0_fallback,
            },
        )
        if resp.get("status") != "ok":
            err = resp.get("error") or {}
            raise DeviceTransportError(
                err.get("name", "AI_DELIVER_FAILED"),
                err.get("message", f"ai.result.deliver failed: {resp}"),
            )
        self.client.drain_events(wait_ms=60)
        new_events = self.client.events[prev_evt_count:]
        playback_events = [e for e in new_events if e.get("op") == "event.ai.playback_done"]

        self._snapshot.responses_delivered += 1
        ack = {
            "delivered": True,
            "protocol_version": resp.get("protocol_version"),
            "session_epoch": resp.get("session_epoch"),
            "turn_id": resp["payload"]["turn_id"],
            "accepted": resp["payload"]["accepted"],
            "rendered_modality": resp["payload"]["rendered_modality"],
            "fallback_applied": resp["payload"]["fallback_applied"],
            "queue_depth": resp["payload"]["queue_depth"],
            "playback_done_event_received": bool(playback_events),
        }
        self._log("tx/rx", "ai.result.deliver", ack)
        return ack

    def get_device_log(self) -> List[Dict[str, Any]]:
        return list(self._logs)


def build_default_fw01_port(config: Optional[RuntimeConfig] = None) -> Fw01ProtocolPort:
    ble_host = os.environ.get("HALO_SIM_BLE_HOST", "127.0.0.1")
    ble_port = int(os.environ.get("HALO_SIM_BLE_PORT", "18761"))
    wifi_host = os.environ.get("HALO_SIM_WIFI_HOST", "127.0.0.1")
    wifi_port = int(os.environ.get("HALO_SIM_WIFI_PORT", "18762"))
    secret = os.environ.get("HALO_SIM_SHARED_SECRET", DEFAULT_SIM_SHARED_SECRET)
    return Fw01ProtocolPort(
        ble_host=ble_host,
        ble_port=ble_port,
        wifi_host=wifi_host,
        wifi_port=wifi_port,
        shared_secret=secret,
    )
