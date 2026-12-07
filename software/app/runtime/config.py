"""Runtime configuration loaded strictly from local environment variables.

API credentials are never hardcoded or persisted into source control.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional


@dataclass(frozen=True)
class RuntimeConfig:
    host: str = "127.0.0.1"
    port: int = 8780
    default_ai_provider: str = "mock_deterministic"
    ai_timeout_sec: float = 15.0
    asr_timeout_sec: float = 10.0
    tts_timeout_sec: float = 10.0
    device_timeout_sec: float = 8.0
    gemini_model: str = "gemini-2.5-flash"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    protocol_path: Optional[str] = None
    max_ephemeral_history: int = 20
    # Security & privacy hard defaults
    persist_audio_to_disk: bool = False
    persist_images_to_disk: bool = False
    persist_transcripts_to_disk: bool = False
    platform_verification_scope: Dict[str, str] = field(
        default_factory=lambda: {
            "windows_host_runtime_and_e2e": "SUPPORTED_LOCALLY",
            "flutter_dart_tests_and_web_build": "SUPPORTED_LOCALLY",
            "android_debug_apk_build": "SUPPORTED_LOCALLY_BUILD_VERIFIED",
            "android_physical_device_and_emulator": "BLOCKED_NO_DEVICE_OR_EMULATOR",
            "ios_static_analyze_plist_symmetry": "SUPPORTED_LOCALLY_STATIC_ONLY",
            "ios_native_xcode_build_and_device": "BLOCKED_NO_MACOS_XCODE_SIGNING",
            "physical_a0_glasses_ble": "BLOCKED_A0_HARDWARE_UNFROZEN",
            "live_cloud_ai_api_call": "BLOCKED_NO_AUTHORIZED_API_KEY",
        }
    )

    @classmethod
    def from_env(cls, env: Optional[Dict[str, str]] = None) -> "RuntimeConfig":
        source = env if env is not None else os.environ
        return cls(
            host=source.get("HALO_HOST", "127.0.0.1"),
            port=int(source.get("HALO_PORT", "8780")),
            default_ai_provider=source.get("HALO_AI_PROVIDER", "mock_deterministic"),
            ai_timeout_sec=float(source.get("HALO_AI_TIMEOUT_SEC", "15.0")),
            asr_timeout_sec=float(source.get("HALO_ASR_TIMEOUT_SEC", "10.0")),
            tts_timeout_sec=float(source.get("HALO_TTS_TIMEOUT_SEC", "10.0")),
            device_timeout_sec=float(source.get("HALO_DEVICE_TIMEOUT_SEC", "8.0")),
            gemini_model=source.get("GEMINI_MODEL", "gemini-2.5-flash"),
            openai_base_url=source.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            openai_model=source.get("OPENAI_MODEL", "gpt-4o-mini"),
            protocol_path=source.get("HALO_PROTOCOL_PATH") or None,
        )

    @staticmethod
    def get_secret(name: str, env: Optional[Dict[str, str]] = None) -> Optional[str]:
        """Read a secret exclusively from environment without exposing its value in logs."""
        source = env if env is not None else os.environ
        val = (source.get(name) or "").strip()
        return val if val else None

    @staticmethod
    def secret_status(env: Optional[Dict[str, str]] = None) -> Dict[str, bool]:
        """Return presence booleans only (never secret material)."""
        return {
            "GEMINI_API_KEY": bool(
                RuntimeConfig.get_secret("GEMINI_API_KEY", env)
                or RuntimeConfig.get_secret("GOOGLE_API_KEY", env)
            ),
            "OPENAI_API_KEY": bool(RuntimeConfig.get_secret("OPENAI_API_KEY", env)),
        }

    @staticmethod
    def app_root() -> Path:
        return Path(__file__).resolve().parent.parent
