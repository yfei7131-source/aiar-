"""Agent 2 (FW-01) unified device protocol v1.0.0+ compatible adapter (SW-02).

Consumes `interfaces/device_protocol/DEVICE_PROTOCOL.json` solely maintained by Agent 2
(`agent/fw-01` @ `d1ba1449fa435f36ee101dd908352f36471622d5`).
SW-02 additions (strictly compliant with v1.x compatibility rules, NO private fields):
- Backward-compatible v1.x negotiation (ignores additive optional fields).
- Full 4-battery & 6-zone thermal telemetry parser with explicit unmeasurable/unknown flags.
- Complete Agent 2 error-code taxonomy (`0`, `1001`-`1604`) with retryability metadata.
- Flow control: envelope/chunk byte guards, queue-depth tracking, 1202/1204 backpressure.
- Exception recovery: `session.heartbeat` miss tracking, exponential backoff reconnect
  (`[500, 1000, 2000, 4000, 5000] ms`), `1104 ERR_STALE_SESSION_EPOCH` auto-recovery,
  and `voice.request.cancel` / `ai.result.cancel` support.
- Strict log sanitization via `runtime.security.sanitize_obj`.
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
    BatteryCellTelemetry,
    CellObservabilityState,
    DeviceConnectionState,
    DeviceInteractionReply,
    DeviceInteractionRequest,
    DeviceProtocolPort,
    DeviceStatusSnapshot,
    DeviceTransportError,
    FlowControlMetrics,
    FourBatterySystemTelemetry,
    ProtocolDependencyInfo,
    ThermalTelemetry,
)
from .security import sanitize_obj, sanitize_text

DEFAULT_SIM_SHARED_SECRET = "zyd-halo-a0-sim-dev-secret-do-not-use-in-prod"
MAX_BLE_ENVELOPE_BYTES = 2048
MAX_BLE_TEXT_UTF8_BYTES = 512
MAX_BLE_INLINE_AUDIO_BYTES = 512
DEFAULT_RECONNECT_BACKOFF_MS = [500, 1000, 2000, 4000, 5000]

# Exact error-code catalog aligned with Agent 2 `DEVICE_PROTOCOL.json` v1.0.0
PROTOCOL_ERROR_CATALOG: Dict[int, Dict[str, Any]] = {
    0: {"name": "OK", "retryable": False, "category": "ok"},
    1001: {"name": "ERR_MALFORMED_FRAME", "retryable": False, "category": "frame"},
    1002: {"name": "ERR_INVALID_FIELD", "retryable": False, "category": "frame"},
    1003: {"name": "ERR_PROTOCOL_VERSION_UNSUPPORTED", "retryable": False, "category": "version"},
    1004: {"name": "ERR_UNSUPPORTED_OP", "retryable": False, "category": "version"},
    1005: {"name": "ERR_CHANNEL_NOT_ALLOWED", "retryable": False, "category": "channel"},
    1006: {"name": "ERR_PAYLOAD_TOO_LARGE", "retryable": False, "category": "channel"},
    1101: {"name": "ERR_AUTH_REQUIRED", "retryable": False, "category": "auth"},
    1102: {"name": "ERR_AUTH_FAILED", "retryable": True, "category": "auth"},
    1103: {"name": "ERR_AUTH_NONCE_INVALID", "retryable": True, "category": "auth"},
    1104: {"name": "ERR_STALE_SESSION_EPOCH", "retryable": True, "category": "session"},
    1105: {"name": "ERR_SESSION_EXPIRED", "retryable": True, "category": "session"},
    1106: {"name": "ERR_BLE_ENCRYPTION_REQUIRED", "retryable": True, "category": "auth"},
    1201: {"name": "ERR_INVALID_STATE", "retryable": True, "category": "state"},
    1202: {"name": "ERR_DEVICE_BUSY", "retryable": True, "category": "flow_control"},
    1203: {"name": "ERR_DUPLICATE_REQUEST_ID", "retryable": False, "category": "session"},
    1204: {"name": "ERR_QUEUE_FULL", "retryable": True, "category": "flow_control"},
    1205: {"name": "ERR_TIMEOUT", "retryable": True, "category": "timeout"},
    1301: {"name": "ERR_NO_CONSENT", "retryable": False, "category": "privacy"},
    1302: {"name": "ERR_PRIVACY_UNVERIFIED", "retryable": False, "category": "privacy"},
    1303: {"name": "ERR_PAIRING_WINDOW_REQUIRED", "retryable": True, "category": "privacy"},
    1401: {"name": "ERR_LOW_BATTERY_LOCKOUT", "retryable": True, "category": "safety_power"},
    1402: {"name": "ERR_THERMAL_THROTTLED", "retryable": True, "category": "safety_thermal"},
    1403: {"name": "ERR_WET_STATE_FAULT", "retryable": False, "category": "safety_wet"},
    1404: {"name": "ERR_HW_BATTERY_PROTECTION", "retryable": False, "category": "safety_power"},
    1405: {"name": "ERR_POWER_MODE_LOCKED", "retryable": False, "category": "safety_power"},
    1406: {"name": "ERR_HW_UNFROZEN", "retryable": False, "category": "hardware"},
    1501: {"name": "ERR_CHANNEL_BANDWIDTH_EXCEEDED", "retryable": False, "category": "channel"},
    1502: {"name": "ERR_MEDIA_SESSION_NOT_OPEN", "retryable": True, "category": "media"},
    1503: {"name": "ERR_CAMERA_FAILED", "retryable": True, "category": "media"},
    1504: {"name": "ERR_AUDIO_STREAM_NOT_FOUND", "retryable": False, "category": "media"},
    1505: {"name": "ERR_WIFI_START_FAILED", "retryable": True, "category": "media"},
    1506: {"name": "ERR_FRAME_NOT_FOUND", "retryable": False, "category": "media"},
    1507: {"name": "ERR_INVALID_RANGE", "retryable": False, "category": "media"},
    1508: {"name": "ERR_MEDIA_REVOKED", "retryable": False, "category": "media"},
    1601: {"name": "ERR_OTA_NOT_PREPARED", "retryable": False, "category": "ota"},
    1602: {"name": "ERR_OTA_IMAGE_TOO_LARGE", "retryable": False, "category": "ota"},
    1603: {"name": "ERR_OTA_DIGEST_MISMATCH", "retryable": True, "category": "ota"},
    1604: {"name": "ERR_OTA_LOW_BATTERY", "retryable": True, "category": "ota"},
}

HW_PROT_BIT_LABELS: List[Tuple[int, str]] = [
    (0x01, "OV"),
    (0x02, "UV"),
    (0x04, "OC"),
    (0x08, "SC"),
    (0x10, "REV_BLOCK"),
    (0x20, "WET_CUTOFF"),
]

EXPECTED_BATTERY_SLOTS: List[Tuple[str, str]] = [
    ("right_base", "base"),
    ("right_detachable", "detachable"),
    ("left_base", "base"),
    ("left_detachable", "detachable"),
]


def decode_hw_prot_flags(flags: int) -> List[str]:
    return [label for bit, label in HW_PROT_BIT_LABELS if flags & bit]


def parse_device_telemetry(
    status_payload: Dict[str, Any],
    *,
    hardware_frozen: bool,
    simulated: bool,
) -> Tuple[FourBatterySystemTelemetry, ThermalTelemetry, List[str]]:
    """Parse 4-battery + 6-zone thermal telemetry while marking unmeasurable/unknown items."""
    raw_bs = status_payload.get("battery_system") or {}
    raw_cells_list = raw_bs.get("cells") or []
    raw_by_slot: Dict[str, Dict[str, Any]] = {
        str(c.get("slot")): c for c in raw_cells_list if isinstance(c, dict) and c.get("slot")
    }

    unmeasurable_fields: List[str] = []
    battery_notes: List[str] = []
    cells: List[BatteryCellTelemetry] = []

    if not hardware_frozen or simulated:
        unmeasurable_fields.append(
            "hardware_frozen=false: telemetry originates from simulated/unfrozen device (not physical A0 PCB)"
        )
        battery_notes.append(
            "HW-DEP-03: 4电芯与2颗BQ27427电量计硬件映射待 contracts/HARDWARE_INTERFACE.json 冻结确认 (WAIT_HARDWARE_INTERFACE)"
        )

    if status_payload.get("privacy_hw_interlock_verified") is not True:
        unmeasurable_fields.append("privacy_hw_interlock_verified=false (物理隐私LED互锁未验证)")

    for slot, default_role in EXPECTED_BATTERY_SLOTS:
        c = raw_by_slot.get(slot)
        if c is None:
            cells.append(
                BatteryCellTelemetry(
                    slot=slot,
                    role=default_role,
                    present=None,
                    observability=CellObservabilityState.UNKNOWN_UNMEASURABLE,
                    note="未上报该电芯槽位遥测（未知/不可测）",
                )
            )
            unmeasurable_fields.append(f"battery.{slot}: missing from telemetry")
            continue

        present = c.get("present")
        role = str(c.get("role") or default_role)
        hw_flags = int(c.get("hw_prot_flags") or 0)
        prot_labels = decode_hw_prot_flags(hw_flags)

        if present is False:
            # Never display stale or fabricated voltage/SOC for an unseated detachable battery
            cells.append(
                BatteryCellTelemetry(
                    slot=slot,
                    role=role,
                    present=False,
                    observability=CellObservabilityState.ABSENT_UNMEASURABLE,
                    voltage_mv=None,
                    current_ma=None,
                    soc_pct=None,
                    temp_c=None,
                    chemistry_max_mv=c.get("chemistry_max_mv"),
                    charging=False,
                    hw_prot_flags=hw_flags,
                    hw_prot_labels=prot_labels,
                    note="电池未装入 / 不可测（热插拔或未安装）",
                )
            )
            unmeasurable_fields.append(f"battery.{slot}: absent (unmeasurable)")
            continue

        v_mv = c.get("voltage_mv")
        i_ma = c.get("current_ma")
        soc = c.get("soc_pct")
        t_x10 = c.get("temp_c_x10")
        has_core_reading = v_mv is not None and soc is not None

        if not has_core_reading:
            obs = CellObservabilityState.UNKNOWN_UNMEASURABLE
            note = "电芯在位但电量计/ADC通道未映射或读数缺失（未知/不可测）"
            unmeasurable_fields.append(f"battery.{slot}: sensor reading missing (unknown)")
        elif simulated or not hardware_frozen:
            obs = CellObservabilityState.SIMULATOR_TELEMETRY
            note = "仿真器遥测值（非实体A0硬件实测）"
        else:
            obs = CellObservabilityState.MEASURED_HW
            note = "硬件实测值"

        cells.append(
            BatteryCellTelemetry(
                slot=slot,
                role=role,
                present=True if present is True else None,
                observability=obs,
                voltage_mv=int(v_mv) if v_mv is not None else None,
                current_ma=int(i_ma) if i_ma is not None else None,
                soc_pct=int(soc) if soc is not None else None,
                temp_c=(int(t_x10) / 10.0) if t_x10 is not None else None,
                chemistry_max_mv=int(c["chemistry_max_mv"]) if c.get("chemistry_max_mv") is not None else None,
                charging=bool(c["charging"]) if c.get("charging") is not None else None,
                hw_prot_flags=hw_flags,
                hw_prot_labels=prot_labels,
                note=note,
            )
        )

    battery_system = FourBatterySystemTelemetry(
        hw_protection_primary=raw_bs.get("hw_protection_primary"),
        pack_profile=raw_bs.get("pack_profile"),
        aggregate_soc_pct=int(raw_bs["aggregate_soc_pct"]) if raw_bs.get("aggregate_soc_pct") is not None else None,
        vsys_mv=int(raw_bs["vsys_mv"]) if raw_bs.get("vsys_mv") is not None else None,
        sw_cutoff_mv=int(raw_bs["sw_cutoff_mv"]) if raw_bs.get("sw_cutoff_mv") is not None else None,
        active_discharge_priority=raw_bs.get("active_discharge_priority"),
        hotswap_in_progress=raw_bs.get("hotswap_in_progress"),
        wet_cutoff_left=raw_bs.get("wet_cutoff_left"),
        wet_cutoff_right=raw_bs.get("wet_cutoff_right"),
        cells=cells,
        unmeasurable_notes=battery_notes,
    )

    raw_th = status_payload.get("thermal") or {}
    sl = raw_th.get("skin_left_c_x10")
    sr = raw_th.get("skin_right_c_x10")
    mc = raw_th.get("max_cell_c_x10")
    st_max = raw_th.get("skin_target_max_c_x10")
    th_obs = (
        "UNKNOWN_UNMEASURABLE"
        if (sl is None and sr is None and mc is None)
        else ("SIMULATOR_TELEMETRY" if (simulated or not hardware_frozen) else "MEASURED_HW")
    )
    if th_obs == "UNKNOWN_UNMEASURABLE":
        unmeasurable_fields.append("thermal: NTC readings missing (unknown)")
    thermal = ThermalTelemetry(
        governor_state=str(raw_th.get("governor_state") or "UNKNOWN"),
        skin_left_c=(int(sl) / 10.0) if sl is not None else None,
        skin_right_c=(int(sr) / 10.0) if sr is not None else None,
        max_cell_c=(int(mc) / 10.0) if mc is not None else None,
        skin_target_max_c=(int(st_max) / 10.0) if st_max is not None else None,
        observability=th_obs,
    )
    return battery_system, thermal, unmeasurable_fields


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
    verify_pinned_digests: bool = True,
) -> Tuple[Path, Optional[tempfile.TemporaryDirectory[str]]]:
    """Locate Agent 2's read-only `interfaces/device_protocol` directory without copying FW source."""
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
            if verify_pinned_digests:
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

    temp_dir = tempfile.TemporaryDirectory(prefix="zyd_halo_fw01_ro_")
    proto_root = Path(temp_dir.name) / "interfaces" / "device_protocol"
    try:
        for rel_path, meta in verified_files.items():
            blob = subprocess.check_output(
                ["git", "-C", str(repo_root), "cat-file", "blob", f"{commit}:{rel_path}"],
                stderr=subprocess.PIPE,
            )
            if verify_pinned_digests:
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


def _error_from_response(resp: Dict[str, Any], fallback_code: str) -> DeviceTransportError:
    err = resp.get("error") or {}
    code_num = err.get("code")
    cat = PROTOCOL_ERROR_CATALOG.get(int(code_num)) if isinstance(code_num, int) else None
    name = str(err.get("name") or (cat["name"] if cat else fallback_code))
    retryable = bool(err.get("retryable", cat["retryable"] if cat else False))
    msg = sanitize_text(str(err.get("message") or f"{resp.get('op')} failed: {name}"))
    return DeviceTransportError(
        name,
        msg,
        protocol_code=int(code_num) if isinstance(code_num, int) else None,
        retryable=retryable,
    )


class Fw01WireClient:
    """Strict v1.x wire-level client for Agent 2's `zyd.halo.device_protocol`."""

    def __init__(
        self,
        *,
        ble_host: str = "127.0.0.1",
        ble_port: int = 18761,
        wifi_host: str = "127.0.0.1",
        wifi_port: int = 18762,
        shared_secret: str = DEFAULT_SIM_SHARED_SECRET,
        protocol_version: str = "1.0.0",
        min_protocol_version: str = "1.0.0",
        max_protocol_version: str = "1.9.0",
        client_id: str = "zyd-halo-sw02-app",
        socket_timeout_sec: float = 3.0,
    ) -> None:
        self.ble_host = ble_host
        self.ble_port = ble_port
        self.wifi_host = wifi_host
        self.wifi_port = wifi_port
        self.shared_secret = shared_secret
        self.protocol_version = protocol_version
        self.negotiated_version = protocol_version
        self.min_protocol_version = min_protocol_version
        self.max_protocol_version = max_protocol_version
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
        self.hardware_stage: str = "A0_UNFROZEN_CANDIDATE"
        self.hardware_frozen: bool = False
        self.simulated: bool = True
        self.channel_limits: Dict[str, int] = {
            "ble_max_envelope_bytes": MAX_BLE_ENVELOPE_BYTES,
            "ble_max_audio_kbps": 16,
            "wifi_max_chunk_bytes": 16384,
        }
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
        self.simulated = bool(body.get("simulated", True))
        self.hardware_frozen = bool(body.get("hardware_frozen", False))
        self.hardware_stage = str(body.get("hardware_stage") or "A0_UNFROZEN_CANDIDATE")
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
                raise DeviceTransportError(
                    "DEVICE_DISCONNECTED", "BLE control TCP socket is closed.", retryable=True
                )
            try:
                self._sock.sendall(raw)
                return self._read_next_response_locked()
            except (OSError, ConnectionError, socket.timeout) as exc:
                self.close_tcp()
                raise DeviceTransportError(
                    "DEVICE_DISCONNECTED",
                    f"BLE control link lost: {sanitize_text(str(exc))}",
                    retryable=True,
                ) from exc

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
        enforce_ble_envelope_cap: bool = True,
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
                "protocol_version": protocol_version or self.negotiated_version,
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
            max_env = int(self.channel_limits.get("ble_max_envelope_bytes", MAX_BLE_ENVELOPE_BYTES))
            if enforce_ble_envelope_cap and channel == "ble_control" and len(raw) > max_env:
                raise DeviceTransportError(
                    "ERR_PAYLOAD_TOO_LARGE",
                    f"BLE control envelope {len(raw)}B exceeds max {max_env}B limit.",
                    protocol_code=1006,
                    retryable=False,
                )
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
        # Reset request_id counter cleanly per new handshake while preserving monotonic safety
        hello = self.send_request(
            "hello",
            {
                "client_id": self.client_id,
                "client_version": "0.2.0-sw02",
                "min_protocol_version": self.min_protocol_version,
                "max_protocol_version": self.max_protocol_version,
                "requested_features": ["a0_voice", "a0_4bat_telemetry"],
            },
            protocol_version=self.protocol_version,
            session_id=None,
            session_epoch=0,
            use_explicit_session_id=True,
        )
        if hello.get("status") != "ok":
            raise _error_from_response(hello, "HELLO_FAILED")
        h_payload = hello["payload"]
        negotiated = str(h_payload.get("negotiated_version") or self.protocol_version)
        if negotiated.split(".")[0] != self.protocol_version.split(".")[0]:
            raise DeviceTransportError(
                "ERR_PROTOCOL_VERSION_UNSUPPORTED",
                f"Incompatible negotiated major version: {negotiated}",
                protocol_code=1003,
                retryable=False,
            )
        self.negotiated_version = negotiated
        self.device_id = h_payload.get("device_id")
        self.firmware_version = h_payload.get("firmware_version")
        self.hardware_stage = str(h_payload.get("hardware_stage") or self.hardware_stage)
        self.hardware_frozen = bool(h_payload.get("hardware_frozen", False))
        self.session_epoch = int(h_payload["session_epoch"])
        if isinstance(h_payload.get("channel_limits"), dict):
            self.channel_limits.update(h_payload["channel_limits"])

        challenge = self.send_request(
            "auth.challenge",
            {"client_id": self.client_id},
            session_id=None,
            session_epoch=self.session_epoch,
            use_explicit_session_id=True,
        )
        if challenge.get("status") != "ok":
            raise _error_from_response(challenge, "AUTH_CHALLENGE_FAILED")
        nonce = challenge["payload"]["nonce"]
        proof = hmac.new(
            self.shared_secret.encode("utf-8"),
            f"{nonce}|{self.client_id}|{self.negotiated_version}".encode("utf-8"),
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
            raise _error_from_response(verify, "AUTH_VERIFY_FAILED")
        v_payload = verify["payload"]
        self.session_id = v_payload["session_id"]
        self.session_epoch = int(v_payload["session_epoch"])
        return {"hello": h_payload, "auth": v_payload}


class Fw01ProtocolPort(DeviceProtocolPort):
    """SW-02 protocol port bound to Agent 2's v1.0.0+ protocol & simulated glasses."""

    def __init__(
        self,
        *,
        ble_host: str = "127.0.0.1",
        ble_port: int = 18761,
        wifi_host: str = "127.0.0.1",
        wifi_port: int = 18762,
        shared_secret: str = DEFAULT_SIM_SHARED_SECRET,
        reconnect_backoff_ms: Optional[List[int]] = None,
    ) -> None:
        manifest = load_protocol_dependency_manifest()
        proto_meta = manifest["verified_artifacts"]["interfaces/device_protocol/DEVICE_PROTOCOL.json"]
        self._dep = ProtocolDependencyInfo(
            source_branch=manifest["source_branch"],
            source_path="interfaces/device_protocol/DEVICE_PROTOCOL.json",
            source_commit=manifest["source_commit"],
            protocol_version=manifest["protocol_version"],
            negotiated_version=manifest["protocol_version"],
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
        fc = FlowControlMetrics(
            reconnect_backoff_schedule_ms=list(reconnect_backoff_ms or DEFAULT_RECONNECT_BACKOFF_MS)
        )
        self._snapshot = DeviceStatusSnapshot(
            connection_state=DeviceConnectionState.DISCONNECTED,
            transport_kind=f"fw01_ble_ndjson({ble_host}:{ble_port})",
            protocol=self._dep,
            flow_control=fc,
            unmeasurable_fields=[
                "device_not_connected: battery/thermal telemetry unavailable until connected",
                "hardware_interface: WAIT_HARDWARE_INTERFACE",
            ],
        )
        self._last_device_req_num = 0
        self._active_voice_stream_id: Optional[str] = None
        self._logs: List[Dict[str, Any]] = []

    def _log(self, direction: str, op: str, detail: Dict[str, Any]) -> None:
        self._logs.append(
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "direction": direction,
                "op": op,
                "detail": sanitize_obj(detail),
            }
        )
        if len(self._logs) > 120:
            del self._logs[:-120]

    def _record_error(self, exc: DeviceTransportError) -> None:
        self._snapshot.last_error = sanitize_text(str(exc))
        self._snapshot.last_error_code = exc.protocol_code
        self._snapshot.last_error_name = exc.code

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

    def _apply_status_payload(self, st_payload: Dict[str, Any]) -> None:
        battery_system, thermal, unmeasurable = parse_device_telemetry(
            st_payload,
            hardware_frozen=self.client.hardware_frozen,
            simulated=self.client.simulated,
        )
        self._snapshot.fsm_state = str(st_payload.get("fsm_state") or "UNKNOWN")
        self._snapshot.power_mode = str(st_payload.get("power_mode") or "UNKNOWN")
        self._snapshot.power_budget_mw = (
            int(st_payload["power_budget_mw"]) if st_payload.get("power_budget_mw") is not None else None
        )
        self._snapshot.privacy_consent = st_payload.get("privacy_consent")
        self._snapshot.privacy_hw_interlock_verified = st_payload.get("privacy_hw_interlock_verified")
        self._snapshot.wifi_media_active = st_payload.get("wifi_media_active")
        self._snapshot.usbc_attached = st_payload.get("usbc_attached")
        self._snapshot.opt_det_present = st_payload.get("opt_det_present")
        self._snapshot.ext_id_accessory = st_payload.get("ext_id_accessory")
        self._snapshot.active_faults = list(st_payload.get("active_faults") or [])
        self._snapshot.battery_pct = battery_system.aggregate_soc_pct
        self._snapshot.battery_system = battery_system
        self._snapshot.thermal = thermal
        self._snapshot.unmeasurable_fields = unmeasurable
        self._snapshot.hardware_stage = self.client.hardware_stage
        self._snapshot.hardware_frozen = self.client.hardware_frozen
        self._snapshot.simulated = self.client.simulated
        self._snapshot.session_epoch = self.client.session_epoch
        self._snapshot.last_heartbeat_utc = datetime.now(timezone.utc).isoformat()

    async def connect(self, endpoint: Optional[str] = None) -> DeviceStatusSnapshot:
        self._parse_endpoint(endpoint)
        self._snapshot.connection_state = DeviceConnectionState.CONNECTING
        self._snapshot.last_error = None
        self._snapshot.last_error_code = None
        self._snapshot.last_error_name = None
        try:
            return await asyncio.to_thread(self._connect_sync)
        except Exception as exc:
            self._snapshot.connection_state = DeviceConnectionState.ERROR
            if isinstance(exc, DeviceTransportError):
                self._record_error(exc)
                raise
            err = DeviceTransportError("CONNECT_FAILED", sanitize_text(str(exc)), retryable=True)
            self._record_error(err)
            raise err from exc

    def _connect_sync(self) -> DeviceStatusSnapshot:
        disc = self.client.discover()
        self._log(
            "rx",
            "discovery",
            {
                "device_id": disc.get("device_id"),
                "version": disc.get("protocol_version"),
                "hardware_frozen": disc.get("hardware_frozen"),
                "simulated": disc.get("simulated"),
            },
        )
        self.client.connect_tcp()
        handshake = self.client.hello_and_authenticate()
        self._dep.negotiated_version = self.client.negotiated_version
        self._snapshot.flow_control.ble_max_envelope_bytes = int(
            self.client.channel_limits.get("ble_max_envelope_bytes", MAX_BLE_ENVELOPE_BYTES)
        )
        self._snapshot.flow_control.ble_max_audio_kbps = int(
            self.client.channel_limits.get("ble_max_audio_kbps", 16)
        )
        self._snapshot.flow_control.consecutive_heartbeat_misses = 0
        self._log(
            "tx/rx",
            "hello+auth",
            {
                "negotiated_version": self.client.negotiated_version,
                "session_epoch": self.client.session_epoch,
                "granted_features": handshake["hello"].get("granted_features"),
            },
        )

        st = self.client.send_request("device.status.get", {"include_cells": True, "include_thermal": True})
        if st.get("status") != "ok":
            raise _error_from_response(st, "STATUS_FAILED")
        self._snapshot.connection_state = DeviceConnectionState.CONNECTED
        self._snapshot.device_id = handshake["hello"].get("device_id")
        self._snapshot.firmware_version = handshake["hello"].get("firmware_version")
        self._apply_status_payload(st["payload"])
        return self._snapshot

    async def reconnect_with_backoff(
        self,
        *,
        endpoint: Optional[str] = None,
        backoff_ms: Optional[List[int]] = None,
    ) -> DeviceStatusSnapshot:
        """Reconnect using Agent 2's bounded backoff schedule (`[500, 1000, 2000, 4000, 5000] ms`)."""
        schedule = list(backoff_ms or self._snapshot.flow_control.reconnect_backoff_schedule_ms)
        self._snapshot.connection_state = DeviceConnectionState.RECONNECTING
        last_exc: Optional[Exception] = None
        for idx, delay_ms in enumerate(schedule):
            self._snapshot.flow_control.reconnect_attempts += 1
            if idx > 0 and delay_ms > 0:
                await asyncio.sleep(delay_ms / 1000.0)
            try:
                snap = await self.connect(endpoint=endpoint)
                self._snapshot.flow_control.reconnect_successes += 1
                self._log(
                    "sys",
                    "reconnect_succeeded",
                    {"attempt": idx + 1, "session_epoch": snap.session_epoch},
                )
                return snap
            except Exception as exc:
                last_exc = exc
                self._log(
                    "sys",
                    "reconnect_attempt_failed",
                    {"attempt": idx + 1, "next_delay_ms": delay_ms, "error": str(exc)},
                )
        self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
        if isinstance(last_exc, DeviceTransportError):
            raise last_exc
        raise DeviceTransportError(
            "RECONNECT_EXHAUSTED",
            f"Reconnect failed after {len(schedule)} backoff attempts: {last_exc}",
            retryable=True,
        )

    async def heartbeat(self) -> Dict[str, Any]:
        """Execute protocol `session.heartbeat` and track miss threshold (`heartbeat_miss_limit=3`)."""
        if self.status().connection_state != DeviceConnectionState.CONNECTED:
            self._snapshot.flow_control.consecutive_heartbeat_misses += 1
            return {
                "ok": False,
                "connection_state": self._snapshot.connection_state.value,
                "consecutive_misses": self._snapshot.flow_control.consecutive_heartbeat_misses,
                "error_code": "DEVICE_DISCONNECTED",
            }
        try:
            resp = await asyncio.to_thread(
                self._send_with_stale_epoch_recovery_sync,
                "session.heartbeat",
                {"client_time_ms": int(time.monotonic() * 1000)},
            )
            self._snapshot.flow_control.consecutive_heartbeat_misses = 0
            self._snapshot.fsm_state = str(resp["payload"].get("fsm_state") or self._snapshot.fsm_state)
            self._snapshot.session_epoch = int(resp["payload"].get("session_epoch") or self.client.session_epoch)
            self._snapshot.last_heartbeat_utc = datetime.now(timezone.utc).isoformat()
            return {"ok": True, **resp["payload"]}
        except DeviceTransportError as exc:
            self._snapshot.flow_control.consecutive_heartbeat_misses += 1
            self._record_error(exc)
            if (
                exc.code == "DEVICE_DISCONNECTED"
                or self._snapshot.flow_control.consecutive_heartbeat_misses
                >= self._snapshot.flow_control.heartbeat_miss_limit
            ):
                self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
            return {
                "ok": False,
                "connection_state": self._snapshot.connection_state.value,
                "consecutive_misses": self._snapshot.flow_control.consecutive_heartbeat_misses,
                "error_code": exc.code,
                "protocol_code": exc.protocol_code,
                "message": str(exc),
            }

    async def refresh_telemetry(self) -> DeviceStatusSnapshot:
        if self.status().connection_state != DeviceConnectionState.CONNECTED:
            return self.status()
        try:
            resp = await asyncio.to_thread(
                self._send_with_stale_epoch_recovery_sync,
                "device.status.get",
                {"include_cells": True, "include_thermal": True},
            )
            self._apply_status_payload(resp["payload"])
            return self._snapshot
        except DeviceTransportError as exc:
            self._record_error(exc)
            if exc.code == "DEVICE_DISCONNECTED":
                self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
            raise

    def _send_with_stale_epoch_recovery_sync(
        self,
        op: str,
        payload: Dict[str, Any],
        *,
        session_epoch_override: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Send an authenticated op; auto-recover once on `1104 ERR_STALE_SESSION_EPOCH`."""
        resp = self.client.send_request(op, payload, session_epoch=session_epoch_override)
        if resp.get("status") == "ok":
            return resp
        err = resp.get("error") or {}
        if err.get("code") == 1104:
            self._snapshot.flow_control.stale_epoch_recoveries += 1
            self._log(
                "sys",
                "stale_epoch_recovery",
                {"op": op, "old_epoch": self.client.session_epoch},
            )
            self._connect_sync()
            retry_resp = self.client.send_request(op, payload)
            if retry_resp.get("status") == "ok":
                return retry_resp
            raise _error_from_response(retry_resp, f"{op}_RETRY_FAILED")
        raise _error_from_response(resp, f"{op}_FAILED")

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
        self._active_voice_stream_id = None
        self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
        return self._snapshot

    async def cancel_turn(self, turn_id: str) -> Dict[str, Any]:
        if self.status().connection_state != DeviceConnectionState.CONNECTED:
            return {"turn_id": turn_id, "cancelled": False, "reason": "device_disconnected"}
        return await asyncio.to_thread(self._cancel_turn_sync, turn_id)

    def _cancel_turn_sync(self, turn_id: str) -> Dict[str, Any]:
        out: Dict[str, Any] = {"turn_id": turn_id, "cancelled": False}
        if self._active_voice_stream_id:
            sid = self._active_voice_stream_id
            self._active_voice_stream_id = None
            try:
                v_cancel = self.client.send_request("voice.request.cancel", {"stream_id": sid})
                out["voice_stream_cancel"] = v_cancel.get("payload")
            except Exception:
                pass
        try:
            resp = self.client.send_request("ai.result.cancel", {"turn_id": turn_id})
            if resp.get("status") == "ok":
                out["cancelled"] = bool(resp["payload"].get("cancelled", False))
                self._log("tx/rx", "ai.result.cancel", out)
        except Exception as exc:
            out["error"] = sanitize_text(str(exc))
        return out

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
            raise DeviceTransportError(
                "DEVICE_DISCONNECTED", "Simulated glasses device is not connected.", retryable=True
            )
        try:
            return await asyncio.to_thread(
                self._trigger_request_sync,
                request_id,
                prompt_text,
                sample_id,
                audio_wav_bytes,
                language,
            )
        except DeviceTransportError as exc:
            self._record_error(exc)
            if exc.code == "DEVICE_DISCONNECTED":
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
        self._send_with_stale_epoch_recovery_sync(
            "privacy.consent.set", {"granted": True, "scope": ["microphone"]}
        )

        # 2. Trigger simulated glasses physical short-press button via simulator harness
        prev_evt_count = len(self.client.events)
        btn_status, btn_body = self.client.http_json("POST", "/v1/sim/button", {"action": "short_press"})
        if btn_status != 200 or not btn_body.get("ok"):
            raise DeviceTransportError(
                "SIM_BUTTON_FAILED", f"POST /v1/sim/button failed: {btn_status} {btn_body}"
            )

        # 3. Start bounded <=16kbps BLE control voice stream per Agent 2 channel separation
        v_start = self._send_with_stale_epoch_recovery_sync(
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
        stream_id = v_start["payload"]["stream_id"]
        self._active_voice_stream_id = stream_id
        self._last_device_req_num = int(v_start["request_id"])

        try:
            descriptor_bytes = json.dumps(
                {
                    "sw02_req": request_id,
                    "sample_id": sample_id,
                    "audio_sha256_prefix": hashlib.sha256(audio_wav_bytes).hexdigest()[:16]
                    if audio_wav_bytes
                    else None,
                },
                separators=(",", ":"),
            ).encode("utf-8")[:MAX_BLE_INLINE_AUDIO_BYTES]
            v_chunk = self._send_with_stale_epoch_recovery_sync(
                "voice.audio.chunk",
                {
                    "stream_id": stream_id,
                    "chunk_seq": 1,
                    "codec": "opus_16k",
                    "data_b64": base64.b64encode(descriptor_bytes).decode("ascii"),
                    "is_final": True,
                },
            )
            self._send_with_stale_epoch_recovery_sync(
                "voice.request.stop", {"stream_id": stream_id, "reason": "user_done"}
            )
        finally:
            self._active_voice_stream_id = None

        # Refresh complete 4-battery + thermal telemetry snapshot
        st = self._send_with_stale_epoch_recovery_sync(
            "device.status.get", {"include_cells": True, "include_thermal": True}
        )
        self._apply_status_payload(st["payload"])

        self.client.drain_events(wait_ms=60)
        new_events = self.client.events[prev_evt_count:]
        btn_events = [e for e in new_events if e.get("op") == "event.button.pressed"]

        self._snapshot.device_events_received += 1
        frame_summary = {
            "protocol_version": self.client.negotiated_version,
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
            raise DeviceTransportError(
                "DEVICE_DISCONNECTED", "Cannot deliver AI reply; device disconnected.", retryable=True
            )
        try:
            return await asyncio.to_thread(self._send_ai_response_sync, reply)
        except DeviceTransportError as exc:
            self._record_error(exc)
            if exc.code == "DEVICE_DISCONNECTED":
                self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
            raise

    def _send_ai_response_sync(self, reply: DeviceInteractionReply) -> Dict[str, Any]:
        prev_evt_count = len(self.client.events)
        text_for_ble = truncate_utf8_bytes(
            reply.hud_text or reply.speech_text or reply.status, MAX_BLE_TEXT_UTF8_BYTES
        )
        modality = "text" if reply.status == "OK" else "action_cue"
        a0_fallback = "audio_tts" if reply.status == "OK" else "cue_tone"

        payload = {
            "turn_id": reply.request_id,
            "in_reply_to_request_id": max(1, self._last_device_req_num),
            "modality": modality,
            "priority": "normal" if reply.status == "OK" else "urgent",
            "language": "zh-CN",
            "text_utf8": text_for_ble,
            "a0_fallback": a0_fallback,
        }

        resp = self.client.send_request("ai.result.deliver", payload)
        # Flow-control backpressure handling on 1204 ERR_QUEUE_FULL: retry with interrupt priority once
        if resp.get("status") == "error" and (resp.get("error") or {}).get("code") == 1204:
            self._snapshot.flow_control.backpressure_events += 1
            self._log("sys", "flow_control_queue_full_interrupt", {"turn_id": reply.request_id})
            payload["priority"] = "interrupt"
            resp = self.client.send_request("ai.result.deliver", payload)

        if resp.get("status") != "ok":
            raise _error_from_response(resp, "AI_DELIVER_FAILED")

        self.client.drain_events(wait_ms=60)
        new_events = self.client.events[prev_evt_count:]
        playback_events = [e for e in new_events if e.get("op") == "event.ai.playback_done"]

        q_depth = int(resp["payload"].get("queue_depth", 0))
        self._snapshot.flow_control.device_queue_depth = q_depth
        self._snapshot.responses_delivered += 1
        ack = {
            "delivered": True,
            "protocol_version": resp.get("protocol_version"),
            "session_epoch": resp.get("session_epoch"),
            "turn_id": resp["payload"]["turn_id"],
            "accepted": resp["payload"]["accepted"],
            "rendered_modality": resp["payload"]["rendered_modality"],
            "fallback_applied": resp["payload"]["fallback_applied"],
            "queue_depth": q_depth,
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
