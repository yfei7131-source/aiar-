#!/usr/bin/env python3
"""
Cross-Implementation Shared Protocol Vector Verifier (C11 Firmware Core Binary).
Executes ALL shared test vectors from interfaces/device_protocol/test_vectors/protocol_vectors.json
(v1.0.0 TV-01..TV-12 + v1.1.0 TV-13..TV-18) directly against the compiled C11 firmware binary
(zyd_halo_fw_sim) to guarantee 1:1 parity with the Python simulated glasses device.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import pathlib
import subprocess
from typing import Any, Dict, List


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
        assert isinstance(actual_list, list) and len(actual_list) == expected_len, f"[{label}] len(payload.{k}) mismatch"


class C11SimProcess:
    def __init__(self, cmd: List[str]) -> None:
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )

    def send_line(self, line: str) -> Dict[str, Any]:
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(line.rstrip("\r\n") + "\n")
        self.proc.stdin.flush()
        out = self.proc.stdout.readline()
        if not out:
            err = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"C11 simulator exited unexpectedly: {err}")
        return json.loads(out)

    def close(self) -> None:
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.wait(timeout=5)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sim-cmd-json", required=True, help="JSON array command to launch zyd_halo_fw_sim")
    parser.add_argument("--vectors", required=True, help="Path to protocol_vectors.json")
    args = parser.parse_args()

    vec_doc = json.loads(pathlib.Path(args.vectors).read_text(encoding="utf-8"))
    secret = vec_doc["shared_secret"]
    sim_cmd = json.loads(args.sim_cmd_json)

    sim = C11SimProcess(sim_cmd)
    results: List[Dict[str, Any]] = []
    try:
        for vec in vec_doc["vectors"]:
            vid = vec["vector_id"]
            ctx: Dict[str, Any] = {}
            session_id = None
            session_epoch = 0
            req_id = 0
            last_nonce = ""
            stale_epoch = 0

            def send_req(
                op: str,
                payload: Dict[str, Any],
                rid: int | None = None,
                ep: int | None = None,
                channel: str = "ble_control",
                proto_ver: str = "1.0.0",
            ) -> Dict[str, Any]:
                nonlocal req_id
                if rid is None:
                    req_id += 1
                    rid = req_id
                env = {
                    "protocol_version": proto_ver,
                    "msg_type": "request",
                    "channel": channel,
                    "request_id": rid,
                    "seq": rid,
                    "session_id": session_id,
                    "session_epoch": session_epoch if ep is None else ep,
                    "timestamp_ms": 1000 + rid * 10,
                    "op": op,
                    "payload": payload,
                }
                return sim.send_line(json.dumps(env, separators=(",", ":"), ensure_ascii=False))

            def do_auth(cid: str) -> None:
                nonlocal session_id, session_epoch
                h = send_req("hello", {
                    "client_id": cid, "client_version": "0.1.0",
                    "min_protocol_version": "1.0.0", "max_protocol_version": "1.9.0",
                    "requested_features": ["a0_voice", "a0_camera_wifi"],
                })
                assert h["status"] == "ok", f"C11 hello failed: {h}"
                session_epoch = h["payload"]["session_epoch"]
                ch = send_req("auth.challenge", {"client_id": cid})
                assert ch["status"] == "ok"
                nonce = ch["payload"]["nonce"]
                proof = hmac.new(secret.encode("utf-8"), f"{nonce}|{cid}|1.0.0".encode("utf-8"), hashlib.sha256).hexdigest()
                v = send_req("auth.verify", {"client_id": cid, "nonce": nonce, "proof_hmac": proof})
                assert v["status"] == "ok", f"C11 auth.verify failed: {v}"
                session_id = v["payload"]["session_id"]
                session_epoch = v["payload"]["session_epoch"]

            pre = vec.get("preconditions", {})
            if pre.get("reset"):
                sim.send_line("@sim reset")
            if pre.get("authenticate"):
                do_auth("c11-vec-client")
            elif pre.get("do_hello"):
                h = send_req("hello", {
                    "client_id": "c11-vec-client", "client_version": "0.1.0",
                    "min_protocol_version": "1.0.0", "max_protocol_version": "1.9.0",
                    "requested_features": [],
                })
                assert h["status"] == "ok"
                session_epoch = h["payload"]["session_epoch"]
            if pre.get("grant_consent"):
                c = send_req("privacy.consent.set", {"granted": True, "scope": pre["grant_consent"]})
                assert c["status"] == "ok"

            for idx, step in enumerate(vec["steps"]):
                label = f"C11:{vid}#step{idx+1}"
                act = step["action"]
                if act == "send":
                    req_obj = _substitute_vars(step["request"], ctx)
                    resp = sim.send_line(json.dumps(req_obj, separators=(",", ":"), ensure_ascii=False))
                    _assert_response(resp, step["expect"], label)
                elif act == "send_raw":
                    resp = sim.send_line(step["raw"].strip())
                    _assert_response(resp, step["expect"], label)
                elif act == "send_authed":
                    payload = _substitute_vars(step.get("payload", {}), ctx)
                    resp = send_req(
                        step["op"],
                        payload,
                        rid=step.get("request_id"),
                        channel=step.get("channel", "ble_control"),
                    )
                    _assert_response(resp, step["expect"], label)
                    for var_name, dotted in (step.get("capture_field") or {}).items():
                        ctx[var_name] = _get_dotted(resp, dotted)
                elif act == "auth_challenge":
                    resp = send_req("auth.challenge", {"client_id": step["client_id"]})
                    _assert_response(resp, step["expect"], label)
                    last_nonce = resp["payload"]["nonce"]
                elif act == "auth_verify_bad_hmac":
                    resp = send_req("auth.verify", {"client_id": step["client_id"], "nonce": last_nonce, "proof_hmac": "0" * 64})
                    _assert_response(resp, step["expect"], label)
                elif act == "auth_verify_valid":
                    proof = hmac.new(secret.encode("utf-8"), f"{last_nonce}|{step['client_id']}|1.0.0".encode("utf-8"), hashlib.sha256).hexdigest()
                    resp = send_req("auth.verify", {"client_id": step["client_id"], "nonce": last_nonce, "proof_hmac": proof})
                    _assert_response(resp, step["expect"], label)
                    session_id = resp["payload"]["session_id"]
                    session_epoch = resp["payload"]["session_epoch"]
                elif act == "auth_verify_replay_last_nonce":
                    proof = hmac.new(secret.encode("utf-8"), f"{last_nonce}|{step['client_id']}|1.0.0".encode("utf-8"), hashlib.sha256).hexdigest()
                    resp = send_req("auth.verify", {"client_id": step["client_id"], "nonce": last_nonce, "proof_hmac": proof})
                    _assert_response(resp, step["expect"], label)
                elif act == "sim_button":
                    sim.send_line(f"@sim button {step['button_action']}")
                elif act == "sim_battery":
                    bp = step["battery_payload"]
                    present = -1 if "present" not in bp else (1 if bp["present"] else 0)
                    vmv = bp.get("voltage_mv", -1)
                    soc = bp.get("soc_pct", -1)
                    temp = bp.get("temp_c_x10", -9999)
                    flags = bp.get("hw_prot_flags", -1)
                    sim.send_line(f"@sim battery {bp['slot']} {present} {vmv} {soc} {temp} {flags}")
                elif act == "sim_cell_observability":
                    opay = step["obs_payload"]
                    hw_obs = 1 if opay.get("hw_prot_observable", True) else 0
                    vmask = opay.get("valid_mask", -1)
                    sim.send_line(
                        f"@sim cell_obs {opay['slot']} {opay.get('measurement_state', 'measured')} "
                        f"{hw_obs} {opay.get('charger_state', 'idle')} {vmask}"
                    )
                elif act == "sim_i2c_fault":
                    ip = step["i2c_payload"]
                    c55 = 1 if ip.get("conflict_0x55") else 0
                    bmi = 1 if ip.get("bmi270_level_fault") else 0
                    sim.send_line(f"@sim i2c_fault {c55} {bmi}")
                elif act == "sim_audio_backpressure":
                    bp = step["bp_payload"]
                    pct = int(bp.get("rx_buffer_pct", 0))
                    fp = 1 if bp.get("force_pause") else 0
                    sim.send_line(f"@sim audio_bp {pct} {fp}")
                elif act == "sim_thermal":
                    tp = step["thermal_payload"]
                    sim.send_line(f"@sim thermal {tp.get('skin_left_c_x10', 355)} {tp.get('skin_right_c_x10', 358)}")
                elif act == "sim_fault":
                    for k, v in step["fault_payload"].items():
                        sim.send_line(f"@sim fault {k} {1 if v else 0}")
                elif act == "disconnect_and_reconnect":
                    stale_epoch = session_epoch
                    sim.send_line("@sim disconnect")
                    session_id = None
                    do_auth("c11-vec-reconn")
                    if step.get("expect_epoch_increment"):
                        assert session_epoch > stale_epoch, f"[{label}] epoch did not increment"
                elif act == "send_with_stale_epoch":
                    resp = send_req(step["op"], step.get("payload", {}), ep=stale_epoch)
                    _assert_response(resp, step["expect"], label)
                else:
                    raise ValueError(f"Unknown action: {act}")
            results.append({"vector_id": vid, "category": vec["category"], "status": "PASS"})
    finally:
        sim.close()

    print(json.dumps({
        "suite": "c11_firmware_core_shared_protocol_vectors",
        "protocol_version": vec_doc["protocol_version"],
        "status": "PASS",
        "vectors_passed": len(results),
        "vectors_total": len(results),
        "vectors": results,
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
