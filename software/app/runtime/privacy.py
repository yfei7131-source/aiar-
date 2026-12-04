"""Permission management, explicit user consent, and ephemeral-only privacy storage.

Privacy invariants:
- No audio, images, or personal interaction transcripts are persisted to disk by default.
- Sensitive capabilities (microphone, audio upload, cloud AI, BLE/device link) require
  explicit user authorization and default to denied except deterministic local mock testing
  when explicitly granted.
- A single purge operation immediately clears all in-memory transcripts, audio buffers,
  and session items and returns an auditable deletion receipt.
"""

from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class PermissionScope(str, Enum):
    MICROPHONE = "microphone"
    AUDIO_UPLOAD = "audio_upload"
    CLOUD_AI = "cloud_ai"
    DEVICE_LINK = "device_link"
    # Reserved scopes (always denied in SW-01 unless explicitly opened in later milestones)
    CAMERA_RESERVED = "camera_reserved"
    LOCATION_RESERVED = "location_reserved"


class PermissionDeniedError(PermissionError):
    """Raised when an operation attempts to run without explicit user authorization."""

    def __init__(self, missing_scopes: List[PermissionScope], message: Optional[str] = None) -> None:
        self.missing_scopes = list(missing_scopes)
        scope_names = ", ".join(s.value for s in self.missing_scopes)
        super().__init__(message or f"Required permission(s) not granted: {scope_names}")


@dataclass
class EphemeralRecord:
    record_id: str
    request_id: str
    created_at_utc: str
    mode: str
    provider: str
    status: str
    transcript: Optional[str]
    response_text: Optional[str]
    audio_input_sha256: Optional[str] = None
    audio_output_sha256: Optional[str] = None
    # Ephemeral audio bytes are held only while explicitly requested for immediate playback
    # and never written to disk; cleared automatically on purge or ring eviction.
    audio_output_wav_b64: Optional[str] = None

    def to_public_dict(self, include_audio_b64: bool = False) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "record_id": self.record_id,
            "request_id": self.request_id,
            "created_at_utc": self.created_at_utc,
            "mode": self.mode,
            "provider": self.provider,
            "status": self.status,
            "transcript": self.transcript,
            "response_text": self.response_text,
            "audio_input_sha256": self.audio_input_sha256,
            "audio_output_sha256": self.audio_output_sha256,
            "has_ephemeral_audio_output": self.audio_output_wav_b64 is not None,
        }
        if include_audio_b64:
            payload["audio_output_wav_b64"] = self.audio_output_wav_b64
        return payload


@dataclass
class DeletionReceipt:
    receipt_id: str
    deleted_at_utc: str
    records_cleared: int
    audio_buffers_cleared: int
    disk_persistence_enabled: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "receipt_id": self.receipt_id,
            "deleted_at_utc": self.deleted_at_utc,
            "records_cleared": self.records_cleared,
            "audio_buffers_cleared": self.audio_buffers_cleared,
            "disk_persistence_enabled": self.disk_persistence_enabled,
        }


class PrivacyAndPermissionManager:
    """Manages explicit permissions and strictly ephemeral in-memory session data."""

    def __init__(self, max_records: int = 20) -> None:
        self._max_records = max(1, max_records)
        self._permissions: Dict[PermissionScope, bool] = {
            PermissionScope.MICROPHONE: False,
            PermissionScope.AUDIO_UPLOAD: False,
            PermissionScope.CLOUD_AI: False,
            PermissionScope.DEVICE_LINK: False,
            PermissionScope.CAMERA_RESERVED: False,
            PermissionScope.LOCATION_RESERVED: False,
        }
        self._consent_timestamps: Dict[str, str] = {}
        self._records: List[EphemeralRecord] = []
        self._active_audio_buffers: Dict[str, bytearray] = {}
        self._last_deletion_receipt: Optional[DeletionReceipt] = None

    def get_permissions(self) -> Dict[str, bool]:
        return {scope.value: granted for scope, granted in self._permissions.items()}

    def set_permission(self, scope: PermissionScope, granted: bool) -> Dict[str, bool]:
        if scope in (PermissionScope.CAMERA_RESERVED, PermissionScope.LOCATION_RESERVED) and granted:
            raise PermissionError(
                f"Scope '{scope.value}' is reserved for future milestones and cannot be enabled in SW-01."
            )
        self._permissions[scope] = bool(granted)
        self._consent_timestamps[scope.value] = datetime.now(timezone.utc).isoformat()
        return self.get_permissions()

    def update_permissions(self, updates: Dict[str, bool]) -> Dict[str, bool]:
        for key, value in updates.items():
            scope = PermissionScope(key)
            self.set_permission(scope, bool(value))
        return self.get_permissions()

    def require(self, scopes: List[PermissionScope]) -> None:
        missing = [scope for scope in scopes if not self._permissions.get(scope, False)]
        if missing:
            raise PermissionDeniedError(missing)

    def register_transient_audio(self, buffer_id: str, audio_bytes: bytes) -> str:
        """Hold transient audio in RAM only and return its SHA-256 digest."""
        self._active_audio_buffers[buffer_id] = bytearray(audio_bytes)
        return hashlib.sha256(audio_bytes).hexdigest()

    def wipe_transient_audio(self, buffer_id: str) -> bool:
        """Zero out and remove a transient audio buffer immediately after processing."""
        buf = self._active_audio_buffers.pop(buffer_id, None)
        if buf is None:
            return False
        for i in range(len(buf)):
            buf[i] = 0
        return True

    def add_ephemeral_record(self, record: EphemeralRecord) -> None:
        self._records.insert(0, record)
        if len(self._records) > self._max_records:
            del self._records[self._max_records :]

    def list_records(self, include_audio_b64: bool = False) -> List[Dict[str, Any]]:
        return [r.to_public_dict(include_audio_b64=include_audio_b64) for r in self._records]

    def get_record(self, request_id: str) -> Optional[EphemeralRecord]:
        for rec in self._records:
            if rec.request_id == request_id:
                return rec
        return None

    def purge_all_user_data(self) -> DeletionReceipt:
        """Immediately erase all in-memory records and zero any transient audio buffers."""
        records_cleared = len(self._records)
        self._records.clear()

        buffers_cleared = len(self._active_audio_buffers)
        for buf in self._active_audio_buffers.values():
            for i in range(len(buf)):
                buf[i] = 0
        self._active_audio_buffers.clear()

        receipt = DeletionReceipt(
            receipt_id=f"del-{uuid.uuid4().hex[:12]}",
            deleted_at_utc=datetime.now(timezone.utc).isoformat(),
            records_cleared=records_cleared,
            audio_buffers_cleared=buffers_cleared,
            disk_persistence_enabled=False,
        )
        self._last_deletion_receipt = receipt
        return receipt

    def privacy_status(self) -> Dict[str, Any]:
        return {
            "disk_persistence_enabled": False,
            "ephemeral_only_policy": "Audio, images, and personal transcripts are never written to disk by default.",
            "active_ephemeral_records": len(self._records),
            "active_transient_audio_buffers": len(self._active_audio_buffers),
            "permissions": self.get_permissions(),
            "consent_timestamps_utc": dict(self._consent_timestamps),
            "last_deletion_receipt": (
                self._last_deletion_receipt.to_dict() if self._last_deletion_receipt else None
            ),
            "server_uptime_monotonic_s": round(time.monotonic(), 2),
        }
