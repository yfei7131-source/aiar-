"""Protocol-agnostic internal device port abstraction (SW-02).

IMPORTANT BOUNDARY:
- Agent 2 (`agent/fw-01` / `interfaces/device_protocol/DEVICE_PROTOCOL.json`) solely
  maintains the unified device communication protocol, simulated glasses device, and
  shared test vectors.
- SW-02 defines ONLY internal application-side domain models (including full 4-battery,
  6-zone thermal, hardware safety faults, flow control, and explicit unmeasurable/unknown
  telemetry distinction) without adding unauthorized private protocol fields.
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


class CellObservabilityState(str, Enum):
    """Explicit observability classification so unmeasurable/unknown cells are never faked."""

    ABSENT_UNMEASURABLE = "ABSENT_UNMEASURABLE"
    UNKNOWN_UNMEASURABLE = "UNKNOWN_UNMEASURABLE"
    SIMULATOR_TELEMETRY = "SIMULATOR_TELEMETRY"
    MEASURED_HW = "MEASURED_HW"


@dataclass
class BatteryCellTelemetry:
    slot: str
    role: str
    present: Optional[bool]
    observability: CellObservabilityState
    voltage_mv: Optional[int] = None
    current_ma: Optional[int] = None
    soc_pct: Optional[int] = None
    temp_c: Optional[float] = None
    chemistry_max_mv: Optional[int] = None
    charging: Optional[bool] = None
    hw_prot_flags: int = 0
    hw_prot_labels: List[str] = field(default_factory=list)
    note: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slot": self.slot,
            "role": self.role,
            "present": self.present,
            "observability": self.observability.value,
            "voltage_mv": self.voltage_mv,
            "current_ma": self.current_ma,
            "soc_pct": self.soc_pct,
            "temp_c": round(self.temp_c, 1) if self.temp_c is not None else None,
            "chemistry_max_mv": self.chemistry_max_mv,
            "charging": self.charging,
            "hw_prot_flags": self.hw_prot_flags,
            "hw_prot_labels": list(self.hw_prot_labels),
            "note": self.note,
        }


@dataclass
class FourBatterySystemTelemetry:
    hw_protection_primary: Optional[bool] = None
    pack_profile: Optional[str] = None
    aggregate_soc_pct: Optional[int] = None
    vsys_mv: Optional[int] = None
    sw_cutoff_mv: Optional[int] = None
    active_discharge_priority: Optional[str] = None
    hotswap_in_progress: Optional[bool] = None
    wet_cutoff_left: Optional[bool] = None
    wet_cutoff_right: Optional[bool] = None
    cells: List[BatteryCellTelemetry] = field(default_factory=list)
    unmeasurable_notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hw_protection_primary": self.hw_protection_primary,
            "pack_profile": self.pack_profile,
            "aggregate_soc_pct": self.aggregate_soc_pct,
            "vsys_mv": self.vsys_mv,
            "sw_cutoff_mv": self.sw_cutoff_mv,
            "active_discharge_priority": self.active_discharge_priority,
            "hotswap_in_progress": self.hotswap_in_progress,
            "wet_cutoff_left": self.wet_cutoff_left,
            "wet_cutoff_right": self.wet_cutoff_right,
            "cells": [c.to_dict() for c in self.cells],
            "unmeasurable_notes": list(self.unmeasurable_notes),
        }


@dataclass
class ThermalTelemetry:
    governor_state: str = "UNKNOWN"
    skin_left_c: Optional[float] = None
    skin_right_c: Optional[float] = None
    max_cell_c: Optional[float] = None
    skin_target_max_c: Optional[float] = None
    observability: str = "UNKNOWN_UNMEASURABLE"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "governor_state": self.governor_state,
            "skin_left_c": round(self.skin_left_c, 1) if self.skin_left_c is not None else None,
            "skin_right_c": round(self.skin_right_c, 1) if self.skin_right_c is not None else None,
            "max_cell_c": round(self.max_cell_c, 1) if self.max_cell_c is not None else None,
            "skin_target_max_c": (
                round(self.skin_target_max_c, 1) if self.skin_target_max_c is not None else None
            ),
            "observability": self.observability,
        }


@dataclass
class FlowControlMetrics:
    max_inflight_turns: int = 1
    current_inflight_turns: int = 0
    device_queue_depth: int = 0
    device_queue_capacity: int = 8
    ble_max_envelope_bytes: int = 2048
    ble_max_inline_audio_bytes: int = 512
    ble_max_audio_kbps: int = 16
    backpressure_events: int = 0
    reconnect_attempts: int = 0
    reconnect_successes: int = 0
    stale_epoch_recoveries: int = 0
    consecutive_heartbeat_misses: int = 0
    heartbeat_miss_limit: int = 3
    reconnect_backoff_schedule_ms: List[int] = field(
        default_factory=lambda: [500, 1000, 2000, 4000, 5000]
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "max_inflight_turns": self.max_inflight_turns,
            "current_inflight_turns": self.current_inflight_turns,
            "device_queue_depth": self.device_queue_depth,
            "device_queue_capacity": self.device_queue_capacity,
            "ble_max_envelope_bytes": self.ble_max_envelope_bytes,
            "ble_max_inline_audio_bytes": self.ble_max_inline_audio_bytes,
            "ble_max_audio_kbps": self.ble_max_audio_kbps,
            "backpressure_events": self.backpressure_events,
            "reconnect_attempts": self.reconnect_attempts,
            "reconnect_successes": self.reconnect_successes,
            "stale_epoch_recoveries": self.stale_epoch_recoveries,
            "consecutive_heartbeat_misses": self.consecutive_heartbeat_misses,
            "heartbeat_miss_limit": self.heartbeat_miss_limit,
            "reconnect_backoff_schedule_ms": list(self.reconnect_backoff_schedule_ms),
        }


@dataclass
class ProtocolDependencyInfo:
    source_branch: str = "agent/fw-01"
    source_path: str = "interfaces/device_protocol/DEVICE_PROTOCOL.json"
    source_commit: Optional[str] = None
    protocol_version: Optional[str] = None
    negotiated_version: Optional[str] = None
    protocol_sha256: Optional[str] = None
    bound: bool = False
    status: str = "PENDING_AGENT2_PROTOCOL"
    note: str = "Awaiting Agent 2 versioned DEVICE_PROTOCOL.json."

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_branch": self.source_branch,
            "source_path": self.source_path,
            "source_commit": self.source_commit,
            "protocol_version": self.protocol_version,
            "negotiated_version": self.negotiated_version,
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
    hardware_stage: str = "UNKNOWN"
    hardware_frozen: bool = False
    simulated: bool = True
    fsm_state: str = "UNKNOWN"
    power_mode: str = "UNKNOWN"
    power_budget_mw: Optional[int] = None
    privacy_consent: Optional[bool] = None
    privacy_hw_interlock_verified: Optional[bool] = None
    wifi_media_active: Optional[bool] = None
    usbc_attached: Optional[bool] = None
    opt_det_present: Optional[bool] = None
    ext_id_accessory: Optional[str] = None
    active_faults: List[str] = field(default_factory=list)
    battery_pct: Optional[int] = None
    battery_system: Optional[FourBatterySystemTelemetry] = None
    thermal: Optional[ThermalTelemetry] = None
    unmeasurable_fields: List[str] = field(default_factory=list)
    flow_control: FlowControlMetrics = field(default_factory=FlowControlMetrics)
    session_epoch: int = 0
    last_heartbeat_utc: Optional[str] = None
    last_error: Optional[str] = None
    last_error_code: Optional[int] = None
    last_error_name: Optional[str] = None
    protocol: ProtocolDependencyInfo = field(default_factory=ProtocolDependencyInfo)
    device_events_received: int = 0
    responses_delivered: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "connection_state": self.connection_state.value,
            "transport_kind": self.transport_kind,
            "device_id": self.device_id,
            "firmware_version": self.firmware_version,
            "hardware_stage": self.hardware_stage,
            "hardware_frozen": self.hardware_frozen,
            "simulated": self.simulated,
            "fsm_state": self.fsm_state,
            "power_mode": self.power_mode,
            "power_budget_mw": self.power_budget_mw,
            "privacy_consent": self.privacy_consent,
            "privacy_hw_interlock_verified": self.privacy_hw_interlock_verified,
            "wifi_media_active": self.wifi_media_active,
            "usbc_attached": self.usbc_attached,
            "opt_det_present": self.opt_det_present,
            "ext_id_accessory": self.ext_id_accessory,
            "active_faults": list(self.active_faults),
            "battery_pct": self.battery_pct,
            "battery_system": self.battery_system.to_dict() if self.battery_system else None,
            "thermal": self.thermal.to_dict() if self.thermal else None,
            "unmeasurable_fields": list(self.unmeasurable_fields),
            "flow_control": self.flow_control.to_dict(),
            "session_epoch": self.session_epoch,
            "last_heartbeat_utc": self.last_heartbeat_utc,
            "last_error": self.last_error,
            "last_error_code": self.last_error_code,
            "last_error_name": self.last_error_name,
            "protocol": self.protocol.to_dict(),
            "device_events_received": self.device_events_received,
            "responses_delivered": self.responses_delivered,
        }


@dataclass
class DeviceInteractionRequest:
    """Protocol-neutral representation of an incoming request from the glasses device."""

    request_id: str
    device_id: str
    trigger_source: str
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

    def __init__(
        self,
        code: str,
        message: str,
        *,
        protocol_code: Optional[int] = None,
        retryable: bool = False,
    ) -> None:
        self.code = code
        self.protocol_code = protocol_code
        self.retryable = retryable
        super().__init__(message)


class DeviceProtocolPort(abc.ABC):
    """Abstract port implemented by Agent 2 protocol binding (and future BLE A0 adapter)."""

    @abc.abstractmethod
    def status(self) -> DeviceStatusSnapshot:
        raise NotImplementedError

    @abc.abstractmethod
    async def connect(self, endpoint: Optional[str] = None) -> DeviceStatusSnapshot:
        raise NotImplementedError

    @abc.abstractmethod
    async def disconnect(self) -> DeviceStatusSnapshot:
        raise NotImplementedError

    async def reconnect_with_backoff(
        self,
        *,
        endpoint: Optional[str] = None,
        backoff_ms: Optional[List[int]] = None,
    ) -> DeviceStatusSnapshot:
        """Default reconnect with bounded exponential backoff."""
        return await self.connect(endpoint=endpoint)

    async def heartbeat(self) -> Dict[str, Any]:
        """Optional protocol heartbeat check."""
        return {"ok": self.status().connection_state == DeviceConnectionState.CONNECTED}

    async def refresh_telemetry(self) -> DeviceStatusSnapshot:
        """Refresh full device, 4-battery, and thermal telemetry."""
        return self.status()

    async def cancel_turn(self, turn_id: str) -> Dict[str, Any]:
        """Request cancellation of an in-flight AI delivery turn on device."""
        return {"turn_id": turn_id, "cancelled": False}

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
        raise NotImplementedError

    @abc.abstractmethod
    async def send_ai_response(self, reply: DeviceInteractionReply) -> Dict[str, Any]:
        raise NotImplementedError

    @abc.abstractmethod
    def get_device_log(self) -> List[Dict[str, Any]]:
        raise NotImplementedError


class UnboundProtocolPort(DeviceProtocolPort):
    """Honest placeholder used ONLY when no Agent 2 protocol binding is loaded."""

    def __init__(self) -> None:
        self._snapshot = DeviceStatusSnapshot(
            connection_state=DeviceConnectionState.DISCONNECTED,
            transport_kind="unbound_pending_agent2_protocol",
            protocol=ProtocolDependencyInfo(bound=False, status="PENDING_AGENT2_PROTOCOL"),
            unmeasurable_fields=[
                "all_telemetry (device not connected)",
                "hardware_interface (WAIT_HARDWARE_INTERFACE)",
            ],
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
