"""Central AI + Device interaction orchestrator for ZYD HALO SW-01.

Coordinates:
  Simulated Glasses Request -> APP Reception -> Permission Gate -> Audio/ASR ->
  Swappable AI Model Call (timeout + cancel) -> TTS Synthesis -> Return to Glasses Device
  -> Automatic Ephemeral Audio Cleanup.
"""

from __future__ import annotations

import asyncio
import base64
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Coroutine, Dict, List, Optional, Set

from .ai_adapter import AIErrorCode, AIModelRegistry, AIRequest, AIResponse
from .audio import (
    ASRAdapter,
    AudioErrorCode,
    AudioPipelineError,
    DeterministicAcousticASRAdapter,
    LocalPcmTTSAdapter,
    TTSAdapter,
    get_reproducible_sample_wav,
)
from .config import RuntimeConfig
from .extensions import ExtensionRegistry
from .privacy import (
    EphemeralRecord,
    PermissionDeniedError,
    PermissionScope,
    PrivacyAndPermissionManager,
)
from .protocol_port import (
    DeviceConnectionState,
    DeviceInteractionReply,
    DeviceInteractionRequest,
    DeviceProtocolPort,
    DeviceTransportError,
    UnboundProtocolPort,
)


class InteractionStage(str, Enum):
    IDLE = "IDLE"
    DEVICE_REQUEST_RECEIVED = "DEVICE_REQUEST_RECEIVED"
    PERMISSION_CHECK = "PERMISSION_CHECK"
    ASR_PROCESSING = "ASR_PROCESSING"
    AI_INFERENCE = "AI_INFERENCE"
    TTS_SYNTHESIS = "TTS_SYNTHESIS"
    DELIVERING_TO_DEVICE = "DELIVERING_TO_DEVICE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"


@dataclass
class InteractionTrace:
    request_id: str
    source: str
    provider: str
    stage: InteractionStage
    status: str  # OK | ERROR | TIMEOUT | BLOCKED | CANCELLED
    error_code: str
    error_message: Optional[str] = None
    transcript: Optional[str] = None
    ai_response: Optional[Dict[str, Any]] = None
    asr_result: Optional[Dict[str, Any]] = None
    tts_result: Optional[Dict[str, Any]] = None
    device_request_frame: Optional[Dict[str, Any]] = None
    device_delivery_ack: Optional[Dict[str, Any]] = None
    stages_visited: List[str] = field(default_factory=list)
    total_latency_ms: int = 0
    ephemeral_audio_wiped: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "source": self.source,
            "provider": self.provider,
            "stage": self.stage.value,
            "status": self.status,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "transcript": self.transcript,
            "ai_response": self.ai_response,
            "asr_result": self.asr_result,
            "tts_result": self.tts_result,
            "device_request_frame": self.device_request_frame,
            "device_delivery_ack": self.device_delivery_ack,
            "stages_visited": self.stages_visited,
            "total_latency_ms": self.total_latency_ms,
            "ephemeral_audio_wiped": self.ephemeral_audio_wiped,
        }


EventListener = Callable[[Dict[str, Any]], Coroutine[Any, Any, None]]


class HaloAppOrchestrator:
    """Application state & interaction orchestrator shared by API server, CLI, and tests."""

    def __init__(
        self,
        config: Optional[RuntimeConfig] = None,
        protocol_port: Optional[DeviceProtocolPort] = None,
        asr_adapter: Optional[ASRAdapter] = None,
        tts_adapter: Optional[TTSAdapter] = None,
    ) -> None:
        self.config = config or RuntimeConfig.from_env()
        self.privacy = PrivacyAndPermissionManager(max_records=self.config.max_ephemeral_history)
        self.models = AIModelRegistry(self.config)
        self.extensions = ExtensionRegistry()
        self.protocol: DeviceProtocolPort = protocol_port or UnboundProtocolPort()
        self.asr: ASRAdapter = asr_adapter or DeterministicAcousticASRAdapter()
        self.tts: TTSAdapter = tts_adapter or LocalPcmTTSAdapter()
        self.current_stage: InteractionStage = InteractionStage.IDLE
        self._active_tasks: Dict[str, asyncio.Task[InteractionTrace]] = {}
        self._listeners: Set[EventListener] = set()

    def bind_protocol_port(self, protocol_port: DeviceProtocolPort) -> None:
        self.protocol = protocol_port

    def add_listener(self, listener: EventListener) -> None:
        self._listeners.add(listener)

    def remove_listener(self, listener: EventListener) -> None:
        self._listeners.discard(listener)

    async def _emit(self, event_type: str, payload: Dict[str, Any]) -> None:
        event = {
            "event_type": event_type,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        for listener in list(self._listeners):
            try:
                await listener(event)
            except Exception:
                # Never let a disconnected UI listener break device/AI orchestration
                pass

    async def connect_device(self, endpoint: Optional[str] = None) -> Dict[str, Any]:
        self.privacy.require([PermissionScope.DEVICE_LINK])
        snapshot = await self.protocol.connect(endpoint=endpoint)
        await self._emit("device_status", snapshot.to_dict())
        return snapshot.to_dict()

    async def disconnect_device(self) -> Dict[str, Any]:
        snapshot = await self.protocol.disconnect()
        await self._emit("device_status", snapshot.to_dict())
        return snapshot.to_dict()

    async def cancel_request(self, request_id: str) -> bool:
        task = self._active_tasks.get(request_id)
        if task is None or task.done():
            return False
        task.cancel()
        await self._emit("interaction_cancelled", {"request_id": request_id})
        return True

    async def run_interaction(
        self,
        *,
        source: str = "simulated_device",
        prompt_text: Optional[str] = None,
        sample_id: Optional[str] = None,
        audio_wav_bytes: Optional[bytes] = None,
        language: str = "zh-CN",
        provider: Optional[str] = None,
        timeout_sec: Optional[float] = None,
        inject_fault: Optional[str] = None,
        deliver_to_device: Optional[bool] = None,
        include_audio_b64: bool = True,
        request_id: Optional[str] = None,
    ) -> InteractionTrace:
        req_id = request_id or f"req-{uuid.uuid4().hex[:12]}"
        task = asyncio.current_task()
        if task is not None:
            self._active_tasks[req_id] = task

        try:
            return await self._execute_interaction(
                req_id=req_id,
                source=source,
                prompt_text=prompt_text,
                sample_id=sample_id,
                audio_wav_bytes=audio_wav_bytes,
                language=language,
                provider=provider,
                timeout_sec=timeout_sec,
                inject_fault=inject_fault,
                deliver_to_device=deliver_to_device,
                include_audio_b64=include_audio_b64,
            )
        finally:
            self._active_tasks.pop(req_id, None)
            self.current_stage = InteractionStage.IDLE

    async def _execute_interaction(
        self,
        *,
        req_id: str,
        source: str,
        prompt_text: Optional[str],
        sample_id: Optional[str],
        audio_wav_bytes: Optional[bytes],
        language: str,
        provider: Optional[str],
        timeout_sec: Optional[float],
        inject_fault: Optional[str],
        deliver_to_device: Optional[bool],
        include_audio_b64: bool,
    ) -> InteractionTrace:
        t0 = time.perf_counter()
        provider_name = provider or self.models.active_provider_name
        eff_timeout = timeout_sec if timeout_sec is not None else self.config.ai_timeout_sec
        should_deliver = (source == "simulated_device") if deliver_to_device is None else deliver_to_device
        stages: List[str] = []
        audio_buffer_id = f"aud-{req_id}"
        audio_input_sha: Optional[str] = None
        device_req: Optional[DeviceInteractionRequest] = None

        async def _enter(stage: InteractionStage) -> None:
            self.current_stage = stage
            stages.append(stage.value)
            await self._emit("interaction_stage", {"request_id": req_id, "stage": stage.value})

        try:
            # 1. Permission gate
            await _enter(InteractionStage.PERMISSION_CHECK)
            needed_scopes: List[PermissionScope] = []
            if should_deliver or source == "simulated_device":
                needed_scopes.append(PermissionScope.DEVICE_LINK)
            if audio_wav_bytes is not None or sample_id is not None:
                needed_scopes.append(PermissionScope.MICROPHONE)
                if self.asr.is_live:
                    needed_scopes.append(PermissionScope.AUDIO_UPLOAD)
            try:
                adapter = self.models.get(provider_name)
                if adapter.is_live:
                    needed_scopes.append(PermissionScope.CLOUD_AI)
            except KeyError:
                pass

            self.privacy.require(needed_scopes)

            # 2. Prepare audio bytes if sample_id requested
            effective_audio = audio_wav_bytes
            if effective_audio is None and sample_id is not None:
                _, effective_audio = get_reproducible_sample_wav(sample_id)

            if effective_audio is not None:
                audio_input_sha = self.privacy.register_transient_audio(audio_buffer_id, effective_audio)

            # 3. Receive request from simulated glasses device (if source == simulated_device)
            if source == "simulated_device":
                await _enter(InteractionStage.DEVICE_REQUEST_RECEIVED)
                dev_status = self.protocol.status()
                if dev_status.connection_state != DeviceConnectionState.CONNECTED:
                    raise DeviceTransportError(
                        "DEVICE_DISCONNECTED",
                        f"Glasses device is not connected (state={dev_status.connection_state.value}).",
                    )
                device_req = await self.protocol.trigger_simulated_request(
                    request_id=req_id,
                    prompt_text=prompt_text,
                    sample_id=sample_id,
                    audio_wav_bytes=effective_audio,
                    language=language,
                )
                if device_req.audio_wav_bytes and effective_audio is None:
                    effective_audio = device_req.audio_wav_bytes
                    audio_input_sha = self.privacy.register_transient_audio(audio_buffer_id, effective_audio)
                if device_req.prompt_text and not prompt_text:
                    prompt_text = device_req.prompt_text
                if device_req.language:
                    language = device_req.language

            # 4. ASR stage (if audio input present)
            asr_dict: Optional[Dict[str, Any]] = None
            transcript = (prompt_text or "").strip()
            if effective_audio is not None:
                await _enter(InteractionStage.ASR_PROCESSING)
                asr_res = await asyncio.wait_for(
                    self.asr.transcribe(
                        effective_audio,
                        language_hint=language,
                        sample_hint=sample_id,
                        timeout_sec=self.config.asr_timeout_sec,
                    ),
                    timeout=self.config.asr_timeout_sec,
                )
                asr_dict = asr_res.to_dict()
                if asr_res.status == "BLOCKED":
                    return await self._finalize_trace(
                        t0=t0,
                        req_id=req_id,
                        source=source,
                        provider_name=provider_name,
                        stage=InteractionStage.BLOCKED,
                        status="BLOCKED",
                        error_code=(
                            asr_res.error_code.value
                            if asr_res.error_code
                            else AudioErrorCode.ASR_BLOCKED_MISSING_CREDENTIALS.value
                        ),
                        error_message=asr_res.error_message,
                        asr_result=asr_dict,
                        device_req=device_req,
                        stages=stages,
                        should_deliver=should_deliver,
                        audio_input_sha=audio_input_sha,
                    )
                transcript = asr_res.transcript
                language = asr_res.language

            if not transcript:
                return await self._finalize_trace(
                    t0=t0,
                    req_id=req_id,
                    source=source,
                    provider_name=provider_name,
                    stage=InteractionStage.FAILED,
                    status="ERROR",
                    error_code="EMPTY_REQUEST",
                    error_message="No prompt text or valid audio transcript provided.",
                    asr_result=asr_dict,
                    device_req=device_req,
                    stages=stages,
                    should_deliver=should_deliver,
                    audio_input_sha=audio_input_sha,
                )

            # 5. AI model call with timeout
            await _enter(InteractionStage.AI_INFERENCE)
            dev_snap = self.protocol.status()
            ai_req = AIRequest(
                request_id=req_id,
                prompt=transcript,
                language=language,
                device_context={
                    "device_id": dev_snap.device_id,
                    "battery_pct": dev_snap.battery_pct,
                    "firmware_version": dev_snap.firmware_version,
                    "connection_state": dev_snap.connection_state.value,
                },
                timeout_sec=eff_timeout,
                inject_fault=inject_fault,
            )
            ai_res: AIResponse = await self.models.invoke_with_timeout(ai_req, provider_name=provider_name)

            if ai_res.status != "OK":
                final_stage = {
                    "TIMEOUT": InteractionStage.TIMEOUT,
                    "BLOCKED": InteractionStage.BLOCKED,
                    "CANCELLED": InteractionStage.CANCELLED,
                }.get(ai_res.status, InteractionStage.FAILED)
                return await self._finalize_trace(
                    t0=t0,
                    req_id=req_id,
                    source=source,
                    provider_name=provider_name,
                    stage=final_stage,
                    status=ai_res.status,
                    error_code=ai_res.error_code.value,
                    error_message=ai_res.error_message,
                    transcript=transcript,
                    ai_response=ai_res.to_dict(),
                    asr_result=asr_dict,
                    device_req=device_req,
                    stages=stages,
                    should_deliver=should_deliver,
                    audio_input_sha=audio_input_sha,
                )

            # 6. TTS speech output synthesis
            await _enter(InteractionStage.TTS_SYNTHESIS)
            tts_res = await asyncio.wait_for(
                self.tts.synthesize(
                    ai_res.speech_text or ai_res.full_text,
                    language=language,
                    timeout_sec=self.config.tts_timeout_sec,
                ),
                timeout=self.config.tts_timeout_sec,
            )
            tts_dict = tts_res.to_dict(include_audio_b64=include_audio_b64)

            # 7. Deliver processed result back to simulated glasses device
            delivery_ack: Optional[Dict[str, Any]] = None
            if should_deliver:
                await _enter(InteractionStage.DELIVERING_TO_DEVICE)
                reply = DeviceInteractionReply(
                    request_id=req_id,
                    status="OK",
                    error_code="OK",
                    hud_text=ai_res.hud_text,
                    speech_text=ai_res.speech_text,
                    tts_wav_bytes=tts_res.wav_bytes,
                    latency_ms=int((time.perf_counter() - t0) * 1000),
                    provider=ai_res.provider,
                )
                delivery_ack = await asyncio.wait_for(
                    self.protocol.send_ai_response(reply),
                    timeout=self.config.device_timeout_sec,
                )

            await _enter(InteractionStage.COMPLETED)
            total_ms = max(1, int((time.perf_counter() - t0) * 1000))
            audio_out_b64 = base64.b64encode(tts_res.wav_bytes).decode("ascii") if include_audio_b64 else None
            self.privacy.add_ephemeral_record(
                EphemeralRecord(
                    record_id=f"rec-{uuid.uuid4().hex[:10]}",
                    request_id=req_id,
                    created_at_utc=datetime.now(timezone.utc).isoformat(),
                    mode=source,
                    provider=ai_res.provider,
                    status="OK",
                    transcript=transcript,
                    response_text=ai_res.full_text,
                    audio_input_sha256=audio_input_sha,
                    audio_output_sha256=tts_res.wav_metadata.sha256,
                    audio_output_wav_b64=audio_out_b64,
                )
            )
            trace = InteractionTrace(
                request_id=req_id,
                source=source,
                provider=ai_res.provider,
                stage=InteractionStage.COMPLETED,
                status="OK",
                error_code="OK",
                transcript=transcript,
                ai_response=ai_res.to_dict(),
                asr_result=asr_dict,
                tts_result=tts_dict,
                device_request_frame=device_req.raw_protocol_frame if device_req else None,
                device_delivery_ack=delivery_ack,
                stages_visited=stages,
                total_latency_ms=total_ms,
                ephemeral_audio_wiped=True,
            )
            await self._emit("interaction_completed", trace.to_dict())
            return trace

        except PermissionDeniedError as exc:
            return await self._finalize_trace(
                t0=t0,
                req_id=req_id,
                source=source,
                provider_name=provider_name,
                stage=InteractionStage.FAILED,
                status="ERROR",
                error_code="PERMISSION_DENIED",
                error_message=str(exc),
                device_req=device_req,
                stages=stages,
                should_deliver=False,
                audio_input_sha=audio_input_sha,
            )
        except AudioPipelineError as exc:
            return await self._finalize_trace(
                t0=t0,
                req_id=req_id,
                source=source,
                provider_name=provider_name,
                stage=InteractionStage.FAILED,
                status="ERROR",
                error_code=exc.code.value,
                error_message=str(exc),
                device_req=device_req,
                stages=stages,
                should_deliver=should_deliver,
                audio_input_sha=audio_input_sha,
            )
        except DeviceTransportError as exc:
            return await self._finalize_trace(
                t0=t0,
                req_id=req_id,
                source=source,
                provider_name=provider_name,
                stage=InteractionStage.FAILED,
                status="ERROR",
                error_code=exc.code,
                error_message=str(exc),
                device_req=device_req,
                stages=stages,
                should_deliver=False,
                audio_input_sha=audio_input_sha,
            )
        except asyncio.TimeoutError:
            return await self._finalize_trace(
                t0=t0,
                req_id=req_id,
                source=source,
                provider_name=provider_name,
                stage=InteractionStage.TIMEOUT,
                status="TIMEOUT",
                error_code=AIErrorCode.TIMEOUT.value,
                error_message="Pipeline operation exceeded timeout.",
                device_req=device_req,
                stages=stages,
                should_deliver=should_deliver,
                audio_input_sha=audio_input_sha,
            )
        except asyncio.CancelledError:
            return await self._finalize_trace(
                t0=t0,
                req_id=req_id,
                source=source,
                provider_name=provider_name,
                stage=InteractionStage.CANCELLED,
                status="CANCELLED",
                error_code=AIErrorCode.CANCELLED.value,
                error_message="Interaction was cancelled by user or disconnect.",
                device_req=device_req,
                stages=stages,
                should_deliver=should_deliver,
                audio_input_sha=audio_input_sha,
            )
        finally:
            # Always wipe raw transient input audio from RAM immediately
            self.privacy.wipe_transient_audio(audio_buffer_id)

    async def _finalize_trace(
        self,
        *,
        t0: float,
        req_id: str,
        source: str,
        provider_name: str,
        stage: InteractionStage,
        status: str,
        error_code: str,
        error_message: Optional[str],
        stages: List[str],
        should_deliver: bool,
        audio_input_sha: Optional[str],
        transcript: Optional[str] = None,
        ai_response: Optional[Dict[str, Any]] = None,
        asr_result: Optional[Dict[str, Any]] = None,
        device_req: Optional[DeviceInteractionRequest] = None,
    ) -> InteractionTrace:
        self.current_stage = stage
        stages.append(stage.value)
        delivery_ack: Optional[Dict[str, Any]] = None
        if should_deliver and self.protocol.status().connection_state == DeviceConnectionState.CONNECTED:
            try:
                err_reply = DeviceInteractionReply(
                    request_id=req_id,
                    status=status,
                    error_code=error_code,
                    hud_text=f"[{status}] {error_code}",
                    speech_text=error_message or error_code,
                    latency_ms=int((time.perf_counter() - t0) * 1000),
                    provider=provider_name,
                )
                delivery_ack = await asyncio.wait_for(
                    self.protocol.send_ai_response(err_reply),
                    timeout=self.config.device_timeout_sec,
                )
            except Exception as exc:
                delivery_ack = {"delivered": False, "error": str(exc)}

        total_ms = max(1, int((time.perf_counter() - t0) * 1000))
        self.privacy.add_ephemeral_record(
            EphemeralRecord(
                record_id=f"rec-{uuid.uuid4().hex[:10]}",
                request_id=req_id,
                created_at_utc=datetime.now(timezone.utc).isoformat(),
                mode=source,
                provider=provider_name,
                status=status,
                transcript=transcript,
                response_text=error_message,
                audio_input_sha256=audio_input_sha,
            )
        )
        trace = InteractionTrace(
            request_id=req_id,
            source=source,
            provider=provider_name,
            stage=stage,
            status=status,
            error_code=error_code,
            error_message=error_message,
            transcript=transcript,
            ai_response=ai_response,
            asr_result=asr_result,
            device_request_frame=device_req.raw_protocol_frame if device_req else None,
            device_delivery_ack=delivery_ack,
            stages_visited=stages,
            total_latency_ms=total_ms,
            ephemeral_audio_wiped=True,
        )
        await self._emit("interaction_completed", trace.to_dict())
        return trace

    def system_snapshot(self) -> Dict[str, Any]:
        return {
            "app_version": "0.1.0-sw01",
            "stage": self.current_stage.value,
            "device": self.protocol.status().to_dict(),
            "models": self.models.list_providers(),
            "active_provider": self.models.active_provider_name,
            "privacy": self.privacy.privacy_status(),
            "extensions": self.extensions.list_capabilities(),
            "platform_verification_scope": self.config.platform_verification_scope,
            "secrets_present": RuntimeConfig.secret_status(),
        }
