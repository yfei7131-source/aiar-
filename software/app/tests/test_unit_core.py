"""Unit tests for ZYD HALO SW-01 core runtime: privacy, audio/WAV/ASR/TTS, AI adapters, extensions."""

from __future__ import annotations

import asyncio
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


class PrivacyAndPermissionTests(unittest.TestCase):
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
                created_at_utc="2026-12-04T08:00:00Z",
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
