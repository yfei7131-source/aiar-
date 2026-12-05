#!/usr/bin/env python3
"""
Automated Protocol Compliance & Simulated Glasses Device Test Suite (v1.1.0 + v1.0.0 regressions).
Runs:
  1. DEVICE_PROTOCOL.json structural integrity checks (v1.1.0 + honest USB-C unverified flag)
  2. All 18 shared test vectors from test_vectors/protocol_vectors.json (TV-01..TV-18)
  3. Wi-Fi Media HTTP Range pull, SHA-256 ETag check, DELETE cleanup, bad Range 416, Origin 403, disconnect revocation 401
  4. Wi-Fi audio streaming endpoint & OTA chunk digest verification happy path
"""

from __future__ import annotations

import hashlib
import hmac
import json
import pathlib
import sys
import time
from typing import Any, Dict, List

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "simulator"))

from mock_client import MockGlassesClient
from mock_glasses_device import SimulatedGlassesServer


def _get_dotted(obj: Dict[str, Any], dotted_key: str) -> Any:
    cur: Any = obj
    for part in dotted_key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise AssertionError(f"Missing expected key '{dotted_key}' in {obj}")
        cur = cur[part]
    return cur


def _substitute_vars(val: Any, ctx: Dict[str, Any]) -> Any:
    if isinstance(val, str) and val.startswith("$"):
        return ctx[val[1:]]
    if isinstance(val, dict):
        return {k: _substitute_vars(v, ctx) for k, v in val.items()}
    if isinstance(val, list):
        return [_substitute_vars(v, ctx) for v in val]
    return val


def _assert_response(resp: Dict[str, Any], expect: Dict[str, Any], label: str) -> None:
    if "status" in expect:
        assert resp.get("status") == expect["status"], f"[{label}] status={resp.get('status')} != {expect['status']} resp={resp}"
    if "error_code" in expect:
        actual_code = 0 if resp.get("status") == "ok" else (resp.get("error") or {}).get("code")
        assert actual_code == expect["error_code"], f"[{label}] error_code={actual_code} != {expect['error_code']} resp={resp}"
    if "error_name" in expect:
        actual_name = (resp.get("error") or {}).get("name")
        assert actual_name == expect["error_name"], f"[{label}] error_name={actual_name} != {expect['error_name']} resp={resp}"
    payload = resp.get("payload") or {}
    for k, expected_v in (expect.get("payload_equals") or {}).items():
        actual_v = _get_dotted(payload, k)
        assert actual_v == expected_v, f"[{label}] payload.{k}={actual_v!r} != {expected_v!r}"
    for k in (expect.get("payload_has_keys") or []):
        _get_dotted(payload, k)
    for k, expected_len in (expect.get("payload_list_len") or {}).items():
        actual_list = _get_dotted(payload, k)
        assert isinstance(actual_list, list) and len(actual_list) == expected_len, (
            f"[{label}] len(payload.{k})={len(actual_list) if isinstance(actual_list, list) else type(actual_list)} != {expected_len}"
        )


def test_protocol_schema_integrity() -> Dict[str, Any]:
    spec_path = ROOT / "DEVICE_PROTOCOL.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    for key in (
        "protocol_id", "version", "compatibility", "channels", "discovery",
        "lifecycle", "envelope", "operations", "async_events", "error_codes",
        "fault_code_registry", "audio_frame_spec", "dfu_spec", "timeouts_and_reconnect"
    ):
        assert key in spec, f"DEVICE_PROTOCOL.json missing top-level key: {key}"
    assert spec["version"] == "1.1.0"
    assert spec["compatibility"]["min_supported_version"] == "1.0.0"
    assert "ble_control" in spec["channels"] and "wifi_media" in spec["channels"] and "usbc_maintenance" in spec["channels"]
    assert spec["channels"]["usbc_maintenance"]["physical_transport_verified"] is False
    assert spec["dfu_spec"]["transports"]["usbc_maintenance"]["physical_transport_verified"] is False
    assert "camera_jpeg_frame" in spec["channels"]["ble_control"]["prohibited_payloads"]
    assert "raw_pcm_16khz_continuous" in spec["channels"]["ble_control"]["prohibited_payloads"]
    return {
        "test": "protocol_schema_integrity",
        "protocol_version": spec["version"],
        "status": "PASS",
        "operations_count": len(spec["operations"]),
        "error_codes_count": len(spec["error_codes"]),
        "fault_code_registry_count": len(spec["fault_code_registry"]),
    }


def run_shared_vectors(ble_port: int, wifi_port: int) -> List[Dict[str, Any]]:
    vec_doc = json.loads((ROOT / "test_vectors" / "protocol_vectors.json").read_text(encoding="utf-8"))
    secret = vec_doc["shared_secret"]
    results: List[Dict[str, Any]] = []

    for vec in vec_doc["vectors"]:
        vid = vec["vector_id"]
        client = MockGlassesClient(ble_port=ble_port, wifi_port=wifi_port, shared_secret=secret)
        ctx: Dict[str, Any] = {}
        last_nonce = ""
        stale_epoch = 0
        try:
            pre = vec.get("preconditions", {})
            if pre.get("reset"):
                client.sim_post("reset")
            client.connect()
            if pre.get("authenticate"):
                client.hello_and_authenticate("sw01-vec-client")
            elif pre.get("do_hello"):
                h = client.send_request("hello", {
                    "client_id": "sw01-vec-client",
                    "client_version": "0.1.0",
                    "min_protocol_version": "1.0.0",
                    "max_protocol_version": "1.9.0",
                    "requested_features": ["a0_voice", "a0_camera_wifi"],
                })
                assert h["status"] == "ok"
                client.session_epoch = h["payload"]["session_epoch"]
            if pre.get("grant_consent"):
                c = client.send_request("privacy.consent.set", {"granted": True, "scope": pre["grant_consent"]})
                assert c["status"] == "ok"

            for idx, step in enumerate(vec["steps"]):
                label = f"{vid}#step{idx+1}"
                act = step["action"]
                if act == "send":
                    req_obj = _substitute_vars(step["request"], ctx)
                    raw = (json.dumps(req_obj, separators=(",", ":")) + "\n").encode("utf-8")
                    resp = client.send_raw(raw)
                    _assert_response(resp, step["expect"], label)
                elif act == "send_raw":
                    resp = client.send_raw(step["raw"].encode("utf-8"))
                    _assert_response(resp, step["expect"], label)
                elif act == "send_authed":
                    payload = _substitute_vars(step.get("payload", {}), ctx)
                    resp = client.send_request(
                        step["op"],
                        payload,
                        channel=step.get("channel", "ble_control"),
                        request_id=step.get("request_id"),
                    )
                    _assert_response(resp, step["expect"], label)
                    for var_name, dotted in (step.get("capture_field") or {}).items():
                        ctx[var_name] = _get_dotted(resp, dotted)
                elif act == "auth_challenge":
                    resp = client.send_request("auth.challenge", {"client_id": step["client_id"]})
                    _assert_response(resp, step["expect"], label)
                    last_nonce = resp["payload"]["nonce"]
                elif act == "auth_verify_bad_hmac":
                    resp = client.send_request("auth.verify", {
                        "client_id": step["client_id"], "nonce": last_nonce, "proof_hmac": "0" * 64
                    })
                    _assert_response(resp, step["expect"], label)
                elif act == "auth_verify_valid":
                    proof = hmac.new(
                        secret.encode("utf-8"),
                        f"{last_nonce}|{step['client_id']}|1.0.0".encode("utf-8"),
                        hashlib.sha256,
                    ).hexdigest()
                    resp = client.send_request("auth.verify", {
                        "client_id": step["client_id"], "nonce": last_nonce, "proof_hmac": proof
                    })
                    _assert_response(resp, step["expect"], label)
                    client.session_id = resp["payload"]["session_id"]
                    client.session_epoch = resp["payload"]["session_epoch"]
                elif act == "auth_verify_replay_last_nonce":
                    proof = hmac.new(
                        secret.encode("utf-8"),
                        f"{last_nonce}|{step['client_id']}|1.0.0".encode("utf-8"),
                        hashlib.sha256,
                    ).hexdigest()
                    resp = client.send_request("auth.verify", {
                        "client_id": step["client_id"], "nonce": last_nonce, "proof_hmac": proof
                    })
                    _assert_response(resp, step["expect"], label)
                elif act == "sim_button":
                    client.sim_post("button", {"action": step["button_action"]})
                elif act == "sim_battery":
                    client.sim_post("battery", step["battery_payload"])
                elif act == "sim_cell_observability":
                    client.sim_post("cell_observability", step["obs_payload"])
                elif act == "sim_i2c_fault":
                    client.sim_post("i2c_fault", step["i2c_payload"])
                elif act == "sim_audio_backpressure":
                    client.sim_post("audio_backpressure", step["bp_payload"])
                elif act == "sim_thermal":
                    client.sim_post("thermal", step["thermal_payload"])
                elif act == "sim_fault":
                    client.sim_post("fault", step["fault_payload"])
                elif act == "disconnect_and_reconnect":
                    stale_epoch = client.session_epoch
                    client.close()
                    time.sleep(0.05)
                    client.connect()
                    client.hello_and_authenticate("sw01-vec-client-reconn")
                    if step.get("expect_epoch_increment"):
                        assert client.session_epoch > stale_epoch, f"[{label}] epoch did not increment: {client.session_epoch} <= {stale_epoch}"
                elif act == "send_with_stale_epoch":
                    resp = client.send_request(step["op"], step.get("payload", {}), session_epoch=stale_epoch)
                    _assert_response(resp, step["expect"], label)
                else:
                    raise ValueError(f"Unknown test action: {act}")
            results.append({"vector_id": vid, "category": vec["category"], "status": "PASS"})
        finally:
            client.close()
    return results


def test_wifi_media_end_to_end_and_security(ble_port: int, wifi_port: int) -> Dict[str, Any]:
    client = MockGlassesClient(ble_port=ble_port, wifi_port=wifi_port)
    try:
        client.sim_post("reset")
        st, _, raw = client.http_request("GET", "/v1/discovery")
        assert st == 200
        disc = json.loads(raw.decode("utf-8"))
        assert disc["protocol_version"] == "1.1.0"
        assert disc["min_compatible_version"] == "1.0.0"
        assert disc["hardware_frozen"] is False
        assert disc["usbc_physical_transport_verified"] is False
        assert disc["simulated"] is True

        client.connect()
        client.hello_and_authenticate("sw01-wifi-e2e")
        client.sim_post("button", {"action": "hold_3s_pairing_window"})
        sess = client.send_request("media.session.open", {"ttl_ms": 60000, "purpose": "photo_pull"})
        assert sess["status"] == "ok"
        token = sess["payload"]["token"]
        assert len(token) == 64

        client.send_request("privacy.consent.set", {"granted": True, "scope": ["camera", "microphone"]})
        client.sim_post("fault", {"privacy_hw_verified_mock_fixture": True})
        cap = client.send_request("media.capture.request", {
            "kind": "photo_jpeg", "width": 640, "height": 480, "quality": 80, "require_privacy_led": True
        })
        assert cap["status"] == "ok"
        frame_id = cap["payload"]["frame_id"]
        total_len = cap["payload"]["byte_length"]
        sha = cap["payload"]["sha256"]
        assert total_len > 16384

        st_org, _, _ = client.http_request("GET", "/v1/media/status", headers={
            "Authorization": f"Bearer {token}", "Origin": "https://evil.example"
        })
        assert st_org == 403, f"Expected 403 on Origin header, got {st_org}"

        st_no_range, _, _ = client.http_request("GET", f"/v1/media/frame/{frame_id}", headers={"Authorization": f"Bearer {token}"})
        assert st_no_range == 416
        st_big_range, _, _ = client.http_request("GET", f"/v1/media/frame/{frame_id}", headers={
            "Authorization": f"Bearer {token}", "Range": "bytes=0-20000"
        })
        assert st_big_range == 416

        jpeg_bytes = client.pull_frame_verified(frame_id, total_len, sha, token, chunk_size=16384)
        assert jpeg_bytes[:2] == b"\xFF\xD8" and jpeg_bytes[-2:] == b"\xFF\xD9"

        st_del, _, _ = client.http_request("DELETE", f"/v1/media/frame/{frame_id}", headers={"Authorization": f"Bearer {token}"})
        assert st_del == 204
        st_after, _, raw_after = client.http_request("GET", "/v1/media/status", headers={"Authorization": f"Bearer {token}"})
        assert st_after == 200 and json.loads(raw_after.decode("utf-8"))["captured"] is False

        vs = client.send_request("voice.request.start", {
            "intent": "transcribe", "codec": "pcm_16k_s16le", "bitrate_kbps": 256,
            "sample_rate_hz": 16000, "frame_ms": 20, "max_duration_ms": 15000, "preferred_channel": "wifi_media"
        })
        assert vs["status"] == "ok" and vs["payload"]["assigned_channel"] == "wifi_media"
        sid = vs["payload"]["stream_id"]
        st_aud, _, raw_aud = client.http_request(
            "POST", f"/v1/media/audio/{sid}",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream"},
            body=b"\x01\x02" * 1600,
        )
        assert st_aud == 200 and json.loads(raw_aud.decode("utf-8"))["total_bytes"] == 3200

        ota_img = b"ZYD-HALO-A0-SIM-OTA-IMAGE-" * 128
        ota_sha = hashlib.sha256(ota_img).hexdigest()
        prep = client.send_request("ota.prepare", {
            "target_version": "0.2.0", "image_size_bytes": len(ota_img),
            "image_sha256": ota_sha, "min_battery_soc_pct": 30, "transport": "wifi_media"
        })
        assert prep["status"] == "ok" and prep["payload"]["dfu_state"] == "PREPARED"
        st_ota, _, _ = client.http_request(
            "POST", "/v1/maintenance/ota/chunk",
            headers={"Authorization": f"Bearer {token}"},
            body=ota_img,
        )
        assert st_ota == 200
        commit = client.send_request("ota.commit", {
            "ota_session_id": prep["payload"]["ota_session_id"], "expected_sha256": ota_sha
        })
        assert commit["status"] == "ok" and commit["payload"]["verified"] is True
        assert commit["payload"]["dfu_state"] == "READY_TO_REBOOT"

        client.sim_post("disconnect")
        time.sleep(0.05)
        st_revoked, _, _ = client.http_request("GET", "/v1/media/status", headers={"Authorization": f"Bearer {token}"})
        assert st_revoked == 401, f"Expected 401 after BLE disconnect, got {st_revoked}"

        return {
            "test": "wifi_media_end_to_end_and_security",
            "status": "PASS",
            "verified_jpeg_bytes": len(jpeg_bytes),
            "ota_bytes": len(ota_img),
        }
    finally:
        client.close()


def main() -> int:
    srv = SimulatedGlassesServer(ble_port=0, wifi_port=0)
    ble_port, wifi_port = srv.start()
    try:
        schema_res = test_protocol_schema_integrity()
        vec_results = run_shared_vectors(ble_port, wifi_port)
        wifi_res = test_wifi_media_end_to_end_and_security(ble_port, wifi_port)
        summary = {
            "suite": "zyd_halo_device_protocol_v1_1",
            "protocol_version": "1.1.0",
            "status": "PASS",
            "schema_check": schema_res,
            "shared_vectors_passed": len(vec_results),
            "shared_vectors_total": len(vec_results),
            "vectors": vec_results,
            "wifi_media_e2e": wifi_res,
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0
    finally:
        srv.stop()


if __name__ == "__main__":
    raise SystemExit(main())
