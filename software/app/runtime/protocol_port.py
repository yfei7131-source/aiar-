"""Protocol-agnostic internal device port abstraction (SW-02 / IC01).

IMPORTANT BOUNDARY:
- Window 02_FW (`agent/fw-02` / `interfaces/device_protocol/DEVICE_PROTOCOL.json`) solely
  maintains the unified device communication protocol (v1.1.0, backward-compatible with v1.0.0),
  simulated glasses device, and shared test vectors.
- SW-02 defines ONLY internal application-side domain models (4-battery observability with
  measurement_state/valid_mask/hw_prot_observable, 6-zone thermal validity, structured fault
  codes 2001-2016, audio credit-window flow control, and DFU capabilities/status) without
  adding unauthorized private protocol fields.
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
    measurement_state: str = "unknown"
    valid_mask: Optional[int] = None
    unmeasurable_fields: List[str] = field(default_factory=list)
    hw_prot_observable: Optional[bool] = None
    charger_state: Optional[str] = None
    fault_codes: List[int] = field(default_factory=list)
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
            "measurement_state": self.measurement_state,
            "valid_mask": self.valid_mask,
            "unmeasurable_fields": list(self.unmeasurable_fields),
            "hw_prot_observable": self.hw_prot_observable,
            "charger_state": self.charger_state,
            "fault_codes": list(self.fault_codes),
            "note": self.note,
        }


@dataclass
class FourBatterySystemTelemetry:
    hw_protection_primary: Optional[bool] = None
    pack_profile: Optional[str] = None
    telemetry_capability: Optional[str] = None
    unknown_channel_mask: int = 0
    soc_source: Optional[str] = None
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
            "telemetry_capability": self.telemetry_capability,
            "unknown_channel_mask": self.unknown_channel_mask,
            "soc_source": self.soc_source,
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
    sensor_validity_mask: Optional[int] = None
    unknown_sensors: List[str] = field(default_factory=list)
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
            "sensor_validity_mask": self.sensor_validity_mask,
            "unknown_sensors": list(self.unknown_sensors),
            "observability": self.observability,
        }


@dataclass
class DfuCapabilities:
    dfu_protocol_version: str = "1.1.0"
    supported_transports: List[str] = field(default_factory=list)
    usbc_physical_transport_verified: bool = False
    active_slot: Optional[str] = None
    standby_slot: Optional[str] = None
    max_image_bytes: Optional[int] = None
    max_chunk_bytes: int = 16384
    hash_algorithm: str = "SHA-256"
    signature_scheme: Optional[str] = None
    rollback_supported: bool = True
    min_battery_soc_pct: int = 30
    hardware_frozen: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dfu_protocol_version": self.dfu_protocol_version,
            "supported_transports": list(self.supported_transports),
            "usbc_physical_transport_verified": self.usbc_physical_transport_verified,
            "active_slot": self.active_slot,
            "standby_slot": self.standby_slot,
            "max_image_bytes": self.max_image_bytes,
            "max_chunk_bytes": self.max_chunk_bytes,
            "hash_algorithm": self.hash_algorithm,
            "signature_scheme": self.signature_scheme,
            "rollback_supported": self.rollback_supported,
            "min_battery_soc_pct": self.min_battery_soc_pct,
            "hardware_frozen": self.hardware_frozen,
        }


@dataclass
class DfuStatusSnapshot:
    dfu_state: str = "IDLE"
    ota_session_id: Optional[str] = None
    transport: Optional[str] = None
    usbc_physical_transport_verified: bool = False
    active_slot: Optional[str] = None
    target_slot: Optional[str] = None
    received_bytes: int = 0
    expected_bytes: int = 0
    next_expected_seq: int = 0
    rollback_armed: bool = True
    last_error_code: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dfu_state": self.dfu_state,
            "ota_session_id": self.ota_session_id,
            "transport": self.transport,
            "usbc_physical_transport_verified": self.usbc_physical_transport_verified,
            "active_slot": self.active_slot,
            "target_slot": self.target_slot,
            "received_bytes": self.received_bytes,
            "expected_bytes": self.expected_bytes,
            "next_expected_seq": self.next_expected_seq,
            "rollback_armed": self.rollback_armed,
            "last_error_code": self.last_error_code,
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
    audio_flow_scheme: str = "credit_window"
    audio_credits_granted: Optional[int] = None
    audio_credits_remaining: Optional[int] = None
    audio_rx_buffer_pct: Optional[int] = None
    audio_backpressure: str = "none"
    audio_dropped_frames: int = 0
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
            "audio_flow_scheme": self.audio_flow_scheme,
            "audio_credits_granted": self.audio_credits_granted,
            "audio_credits_remaining": self.audio_credits_remaining,
            "audio_rx_buffer_pct": self.audio_rx_buffer_pct,
            "audio_backpressure": self.audio_backpressure,
            "audio_dropped_frames": self.audio_dropped_frames,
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
    source_branch: str = "agent/fw-02"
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
    active_fault_codes: List[int] = field(default_factory=list)
    active_fault_details: List[Dict[str, Any]] = field(default_factory=list)
    battery_pct: Optional[int] = None
    battery_system: Optional[FourBatterySystemTelemetry] = None
    thermal: Optional[ThermalTelemetry] = None
    dfu_capabilities: Optional[DfuCapabilities] = None
    dfu_status: Optional[DfuStatusSnapshot] = None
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
            "active_fault_codes": list(self.active_fault_codes),
            "active_fault_details": list(self.active_fault_details),
            "battery_pct": self.battery_pct,
            "battery_system": self.battery_system.to_dict() if self.battery_system else None,
            "thermal": self.thermal.to_dict() if self.thermal else None,
            "dfu_capabilities": self.dfu_capabilities.to_dict() if self.dfu_capabilities else None,
            "dfu_status": self.dfu_status.to_dict() if self.dfu_status else None,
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

    async def get_dfu_capabilities(self) -> DfuCapabilities:
        """Query DFU/OTA capability negotiation metadata (v1.1.0)."""
        raise DeviceTransportError("ERR_UNSUPPORTED_OP", "DFU capabilities not supported by this port.", protocol_code=1004)

    async def get_dfu_status(self) -> DfuStatusSnapshot:
        """Query current DFU/OTA staging & rollback state (v1.1.0)."""
        raise DeviceTransportError("ERR_UNSUPPORTED_OP", "DFU status not supported by this port.", protocol_code=1004)

    async def run_dfu_stage(
        self,
        *,
        image_bytes: bytes,
        target_version: str,
        transport: str = "wifi_media",
        chunk_size: int = 16384,
        min_battery_soc_pct: int = 30,
        confirm_rollback: bool = True,
        expected_sha256_override: Optional[str] = None,
        inject_out_of_order: bool = False,
    ) -> Dict[str, Any]:
        """Execute simulated v1.1.0 DFU prepare -> chunk -> commit -> rollback_confirm lifecycle."""
        raise DeviceTransportError("ERR_UNSUPPORTED_OP", "DFU staging not supported by this port.", protocol_code=1004)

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
                "hardware_interface (WAIT_SNAP1_HARDWARE_INTERFACE)",
            ],
        )
        self._log: List[Dict[str, Any]] = []

    def status(self) -> DeviceStatusSnapshot:
        return self._snapshot

    async def connect(self, endpoint: Optional[str] = None) -> DeviceStatusSnapshot:
        self._snapshot.connection_state = DeviceConnectionState.ERROR
        self._snapshot.last_error = (
            "BLOCKED: Agent 2 protocol (agent/fw-02: interfaces/device_protocol/DEVICE_PROTOCOL.json) "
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
