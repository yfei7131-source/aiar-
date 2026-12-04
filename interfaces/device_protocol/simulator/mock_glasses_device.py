#!/usr/bin/env python3
"""
ZYD HALO A0 Simulated Glasses Device (Mock Device)
Maintainer: Agent 2 (FW-01)
Protocol: interfaces/device_protocol/DEVICE_PROTOCOL.json (v1.0.0)

Zero external dependencies (Python 3.10+ stdlib only).
Provides:
  1. Simulated BLE Control Channel (NDJSON over localhost TCP, default 127.0.0.1:18761)
  2. Simulated Wi-Fi Media Channel (HTTP/1.1 over localhost, default 127.0.0.1:18762)
  3. Simulation-only fault/hardware harness endpoints (/v1/sim/*) for Agent 3 & CI.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import pathlib
import re
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple

PROTOCOL_PATH = pathlib.Path(__file__).resolve().parent.parent / "DEVICE_PROTOCOL.json"
DEFAULT_SHARED_SECRET = "zyd-halo-a0-sim-dev-secret-do-not-use-in-prod"
RANGE_RE = re.compile(r"^bytes=(\d+)-(\d+)$")

POWER_MODES_MW = {
    "M0_A0_IDLE": 220,
    "M1_A0_WIFI4": 480,
    "M2A_A1_BLE2M": 520,
    "M2B_A1_WIFI4": 650,
    "M4_A1_AR_SHORT": 920,
    "M5_A1_AR_PULSE": 1550,
}

# Minimal syntactically valid JPEG fixture (>20KB when padded for multi-chunk Range tests)
def _build_deterministic_jpeg_fixture(frame_id: int, target_size: int = 24576) -> bytes:
    header = bytes([
        0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00, 0x01,
        0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0xFF, 0xFE,
    ])
    comment = f"ZYD-HALO-SIMULATOR-FIXTURE-NOT-REAL-HW-FRAME-{frame_id}".encode("ascii")
    comment_len = (len(comment) + 2).to_bytes(2, "big")
    body_prefix = header + comment_len + comment + bytes([0xFF, 0xDA, 0x00, 0x08, 0x01, 0x01, 0x00, 0x00, 0x3F, 0x00])
    eoi = bytes([0xFF, 0xD9])
    pad_len = max(0, target_size - len(body_prefix) - len(eoi))
    seed = hashlib.sha256(f"halo-sim-frame-{frame_id}".encode("ascii")).digest()
    # Avoid 0xFF inside entropy payload so fixture stays clean
    chunk = bytes((b if b != 0xFF else 0xFE) for b in seed)
    reps = (pad_len // len(chunk)) + 1
    payload = (chunk * reps)[:pad_len]
    return body_prefix + payload + eoi


def _load_protocol() -> Dict[str, Any]:
    with PROTOCOL_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _now_ms() -> int:
    return int(time.monotonic() * 1000)


class SimulatedGlassesCore:
    """Thread-safe protocol & firmware-equivalent state machine for the mock glasses."""

    def __init__(
        self,
        device_id: str = "zyd-halo-a0-sim-001",
        shared_secret: str = DEFAULT_SHARED_SECRET,
        ble_host: str = "127.0.0.1",
        ble_port: int = 18761,
        wifi_host: str = "127.0.0.1",
        wifi_port: int = 18762,
    ) -> None:
        self.spec = _load_protocol()
        self.error_defs: Dict[int, Dict[str, Any]] = {
            int(k): v for k, v in self.spec["error_codes"].items()
        }
        self.protocol_version: str = self.spec["version"]
        self.device_id = device_id
        self.firmware_version = "0.1.0-a0-sim"
        self.shared_secret = shared_secret
        self.ble_host = ble_host
        self.ble_port = ble_port
        self.wifi_host = wifi_host
        self.wifi_port = wifi_port

        self._lock = threading.RLock()
        self._start_ms = _now_ms()
        self._event_id = 0
        self._ble_subscribers: List[socket.socket] = []
        self._ble_disconnect_callbacks: List[Any] = []
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.fsm_state = "STANDBY"
            self.power_mode = "M0_A0_IDLE"
            self.session_epoch = 1
            self.session_id: Optional[str] = None
            self.authenticated = False
            self.client_id: Optional[str] = None
            self.pending_nonces: Dict[str, Tuple[str, int]] = {}  # nonce -> (client_id, expire_ms)
            self.used_nonces: set[str] = set()
            self.recent_request_ids: List[int] = []
            self.seq_out = 0

            self.privacy_consent = False
            self.consent_scope: List[str] = []
            # Honest default: hardware privacy LED interlock is NOT verified on unfrozen/mock HW.
            self.privacy_hw_interlock_verified = False
            self.pairing_window_until_ms = 0
            self.usbc_attached = False
            self.opt_det_present = False
            self.ext_id_accessory = "DAILY_MINI"

            # Fault injection switches
            self.wet_cutoff_left = False
            self.wet_cutoff_right = False
            self.inject_camera_fail = False
            self.inject_wifi_fail = False

            # 4-Battery architecture (PACK-142 default candidate, unfrozen)
            self.pack_profile = "PACK-142"
            self.sw_cutoff_mv = 3200
            self.cells: Dict[str, Dict[str, Any]] = {
                "right_base": {
                    "slot": "right_base", "role": "base", "present": True,
                    "voltage_mv": 3920, "current_ma": -15, "soc_pct": 80,
                    "temp_c_x10": 320, "chemistry_max_mv": 4200,
                    "charging": False, "hw_prot_flags": 0,
                },
                "right_detachable": {
                    "slot": "right_detachable", "role": "detachable", "present": True,
                    "voltage_mv": 4120, "current_ma": -45, "soc_pct": 85,
                    "temp_c_x10": 325, "chemistry_max_mv": 4350,
                    "charging": False, "hw_prot_flags": 0,
                },
                "left_base": {
                    "slot": "left_base", "role": "base", "present": True,
                    "voltage_mv": 3910, "current_ma": -15, "soc_pct": 79,
                    "temp_c_x10": 318, "chemistry_max_mv": 4200,
                    "charging": False, "hw_prot_flags": 0,
                },
                "left_detachable": {
                    "slot": "left_detachable", "role": "detachable", "present": True,
                    "voltage_mv": 4110, "current_ma": -45, "soc_pct": 84,
                    "temp_c_x10": 322, "chemistry_max_mv": 4350,
                    "charging": False, "hw_prot_flags": 0,
                },
            }

            # 6-zone thermal (4 cell NTCs + 2 skin NTCs)
            self.skin_left_c_x10 = 355
            self.skin_right_c_x10 = 358

            # Wi-Fi Media session & RAM frame store
            self.media_active = False
            self.media_ssid: Optional[str] = None
            self.media_passphrase: Optional[str] = None
            self.media_token: Optional[str] = None
            self.media_expires_at_ms = 0
            self.last_media_request_id = 0
            self.next_frame_id = 1
            self.frame_store: Optional[Dict[str, Any]] = None  # RAM-only single active frame

            # Voice streams & AI playback
            self.voice_streams: Dict[str, Dict[str, Any]] = {}
            self.next_stream_num = 1
            self.ai_queue: List[Dict[str, Any]] = []

            # OTA state
            self.ota_session: Optional[Dict[str, Any]] = None
            self.active_ota_slot = "ota_0"
            self.recent_errors: List[Dict[str, Any]] = []

    def uptime_ms(self) -> int:
        return _now_ms() - self._start_ms

    # ---- Subscribers & Async Events ----
    def register_ble_client(self, sock: socket.socket) -> None:
        with self._lock:
            if sock not in self._ble_subscribers:
                self._ble_subscribers.append(sock)

    def unregister_ble_client(self, sock: socket.socket, handle_drop: bool = True) -> None:
        with self._lock:
            if sock in self._ble_subscribers:
                self._ble_subscribers.remove(sock)
            if handle_drop:
                self.on_transport_disconnected(reason="ble_link_closed")

    def on_transport_disconnected(self, reason: str = "disconnect") -> bool:
        """Enforce disconnect invariants: revoke Wi-Fi session, zero RAM frames, bump epoch."""
        with self._lock:
            was_media_active = self.media_active
            self._revoke_media_locked(reason=reason)
            self.voice_streams.clear()
            self.authenticated = False
            self.session_id = None
            self.pending_nonces.clear()
            self.recent_request_ids.clear()
            self.session_epoch += 1
            if self.fsm_state == "ACTIVE":
                self._set_fsm_state_locked("STANDBY", reason)
            return was_media_active

    def force_disconnect_all_ble(self) -> int:
        with self._lock:
            socks = list(self._ble_subscribers)
            self._ble_subscribers.clear()
            for s in socks:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    s.close()
                except OSError:
                    pass
            self.on_transport_disconnected(reason="sim_forced_disconnect")
            return len(socks)

    def _emit_event_locked(self, op: str, payload: Dict[str, Any], channel: str = "ble_control") -> None:
        self._event_id += 1
        evt = {
            "protocol_version": self.protocol_version,
            "msg_type": "event",
            "channel": channel,
            "event_id": self._event_id,
            "session_id": self.session_id,
            "session_epoch": self.session_epoch,
            "timestamp_ms": self.uptime_ms(),
            "op": op,
            "payload": payload,
        }
        line = (json.dumps(evt, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
        dead: List[socket.socket] = []
        for s in list(self._ble_subscribers):
            try:
                s.sendall(line)
            except OSError:
                dead.append(s)
        for s in dead:
            if s in self._ble_subscribers:
                self._ble_subscribers.remove(s)

    # ---- Derived Power, Thermal & FSM Evaluation ----
    def _max_cell_temp_locked(self) -> int:
        present = [c["temp_c_x10"] for c in self.cells.values() if c["present"]]
        return max(present) if present else 250

    def _thermal_state_locked(self) -> str:
        max_skin = max(self.skin_left_c_x10, self.skin_right_c_x10)
        max_cell = self._max_cell_temp_locked()
        if max_skin >= 420 or max_cell >= 600:
            return "SHUTDOWN"
        if max_skin >= 405 or max_cell >= 550:
            return "CRITICAL_THROTTLE"
        if max_skin >= 390 or max_cell >= 450:
            return "WARN_DERATE"
        return "NORMAL"

    def _battery_summary_locked(self) -> Dict[str, Any]:
        present_cells = [c for c in self.cells.values() if c["present"]]
        det_present = [c for c in present_cells if c["role"] == "detachable"]
        base_present = [c for c in present_cells if c["role"] == "base"]

        if self.usbc_attached:
            priority = "EXTERNAL_USB"
        elif det_present and any(c["voltage_mv"] > self.sw_cutoff_mv for c in det_present):
            priority = "DETACHABLE_PRIMARY"
        elif base_present and not det_present:
            priority = "BASE_ONLY_DERATED"
        else:
            priority = "BASE_BACKUP"

        if present_cells:
            agg_soc = int(round(sum(c["soc_pct"] for c in present_cells) / len(present_cells)))
            vsys_mv = max(c["voltage_mv"] for c in present_cells)
        else:
            agg_soc = 0
            vsys_mv = 0

        return {
            "hw_protection_primary": True,
            "pack_profile": self.pack_profile,
            "aggregate_soc_pct": agg_soc,
            "vsys_mv": vsys_mv,
            "sw_cutoff_mv": self.sw_cutoff_mv,
            "active_discharge_priority": priority,
            "hotswap_in_progress": len(det_present) < 2,
            "wet_cutoff_left": self.wet_cutoff_left,
            "wet_cutoff_right": self.wet_cutoff_right,
            "cells": [
                self.cells["right_base"],
                self.cells["right_detachable"],
                self.cells["left_base"],
                self.cells["left_detachable"],
            ],
        }

    def _active_faults_locked(self) -> List[str]:
        faults: List[str] = []
        if self.wet_cutoff_left:
            faults.append("WET_CUTOFF_LEFT")
        if self.wet_cutoff_right:
            faults.append("WET_CUTOFF_RIGHT")
        for slot, c in self.cells.items():
            if c["hw_prot_flags"] != 0:
                faults.append(f"HW_PROT_{slot.upper()}_0x{c['hw_prot_flags']:02X}")
        t_state = self._thermal_state_locked()
        if t_state == "SHUTDOWN":
            faults.append("THERMAL_SHUTDOWN")
        elif t_state == "CRITICAL_THROTTLE":
            faults.append("THERMAL_CRITICAL")
        return faults

    def _has_hw_prot_fault_locked(self) -> bool:
        return any(c["hw_prot_flags"] != 0 for c in self.cells.values())

    def _is_low_battery_locked(self) -> bool:
        if self.usbc_attached:
            return False
        bs = self._battery_summary_locked()
        return bs["vsys_mv"] <= self.sw_cutoff_mv or bs["aggregate_soc_pct"] <= 10

    def _reevaluate_fsm_locked(self, reason: str) -> None:
        t_state = self._thermal_state_locked()
        critical_fault = (
            self.wet_cutoff_left
            or self.wet_cutoff_right
            or self._has_hw_prot_fault_locked()
            or t_state == "SHUTDOWN"
        )
        if critical_fault:
            self._revoke_media_locked(reason="safety_fault")
            self.power_mode = "M0_A0_IDLE"
            self._set_fsm_state_locked("FAULT", reason)
            return
        if self._is_low_battery_locked():
            self._revoke_media_locked(reason="low_battery")
            self.power_mode = "M0_A0_IDLE"
            self._set_fsm_state_locked("LOW_BATTERY", reason)
            return
        if self.fsm_state in ("FAULT", "LOW_BATTERY"):
            self._set_fsm_state_locked("RECOVERY", "fault_cleared")
            self._set_fsm_state_locked("STANDBY", "recovery_verified")

    def _set_fsm_state_locked(self, new_state: str, reason: str) -> None:
        if new_state != self.fsm_state:
            prev = self.fsm_state
            self.fsm_state = new_state
            self._emit_event_locked("event.state.changed", {
                "from_state": prev,
                "to_state": new_state,
                "reason": reason,
            })

    def _expire_timers_locked(self) -> None:
        now = _now_ms()
        if self.media_active and now >= self.media_expires_at_ms:
            self._revoke_media_locked(reason="session_ttl_expired")
        if self.frame_store is not None and now >= self.frame_store["expires_at_ms"]:
            self._clear_frame_locked()

    def _clear_frame_locked(self) -> int:
        if self.frame_store is not None:
            buf = self.frame_store.get("bytes")
            if isinstance(buf, bytearray):
                for i in range(len(buf)):
                    buf[i] = 0
            self.frame_store = None
            return 1
        return 0

    def _revoke_media_locked(self, reason: str) -> int:
        cleared = self._clear_frame_locked()
        was_active = self.media_active
        self.media_active = False
        self.media_ssid = None
        self.media_passphrase = None
        self.media_token = None
        self.media_expires_at_ms = 0
        if self.power_mode == "M1_A0_WIFI4":
            self.power_mode = "M0_A0_IDLE"
        if was_active:
            self._emit_event_locked("event.media.session_revoked", {
                "reason": reason,
                "frames_cleared": cleared,
            })
        return cleared

    # ---- Response Helpers ----
    def _make_ok(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        self.seq_out += 1
        return {
            "protocol_version": self.protocol_version,
            "msg_type": "response",
            "channel": req.get("channel", "ble_control"),
            "request_id": req.get("request_id", 0),
            "seq": self.seq_out,
            "session_id": self.session_id,
            "session_epoch": self.session_epoch,
            "timestamp_ms": self.uptime_ms(),
            "op": req.get("op", ""),
            "status": "ok",
            "payload": payload,
            "error": None,
        }

    def _make_err(
        self,
        req: Optional[Dict[str, Any]],
        code: int,
        message: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self.seq_out += 1
        edef = self.error_defs.get(code, {"name": "ERR_UNKNOWN", "retryable": False, "description": "Unknown error"})
        err_obj = {
            "code": code,
            "name": edef["name"],
            "retryable": bool(edef.get("retryable", False)),
            "retry_after_ms": 1000 if edef.get("retryable", False) else 0,
            "message": message or edef.get("description", ""),
            "details": details or {},
        }
        self.recent_errors.append({"uptime_ms": self.uptime_ms(), "code": code, "name": edef["name"]})
        if len(self.recent_errors) > 16:
            self.recent_errors.pop(0)
        return {
            "protocol_version": self.protocol_version,
            "msg_type": "response",
            "channel": (req or {}).get("channel", "ble_control"),
            "request_id": (req or {}).get("request_id", 0),
            "seq": self.seq_out,
            "session_id": self.session_id,
            "session_epoch": self.session_epoch,
            "timestamp_ms": self.uptime_ms(),
            "op": (req or {}).get("op", ""),
            "status": "error",
            "payload": {},
            "error": err_obj,
        }

    # ---- Discovery Descriptor ----
    def discovery_descriptor(self) -> Dict[str, Any]:
        with self._lock:
            self._expire_timers_locked()
            bs = self._battery_summary_locked()
            return {
                "device_id": self.device_id,
                "device_name": "ZYD-HALO-A0-SIM",
                "protocol_id": self.spec["protocol_id"],
                "protocol_version": self.protocol_version,
                "firmware_version": self.firmware_version,
                "hardware_stage": "A0_UNFROZEN_CANDIDATE",
                "hardware_frozen": False,
                "simulated": True,
                "ble_service_uuid": self.spec["channels"]["ble_control"]["gatt_profile"]["service_uuid"],
                "pairing_window_open": _now_ms() < self.pairing_window_until_ms,
                "aggregate_soc_pct": bs["aggregate_soc_pct"],
                "fsm_state": self.fsm_state,
                "privacy_hw_interlock_verified": self.privacy_hw_interlock_verified,
                "channels": {
                    "ble_control": {"host": self.ble_host, "port": self.ble_port, "framing": "ndjson"},
                    "wifi_media": {
                        "base_url": f"http://{self.wifi_host}:{self.wifi_port}",
                        "active_only_when_session_open": True,
                    },
                },
            }

    # ---- Main Protocol Request Dispatcher ----
    def handle_raw_line(self, raw_bytes: bytes) -> Dict[str, Any]:
        if len(raw_bytes) > 2048:
            return self._make_err(None, 1006, "Envelope exceeds ble_control 2048-byte limit")
        try:
            text = raw_bytes.decode("utf-8")
            req = json.loads(text)
        except Exception:
            return self._make_err(None, 1001, "Malformed JSON frame")
        if not isinstance(req, dict):
            return self._make_err(None, 1001, "Envelope must be a JSON object")
        return self.handle_request(req)

    def handle_request(self, req: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._expire_timers_locked()

            for field in ("protocol_version", "msg_type", "channel", "op"):
                if field not in req or not isinstance(req[field], str):
                    return self._make_err(req, 1002, f"Missing or invalid required field: {field}")

            if req["msg_type"] != "request":
                return self._make_err(req, 1002, "msg_type must be 'request'")

            channel = req["channel"]
            if channel not in ("ble_control", "wifi_media", "usbc_maintenance"):
                return self._make_err(req, 1005, f"Unsupported channel: {channel}")

            # Major version check
            ver_parts = req["protocol_version"].split(".")
            if not ver_parts or not ver_parts[0].isdigit() or int(ver_parts[0]) != 1:
                return self._make_err(
                    req, 1003, f"Unsupported protocol major version: {req['protocol_version']}"
                )

            op = req["op"]
            payload = req.get("payload", {})
            if not isinstance(payload, dict):
                return self._make_err(req, 1002, "payload must be an object")

            # Unauthenticated ops
            if op == "hello":
                return self._op_hello(req, payload)
            if op == "auth.challenge":
                return self._op_auth_challenge(req, payload)
            if op == "auth.verify":
                return self._op_auth_verify(req, payload)

            # Authentication gate
            if not self.authenticated:
                return self._make_err(req, 1101, "Authentication required before invoking operation")

            # Session epoch validation
            req_epoch = req.get("session_epoch")
            if not isinstance(req_epoch, int) or req_epoch != self.session_epoch:
                return self._make_err(
                    req, 1104, f"Stale session_epoch {req_epoch}; expected {self.session_epoch}"
                )

            # Request ID deduplication within active session_epoch
            req_id = req.get("request_id")
            if isinstance(req_id, int) and req_id > 0:
                if req_id in self.recent_request_ids:
                    return self._make_err(req, 1203, f"Duplicate request_id {req_id} in epoch {self.session_epoch}")
                self.recent_request_ids.append(req_id)
                if len(self.recent_request_ids) > 64:
                    self.recent_request_ids.pop(0)

            handlers = {
                "session.heartbeat": self._op_heartbeat,
                "session.disconnect": self._op_disconnect,
                "device.status.get": self._op_status_get,
                "device.power_mode.set": self._op_power_mode_set,
                "privacy.consent.set": self._op_privacy_consent_set,
                "voice.request.start": self._op_voice_start,
                "voice.audio.chunk": self._op_voice_chunk,
                "voice.request.stop": self._op_voice_stop,
                "voice.request.cancel": self._op_voice_cancel,
                "media.session.open": self._op_media_session_open,
                "media.session.query": self._op_media_session_query,
                "media.session.revoke": self._op_media_session_revoke,
                "media.capture.request": self._op_media_capture,
                "ai.result.deliver": self._op_ai_deliver,
                "ai.result.cancel": self._op_ai_cancel,
                "ota.prepare": self._op_ota_prepare,
                "ota.commit": self._op_ota_commit,
                "ota.rollback_confirm": self._op_ota_rollback_confirm,
                "maintenance.diag.get": self._op_maintenance_diag,
            }
            handler = handlers.get(op)
            if handler is None:
                return self._make_err(req, 1004, f"Unsupported operation: {op}")
            return handler(req, payload)

    # ---- Operation Implementations ----
    def _op_hello(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        client_id = payload.get("client_id")
        if not isinstance(client_id, str) or not (1 <= len(client_id) <= 64):
            return self._make_err(req, 1002, "hello requires client_id (1..64 chars)")
        min_v = str(payload.get("min_protocol_version", "1.0.0"))
        max_v = str(payload.get("max_protocol_version", "1.0.0"))
        try:
            min_major = int(min_v.split(".")[0])
            max_major = int(max_v.split(".")[0])
        except ValueError:
            return self._make_err(req, 1002, "Invalid min/max protocol version format")
        if not (min_major <= 1 <= max_major):
            return self._make_err(req, 1003, f"Version range {min_v}..{max_v} incompatible with 1.0.0")

        supported = {"a0_voice", "a0_camera_wifi", "a0_4bat_telemetry", "a0_usbc_maintenance"}
        requested = payload.get("requested_features", [])
        if not isinstance(requested, list):
            requested = []
        granted = [f for f in requested if f in supported]
        self.client_id = client_id
        return self._make_ok(req, {
            "device_id": self.device_id,
            "firmware_version": self.firmware_version,
            "hardware_stage": "A0_UNFROZEN_CANDIDATE",
            "hardware_frozen": False,
            "negotiated_version": self.protocol_version,
            "session_epoch": self.session_epoch,
            "auth_required": True,
            "granted_features": granted,
            "channel_limits": {
                "ble_max_envelope_bytes": 2048,
                "ble_max_audio_kbps": 16,
                "wifi_max_chunk_bytes": 16384,
            },
        })

    def _op_auth_challenge(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        client_id = payload.get("client_id")
        if not isinstance(client_id, str) or not client_id:
            return self._make_err(req, 1002, "auth.challenge requires client_id")
        nonce = secrets.token_hex(16)
        ttl_ms = 5000
        self.pending_nonces[nonce] = (client_id, _now_ms() + ttl_ms)
        return self._make_ok(req, {
            "nonce": nonce,
            "key_id": "sim-default-k1",
            "algorithm": "HMAC-SHA256",
            "expires_in_ms": ttl_ms,
        })

    def _op_auth_verify(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        client_id = payload.get("client_id")
        nonce = payload.get("nonce")
        proof = payload.get("proof_hmac")
        if not all(isinstance(x, str) and x for x in (client_id, nonce, proof)):
            return self._make_err(req, 1002, "auth.verify requires client_id, nonce, proof_hmac")

        if nonce in self.used_nonces:
            return self._make_err(req, 1103, "Nonce already consumed (replay rejected)")
        entry = self.pending_nonces.get(nonce)
        if entry is None:
            return self._make_err(req, 1103, "Unknown or expired nonce")
        expected_client, exp_ms = entry
        if _now_ms() > exp_ms or expected_client != client_id:
            self.pending_nonces.pop(nonce, None)
            return self._make_err(req, 1103, "Nonce expired or client_id mismatch")

        # Single-use nonce consumed regardless of verification outcome
        self.pending_nonces.pop(nonce, None)
        self.used_nonces.add(nonce)

        msg = f"{nonce}|{client_id}|{self.protocol_version}".encode("utf-8")
        expected_hmac = hmac.new(self.shared_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected_hmac, proof.lower()):
            return self._make_err(req, 1102, "HMAC verification failed")

        self.authenticated = True
        self.client_id = client_id
        self.session_id = f"sess-{self.session_epoch}-{secrets.token_hex(6)}"
        return self._make_ok(req, {
            "authenticated": True,
            "session_id": self.session_id,
            "session_epoch": self.session_epoch,
            "session_ttl_ms": 3600000,
        })

    def _op_heartbeat(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._make_ok(req, {
            "device_uptime_ms": self.uptime_ms(),
            "fsm_state": self.fsm_state,
            "session_epoch": self.session_epoch,
            "next_heartbeat_ms": 5000,
        })

    def _op_disconnect(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        reason = str(payload.get("reason", "client_requested"))
        revoked = self.on_transport_disconnected(reason=reason)
        return self._make_ok(req, {
            "disconnected": True,
            "media_session_revoked": revoked,
        })

    def _op_status_get(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        bs = self._battery_summary_locked()
        now = _now_ms()
        return self._make_ok(req, {
            "fsm_state": self.fsm_state,
            "uptime_ms": self.uptime_ms(),
            "power_mode": self.power_mode,
            "power_budget_mw": POWER_MODES_MW[self.power_mode],
            "privacy_consent": self.privacy_consent,
            "privacy_hw_interlock_verified": self.privacy_hw_interlock_verified,
            "pairing_window_remaining_ms": max(0, self.pairing_window_until_ms - now),
            "wifi_media_active": self.media_active,
            "usbc_attached": self.usbc_attached,
            "opt_det_present": self.opt_det_present,
            "ext_id_accessory": self.ext_id_accessory,
            "active_faults": self._active_faults_locked(),
            "battery_system": bs,
            "thermal": {
                "governor_state": self._thermal_state_locked(),
                "skin_left_c_x10": self.skin_left_c_x10,
                "skin_right_c_x10": self.skin_right_c_x10,
                "max_cell_c_x10": self._max_cell_temp_locked(),
                "skin_target_max_c_x10": 410,
            },
        })

    def _op_power_mode_set(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        mode = payload.get("power_mode")
        if mode not in POWER_MODES_MW:
            return self._make_err(req, 1002, f"Unknown power_mode: {mode}")
        if mode in ("M4_A1_AR_SHORT", "M5_A1_AR_PULSE"):
            if not (self.opt_det_present and self.ext_id_accessory == "PACK_EXT_NECKBAND"):
                return self._make_err(
                    req, 1405, "A1 high-power modes M4/M5 locked without OPT_DET + PACK_EXT_NECKBAND"
                )
        if mode in ("M2A_A1_BLE2M", "M2B_A1_WIFI4") and not self.opt_det_present:
            return self._make_err(req, 1405, "A1 optical mode requires OPT_DET hardware present")
        if mode != "M0_A0_IDLE":
            if self.wet_cutoff_left or self.wet_cutoff_right:
                return self._make_err(req, 1403, "Wet-state hardware cutoff active")
            if self._has_hw_prot_fault_locked():
                return self._make_err(req, 1404, "Hardware battery protection tripped")
            if self._is_low_battery_locked():
                return self._make_err(req, 1401, "Low battery lockout prevents elevated power mode")
            if self._thermal_state_locked() in ("CRITICAL_THROTTLE", "SHUTDOWN"):
                return self._make_err(req, 1402, "Thermal governor blocks elevated power mode")
        self.power_mode = mode
        return self._make_ok(req, {
            "power_mode": self.power_mode,
            "power_budget_mw": POWER_MODES_MW[self.power_mode],
            "derated": self._thermal_state_locked() == "WARN_DERATE",
        })

    def _op_privacy_consent_set(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        granted = payload.get("granted")
        scope = payload.get("scope", ["camera", "microphone"])
        if not isinstance(granted, bool) or not isinstance(scope, list):
            return self._make_err(req, 1002, "privacy.consent.set requires boolean granted and scope list")
        self.privacy_consent = granted
        self.consent_scope = [str(s) for s in scope] if granted else []
        revoked = False
        if not granted:
            revoked = self._revoke_media_locked(reason="consent_revoked") > 0 or True
            self.voice_streams.clear()
        return self._make_ok(req, {
            "privacy_consent": self.privacy_consent,
            "scope": self.consent_scope,
            "media_session_revoked": revoked if not granted else False,
        })

    def _op_voice_start(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self.privacy_consent or "microphone" not in self.consent_scope:
            return self._make_err(req, 1301, "Microphone privacy consent required")
        codec = str(payload.get("codec", "opus_16k"))
        bitrate = int(payload.get("bitrate_kbps", 16))
        pref = str(payload.get("preferred_channel", req.get("channel", "ble_control")))
        if codec not in ("opus_16k", "pcm_16k_s16le"):
            return self._make_err(req, 1002, f"Unsupported voice codec: {codec}")
        # Strictly enforce BLE vs Wi-Fi media separation!
        if pref == "ble_control" and (codec == "pcm_16k_s16le" or bitrate > 16):
            return self._make_err(
                req,
                1501,
                "Raw PCM or >16kbps audio exceeds ble_control throughput; open wifi_media session instead.",
                {"recommended_channel": "wifi_media", "ble_max_kbps": 16},
            )
        if pref == "wifi_media" and not self.media_active:
            return self._make_err(req, 1502, "Wi-Fi media session must be opened before wifi_media audio stream")

        stream_id = f"vs-{self.session_epoch}-{self.next_stream_num}"
        self.next_stream_num += 1
        self.voice_streams[stream_id] = {
            "stream_id": stream_id,
            "channel": pref,
            "codec": codec,
            "bitrate_kbps": bitrate,
            "chunks": 0,
            "total_bytes": 0,
            "buffer": bytearray(),
            "active": True,
        }
        self._set_fsm_state_locked("ACTIVE", "voice_request_start")
        upload_url = f"http://{self.wifi_host}:{self.wifi_port}/v1/media/audio/{stream_id}" if pref == "wifi_media" else None
        return self._make_ok(req, {
            "stream_id": stream_id,
            "assigned_channel": pref,
            "codec": codec,
            "bitrate_kbps": bitrate,
            "upload_url": upload_url,
            "max_chunk_bytes": 512 if pref == "ble_control" else 16384,
        })

    def _op_voice_chunk(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        stream_id = payload.get("stream_id")
        if not isinstance(stream_id, str) or stream_id not in self.voice_streams:
            return self._make_err(req, 1504, f"Voice stream not found: {stream_id}")
        stream = self.voice_streams[stream_id]
        if not stream["active"]:
            return self._make_err(req, 1504, "Voice stream already closed")
        data_b64 = payload.get("data_b64", "")
        try:
            raw = base64.b64decode(data_b64, validate=True)
        except Exception:
            return self._make_err(req, 1002, "Invalid base64 audio payload")

        max_chunk = 512 if req.get("channel") == "ble_control" else 16384
        if len(raw) > max_chunk:
            return self._make_err(req, 1006, f"Audio chunk {len(raw)}B exceeds channel max {max_chunk}B")

        seq = int(payload.get("chunk_seq", stream["chunks"] + 1))
        is_final = bool(payload.get("is_final", False))
        stream["chunks"] += 1
        stream["total_bytes"] += len(raw)
        stream["buffer"].extend(raw)
        return self._make_ok(req, {
            "stream_id": stream_id,
            "acked_seq": seq,
            "total_bytes": stream["total_bytes"],
            "completed": is_final,
        })

    def _op_voice_stop(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        stream_id = payload.get("stream_id")
        if not isinstance(stream_id, str) or stream_id not in self.voice_streams:
            return self._make_err(req, 1504, f"Voice stream not found: {stream_id}")
        stream = self.voice_streams[stream_id]
        stream["active"] = False
        if not any(v["active"] for v in self.voice_streams.values()) and not self.media_active:
            self._set_fsm_state_locked("STANDBY", "voice_request_stop")
        return self._make_ok(req, {
            "stream_id": stream_id,
            "total_chunks": stream["chunks"],
            "total_bytes": stream["total_bytes"],
            "state": "stopped",
        })

    def _op_voice_cancel(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        stream_id = payload.get("stream_id")
        if not isinstance(stream_id, str) or stream_id not in self.voice_streams:
            return self._make_err(req, 1504, f"Voice stream not found: {stream_id}")
        self.voice_streams.pop(stream_id, None)
        if not self.voice_streams and not self.media_active:
            self._set_fsm_state_locked("STANDBY", "voice_cancelled")
        return self._make_ok(req, {"stream_id": stream_id, "state": "cancelled"})

    def _op_media_session_open(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        ttl_ms = payload.get("ttl_ms")
        if not isinstance(ttl_ms, int) or not (1000 <= ttl_ms <= 120000):
            return self._make_err(req, 1002, "ttl_ms must be integer in range 1000..120000")

        # Safety gates BEFORE opening high-power Wi-Fi SoftAP
        if self.wet_cutoff_left or self.wet_cutoff_right:
            return self._make_err(req, 1403, "Wet-state hardware Pogo cutoff active")
        if self._has_hw_prot_fault_locked():
            return self._make_err(req, 1404, "Hardware battery protection fault active")
        if self._is_low_battery_locked():
            return self._make_err(req, 1401, "Battery at/below 3.20V cutoff; Wi-Fi media locked")
        if self._thermal_state_locked() in ("CRITICAL_THROTTLE", "SHUTDOWN"):
            return self._make_err(req, 1402, "Thermal limit exceeded; Wi-Fi media throttled")

        now = _now_ms()
        if now >= self.pairing_window_until_ms:
            return self._make_err(req, 1303, "Physical >=3s button pairing window required before opening Wi-Fi media AP")
        if self.inject_wifi_fail:
            return self._make_err(req, 1505, "Simulated Wi-Fi SoftAP initialization failure")

        # Consume pairing window once
        self.pairing_window_until_ms = 0
        self.media_active = True
        self.media_ssid = f"ZYD-HALO-{secrets.token_hex(3).upper()}"
        self.media_passphrase = secrets.token_hex(16)
        self.media_token = secrets.token_hex(32)
        self.media_expires_at_ms = now + ttl_ms
        self.last_media_request_id = int(req.get("request_id", 0))
        self.power_mode = "M1_A0_WIFI4"
        self._set_fsm_state_locked("ACTIVE", "media_session_open")
        return self._make_ok(req, {
            "ready": True,
            "ssid": self.media_ssid,
            "passphrase": self.media_passphrase,
            "base_url": f"http://{self.wifi_host}:{self.wifi_port}",
            "token": self.media_token,
            "expires_in_ms": ttl_ms,
            "max_chunk_bytes": 16384,
        })

    def _op_media_session_query(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_ms()
        remaining = max(0, self.media_expires_at_ms - now) if self.media_active else 0
        return self._make_ok(req, {
            "ready": self.media_active,
            "base_url": f"http://{self.wifi_host}:{self.wifi_port}" if self.media_active else None,
            "expires_in_ms": remaining,
            "last_media_request_id": self.last_media_request_id,
        })

    def _op_media_session_revoke(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        reason = str(payload.get("reason", "client_revoke"))
        cleared = self._revoke_media_locked(reason=reason)
        if not self.voice_streams and self.fsm_state == "ACTIVE":
            self._set_fsm_state_locked("STANDBY", "media_session_revoked")
        return self._make_ok(req, {
            "ready": False,
            "revoked": True,
            "frames_cleared": cleared,
        })

    def _op_media_capture(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        if self.wet_cutoff_left or self.wet_cutoff_right:
            return self._make_err(req, 1403, "Wet-state fault blocks camera capture")
        if self._is_low_battery_locked():
            return self._make_err(req, 1401, "Low battery blocks camera capture")
        if self._thermal_state_locked() in ("CRITICAL_THROTTLE", "SHUTDOWN"):
            return self._make_err(req, 1402, "Thermal critical blocks camera capture")
        if not self.privacy_consent or "camera" not in self.consent_scope:
            return self._make_err(req, 1301, "Camera privacy consent required")
        if not self.privacy_hw_interlock_verified:
            return self._make_err(
                req,
                1302,
                "Hardware privacy LED interlock unverified (unfrozen HW default); capture blocked.",
            )
        if not self.media_active:
            return self._make_err(req, 1502, "Wi-Fi media session must be open for camera JPEG pull")
        if self.inject_camera_fail:
            return self._make_err(req, 1503, "Simulated camera capture failure")

        # Replace any prior RAM frame cleanly
        self._clear_frame_locked()
        frame_id = self.next_frame_id
        self.next_frame_id += 1
        jpeg = bytearray(_build_deterministic_jpeg_fixture(frame_id))
        digest = hashlib.sha256(jpeg).hexdigest()
        ttl_ms = 15000
        self.frame_store = {
            "frame_id": frame_id,
            "request_id": int(req.get("request_id", 0)),
            "bytes": jpeg,
            "length": len(jpeg),
            "sha256": digest,
            "mime": "image/jpeg",
            "source": "simulator_fixture",
            "expires_at_ms": _now_ms() + ttl_ms,
        }
        download_path = f"/v1/media/frame/{frame_id}"
        self._emit_event_locked("event.media.frame_ready", {
            "frame_id": frame_id,
            "request_id": int(req.get("request_id", 0)),
            "source": "simulator_fixture",
            "mime": "image/jpeg",
            "byte_length": len(jpeg),
            "sha256": digest,
            "transport": "wifi_media",
            "download_path": download_path,
            "expires_in_ms": ttl_ms,
        })
        return self._make_ok(req, {
            "accepted": True,
            "capture_request_id": int(req.get("request_id", 0)),
            "frame_id": frame_id,
            "source": "simulator_fixture",
            "mime": "image/jpeg",
            "byte_length": len(jpeg),
            "sha256": digest,
            "transport": "wifi_media",
            "download_path": download_path,
            "expires_in_ms": ttl_ms,
        })

    def _op_ai_deliver(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        turn_id = payload.get("turn_id")
        modality = payload.get("modality")
        if not isinstance(turn_id, str) or not turn_id:
            return self._make_err(req, 1002, "ai.result.deliver requires turn_id")
        valid_modalities = ("text", "tts_inline_opus", "tts_audio_ref", "action_cue", "ar_overlay_reserved")
        if modality not in valid_modalities:
            return self._make_err(req, 1002, f"Invalid modality: {modality}")

        text_utf8 = str(payload.get("text_utf8", ""))
        if req.get("channel") == "ble_control" and len(text_utf8.encode("utf-8")) > 512:
            return self._make_err(req, 1006, "text_utf8 exceeds 512B ble_control limit")

        fallback_applied = False
        rendered = "audio_tts"
        if modality == "ar_overlay_reserved":
            if self.opt_det_present:
                rendered = "ar_overlay"
            else:
                fallback_applied = True
                fb = str(payload.get("a0_fallback", "audio_tts"))
                rendered = "audio_tts" if fb == "audio_tts" else ("cue_tone" if fb == "cue_tone" else "dropped_no_display")
        elif modality == "action_cue":
            rendered = "cue_tone"

        if payload.get("priority") == "interrupt":
            self.ai_queue.clear()
        if len(self.ai_queue) >= 8:
            return self._make_err(req, 1204, "AI playback queue full")

        item = {"turn_id": turn_id, "rendered": rendered, "text": text_utf8}
        self.ai_queue.append(item)
        self._emit_event_locked("event.ai.playback_done", {
            "turn_id": turn_id,
            "rendered_modality": rendered,
            "fallback_applied": fallback_applied,
        })
        return self._make_ok(req, {
            "turn_id": turn_id,
            "accepted": True,
            "rendered_modality": rendered,
            "fallback_applied": fallback_applied,
            "queue_depth": len(self.ai_queue),
        })

    def _op_ai_cancel(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        turn_id = str(payload.get("turn_id", ""))
        before = len(self.ai_queue)
        self.ai_queue = [x for x in self.ai_queue if x["turn_id"] != turn_id]
        return self._make_ok(req, {"turn_id": turn_id, "cancelled": len(self.ai_queue) < before})

    def _op_ota_prepare(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        bs = self._battery_summary_locked()
        if not self.usbc_attached and bs["aggregate_soc_pct"] < 30:
            return self._make_err(req, 1604, "OTA blocked: battery SOC < 30% without USB-C power")
        img_size = payload.get("image_size_bytes", 0)
        img_sha = payload.get("image_sha256", "")
        if not isinstance(img_size, int) or img_size <= 0 or not isinstance(img_sha, str) or len(img_sha) != 64:
            return self._make_err(req, 1002, "ota.prepare requires positive image_size_bytes and 64-hex image_sha256")
        # 4MB Flash dual-OTA conservative slot limit (~1.5 MiB)
        if img_size > 1572864:
            return self._make_err(req, 1602, "OTA image exceeds conservative 1.5MiB dual-OTA slot budget")

        target_slot = "ota_1" if self.active_ota_slot == "ota_0" else "ota_0"
        ota_id = f"ota-{secrets.token_hex(6)}"
        self.ota_session = {
            "ota_session_id": ota_id,
            "target_version": str(payload.get("target_version", "0.2.0")),
            "image_size_bytes": img_size,
            "expected_sha256": img_sha.lower(),
            "target_slot": target_slot,
            "received_bytes": 0,
            "hasher": hashlib.sha256(),
        }
        self._set_fsm_state_locked("OTA_MAINTENANCE", "ota_prepare")
        return self._make_ok(req, {
            "ota_session_id": ota_id,
            "target_slot": target_slot,
            "max_chunk_bytes": 16384,
            "upload_path": "/v1/maintenance/ota/chunk",
        })

    def _op_ota_commit(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self.ota_session:
            return self._make_err(req, 1601, "No active OTA session")
        sid = payload.get("ota_session_id")
        exp = str(payload.get("expected_sha256", "")).lower()
        if sid != self.ota_session["ota_session_id"]:
            return self._make_err(req, 1601, "Unknown ota_session_id")
        actual = self.ota_session["hasher"].hexdigest()
        if exp != self.ota_session["expected_sha256"] or (self.ota_session["received_bytes"] > 0 and actual != exp) or self.ota_session["received_bytes"] == 0:
            self.ota_session = None
            self._set_fsm_state_locked("STANDBY", "ota_digest_mismatch_rollback")
            return self._make_err(req, 1603, "OTA SHA-256 verification failed; rollback slot preserved")
        self.active_ota_slot = self.ota_session["target_slot"]
        self.ota_session = None
        self._set_fsm_state_locked("STANDBY", "ota_commit_ok")
        return self._make_ok(req, {
            "verified": True,
            "pending_reboot": True,
            "rollback_armed": True,
        })

    def _op_ota_rollback_confirm(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._make_ok(req, {"confirmed": True, "active_slot": self.active_ota_slot})

    def _op_maintenance_diag(self, req: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._make_ok(req, {
            "reset_reason": "SIM_POWER_ON",
            "event_queue_drops": 0,
            "scheduler_overruns": 0,
            "recent_errors": list(self.recent_errors),
            "board_profile": "A0_UNFROZEN_MOCK_CANDIDATE",
            "pins_frozen": False,
        })

    # ---- Wi-Fi Media HTTP Helpers ----
    def check_wifi_bearer(self, auth_header: Optional[str]) -> bool:
        with self._lock:
            self._expire_timers_locked()
            if not self.media_active or not self.media_token:
                return False
            if not auth_header or not auth_header.startswith("Bearer "):
                return False
            candidate = auth_header[7:].strip()
            return hmac.compare_digest(self.media_token, candidate)

    def wifi_media_status(self) -> Dict[str, Any]:
        with self._lock:
            self._expire_timers_locked()
            if self.frame_store is None:
                return {"version": 1, "source": "simulator_fixture", "captured": False, "frame": None}
            rem = max(0, self.frame_store["expires_at_ms"] - _now_ms())
            return {
                "version": 1,
                "source": self.frame_store["source"],
                "captured": True,
                "frame": {
                    "frame_id": self.frame_store["frame_id"],
                    "request_id": self.frame_store["request_id"],
                    "length": self.frame_store["length"],
                    "sha256": self.frame_store["sha256"],
                    "mime": self.frame_store["mime"],
                    "captured": True,
                    "expires_in_ms": rem,
                },
            }

    def wifi_get_frame_range(self, frame_id: int, range_header: Optional[str]) -> Tuple[int, Dict[str, str], bytes]:
        with self._lock:
            self._expire_timers_locked()
            if self.frame_store is None or self.frame_store["frame_id"] != frame_id:
                return 404, {"Content-Type": "application/json", "Cache-Control": "no-store"}, b'{"error":"frame_not_found"}'
            if not range_header:
                return 416, {"Content-Type": "application/json", "Cache-Control": "no-store"}, b'{"error":"range_required"}'
            m = RANGE_RE.match(range_header.strip())
            if not m:
                return 416, {"Content-Type": "application/json", "Cache-Control": "no-store"}, b'{"error":"invalid_range_format"}'
            start, end = int(m.group(1)), int(m.group(2))
            total = self.frame_store["length"]
            if start > end or end >= total or (end - start + 1) > 16384:
                return 416, {"Content-Type": "application/json", "Cache-Control": "no-store"}, b'{"error":"range_out_of_bounds_or_gt_16384"}'
            chunk = bytes(self.frame_store["bytes"][start : end + 1])
            headers = {
                "Content-Type": self.frame_store["mime"],
                "Content-Range": f"bytes {start}-{end}/{total}",
                "ETag": f'"{self.frame_store["sha256"]}"',
                "Cache-Control": "no-store",
            }
            return 206, headers, chunk

    def wifi_delete_frame(self, frame_id: int) -> int:
        with self._lock:
            self._expire_timers_locked()
            if self.frame_store is None or self.frame_store["frame_id"] != frame_id:
                return 404
            self._clear_frame_locked()
            return 204

    def wifi_audio_push(self, stream_id: str, data: bytes) -> Tuple[int, Dict[str, Any]]:
        with self._lock:
            if stream_id not in self.voice_streams:
                return 404, {"error": "audio_stream_not_found"}
            if len(data) > 65536:
                return 413, {"error": "chunk_too_large"}
            st = self.voice_streams[stream_id]
            st["chunks"] += 1
            st["total_bytes"] += len(data)
            st["buffer"].extend(data)
            return 200, {"stream_id": stream_id, "chunks": st["chunks"], "total_bytes": st["total_bytes"]}

    def wifi_ota_chunk(self, data: bytes) -> Tuple[int, Dict[str, Any]]:
        with self._lock:
            if not self.ota_session:
                return 409, {"error": "ota_not_prepared"}
            self.ota_session["hasher"].update(data)
            self.ota_session["received_bytes"] += len(data)
            return 200, {
                "ota_session_id": self.ota_session["ota_session_id"],
                "received_bytes": self.ota_session["received_bytes"],
            }

    # ---- Simulator-Only Harness Mutations ----
    def sim_button(self, action: str) -> Dict[str, Any]:
        with self._lock:
            if action == "hold_3s_pairing_window":
                self.pairing_window_until_ms = _now_ms() + 30000
                self._emit_event_locked("event.button.pressed", {"action": action, "pairing_window_ms": 30000})
            elif action == "hold_1s_revoke":
                self.privacy_consent = False
                self.consent_scope = []
                self._revoke_media_locked(reason="physical_button_1s_revoke")
                self._emit_event_locked("event.button.pressed", {"action": action})
            else:
                self._emit_event_locked("event.button.pressed", {"action": action})
            return {"ok": True, "action": action, "pairing_window_remaining_ms": max(0, self.pairing_window_until_ms - _now_ms())}

    def sim_battery(self, params: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            slot = params.get("slot")
            if slot not in self.cells:
                return {"ok": False, "error": f"Unknown battery slot: {slot}"}
            cell = self.cells[slot]
            prev_present = cell["present"]
            for k in ("present", "voltage_mv", "current_ma", "soc_pct", "temp_c_x10", "charging", "hw_prot_flags"):
                if k in params:
                    cell[k] = params[k]
            if cell["present"] != prev_present:
                self._emit_event_locked("event.battery.hotswap", {
                    "slot": slot,
                    "present": cell["present"],
                    "vsys_mv": self._battery_summary_locked()["vsys_mv"],
                })
            self._reevaluate_fsm_locked(f"battery_update_{slot}")
            return {"ok": True, "fsm_state": self.fsm_state, "battery_system": self._battery_summary_locked()}

    def sim_thermal(self, params: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            if "skin_left_c_x10" in params:
                self.skin_left_c_x10 = int(params["skin_left_c_x10"])
            if "skin_right_c_x10" in params:
                self.skin_right_c_x10 = int(params["skin_right_c_x10"])
            t_state = self._thermal_state_locked()
            if t_state != "NORMAL":
                self._emit_event_locked("event.thermal.warning", {
                    "governor_state": t_state,
                    "skin_left_c_x10": self.skin_left_c_x10,
                    "skin_right_c_x10": self.skin_right_c_x10,
                })
            self._reevaluate_fsm_locked("thermal_update")
            return {"ok": True, "fsm_state": self.fsm_state, "governor_state": t_state}

    def sim_fault(self, params: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            if "wet_left" in params:
                self.wet_cutoff_left = bool(params["wet_left"])
            if "wet_right" in params:
                self.wet_cutoff_right = bool(params["wet_right"])
            if "camera_fail" in params:
                self.inject_camera_fail = bool(params["camera_fail"])
            if "wifi_fail" in params:
                self.inject_wifi_fail = bool(params["wifi_fail"])
            if "privacy_hw_verified_mock_fixture" in params:
                self.privacy_hw_interlock_verified = bool(params["privacy_hw_verified_mock_fixture"])
            if "usbc_attached" in params:
                self.usbc_attached = bool(params["usbc_attached"])
            if "opt_det_present" in params:
                self.opt_det_present = bool(params["opt_det_present"])
            if "ext_id_accessory" in params:
                self.ext_id_accessory = str(params["ext_id_accessory"])
            self._reevaluate_fsm_locked("sim_fault_update")
            return {"ok": True, "fsm_state": self.fsm_state, "active_faults": self._active_faults_locked()}


class SimulatedGlassesServer:
    """Runs both the BLE Control TCP NDJSON server and Wi-Fi Media HTTP/1.1 server."""

    def __init__(
        self,
        ble_host: str = "127.0.0.1",
        ble_port: int = 18761,
        wifi_host: str = "127.0.0.1",
        wifi_port: int = 18762,
        shared_secret: str = DEFAULT_SHARED_SECRET,
    ) -> None:
        self.core = SimulatedGlassesCore(
            shared_secret=shared_secret,
            ble_host=ble_host,
            ble_port=ble_port,
            wifi_host=wifi_host,
            wifi_port=wifi_port,
        )
        self._stop_evt = threading.Event()
        self._ble_sock: Optional[socket.socket] = None
        self._ble_thread: Optional[threading.Thread] = None
        self._http_server: Optional[ThreadingHTTPServer] = None
        self._http_thread: Optional[threading.Thread] = None

    def start(self) -> Tuple[int, int]:
        # 1. Start BLE Control NDJSON TCP server
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.core.ble_host, self.core.ble_port))
        srv.listen(8)
        srv.settimeout(0.2)
        self.core.ble_port = srv.getsockname()[1]
        self._ble_sock = srv

        self._ble_thread = threading.Thread(target=self._ble_accept_loop, daemon=True)
        self._ble_thread.start()

        # 2. Start Wi-Fi Media + Simulator HTTP server
        core = self.core

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt: str, *args: Any) -> None:
                return  # Keep test output clean & never log secrets

            def _send_json(self, code: int, body: Dict[str, Any]) -> None:
                raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _read_body(self) -> bytes:
                length = int(self.headers.get("Content-Length", "0"))
                return self.rfile.read(length) if length > 0 else b""

            def _reject_browser_origin(self) -> bool:
                if self.headers.get("Origin"):
                    self._send_json(403, {"error": "browser_origin_rejected"})
                    return True
                return False

            def do_GET(self) -> None:
                if self.path == "/v1/discovery":
                    self._send_json(200, core.discovery_descriptor())
                    return
                if self._reject_browser_origin():
                    return
                if not core.check_wifi_bearer(self.headers.get("Authorization")):
                    self._send_json(401, {"error": "unauthorized_or_expired"})
                    return
                if self.path == "/v1/media/status":
                    self._send_json(200, core.wifi_media_status())
                    return
                if self.path.startswith("/v1/media/frame/"):
                    fid_str = self.path.rsplit("/", 1)[-1]
                    if not fid_str.isdigit():
                        self._send_json(404, {"error": "invalid_frame_id"})
                        return
                    status, hdrs, data = core.wifi_get_frame_range(int(fid_str), self.headers.get("Range"))
                    self.send_response(status)
                    for k, v in hdrs.items():
                        self.send_header(k, v)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                self._send_json(404, {"error": "not_found"})

            def do_DELETE(self) -> None:
                if self._reject_browser_origin():
                    return
                if not core.check_wifi_bearer(self.headers.get("Authorization")):
                    self._send_json(401, {"error": "unauthorized_or_expired"})
                    return
                if self.path.startswith("/v1/media/frame/"):
                    fid_str = self.path.rsplit("/", 1)[-1]
                    if not fid_str.isdigit():
                        self._send_json(404, {"error": "invalid_frame_id"})
                        return
                    code = core.wifi_delete_frame(int(fid_str))
                    self.send_response(code)
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self._send_json(404, {"error": "not_found"})

            def do_POST(self) -> None:
                body = self._read_body()
                # Simulator-only test harness endpoints (NOT part of production firmware!)
                if self.path.startswith("/v1/sim/"):
                    try:
                        params = json.loads(body.decode("utf-8")) if body else {}
                    except Exception:
                        self._send_json(400, {"error": "bad_json"})
                        return
                    if self.path == "/v1/sim/reset":
                        core.reset()
                        self._send_json(200, {"ok": True})
                    elif self.path == "/v1/sim/button":
                        self._send_json(200, core.sim_button(str(params.get("action", "short_press"))))
                    elif self.path == "/v1/sim/battery":
                        self._send_json(200, core.sim_battery(params))
                    elif self.path == "/v1/sim/thermal":
                        self._send_json(200, core.sim_thermal(params))
                    elif self.path == "/v1/sim/fault":
                        self._send_json(200, core.sim_fault(params))
                    elif self.path == "/v1/sim/disconnect":
                        dropped = core.force_disconnect_all_ble()
                        self._send_json(200, {"ok": True, "dropped_clients": dropped, "session_epoch": core.session_epoch})
                    else:
                        self._send_json(404, {"error": "unknown_sim_endpoint"})
                    return

                if self._reject_browser_origin():
                    return
                if not core.check_wifi_bearer(self.headers.get("Authorization")):
                    self._send_json(401, {"error": "unauthorized_or_expired"})
                    return
                if self.path.startswith("/v1/media/audio/"):
                    sid = self.path.rsplit("/", 1)[-1]
                    code, resp = core.wifi_audio_push(sid, body)
                    self._send_json(code, resp)
                    return
                if self.path == "/v1/maintenance/ota/chunk":
                    code, resp = core.wifi_ota_chunk(body)
                    self._send_json(code, resp)
                    return
                self._send_json(404, {"error": "not_found"})

        httpd = ThreadingHTTPServer((self.core.wifi_host, self.core.wifi_port), Handler)
        httpd.daemon_threads = True
        self.core.wifi_port = httpd.server_address[1]
        self._http_server = httpd
        self._http_thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        self._http_thread.start()
        return self.core.ble_port, self.core.wifi_port

    def _ble_accept_loop(self) -> None:
        assert self._ble_sock is not None
        while not self._stop_evt.is_set():
            try:
                conn, _ = self._ble_sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            t = threading.Thread(target=self._handle_ble_conn, args=(conn,), daemon=True)
            t.start()

    def _handle_ble_conn(self, conn: socket.socket) -> None:
        self.core.register_ble_client(conn)
        conn.settimeout(0.5)
        buf = bytearray()
        try:
            while not self._stop_evt.is_set():
                try:
                    data = conn.recv(4096)
                except socket.timeout:
                    continue
                if not data:
                    break
                buf.extend(data)
                while b"\n" in buf:
                    nl = buf.index(b"\n")
                    line = bytes(buf[:nl])
                    del buf[: nl + 1]
                    if not line.strip():
                        continue
                    resp = self.core.handle_raw_line(line)
                    out = (json.dumps(resp, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
                    conn.sendall(out)
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass
            self.core.unregister_ble_client(conn, handle_drop=True)

    def stop(self) -> None:
        self._stop_evt.set()
        self.core.force_disconnect_all_ble()
        if self._ble_sock is not None:
            try:
                self._ble_sock.close()
            except OSError:
                pass
        if self._http_server is not None:
            self._http_server.shutdown()
            self._http_server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="ZYD HALO A0 Simulated Glasses Device")
    parser.add_argument("--ble-host", default="127.0.0.1")
    parser.add_argument("--ble-port", type=int, default=18761)
    parser.add_argument("--wifi-host", default="127.0.0.1")
    parser.add_argument("--wifi-port", type=int, default=18762)
    parser.add_argument("--secret", default=DEFAULT_SHARED_SECRET)
    args = parser.parse_args()

    srv = SimulatedGlassesServer(
        ble_host=args.ble_host,
        ble_port=args.ble_port,
        wifi_host=args.wifi_host,
        wifi_port=args.wifi_port,
        shared_secret=args.secret,
    )
    ble_p, wifi_p = srv.start()
    print(json.dumps({
        "status": "running",
        "protocol_version": srv.core.protocol_version,
        "ble_control_tcp": f"{args.ble_host}:{ble_p}",
        "wifi_media_http": f"http://{args.wifi_host}:{wifi_p}",
        "discovery_url": f"http://{args.wifi_host}:{wifi_p}/v1/discovery",
    }, ensure_ascii=False), flush=True)
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        srv.stop()


if __name__ == "__main__":
    main()
