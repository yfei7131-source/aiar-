"""Reserved extension interfaces for future ZYD HALO milestones (G01-G12 subset).

SW-01 intentionally reserves typed interfaces ONLY for:
- Vision recognition (视觉识别)
- Translation (翻译)
- Meeting minutes (会议纪要)
- Memory (记忆)
- Navigation (导航)
- AR display (AR显示)

None of these capabilities are prematurely implemented in SW-01. Invoking any reserved
interface returns an explicit structured RESERVED_NOT_IMPLEMENTED response.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class ExtensionCapabilityMeta:
    capability_id: str
    display_name: str
    status: str  # RESERVED_NOT_IMPLEMENTED
    planned_milestone: str
    required_future_permissions: List[str]
    contract_summary: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "display_name": self.display_name,
            "status": self.status,
            "planned_milestone": self.planned_milestone,
            "required_future_permissions": self.required_future_permissions,
            "contract_summary": self.contract_summary,
        }


@dataclass(frozen=True)
class ReservedInvocationResult:
    capability_id: str
    status: str = "RESERVED_NOT_IMPLEMENTED"
    error_code: str = "NOT_IMPLEMENTED_IN_SW01"
    message: str = ""
    echo_request_keys: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "status": self.status,
            "error_code": self.error_code,
            "message": self.message,
            "echo_request_keys": self.echo_request_keys,
        }


class ReservedExtensionInterface(abc.ABC):
    meta: ExtensionCapabilityMeta

    @abc.abstractmethod
    async def invoke(self, payload: Dict[str, Any]) -> ReservedInvocationResult:
        raise NotImplementedError


class VisionRecognitionInterface(ReservedExtensionInterface):
    """Reserved contract for single-frame capture -> OCR/VLM recognition."""

    meta = ExtensionCapabilityMeta(
        capability_id="vision",
        display_name="视觉识别 (Vision Recognition)",
        status="RESERVED_NOT_IMPLEMENTED",
        planned_milestone="SW-02 / M1",
        required_future_permissions=["camera_reserved", "cloud_ai"],
        contract_summary="Input: single JPEG/PNG frame + prompt -> Output: structured caption/OCR/confidence.",
    )

    async def invoke(self, payload: Dict[str, Any]) -> ReservedInvocationResult:
        return ReservedInvocationResult(
            capability_id=self.meta.capability_id,
            message="Vision recognition interface is reserved in SW-01; no camera capture or VLM call executed.",
            echo_request_keys=sorted(payload.keys()),
        )


class TranslationInterface(ReservedExtensionInterface):
    """Reserved contract for explicit-trigger speech/text sentence translation."""

    meta = ExtensionCapabilityMeta(
        capability_id="translation",
        display_name="翻译 (Translation)",
        status="RESERVED_NOT_IMPLEMENTED",
        planned_milestone="SW-02 / M2",
        required_future_permissions=["microphone", "cloud_ai"],
        contract_summary="Input: source_text/audio + source_lang + target_lang -> Output: segmented translation + uncertainty flag.",
    )

    async def invoke(self, payload: Dict[str, Any]) -> ReservedInvocationResult:
        return ReservedInvocationResult(
            capability_id=self.meta.capability_id,
            message="Translation interface is reserved in SW-01; not yet implemented.",
            echo_request_keys=sorted(payload.keys()),
        )


class MeetingMinutesInterface(ReservedExtensionInterface):
    """Reserved contract for consent-gated session transcription and action extraction."""

    meta = ExtensionCapabilityMeta(
        capability_id="meeting_minutes",
        display_name="会议纪要 (Meeting Minutes)",
        status="RESERVED_NOT_IMPLEMENTED",
        planned_milestone="SW-03",
        required_future_permissions=["microphone", "audio_upload", "cloud_ai"],
        contract_summary="Input: explicit session_id + consent_token -> Output: structured summary, action items, deletion handle.",
    )

    async def invoke(self, payload: Dict[str, Any]) -> ReservedInvocationResult:
        return ReservedInvocationResult(
            capability_id=self.meta.capability_id,
            message="Meeting minutes interface is reserved in SW-01; long-term personal recording is disabled.",
            echo_request_keys=sorted(payload.keys()),
        )


class MemoryInterface(ReservedExtensionInterface):
    """Reserved contract for opt-in personal memory store with user-controlled export/delete."""

    meta = ExtensionCapabilityMeta(
        capability_id="memory",
        display_name="记忆 (Memory)",
        status="RESERVED_NOT_IMPLEMENTED",
        planned_milestone="SW-03",
        required_future_permissions=["cloud_ai"],
        contract_summary="Input: explicit opt-in memory query/store/delete -> Output: traceable citation or deletion receipt.",
    )

    async def invoke(self, payload: Dict[str, Any]) -> ReservedInvocationResult:
        return ReservedInvocationResult(
            capability_id=self.meta.capability_id,
            message="Memory interface is reserved in SW-01; default policy forbids persistent personal records.",
            echo_request_keys=sorted(payload.keys()),
        )


class NavigationInterface(ReservedExtensionInterface):
    """Reserved contract for pedestrian turn-by-turn HUD cues (explicitly non-driving)."""

    meta = ExtensionCapabilityMeta(
        capability_id="navigation",
        display_name="导航 (Navigation)",
        status="RESERVED_NOT_IMPLEMENTED",
        planned_milestone="SW-03",
        required_future_permissions=["location_reserved", "device_link"],
        contract_summary="Input: pedestrian route step -> Output: compact direction icon + distance cue.",
    )

    async def invoke(self, payload: Dict[str, Any]) -> ReservedInvocationResult:
        return ReservedInvocationResult(
            capability_id=self.meta.capability_id,
            message="Navigation interface is reserved in SW-01; location permission is disabled.",
            echo_request_keys=sorted(payload.keys()),
        )


class ArDisplayInterface(ReservedExtensionInterface):
    """Reserved contract for monocular HUD optical display layout and rasterization."""

    meta = ExtensionCapabilityMeta(
        capability_id="ar_display",
        display_name="AR显示 (AR Display)",
        status="RESERVED_NOT_IMPLEMENTED",
        planned_milestone="SW-02 / A0-Optical",
        required_future_permissions=["device_link"],
        contract_summary="Input: up to 3 lines of HUD text or 1-bit glyph bitmap -> Output: optical delivery ACK (no optical hardware in SW-01).",
    )

    async def invoke(self, payload: Dict[str, Any]) -> ReservedInvocationResult:
        return ReservedInvocationResult(
            capability_id=self.meta.capability_id,
            message="AR optical display interface is reserved in SW-01; physical optical engine is outside scope.",
            echo_request_keys=sorted(payload.keys()),
        )


class ExtensionRegistry:
    """Registry holding all 6 reserved extension contracts."""

    def __init__(self) -> None:
        self._extensions: Dict[str, ReservedExtensionInterface] = {
            ext.meta.capability_id: ext
            for ext in (
                VisionRecognitionInterface(),
                TranslationInterface(),
                MeetingMinutesInterface(),
                MemoryInterface(),
                NavigationInterface(),
                ArDisplayInterface(),
            )
        }

    def list_capabilities(self) -> List[Dict[str, Any]]:
        return [ext.meta.to_dict() for ext in self._extensions.values()]

    def get(self, capability_id: str) -> Optional[ReservedExtensionInterface]:
        return self._extensions.get(capability_id)

    async def invoke(self, capability_id: str, payload: Dict[str, Any]) -> ReservedInvocationResult:
        ext = self._extensions.get(capability_id)
        if ext is None:
            raise KeyError(f"Unknown reserved extension: {capability_id}")
        return await ext.invoke(payload)
