"""FastAPI companion runtime server for ZYD HALO SW-02.

Exposes:
- Loopback REST API for Flutter iOS/Android/Web app and automated E2E tests.
- Full 4-battery/thermal telemetry, heartbeat, exponential-backoff reconnect, and
  protocol error catalog endpoints.
- Direct WAV audio upload (`POST /api/audio/upload`) and ephemeral voice feedback
  playback (`GET /api/audio/playback/{request_id}`, zero disk persistence).
- WebSocket `/ws/events` for live connection/stage updates.
- Static hosting for compiled Flutter Web UI (`mobile/build/web`) when present.
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ai_adapter import AIRequest
from .audio import MAX_AUDIO_BYTES, list_reproducible_samples
from .config import RuntimeConfig
from .orchestrator import HaloAppOrchestrator
from .privacy import PermissionDeniedError
from .protocol_fw01 import FAULT_CODE_REGISTRY, PROTOCOL_ERROR_CATALOG
from .protocol_port import DeviceProtocolPort, DeviceTransportError
from .security import sanitize_text


class DeviceConnectBody(BaseModel):
    endpoint: Optional[str] = None


class DeviceReconnectBody(BaseModel):
    endpoint: Optional[str] = None
    backoff_ms: Optional[List[int]] = None


class PermissionsUpdateBody(BaseModel):
    permissions: Dict[str, bool] = Field(default_factory=dict)


class ProviderSelectBody(BaseModel):
    provider: str


class InteractionRunBody(BaseModel):
    source: str = Field(default="simulated_device", pattern="^(simulated_device|app_direct)$")
    prompt_text: Optional[str] = None
    sample_id: Optional[str] = None
    audio_wav_b64: Optional[str] = None
    language: str = "zh-CN"
    provider: Optional[str] = None
    timeout_sec: Optional[float] = Field(default=None, gt=0.05, le=120.0)
    inject_fault: Optional[str] = None
    deliver_to_device: Optional[bool] = None
    include_audio_b64: bool = True


class LiveModelCheckBody(BaseModel):
    provider: str = "gemini"
    prompt: str = "Reply with OK and one short sentence confirming live ZYD HALO SW-02 AI link."
    timeout_sec: float = 15.0


class ReservedExtensionBody(BaseModel):
    payload: Dict[str, Any] = Field(default_factory=dict)


class DfuStageBody(BaseModel):
    target_version: str = "0.2.1-fw02-sim"
    transport: str = Field(default="wifi_media", pattern="^(wifi_media|usbc_maintenance)$")
    image_b64: str = "AQIDBA=="
    chunk_size: int = Field(default=16384, ge=1, le=16384)
    min_battery_soc_pct: int = Field(default=30, ge=0, le=100)
    confirm_rollback: bool = True
    expected_sha256_override: Optional[str] = None
    inject_out_of_order: bool = False


def create_app(
    orchestrator: Optional[HaloAppOrchestrator] = None,
    protocol_port: Optional[DeviceProtocolPort] = None,
) -> FastAPI:
    config = RuntimeConfig.from_env()
    orch = orchestrator or HaloAppOrchestrator(config=config, protocol_port=protocol_port)

    app = FastAPI(
        title="ZYD HALO SW-02 IC01 Companion Runtime",
        version="0.2.1-sw02-ic01",
        docs_url="/api/docs",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    app.state.orchestrator = orch

    @app.get("/api/health")
    async def health() -> Dict[str, Any]:
        return {"ok": True, **orch.system_snapshot()}

    @app.get("/api/protocol/errors")
    async def protocol_errors() -> Dict[str, Any]:
        return {
            "protocol_id": "zyd.halo.device_protocol",
            "protocol_version": orch.protocol.status().protocol.protocol_version or "1.1.0",
            "negotiated_version": orch.protocol.status().protocol.negotiated_version,
            "error_codes": {str(k): v for k, v in PROTOCOL_ERROR_CATALOG.items()},
            "fault_code_registry": {str(k): v for k, v in FAULT_CODE_REGISTRY.items()},
        }

    @app.get("/api/device/dfu/capabilities")
    async def device_dfu_capabilities() -> Dict[str, Any]:
        try:
            return await orch.get_dfu_capabilities()
        except DeviceTransportError as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "error_code": exc.code,
                    "protocol_code": exc.protocol_code,
                    "retryable": exc.retryable,
                    "message": sanitize_text(str(exc)),
                },
            )

    @app.get("/api/device/dfu/status")
    async def device_dfu_status() -> Dict[str, Any]:
        try:
            return await orch.get_dfu_status()
        except DeviceTransportError as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "error_code": exc.code,
                    "protocol_code": exc.protocol_code,
                    "retryable": exc.retryable,
                    "message": sanitize_text(str(exc)),
                },
            )

    @app.post("/api/device/dfu/stage")
    async def device_dfu_stage(body: DfuStageBody) -> Dict[str, Any]:
        try:
            raw_img = base64.b64decode(body.image_b64, validate=True)
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail={"error_code": "INVALID_IMAGE_BASE64", "message": str(exc)},
            )
        try:
            return await orch.run_dfu_stage(
                image_bytes=raw_img,
                target_version=body.target_version,
                transport=body.transport,
                chunk_size=body.chunk_size,
                min_battery_soc_pct=body.min_battery_soc_pct,
                confirm_rollback=body.confirm_rollback,
                expected_sha256_override=body.expected_sha256_override,
                inject_out_of_order=body.inject_out_of_order,
            )
        except PermissionDeniedError as exc:
            raise HTTPException(
                status_code=403,
                detail={"error_code": "PERMISSION_DENIED", "message": str(exc)},
            )
        except DeviceTransportError as exc:
            raise HTTPException(
                status_code=409 if exc.protocol_code in (1603, 1604, 1605) else 503,
                detail={
                    "error_code": exc.code,
                    "protocol_code": exc.protocol_code,
                    "retryable": exc.retryable,
                    "message": sanitize_text(str(exc)),
                },
            )

    @app.get("/api/device/status")
    async def device_status() -> Dict[str, Any]:
        return orch.protocol.status().to_dict()

    @app.get("/api/device/telemetry")
    async def device_telemetry() -> Dict[str, Any]:
        try:
            return await orch.refresh_device_telemetry()
        except DeviceTransportError as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "error_code": exc.code,
                    "protocol_code": exc.protocol_code,
                    "retryable": exc.retryable,
                    "message": sanitize_text(str(exc)),
                },
            )

    @app.post("/api/device/heartbeat")
    async def device_heartbeat() -> Dict[str, Any]:
        return await orch.heartbeat_device()

    @app.get("/api/device/logs")
    async def device_logs() -> Dict[str, Any]:
        return {"logs": orch.protocol.get_device_log()}

    @app.post("/api/device/connect")
    async def device_connect(body: DeviceConnectBody) -> Dict[str, Any]:
        try:
            return await orch.connect_device(endpoint=body.endpoint)
        except PermissionDeniedError as exc:
            raise HTTPException(
                status_code=403,
                detail={"error_code": "PERMISSION_DENIED", "message": str(exc)},
            )
        except DeviceTransportError as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "error_code": exc.code,
                    "protocol_code": exc.protocol_code,
                    "retryable": exc.retryable,
                    "message": sanitize_text(str(exc)),
                },
            )

    @app.post("/api/device/reconnect")
    async def device_reconnect(body: DeviceReconnectBody) -> Dict[str, Any]:
        try:
            return await orch.reconnect_device(endpoint=body.endpoint, backoff_ms=body.backoff_ms)
        except PermissionDeniedError as exc:
            raise HTTPException(
                status_code=403,
                detail={"error_code": "PERMISSION_DENIED", "message": str(exc)},
            )
        except DeviceTransportError as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "error_code": exc.code,
                    "protocol_code": exc.protocol_code,
                    "retryable": exc.retryable,
                    "message": sanitize_text(str(exc)),
                },
            )

    @app.post("/api/device/disconnect")
    async def device_disconnect() -> Dict[str, Any]:
        return await orch.disconnect_device()

    @app.get("/api/permissions")
    async def get_permissions() -> Dict[str, Any]:
        return orch.privacy.privacy_status()

    @app.put("/api/permissions")
    async def update_permissions(body: PermissionsUpdateBody) -> Dict[str, Any]:
        try:
            orch.privacy.update_permissions(body.permissions)
            return orch.privacy.privacy_status()
        except (ValueError, PermissionError) as exc:
            raise HTTPException(
                status_code=400, detail={"error_code": "INVALID_PERMISSION", "message": str(exc)}
            )

    @app.get("/api/privacy/records")
    async def list_records(include_audio_b64: bool = False) -> Dict[str, Any]:
        return {
            "disk_persistence_enabled": False,
            "records": orch.privacy.list_records(include_audio_b64=include_audio_b64),
        }

    @app.delete("/api/privacy/purge")
    async def purge_privacy_data() -> Dict[str, Any]:
        receipt = orch.privacy.purge_all_user_data()
        await orch._emit("privacy_purged", receipt.to_dict())
        return receipt.to_dict()

    @app.get("/api/audio/samples")
    async def audio_samples() -> Dict[str, Any]:
        return {"samples": list_reproducible_samples()}

    @app.post("/api/audio/upload")
    async def upload_audio_and_run(
        file: UploadFile = File(...),
        source: str = Form("simulated_device"),
        language: str = Form("zh-CN"),
        provider: Optional[str] = Form(None),
        timeout_sec: Optional[float] = Form(None),
    ) -> Dict[str, Any]:
        """Accept real WAV audio upload (e.g., mic capture) -> ASR -> authorized AI -> TTS."""
        raw = await file.read(MAX_AUDIO_BYTES + 1)
        if len(raw) > MAX_AUDIO_BYTES:
            raise HTTPException(
                status_code=413,
                detail={"error_code": "AUDIO_TOO_LARGE", "message": f"Audio exceeds {MAX_AUDIO_BYTES} bytes."},
            )
        trace = await orch.run_interaction(
            source=source,
            audio_wav_bytes=raw,
            language=language,
            provider=provider,
            timeout_sec=timeout_sec,
            include_audio_b64=False,
        )
        return trace.to_dict()

    @app.get("/api/audio/playback/{request_id}")
    async def audio_playback(request_id: str) -> Response:
        """Serve ephemeral RAM-only TTS WAV audio feedback (no-store; wiped on purge)."""
        rec = orch.privacy.get_record(request_id)
        if rec is None or not rec.audio_output_wav_b64:
            raise HTTPException(
                status_code=404,
                detail={"error_code": "AUDIO_NOT_FOUND", "message": "Ephemeral audio unavailable or purged."},
            )
        wav_bytes = base64.b64decode(rec.audio_output_wav_b64)
        return Response(
            content=wav_bytes,
            media_type="audio/wav",
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/models")
    async def list_models() -> Dict[str, Any]:
        return {
            "active_provider": orch.models.active_provider_name,
            "providers": orch.models.list_providers(),
        }

    @app.post("/api/models/select")
    async def select_model(body: ProviderSelectBody) -> Dict[str, Any]:
        try:
            adapter = orch.models.select_provider(body.provider)
            return {"active_provider": adapter.name, "readiness": adapter.readiness()}
        except KeyError as exc:
            raise HTTPException(
                status_code=404, detail={"error_code": "UNKNOWN_PROVIDER", "message": str(exc)}
            )

    @app.post("/api/models/live-check")
    async def live_model_check(body: LiveModelCheckBody) -> Dict[str, Any]:
        req = AIRequest(
            request_id="live-check",
            prompt=body.prompt,
            timeout_sec=body.timeout_sec,
        )
        res = await orch.models.invoke_with_timeout(req, provider_name=body.provider)
        return res.to_dict()

    @app.post("/api/interaction/run")
    async def run_interaction(body: InteractionRunBody) -> Dict[str, Any]:
        wav_bytes: Optional[bytes] = None
        if body.audio_wav_b64:
            try:
                wav_bytes = base64.b64decode(body.audio_wav_b64, validate=True)
            except Exception as exc:
                raise HTTPException(
                    status_code=400,
                    detail={"error_code": "INVALID_AUDIO_BASE64", "message": str(exc)},
                )

        trace = await orch.run_interaction(
            source=body.source,
            prompt_text=body.prompt_text,
            sample_id=body.sample_id,
            audio_wav_bytes=wav_bytes,
            language=body.language,
            provider=body.provider,
            timeout_sec=body.timeout_sec,
            inject_fault=body.inject_fault,
            deliver_to_device=body.deliver_to_device,
            include_audio_b64=body.include_audio_b64,
        )
        return trace.to_dict()

    @app.post("/api/interaction/{request_id}/cancel")
    async def cancel_interaction(request_id: str) -> Dict[str, Any]:
        return await orch.cancel_request(request_id)

    @app.get("/api/extensions")
    async def list_extensions() -> Dict[str, Any]:
        return {"extensions": orch.extensions.list_capabilities()}

    @app.post("/api/extensions/{capability_id}/invoke")
    async def invoke_extension(capability_id: str, body: ReservedExtensionBody) -> Dict[str, Any]:
        try:
            res = await orch.extensions.invoke(capability_id, body.payload)
            return res.to_dict()
        except KeyError as exc:
            raise HTTPException(
                status_code=404, detail={"error_code": "UNKNOWN_EXTENSION", "message": str(exc)}
            )

    @app.websocket("/ws/events")
    async def ws_events(websocket: WebSocket) -> None:
        await websocket.accept()

        async def _push(event: Dict[str, Any]) -> None:
            await websocket.send_json(event)

        orch.add_listener(_push)
        try:
            await websocket.send_json({"event_type": "snapshot", "payload": orch.system_snapshot()})
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            orch.remove_listener(_push)

    web_dist = Path(__file__).resolve().parent.parent / "mobile" / "build" / "web"
    if web_dist.is_dir():
        app.mount("/", StaticFiles(directory=str(web_dist), html=True), name="flutter_web_ui")

    return app
