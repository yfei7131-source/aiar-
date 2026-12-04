"""Protocol-agnostic internal device port abstraction.

IMPORTANT BOUNDARY:
- Agent 2 (`agent/fw-01`, `interfaces/device_protocol/DEVICE_PROTOCOL.json`) owns the
  unified device communication protocol, simulated glasses device, and test vectors.
- This module defines ONLY the internal application-side port and domain events so that
  APP architecture, UI, AI model adapter, audio pipeline, and privacy controls never
  freeze a competing wire protocol.
- Concrete protocol adapters bind to Agent 2's versioned DEVICE_PROTOCOL.json once
  `agent/fw-01` is available.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Coroutine, Dict, List, Optional


class DeviceConnectionState(str, Enum):
    DISCONNECTED = "DISCONNECTED"
    CONNECTING = "CONNECTING"
    CONNECTED = "CONNECTED"
    RECONNECTING = "RECONNECTING"
    ERROR = "ERROR"


@dataclass
class ProtocolDependencyInfo:
    source_branch: str = "agent/fw-01"
    source_path: str = "interfaces/device_protocol/DEVICE_PROTOCOL.json"
    source_commit: Optional[str] = None
    protocol_version: Optional[str] = None
    protocol_sha256: Optional[str] = None
    bound: bool = False
    status: str = "PENDING_AGENT2_PROTOCOL"
    note: str = "Awaiting Agent 2 versioned DEVICE_PROTOCOL.json on agent/fw-01."

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_branch": self.source_branch,
            "source_path": self.source_path,
            "source_commit": self.source_commit,
            "protocol_version": self.protocol_version,
            "protocol_sha256": self.protocol_sha256,
            "bound": self.bound,
            "status": self.status,
            "note": self.note,
        }


@dataclass
class DeviceStatusSnapshot:
    connection_state: DeviceConnectionState = DeviceConnectionState.DISCONNECTED
    transport_kind: str = "unbound"
    device_id: Optional[str] = None
    firmware_version: Optional[str] = None
    battery_pct: Optional[int] = None
    last_heartbeat_utc: Optional[str] = None
    last_error: Optional[str] = None
    protocol: ProtocolDependencyInfo = field(default_factory=ProtocolDependencyInfo)
    device_events_received: int = 0
    responses_delivered: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "connection_state": self.connection_state.value,
            "transport_kind": self.transport_kind,
            "device_id": self.device_id,
            "firmware_version": self.firmware_version,
            "battery_pct": self.battery_pct,
            "last_heartbeat_utc": self.last_heartbeat_utc,
            "last_error": self.last_error,
            "protocol": self.protocol.to_dict(),
            "device_events_received": self.device_events_received,
            "responses_delivered": self.responses_delivered,
        }


@dataclass
class DeviceInteractionRequest:
    """Protocol-neutral representation of an incoming request from the glasses device."""

    request_id: str
    device_id: str
    trigger_source: str  # e.g. button_press | voice_trigger | simulated_vector | app_manual
    prompt_text: Optional[str] = None
    audio_wav_bytes: Optional[bytes] = None
    sample_id: Optional[str] = None
    language: str = "zh-CN"
    raw_protocol_frame: Optional[Dict[str, Any]] = None
    received_at_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class DeviceInteractionReply:
    """Protocol-neutral representation of an AI response sent back to the glasses device."""

    request_id: str
    status: str  # OK | ERROR | TIMEOUT | BLOCKED | CANCELLED
    error_code: str
    hud_text: str
    speech_text: str
    tts_wav_bytes: Optional[bytes] = None
    latency_ms: int = 0
    provider: str = ""
    raw_ack: Optional[Dict[str, Any]] = None


DeviceRequestHandler = Callable[[DeviceInteractionRequest], Coroutine[Any, Any, None]]


class DeviceTransportError(RuntimeError):
    """Raised when sending or receiving over the device link fails."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


class DeviceProtocolPort(abc.ABC):
    """Abstract port implemented by the Agent 2 protocol binding (and future BLE adapter)."""

    @abc.abstractmethod
    def status(self) -> DeviceStatusSnapshot:
        raise NotImplementedError

    @abc.abstractmethod
    async def connect(self, endpoint: Optional[str] = None) -> DeviceStatusSnapshot:
        raise NotImplementedError

    @abc.abstractmethod
    async def disconnect(self) -> DeviceStatusSnapshot:
        raise NotImplementedError

    @abc.abstractmethod
    async def trigger_simulated_request(
        self,
        *,
        request_id: str,
        prompt_text: Optional[str] = None,
        sample_id: Optional[str] = None,
        audio_wav_bytes: Optional[bytes] = None,
        language: str = "zh-CN",
    ) -> DeviceInteractionRequest:
        """Initiate a request originating from the simulated glasses device."""
        raise NotImplementedError

    @abc.abstractmethod
    async def send_ai_response(self, reply: DeviceInteractionReply) -> Dict[str, Any]:
        """Deliver the processed AI response (and optional audio/error status) back to the device."""
        raise NotImplementedError

    @abc.abstractmethod
    def get_device_log(self) -> List[Dict[str, Any]]:
        raise NotImplementedError


class UnboundProtocolPort(DeviceProtocolPort):
    """Honest placeholder used ONLY before Agent 2's DEVICE_PROTOCOL.json is integrated.

    Never fabricates a fake frozen protocol or pretends hardware is connected.
    """

    def __init__(self) -> None:
        self._snapshot = DeviceStatusSnapshot(
            connection_state=DeviceConnectionState.DISCONNECTED,
            transport_kind="unbound_pending_agent2_protocol",
            protocol=ProtocolDependencyInfo(bound=False, status="PENDING_AGENT2_PROTOCOL"),
        )
        self._log: List[Dict[str, Any]] = []

    def status(self) -> DeviceStatusSnapshot:
        return self._snapshot

    async def connect(self, endpoint: Optional[str] = None) -> DeviceStatusSnapshot:
        self._snapshot.connection_state = DeviceConnectionState.ERROR
        self._snapshot.last_error = (
            "BLOCKED: Agent 2 protocol (agent/fw-01: interfaces/device_protocol/DEVICE_PROTOCOL.json) "
            "is not yet bound."
        )
        raise DeviceTransportError("PROTOCOL_NOT_BOUND", self._snapshot.last_error)

    async def disconnect(self) -> DeviceStatusSnapshot:
        self._snapshot.connection_state = DeviceConnectionState.DISCONNECTED
        return self._snapshot

    async def trigger_simulated_request(
        self,
        *,
        request_id: str,
        prompt_text: Optional[str] = None,
        sample_id: Optional[str] = None,
        audio_wav_bytes: Optional[bytes] = None,
        language: str = "zh-CN",
    ) -> DeviceInteractionRequest:
        raise DeviceTransportError(
            "PROTOCOL_NOT_BOUND",
            "Cannot trigger simulated device request before binding Agent 2's protocol.",
        )

    async def send_ai_response(self, reply: DeviceInteractionReply) -> Dict[str, Any]:
        raise DeviceTransportError(
            "PROTOCOL_NOT_BOUND",
            "Cannot deliver AI response before binding Agent 2's protocol.",
        )

    def get_device_log(self) -> List[Dict[str, Any]]:
        return list(self._log)
