#!/usr/bin/env python3
"""
Reusable Reference Client for ZYD HALO Simulated Glasses Device (for Agent 3 / SW-01 & CI).
Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import socket
import time
from typing import Any, Dict, List, Optional, Tuple


class MockGlassesClient:
    """Reference client implementing BLE control (NDJSON/TCP) + Wi-Fi media (HTTP Range) planes."""

    def __init__(
        self,
        ble_host: str = "127.0.0.1",
        ble_port: int = 18761,
        wifi_host: str = "127.0.0.1",
        wifi_port: int = 18762,
        shared_secret: str = "zyd-halo-a0-sim-dev-secret-do-not-use-in-prod",
        protocol_version: str = "1.0.0",
    ) -> None:
        self.ble_host = ble_host
        self.ble_port = ble_port
        self.wifi_host = wifi_host
        self.wifi_port = wifi_port
        self.shared_secret = shared_secret
        self.protocol_version = protocol_version
        self._sock: Optional[socket.socket] = None
        self._buf = bytearray()
        self.events: List[Dict[str, Any]] = []
        self.session_id: Optional[str] = None
        self.session_epoch: int = 0
        self.negotiated_version: str = protocol_version
        self._req_id = 0
        self._seq = 0

    def connect(self, timeout: float = 3.0) -> None:
        self.close()
        self._sock = socket.create_connection((self.ble_host, self.ble_port), timeout=timeout)
        self._sock.settimeout(timeout)
        self._buf.clear()

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def next_request_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def send_raw(self, raw_bytes: bytes) -> Dict[str, Any]:
        assert self._sock is not None, "BLE socket not connected"
        self._sock.sendall(raw_bytes)
        return self._read_next_response()

    def send_request(
        self,
        op: str,
        payload: Dict[str, Any],
        channel: str = "ble_control",
        request_id: Optional[int] = None,
        session_epoch: Optional[int] = None,
        protocol_version: Optional[str] = None,
    ) -> Dict[str, Any]:
        self._seq += 1
        rid = request_id if request_id is not None else self.next_request_id()
        env = {
            "protocol_version": protocol_version or self.protocol_version,
            "msg_type": "request",
            "channel": channel,
            "request_id": rid,
            "seq": self._seq,
            "session_id": self.session_id,
            "session_epoch": self.session_epoch if session_epoch is None else session_epoch,
            "timestamp_ms": int(time.monotonic() * 1000),
            "op": op,
            "payload": payload,
        }
        line = (json.dumps(env, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
        return self.send_raw(line)

    def _read_next_response(self) -> Dict[str, Any]:
        assert self._sock is not None
        while True:
            while b"\n" not in self._buf:
                chunk = self._sock.recv(4096)
                if not chunk:
                    raise ConnectionError("BLE control socket closed by peer")
                self._buf.extend(chunk)
            nl = self._buf.index(b"\n")
            line = bytes(self._buf[:nl])
            del self._buf[: nl + 1]
            msg = json.loads(line.decode("utf-8"))
            if msg.get("msg_type") == "event":
                self.events.append(msg)
                continue
            return msg

    def hello_and_authenticate(self, client_id: str = "sw01-ref-client") -> Dict[str, Any]:
        hello = self.send_request("hello", {
            "client_id": client_id,
            "client_version": "0.1.0",
            "min_protocol_version": "1.0.0",
            "max_protocol_version": "1.9.0",
            "requested_features": ["a0_voice", "a0_camera_wifi", "a0_4bat_telemetry"],
        })
        if hello.get("status") != "ok":
            raise RuntimeError(f"hello failed: {hello}")
        self.session_epoch = int(hello["payload"]["session_epoch"])
        self.negotiated_version = str(hello["payload"].get("negotiated_version", self.protocol_version))

        ch = self.send_request("auth.challenge", {"client_id": client_id})
        if ch.get("status") != "ok":
            raise RuntimeError(f"auth.challenge failed: {ch}")
        nonce = ch["payload"]["nonce"]
        proof = hmac.new(
            self.shared_secret.encode("utf-8"),
            f"{nonce}|{client_id}|{self.protocol_version}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        ver = self.send_request("auth.verify", {
            "client_id": client_id,
            "nonce": nonce,
            "proof_hmac": proof,
        })
        if ver.get("status") != "ok":
            raise RuntimeError(f"auth.verify failed: {ver}")
        self.session_id = ver["payload"]["session_id"]
        self.session_epoch = int(ver["payload"]["session_epoch"])
        return ver

    # ---- Wi-Fi HTTP Plane Helpers ----
    def http_request(
        self,
        method: str,
        path: str,
        headers: Optional[Dict[str, str]] = None,
        body: Optional[bytes] = None,
    ) -> Tuple[int, Dict[str, str], bytes]:
        conn = http.client.HTTPConnection(self.wifi_host, self.wifi_port, timeout=3.0)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            data = resp.read()
            hdrs = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, hdrs, data
        finally:
            conn.close()

    def sim_post(self, endpoint: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        raw = json.dumps(payload or {}).encode("utf-8")
        status, _, data = self.http_request(
            "POST", f"/v1/sim/{endpoint}", headers={"Content-Type": "application/json"}, body=raw
        )
        if status != 200:
            raise RuntimeError(f"sim/{endpoint} failed: HTTP {status} {data!r}")
        return json.loads(data.decode("utf-8"))

    def pull_frame_verified(self, frame_id: int, total_length: int, expected_sha256: str, token: str, chunk_size: int = 16384) -> bytes:
        buf = bytearray()
        offset = 0
        while offset < total_length:
            end = min(total_length - 1, offset + chunk_size - 1)
            status, hdrs, data = self.http_request(
                "GET",
                f"/v1/media/frame/{frame_id}",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Range": f"bytes={offset}-{end}",
                },
            )
            if status != 206:
                raise RuntimeError(f"Expected 206 Partial Content, got {status}: {data!r}")
            if hdrs.get("cache-control") != "no-store":
                raise RuntimeError(f"Missing Cache-Control: no-store: {hdrs}")
            if hdrs.get("etag") != f'"{expected_sha256}"':
                raise RuntimeError(f"ETag mismatch: {hdrs.get('etag')} vs {expected_sha256}")
            buf.extend(data)
            offset = end + 1
        actual_sha = hashlib.sha256(buf).hexdigest()
        if len(buf) != total_length or actual_sha != expected_sha256:
            raise RuntimeError(f"Frame integrity mismatch: len={len(buf)}/{total_length}, sha={actual_sha}/{expected_sha256}")
        return bytes(buf)
