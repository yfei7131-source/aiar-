"""Unit tests for ZYD HALO SW-02 core runtime: privacy, log redaction, WAV/ASR/TTS,
4-battery unmeasurable telemetry decoding, protocol error taxonomy, AI adapters, extensions.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from runtime.ai_adapter import AIErrorCode, AIModelRegistry, AIRequest
from runtime.audio import (
    AudioErrorCode,
    AudioPipelineError,
    DeterministicAcousticASRAdapter,
    LocalPcmTTSAdapter,
    get_reproducible_sample_wav,
    inspect_wav_bytes,
    list_reproducible_samples,
)
from runtime.config import RuntimeConfig
from runtime.extensions import ExtensionRegistry
from runtime.privacy import (
    EphemeralRecord,
    PermissionDeniedError,
    PermissionScope,
    PrivacyAndPermissionManager,
)
from runtime.protocol_fw01 import (
    FAULT_CODE_REGISTRY,
    PROTOCOL_ERROR_CATALOG,
    decode_fault_codes,
    decode_hw_prot_flags,
    parse_device_telemetry,
    parse_dfu_capabilities,
    parse_dfu_status,
    truncate_utf8_bytes,
)
from runtime.protocol_port import CellObservabilityState
from runtime.security import REDACTED, sanitize_obj, sanitize_text


class PrivacyAndSecurityTests(unittest.TestCase):
    def test_defaults_denied_and_reserved_cannot_be_enabled(self) -> None:
        mgr = PrivacyAndPermissionManager()
        perms = mgr.get_permissions()
        self.assertTrue(all(v is False for v in perms.values()))
        with self.assertRaises(PermissionDeniedError):
            mgr.require([PermissionScope.MICROPHONE, PermissionScope.DEVICE_LINK])
        with self.assertRaises(PermissionError):
            mgr.set_permission(PermissionScope.CAMERA_RESERVED, True)
        with self.assertRaises(PermissionError):
            mgr.set_permission(PermissionScope.LOCATION_RESERVED, True)

    def test_ephemeral_storage_and_purge_receipt(self) -> None:
        mgr = PrivacyAndPermissionManager()
        sha = mgr.register_transient_audio("buf-1", b"RIFFtestbytes")
        self.assertEqual(len(sha), 64)
        mgr.add_ephemeral_record(
            EphemeralRecord(
                record_id="r1",
                request_id="req1",
                created_at_utc="2026-12-04T13:00:00Z",
                mode="simulated_device",
                provider="mock_deterministic",
                status="OK",
                transcript="hello",
                response_text="world",
            )
        )
        self.assertEqual(len(mgr.list_records()), 1)
        self.assertFalse(mgr.privacy_status()["disk_persistence_enabled"])

        receipt = mgr.purge_all_user_data()
        self.assertEqual(receipt.records_cleared, 1)
        self.assertEqual(receipt.audio_buffers_cleared, 1)
        self.assertEqual(len(mgr.list_records()), 0)
        self.assertEqual(mgr.privacy_status()["active_transient_audio_buffers"], 0)

    def test_credential_sanitization_and_log_redaction(self) -> None:
        raw_err = (
            "Upstream HTTP 401 failed with Authorization: Bearer deadbeef1234567890abcdef "
            "and x-goog-api-key=AIzaSyDummyKey12345678901234567890 "
            "and sk-proj-FakeOpenAIKey1234567890abcd"
        )
        clean = sanitize_text(raw_err)
        self.assertNotIn("deadbeef1234567890abcdef", clean)
        self.assertNotIn("AIzaSyDummyKey", clean)
        self.assertNotIn("sk-proj-FakeOpenAIKey", clean)
        self.assertIn(REDACTED, clean)

        nested = sanitize_obj(
            {
                "token": "0123456789abcdef" * 4,
                "passphrase": "ephemeral-wifi-passphrase",
                "proof_hmac": "abcdef" * 10,
                "safe_field": "device-ok",
                "nested": {"api_key": "sk-secret1234567890123456", "detail": raw_err},
            }
        )
        self.assertEqual(nested["token"], REDACTED)
        self.assertEqual(nested["passphrase"], REDACTED)
        self.assertEqual(nested["proof_hmac"], REDACTED)
        self.assertEqual(nested["safe_field"], "device-ok")
        self.assertEqual(nested["nested"]["api_key"], REDACTED)
        self.assertNotIn("AIzaSyDummyKey", nested["nested"]["detail"])


class FourBatteryAndProtocolTelemetryTests(unittest.TestCase):
    def test_four_battery_marks_absent_and_missing_cells_unmeasurable(self) -> None:
        payload = {
            "privacy_hw_interlock_verified": False,
            "battery_system": {
                "hw_protection_primary": True,
                "pack_profile": "PACK-142",
                "aggregate_soc_pct": 79,
                "vsys_mv": 3910,
                "sw_cutoff_mv": 3200,
                "active_discharge_priority": "BASE_ONLY_DERATED",
                "hotswap_in_progress": True,
                "wet_cutoff_left": True,
                "wet_cutoff_right": False,
                "cells": [
                    {
                        "slot": "right_base",
                        "role": "base",
                        "present": True,
                        "voltage_mv": 3920,
                        "current_ma": -15,
                        "soc_pct": 80,
                        "temp_c_x10": 320,
                        "hw_prot_flags": 0x00,
                    },
                    {
                        "slot": "right_detachable",
                        "role": "detachable",
                        "present": False,
                        "voltage_mv": 4100,  # stale value must NOT leak when absent!
                        "soc_pct": 85,
                        "hw_prot_flags": 0x00,
                    },
                    {
                        "slot": "left_base",
                        "role": "base",
                        "present": True,
                        "voltage_mv": None,
                        "soc_pct": None,
                        "hw_prot_flags": 0x22,  # UV + WET_CUTOFF
                    },
                    # left_detachable intentionally omitted to test missing-slot handling
                ],
            },
            "thermal": {
                "governor_state": "WARN_DERATE",
                "skin_left_c_x10": 395,
                "skin_right_c_x10": None,
                "max_cell_c_x10": 455,
                "skin_target_max_c_x10": 410,
            },
        }
        bs, th, unmeas = parse_device_telemetry(payload, hardware_frozen=False, simulated=True)
        self.assertEqual(len(bs.cells), 4)

        by_slot = {c.slot: c for c in bs.cells}
        self.assertEqual(by_slot["right_base"].observability, CellObservabilityState.SIMULATOR_TELEMETRY)
        self.assertEqual(by_slot["right_detachable"].observability, CellObservabilityState.ABSENT_UNMEASURABLE)
        self.assertIsNone(by_slot["right_detachable"].voltage_mv)
        self.assertIsNone(by_slot["right_detachable"].soc_pct)
        self.assertEqual(by_slot["left_base"].observability, CellObservabilityState.UNKNOWN_UNMEASURABLE)
        self.assertEqual(by_slot["left_base"].hw_prot_labels, ["UV", "WET_CUTOFF"])
        self.assertEqual(by_slot["left_detachable"].observability, CellObservabilityState.UNKNOWN_UNMEASURABLE)

        self.assertEqual(th.governor_state, "WARN_DERATE")
        self.assertEqual(th.skin_left_c, 39.5)
        self.assertIsNone(th.skin_right_c)
        self.assertTrue(any("hardware_frozen=false" in u for u in unmeas))
        self.assertTrue(any("left_detachable" in u for u in unmeas))

    def test_hw_prot_bitmask_and_ble_utf8_truncation_and_error_catalog(self) -> None:
        self.assertEqual(decode_hw_prot_flags(0x3F), ["OV", "UV", "OC", "SC", "REV_BLOCK", "WET_CUTOFF"])
        long_zh = "蓝牙控制通道单条消息严格受限于512字节。" * 30
        truncated = truncate_utf8_bytes(long_zh, 512)
        self.assertLessEqual(len(truncated.encode("utf-8")), 512)
        # Verify complete v1.1.0 47-code error catalog & 16-code fault registry
        self.assertEqual(len(PROTOCOL_ERROR_CATALOG), 47)
        for code in (0, 1003, 1104, 1204, 1501, 1509, 1510, 1511, 1605, 1606, 1607, 1608, 1609):
            self.assertIn(code, PROTOCOL_ERROR_CATALOG)
        self.assertEqual(len(FAULT_CODE_REGISTRY), 16)
        decoded = decode_fault_codes([2011, 2012, 2013])
        self.assertEqual([d["code"] for d in decoded], [
            "F_I2C_BUS_CONFLICT_OR_ERROR",
            "F_TELEMETRY_CHANNEL_UNAVAILABLE",
            "F_IMU_LEVEL_OR_INIT_FAULT",
        ])

    def test_v110_unavailable_valid_mask_honesty_and_dfu_parsers(self) -> None:
        payload = {
            "privacy_hw_interlock_verified": False,
            "active_fault_codes": [2011, 2012, 2013],
            "battery_system": {
                "hw_protection_primary": True,
                "pack_profile": "PACK-142",
                "telemetry_capability": "degraded_partial",
                "unknown_channel_mask": 0x08,
                "soc_source": "estimated",
                "aggregate_soc_pct": 80,
                "vsys_mv": 3900,
                "sw_cutoff_mv": 3200,
                "active_discharge_priority": "DETACHABLE_PRIMARY",
                "hotswap_in_progress": False,
                "wet_cutoff_left": False,
                "wet_cutoff_right": False,
                "cells": [
                    {
                        "slot": "right_base",
                        "role": "base",
                        "present": True,
                        "voltage_mv": 3910,
                        "current_ma": -20,
                        "soc_pct": 80,
                        "temp_c_x10": 310,
                        "measurement_state": "measured",
                        "valid_mask": 0x3F,
                        "hw_prot_observable": True,
                        "charger_state": "not_charging",
                        "fault_codes": [],
                    },
                    {
                        "slot": "right_detachable",
                        "role": "detachable",
                        "present": True,
                        "voltage_mv": 3920,
                        "current_ma": -25,
                        "soc_pct": 81,
                        "temp_c_x10": 315,
                        "measurement_state": "estimated",
                        "valid_mask": 0x2F,  # bit4 hw_prot_observable=0
                        "hw_prot_observable": False,
                        "charger_state": "unknown",
                        "fault_codes": [],
                    },
                    {
                        "slot": "left_base",
                        "role": "base",
                        "present": True,
                        "voltage_mv": 3900,
                        "current_ma": -15,
                        "soc_pct": 79,
                        "temp_c_x10": 308,
                        "measurement_state": "measured",
                        "valid_mask": 0x3F,
                        "hw_prot_observable": True,
                        "charger_state": "not_charging",
                        "fault_codes": [],
                    },
                    {
                        "slot": "left_detachable",
                        "role": "detachable",
                        "present": True,
                        "voltage_mv": 4050,  # MUST be masked out when measurement_state=unavailable!
                        "current_ma": -10,
                        "soc_pct": 85,
                        "temp_c_x10": 300,
                        "measurement_state": "unavailable",
                        "valid_mask": 0x00,
                        "hw_prot_observable": False,
                        "charger_state": "unknown",
                        "fault_codes": [2012],
                    },
                ],
            },
            "thermal": {
                "governor_state": "NORMAL",
                "sensor_validity_mask": 0x01,  # skin_right bit1 invalid!
                "skin_left_c_x10": 350,
                "skin_right_c_x10": 355,
                "max_cell_c_x10": 315,
                "skin_target_max_c_x10": 410,
            },
        }
        bs, th, unmeas = parse_device_telemetry(payload, hardware_frozen=False, simulated=True)
        self.assertEqual(bs.telemetry_capability, "degraded_partial")
        self.assertEqual(bs.unknown_channel_mask, 0x08)
        self.assertEqual(bs.soc_source, "estimated")
        by_slot = {c.slot: c for c in bs.cells}
        self.assertEqual(by_slot["left_detachable"].observability, CellObservabilityState.UNKNOWN_UNMEASURABLE)
        self.assertIsNone(by_slot["left_detachable"].voltage_mv)
        self.assertIsNone(by_slot["left_detachable"].soc_pct)
        self.assertFalse(by_slot["left_detachable"].hw_prot_observable)
        self.assertEqual(by_slot["left_detachable"].fault_codes, [2012])
        self.assertIsNone(th.skin_right_c)
        self.assertIn("skin_right", th.unknown_sensors)
        self.assertTrue(any("unknown_channel_mask" in u for u in unmeas))

        caps = parse_dfu_capabilities(
            {
                "dfu_protocol_version": "1.1.0",
                "transports": ["wifi_media", "usbc_maintenance"],
                "usbc_physical_transport_verified": False,
                "active_slot": "ota_0",
                "max_slot_bytes": 1572864,
                "max_chunk_bytes": 16384,
                "hash_algorithm": "SHA-256",
                "rollback_supported": True,
                "hardware_frozen": False,
            }
        )
        self.assertFalse(caps.usbc_physical_transport_verified)
        self.assertEqual(caps.standby_slot, "ota_1")
        st = parse_dfu_status(
            {
                "dfu_state": "FAILED_RECOVERED",
                "active_slot": "ota_0",
                "expected_size_bytes": 4,
                "expected_next_seq": 1,
                "last_error_code": 1603,
                "rollback_armed": True,
                "usbc_physical_transport_verified": False,
            }
        )
        self.assertEqual(st.dfu_state, "FAILED_RECOVERED")
        self.assertTrue(st.rollback_armed)
        self.assertEqual(st.expected_bytes, 4)


class AudioPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def test_reproducible_wav_inspection_asr_and_tts(self) -> None:
        samples = list_reproducible_samples()
        self.assertGreaterEqual(len(samples), 4)

        spec, wav_bytes = get_reproducible_sample_wav("status_query_zh")
        meta = inspect_wav_bytes(wav_bytes)
        self.assertEqual(meta.sample_rate_hz, 16000)
        self.assertEqual(meta.channels, 1)
        self.assertEqual(meta.sample_width_bytes, 2)
        self.assertGreater(meta.rms_energy, 0.05)

        asr = DeterministicAcousticASRAdapter()
        asr_res = await asr.transcribe(wav_bytes)
        self.assertEqual(asr_res.status, "OK")
        self.assertEqual(asr_res.transcript, spec.expected_transcript)

        tts = LocalPcmTTSAdapter()
        tts_res = await tts.synthesize("设备状态正常，电量88%。")
        self.assertEqual(tts_res.status, "OK")
        self.assertGreater(tts_res.wav_metadata.duration_ms, 200)
        self.assertEqual(tts_res.wav_metadata.sample_rate_hz, 16000)

    async def test_silent_and_corrupt_wav_rejected(self) -> None:
        asr = DeterministicAcousticASRAdapter()
        _, silent_wav = get_reproducible_sample_wav("silence_negative")
        with self.assertRaises(AudioPipelineError) as ctx:
            await asr.transcribe(silent_wav)
        self.assertEqual(ctx.exception.code, AudioErrorCode.SILENT_OR_EMPTY)

        with self.assertRaises(AudioPipelineError) as ctx2:
            await asr.transcribe(b"not-a-valid-wav")
        self.assertEqual(ctx2.exception.code, AudioErrorCode.INVALID_WAV)


class AIAdapterAndExtensionTests(unittest.IsolatedAsyncioTestCase):
    async def test_mock_adapter_normal_faults_and_timeout(self) -> None:
        reg = AIModelRegistry(RuntimeConfig.from_env({}))
        ok = await reg.invoke_with_timeout(
            AIRequest(request_id="u1", prompt="当前眼镜连接状态和电量如何？", device_context={"battery_pct": 85})
        )
        self.assertEqual(ok.status, "OK")
        self.assertIn("85%", ok.full_text)

        err = await reg.invoke_with_timeout(
            AIRequest(request_id="u2", prompt="test", inject_fault="provider_error")
        )
        self.assertEqual(err.status, "ERROR")
        self.assertEqual(err.error_code, AIErrorCode.PROVIDER_ERROR)

        timed_out = await reg.invoke_with_timeout(
            AIRequest(request_id="u3", prompt="test", timeout_sec=0.1, inject_fault="timeout")
        )
        self.assertEqual(timed_out.status, "TIMEOUT")
        self.assertEqual(timed_out.error_code, AIErrorCode.TIMEOUT)

    async def test_all_six_reserved_extensions_return_not_implemented(self) -> None:
        ext_reg = ExtensionRegistry()
        caps = [c["capability_id"] for c in ext_reg.list_capabilities()]
        self.assertEqual(
            caps,
            ["vision", "translation", "meeting_minutes", "memory", "navigation", "ar_display"],
        )
        for cap_id in caps:
            res = await ext_reg.invoke(cap_id, {"probe": 1})
            self.assertEqual(res.status, "RESERVED_NOT_IMPLEMENTED")
            self.assertEqual(res.error_code, "NOT_IMPLEMENTED_IN_SW01")


if __name__ == "__main__":
    unittest.main(verbosity=2)
