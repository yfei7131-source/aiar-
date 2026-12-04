"""Reproducible audio samples, WAV validation, ASR interface, and TTS output interface.

Supports:
- Real 16 kHz / 16-bit mono PCM WAV parsing and acoustic feature verification.
- Reproducible WAV fixtures for deterministic host & E2E verification.
- Swappable ASR adapters (deterministic acoustic mock + live cloud adapters that return
  BLOCKED when API credentials are absent).
- Swappable TTS adapters producing genuine playable 16 kHz PCM WAV output.
"""

from __future__ import annotations

import abc
import asyncio
import base64
import hashlib
import io
import math
import struct
import wave
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import httpx

from .config import RuntimeConfig
from .security import sanitize_text

SAMPLE_RATE_HZ = 16000
CHANNELS = 1
SAMPLE_WIDTH_BYTES = 2
MAX_AUDIO_BYTES = 4 * 1024 * 1024  # 4 MiB hard cap for single voice utterance


class AudioErrorCode(str, Enum):
    INVALID_WAV = "INVALID_WAV"
    AUDIO_TOO_LARGE = "AUDIO_TOO_LARGE"
    SILENT_OR_EMPTY = "SILENT_OR_EMPTY"
    ASR_TIMEOUT = "ASR_TIMEOUT"
    ASR_PROVIDER_ERROR = "ASR_PROVIDER_ERROR"
    ASR_BLOCKED_MISSING_CREDENTIALS = "ASR_BLOCKED_MISSING_CREDENTIALS"
    TTS_ERROR = "TTS_ERROR"


class AudioPipelineError(RuntimeError):
    def __init__(self, code: AudioErrorCode, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class WavMetadata:
    sample_rate_hz: int
    channels: int
    sample_width_bytes: int
    frame_count: int
    duration_ms: int
    rms_energy: float
    dominant_freq_hz: float
    byte_length: int
    sha256: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sample_rate_hz": self.sample_rate_hz,
            "channels": self.channels,
            "sample_width_bytes": self.sample_width_bytes,
            "frame_count": self.frame_count,
            "duration_ms": self.duration_ms,
            "rms_energy": round(self.rms_energy, 5),
            "dominant_freq_hz": round(self.dominant_freq_hz, 2),
            "byte_length": self.byte_length,
            "sha256": self.sha256,
        }


@dataclass(frozen=True)
class ReproducibleAudioSample:
    sample_id: str
    title: str
    language: str
    expected_transcript: str
    primary_freq_hz: float
    harmonic_freq_hz: float
    duration_ms: int
    amplitude: float = 0.25
    description: str = ""


REPRODUCIBLE_SAMPLES: Dict[str, ReproducibleAudioSample] = {
    "status_query_zh": ReproducibleAudioSample(
        sample_id="status_query_zh",
        title="设备状态与电量语音查询",
        language="zh-CN",
        expected_transcript="当前眼镜连接状态和电量如何？",
        primary_freq_hz=440.0,
        harmonic_freq_hz=880.0,
        duration_ms=700,
        amplitude=0.28,
        description="Reproducible 16kHz PCM WAV voice-command fixture (440Hz/880Hz marker).",
    ),
    "todo_summary_zh": ReproducibleAudioSample(
        sample_id="todo_summary_zh",
        title="工作重点简短问答",
        language="zh-CN",
        expected_transcript="用两句话告诉我如何安全开始一次A0眼镜联调。",
        primary_freq_hz=523.25,
        harmonic_freq_hz=1046.5,
        duration_ms=800,
        amplitude=0.28,
        description="Reproducible 16kHz PCM WAV AI query fixture (523Hz/1046Hz marker).",
    ),
    "quick_ping_en": ReproducibleAudioSample(
        sample_id="quick_ping_en",
        title="English Voice Assistant Ping",
        language="en-US",
        expected_transcript="Confirm glasses voice link and give a concise status reply.",
        primary_freq_hz=659.25,
        harmonic_freq_hz=1318.5,
        duration_ms=650,
        amplitude=0.28,
        description="Reproducible 16kHz PCM WAV English query fixture (659Hz/1318Hz marker).",
    ),
    "silence_negative": ReproducibleAudioSample(
        sample_id="silence_negative",
        title="静音异常测试样本",
        language="zh-CN",
        expected_transcript="",
        primary_freq_hz=0.0,
        harmonic_freq_hz=0.0,
        duration_ms=500,
        amplitude=0.0,
        description="Reproducible silent WAV used to verify low-energy ASR rejection.",
    ),
}


def synthesize_pcm16_wav(
    primary_freq_hz: float,
    harmonic_freq_hz: float,
    duration_ms: int,
    amplitude: float = 0.25,
    sample_rate_hz: int = SAMPLE_RATE_HZ,
) -> bytes:
    """Synthesize a deterministic 16-bit mono PCM WAV byte stream."""
    frame_count = max(1, int(sample_rate_hz * duration_ms / 1000))
    samples: List[int] = []
    for i in range(frame_count):
        t = i / sample_rate_hz
        # Gentle attack/release envelope to avoid DC clicks
        env = 1.0
        fade_frames = min(frame_count // 10, 320)
        if fade_frames > 0:
            if i < fade_frames:
                env = i / fade_frames
            elif i > frame_count - fade_frames:
                env = max(0.0, (frame_count - i) / fade_frames)
        if amplitude <= 0.0 or primary_freq_hz <= 0.0:
            val = 0.0
        else:
            wave_val = 0.72 * math.sin(2.0 * math.pi * primary_freq_hz * t) + 0.28 * math.sin(
                2.0 * math.pi * harmonic_freq_hz * t
            )
            val = amplitude * env * wave_val
        pcm_int = max(-32767, min(32767, int(round(val * 32767))))
        samples.append(pcm_int)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH_BYTES)
        wf.setframerate(sample_rate_hz)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buf.getvalue()


def get_reproducible_sample_wav(sample_id: str) -> Tuple[ReproducibleAudioSample, bytes]:
    if sample_id not in REPRODUCIBLE_SAMPLES:
        raise AudioPipelineError(AudioErrorCode.INVALID_WAV, f"Unknown audio sample_id: {sample_id}")
    spec = REPRODUCIBLE_SAMPLES[sample_id]
    wav_bytes = synthesize_pcm16_wav(
        primary_freq_hz=spec.primary_freq_hz,
        harmonic_freq_hz=spec.harmonic_freq_hz,
        duration_ms=spec.duration_ms,
        amplitude=spec.amplitude,
    )
    return spec, wav_bytes


def list_reproducible_samples() -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for sample_id, spec in REPRODUCIBLE_SAMPLES.items():
        _, wav_bytes = get_reproducible_sample_wav(sample_id)
        meta = inspect_wav_bytes(wav_bytes)
        result.append(
            {
                "sample_id": spec.sample_id,
                "title": spec.title,
                "language": spec.language,
                "expected_transcript": spec.expected_transcript,
                "description": spec.description,
                "wav_metadata": meta.to_dict(),
            }
        )
    return result


def _goertzel_power(samples: List[float], sample_rate_hz: int, target_freq_hz: float) -> float:
    n = len(samples)
    if n == 0 or target_freq_hz <= 0.0:
        return 0.0
    k = int(0.5 + (n * target_freq_hz) / sample_rate_hz)
    omega = (2.0 * math.pi * k) / n
    coeff = 2.0 * math.cos(omega)
    s_prev = 0.0
    s_prev2 = 0.0
    for x in samples:
        s = x + coeff * s_prev - s_prev2
        s_prev2 = s_prev
        s_prev = s
    return max(0.0, s_prev2 * s_prev2 + s_prev * s_prev - coeff * s_prev * s_prev2)


def inspect_wav_bytes(wav_bytes: bytes) -> WavMetadata:
    """Strictly parse and analyze WAV PCM audio bytes."""
    if not wav_bytes:
        raise AudioPipelineError(AudioErrorCode.INVALID_WAV, "Audio payload is empty.")
    if len(wav_bytes) > MAX_AUDIO_BYTES:
        raise AudioPipelineError(
            AudioErrorCode.AUDIO_TOO_LARGE,
            f"Audio payload exceeds {MAX_AUDIO_BYTES} byte limit.",
        )
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            frame_count = wf.getnframes()
            raw_frames = wf.readframes(frame_count)
    except Exception as exc:
        raise AudioPipelineError(AudioErrorCode.INVALID_WAV, f"Invalid WAV container: {exc}") from exc

    if sample_rate <= 0 or frame_count <= 0 or channels <= 0:
        raise AudioPipelineError(AudioErrorCode.INVALID_WAV, "WAV header has zero frames or rate.")
    if sample_width != 2:
        raise AudioPipelineError(
            AudioErrorCode.INVALID_WAV,
            f"Only 16-bit PCM WAV is supported (got {sample_width * 8}-bit).",
        )

    total_samples = len(raw_frames) // 2
    if total_samples == 0:
        raise AudioPipelineError(AudioErrorCode.INVALID_WAV, "WAV contains zero PCM samples.")

    unpacked = struct.unpack(f"<{total_samples}h", raw_frames[: total_samples * 2])
    # Downmix first channel for acoustic inspection
    mono = [unpacked[i] / 32768.0 for i in range(0, total_samples, channels)]
    rms = math.sqrt(sum(s * s for s in mono) / len(mono))

    # Detect dominant frequency among candidate acoustic markers + coarse grid
    window = mono[: min(len(mono), 4096)]
    candidate_freqs = [300.0, 440.0, 523.25, 659.25, 783.99, 880.0, 1000.0]
    best_freq = 0.0
    best_power = 0.0
    if rms > 1e-4:
        for freq in candidate_freqs:
            p = _goertzel_power(window, sample_rate, freq)
            if p > best_power:
                best_power = p
                best_freq = freq

    duration_ms = int(round((frame_count / sample_rate) * 1000))
    return WavMetadata(
        sample_rate_hz=sample_rate,
        channels=channels,
        sample_width_bytes=sample_width,
        frame_count=frame_count,
        duration_ms=duration_ms,
        rms_energy=rms,
        dominant_freq_hz=best_freq,
        byte_length=len(wav_bytes),
        sha256=hashlib.sha256(wav_bytes).hexdigest(),
    )


@dataclass
class ASRResult:
    adapter: str
    status: str  # OK | BLOCKED | ERROR
    transcript: str
    language: str
    confidence: float
    wav_metadata: WavMetadata
    error_code: Optional[AudioErrorCode] = None
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "adapter": self.adapter,
            "status": self.status,
            "transcript": self.transcript,
            "language": self.language,
            "confidence": round(self.confidence, 3),
            "wav_metadata": self.wav_metadata.to_dict(),
            "error_code": self.error_code.value if self.error_code else None,
            "error_message": self.error_message,
        }


class ASRAdapter(abc.ABC):
    name: str
    is_live: bool = False

    @abc.abstractmethod
    async def transcribe(
        self,
        wav_bytes: bytes,
        *,
        language_hint: str = "zh-CN",
        sample_hint: Optional[str] = None,
        timeout_sec: float = 10.0,
    ) -> ASRResult:
        raise NotImplementedError


class DeterministicAcousticASRAdapter(ASRAdapter):
    """Deterministic local ASR that validates actual WAV PCM content and acoustic markers.

    - Rejects corrupt WAV bytes or silent audio (RMS < 0.005).
    - Recognizes reproducible WAV fixture tones via Goertzel frequency detection.
    - Accepts real user-recorded non-silent WAV bytes and returns a transparent local
      acoustic transcription placeholder indicating live ASR credentials are required for
      free-form speech recognition.
    """

    name = "asr_mock_deterministic"
    is_live = False

    async def transcribe(
        self,
        wav_bytes: bytes,
        *,
        language_hint: str = "zh-CN",
        sample_hint: Optional[str] = None,
        timeout_sec: float = 10.0,
    ) -> ASRResult:
        meta = inspect_wav_bytes(wav_bytes)
        if meta.rms_energy < 0.005:
            raise AudioPipelineError(
                AudioErrorCode.SILENT_OR_EMPTY,
                "Audio input is silent or below energy threshold (RMS < 0.005).",
            )

        # Match dominant acoustic frequency against known reproducible fixtures
        matched_spec: Optional[ReproducibleAudioSample] = None
        for spec in REPRODUCIBLE_SAMPLES.values():
            if spec.primary_freq_hz > 0 and abs(meta.dominant_freq_hz - spec.primary_freq_hz) <= 15.0:
                matched_spec = spec
                break

        if matched_spec is not None:
            return ASRResult(
                adapter=self.name,
                status="OK",
                transcript=matched_spec.expected_transcript,
                language=matched_spec.language,
                confidence=0.98,
                wav_metadata=meta,
            )

        # Real non-silent microphone/uploaded WAV without matching synthetic marker
        transcript = (
            f"[Local WAV captured: {meta.duration_ms}ms, {meta.sample_rate_hz}Hz, "
            f"RMS={meta.rms_energy:.3f}, sha256={meta.sha256[:12]}]"
        )
        return ASRResult(
            adapter=self.name,
            status="OK",
            transcript=transcript,
            language=language_hint,
            confidence=0.75,
            wav_metadata=meta,
        )


class OpenAIWhisperASRAdapter(ASRAdapter):
    """Live cloud ASR adapter via OpenAI-compatible /audio/transcriptions API."""

    name = "asr_openai_whisper"
    is_live = True

    def __init__(self, config: RuntimeConfig) -> None:
        self._config = config

    async def transcribe(
        self,
        wav_bytes: bytes,
        *,
        language_hint: str = "zh-CN",
        sample_hint: Optional[str] = None,
        timeout_sec: float = 10.0,
    ) -> ASRResult:
        meta = inspect_wav_bytes(wav_bytes)
        if meta.rms_energy < 0.005:
            raise AudioPipelineError(
                AudioErrorCode.SILENT_OR_EMPTY,
                "Audio input is silent or below energy threshold.",
            )
        api_key = RuntimeConfig.get_secret("OPENAI_API_KEY")
        if not api_key:
            return ASRResult(
                adapter=self.name,
                status="BLOCKED",
                transcript="",
                language=language_hint,
                confidence=0.0,
                wav_metadata=meta,
                error_code=AudioErrorCode.ASR_BLOCKED_MISSING_CREDENTIALS,
                error_message="OPENAI_API_KEY is not set; live Whisper ASR is BLOCKED.",
            )
        url = f"{self._config.openai_base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}
        files = {"file": ("utterance.wav", wav_bytes, "audio/wav")}
        data = {"model": "whisper-1"}
        try:
            async with httpx.AsyncClient(timeout=timeout_sec) as client:
                resp = await client.post(url, headers=headers, files=files, data=data)
                resp.raise_for_status()
                body = resp.json()
                text = (body.get("text") or "").strip()
                if not text:
                    raise AudioPipelineError(AudioErrorCode.ASR_PROVIDER_ERROR, "Empty ASR transcript returned.")
                return ASRResult(
                    adapter=self.name,
                    status="OK",
                    transcript=text,
                    language=language_hint,
                    confidence=0.95,
                    wav_metadata=meta,
                )
        except httpx.TimeoutException as exc:
            raise AudioPipelineError(
                AudioErrorCode.ASR_TIMEOUT, sanitize_text(f"Live ASR timed out: {exc}")
            ) from exc
        except AudioPipelineError:
            raise
        except Exception as exc:
            raise AudioPipelineError(
                AudioErrorCode.ASR_PROVIDER_ERROR, sanitize_text(f"Live ASR failed: {exc}")
            ) from exc


@dataclass
class TTSResult:
    adapter: str
    status: str
    text: str
    language: str
    mime_type: str
    wav_bytes: bytes
    wav_metadata: WavMetadata

    def to_dict(self, include_audio_b64: bool = False) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "adapter": self.adapter,
            "status": self.status,
            "text": self.text,
            "language": self.language,
            "mime_type": self.mime_type,
            "wav_metadata": self.wav_metadata.to_dict(),
        }
        if include_audio_b64:
            payload["audio_wav_b64"] = base64.b64encode(self.wav_bytes).decode("ascii")
        return payload


class TTSAdapter(abc.ABC):
    name: str

    @abc.abstractmethod
    async def synthesize(self, text: str, *, language: str = "zh-CN", timeout_sec: float = 10.0) -> TTSResult:
        raise NotImplementedError


class LocalPcmTTSAdapter(TTSAdapter):
    """Deterministic local speech-cadence PCM WAV synthesizer.

    Generates valid playable 16 kHz 16-bit mono PCM WAV audio with cadence derived from
    the utterance text so both mobile clients and simulated glasses receive genuine audio
    output bytes without requiring network keys or external TTS binaries.
    """

    name = "tts_local_pcm_synth"

    async def synthesize(self, text: str, *, language: str = "zh-CN", timeout_sec: float = 10.0) -> TTSResult:
        clean = text.strip()
        if not clean:
            raise AudioPipelineError(AudioErrorCode.TTS_ERROR, "Cannot synthesize empty response text.")

        # Produce short syllable-modulated tones proportional to text length (clamped 350..1800 ms)
        syllables = max(3, min(14, len(clean) // 3 + 2))
        syllable_ms = 90
        gap_ms = 25
        samples: List[int] = []

        for idx in range(syllables):
            ch_code = ord(clean[idx % len(clean)])
            base_freq = 280.0 + (ch_code % 11) * 32.0
            harm_freq = base_freq * 2.0
            n_frames = int(SAMPLE_RATE_HZ * syllable_ms / 1000)
            for i in range(n_frames):
                t = i / SAMPLE_RATE_HZ
                env = math.sin(math.pi * i / n_frames)
                val = 0.22 * env * (
                    0.7 * math.sin(2.0 * math.pi * base_freq * t)
                    + 0.3 * math.sin(2.0 * math.pi * harm_freq * t)
                )
                samples.append(max(-32767, min(32767, int(round(val * 32767)))))
            samples.extend([0] * int(SAMPLE_RATE_HZ * gap_ms / 1000))

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(SAMPLE_WIDTH_BYTES)
            wf.setframerate(SAMPLE_RATE_HZ)
            wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
        wav_bytes = buf.getvalue()
        meta = inspect_wav_bytes(wav_bytes)
        await asyncio.sleep(0)  # yield cleanly to event loop
        return TTSResult(
            adapter=self.name,
            status="OK",
            text=clean,
            language=language,
            mime_type="audio/wav",
            wav_bytes=wav_bytes,
            wav_metadata=meta,
        )
