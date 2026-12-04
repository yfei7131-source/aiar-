"""Swappable AI Model Adapter layer with explicit error taxonomy, timeout enforcement,
and strict separation between deterministic mock testing and live cloud inference.

Rule:
- Live adapters NEVER fabricate mock responses when API credentials are missing.
  Instead they return status='BLOCKED' and error_code='BLOCKED_MISSING_CREDENTIALS'.
"""

from __future__ import annotations

import abc
import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

import httpx

from .config import RuntimeConfig
from .security import sanitize_text


class AIErrorCode(str, Enum):
    OK = "OK"
    BLOCKED_MISSING_CREDENTIALS = "BLOCKED_MISSING_CREDENTIALS"
    TIMEOUT = "TIMEOUT"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    NETWORK_ERROR = "NETWORK_ERROR"
    RATE_LIMITED = "RATE_LIMITED"
    MALFORMED_RESPONSE = "MALFORMED_RESPONSE"
    CANCELLED = "CANCELLED"
    UNKNOWN_PROVIDER = "UNKNOWN_PROVIDER"


@dataclass
class AIRequest:
    request_id: str
    prompt: str
    language: str = "zh-CN"
    device_context: Dict[str, Any] = field(default_factory=dict)
    timeout_sec: float = 15.0
    max_hud_chars: int = 96
    # Deterministic fault injection (used strictly by mock adapter tests)
    inject_fault: Optional[str] = None


@dataclass
class AIResponse:
    request_id: str
    provider: str
    model: str
    is_live: bool
    status: str  # OK | BLOCKED | TIMEOUT | ERROR | CANCELLED
    error_code: AIErrorCode
    full_text: str = ""
    hud_text: str = ""
    speech_text: str = ""
    latency_ms: int = 0
    error_message: Optional[str] = None
    usage: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "provider": self.provider,
            "model": self.model,
            "is_live": self.is_live,
            "status": self.status,
            "error_code": self.error_code.value,
            "full_text": self.full_text,
            "hud_text": self.hud_text,
            "speech_text": self.speech_text,
            "latency_ms": self.latency_ms,
            "error_message": self.error_message,
            "usage": self.usage,
        }


def format_hud_text(full_text: str, max_chars: int = 96) -> str:
    """Distill an AI reply into concise 1-3 line glasses HUD text."""
    single_space = " ".join(full_text.strip().split())
    if len(single_space) <= max_chars:
        return single_space
    return single_space[: max(1, max_chars - 1)].rstrip() + "…"


class AIModelAdapter(abc.ABC):
    name: str
    model_name: str
    is_live: bool

    @abc.abstractmethod
    def readiness(self) -> Dict[str, Any]:
        raise NotImplementedError

    @abc.abstractmethod
    async def generate(self, request: AIRequest) -> AIResponse:
        raise NotImplementedError


class DeterministicMockAIAdapter(AIModelAdapter):
    """Deterministic zero-network AI adapter for reproducible tests & fault injection."""

    name = "mock_deterministic"
    model_name = "halo-mock-v1"
    is_live = False

    def __init__(self, forced_fault: Optional[str] = None) -> None:
        self._forced_fault = forced_fault

    def set_forced_fault(self, fault: Optional[str]) -> None:
        self._forced_fault = fault

    def readiness(self) -> Dict[str, Any]:
        return {
            "provider": self.name,
            "model": self.model_name,
            "is_live": False,
            "status": "READY",
            "credentials_present": True,
            "note": "Deterministic local mock for automated tests; not a live LLM.",
        }

    async def generate(self, request: AIRequest) -> AIResponse:
        t0 = time.perf_counter()
        fault = request.inject_fault or self._forced_fault

        if fault == "timeout":
            # Sleep longer than timeout_sec so caller's asyncio.wait_for triggers real timeout
            await asyncio.sleep(max(request.timeout_sec + 0.5, 0.2))
        elif fault and fault.startswith("slow_ms:"):
            delay_ms = int(fault.split(":", 1)[1])
            await asyncio.sleep(delay_ms / 1000.0)
        elif fault == "provider_error":
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=False,
                status="ERROR",
                error_code=AIErrorCode.PROVIDER_ERROR,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message="Injected deterministic AI provider 503 failure.",
            )
        elif fault == "rate_limited":
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=False,
                status="ERROR",
                error_code=AIErrorCode.RATE_LIMITED,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message="Injected deterministic HTTP 429 rate limit.",
            )
        elif fault == "malformed_response":
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=False,
                status="ERROR",
                error_code=AIErrorCode.MALFORMED_RESPONSE,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message="Injected malformed provider payload.",
            )

        prompt = request.prompt.strip()
        if not prompt:
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=False,
                status="ERROR",
                error_code=AIErrorCode.PROVIDER_ERROR,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message="Prompt cannot be empty.",
            )

        battery = request.device_context.get("battery_pct")
        device_id = request.device_context.get("device_id", "sim-glasses")
        if "电量" in prompt or "状态" in prompt:
            bat_str = f"{battery}%" if battery is not None else "未知"
            reply = f"设备 {device_id} 已连接，当前电量 {bat_str}，语音与AI链路正常。"
        elif "A0" in prompt or "联调" in prompt:
            reply = "先核对协议版本与模拟设备连接，再完成权限确认和单轮语音闭环测试。"
        elif request.language.startswith("en"):
            reply = f"Device {device_id} voice link confirmed. Ready for concise glasses AI reply."
        else:
            reply = f"已收到请求「{prompt[:36]}」，模拟眼镜AI闭环处理完成。"

        hud = format_hud_text(reply, request.max_hud_chars)
        latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
        return AIResponse(
            request_id=request.request_id,
            provider=self.name,
            model=self.model_name,
            is_live=False,
            status="OK",
            error_code=AIErrorCode.OK,
            full_text=reply,
            hud_text=hud,
            speech_text=reply,
            latency_ms=latency_ms,
            usage={"prompt_chars": len(prompt), "completion_chars": len(reply)},
        )


class GeminiAIAdapter(AIModelAdapter):
    """Live Google Gemini REST adapter using local GEMINI_API_KEY / GOOGLE_API_KEY env var."""

    name = "gemini"
    is_live = True

    def __init__(self, config: RuntimeConfig) -> None:
        self._config = config
        self.model_name = config.gemini_model

    def _api_key(self) -> Optional[str]:
        return RuntimeConfig.get_secret("GEMINI_API_KEY") or RuntimeConfig.get_secret("GOOGLE_API_KEY")

    def readiness(self) -> Dict[str, Any]:
        has_key = bool(self._api_key())
        return {
            "provider": self.name,
            "model": self.model_name,
            "is_live": True,
            "status": "READY" if has_key else "BLOCKED",
            "credentials_present": has_key,
            "required_env": ["GEMINI_API_KEY or GOOGLE_API_KEY"],
            "note": (
                "Live Gemini REST API ready."
                if has_key
                else "BLOCKED: GEMINI_API_KEY/GOOGLE_API_KEY is unset; live calls will not fabricate mock output."
            ),
        }

    async def generate(self, request: AIRequest) -> AIResponse:
        t0 = time.perf_counter()
        api_key = self._api_key()
        if not api_key:
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=True,
                status="BLOCKED",
                error_code=AIErrorCode.BLOCKED_MISSING_CREDENTIALS,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message="BLOCKED: GEMINI_API_KEY/GOOGLE_API_KEY not found in local environment.",
            )

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent"
        )
        system_note = (
            "You are the ZYD HALO smart glasses AI assistant. Reply concisely in 1-2 short "
            "sentences suitable for spoken TTS and compact HUD display."
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_note}]},
            "contents": [{"role": "user", "parts": [{"text": request.prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 180},
        }
        headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}

        try:
            async with httpx.AsyncClient(timeout=request.timeout_sec) as client:
                resp = await client.post(url, headers=headers, json=payload)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            if resp.status_code == 429:
                return AIResponse(
                    request_id=request.request_id,
                    provider=self.name,
                    model=self.model_name,
                    is_live=True,
                    status="ERROR",
                    error_code=AIErrorCode.RATE_LIMITED,
                    latency_ms=latency_ms,
                    error_message="Gemini API returned HTTP 429 rate limit.",
                )
            if resp.status_code >= 400:
                return AIResponse(
                    request_id=request.request_id,
                    provider=self.name,
                    model=self.model_name,
                    is_live=True,
                    status="ERROR",
                    error_code=AIErrorCode.PROVIDER_ERROR,
                    latency_ms=latency_ms,
                    error_message=sanitize_text(f"Gemini API HTTP {resp.status_code}: {resp.text[:240]}"),
                )
            body = resp.json()
            candidates = body.get("candidates") or []
            parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
            text = "".join(p.get("text", "") for p in parts).strip()
            if not text:
                return AIResponse(
                    request_id=request.request_id,
                    provider=self.name,
                    model=self.model_name,
                    is_live=True,
                    status="ERROR",
                    error_code=AIErrorCode.MALFORMED_RESPONSE,
                    latency_ms=latency_ms,
                    error_message="Gemini API returned no candidate text.",
                )
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=True,
                status="OK",
                error_code=AIErrorCode.OK,
                full_text=text,
                hud_text=format_hud_text(text, request.max_hud_chars),
                speech_text=text,
                latency_ms=latency_ms,
                usage=body.get("usageMetadata") or {},
            )
        except httpx.TimeoutException as exc:
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=True,
                status="TIMEOUT",
                error_code=AIErrorCode.TIMEOUT,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message=f"Gemini API request timed out: {exc}",
            )
        except Exception as exc:
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=True,
                status="ERROR",
                error_code=AIErrorCode.NETWORK_ERROR,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message=sanitize_text(f"Gemini API network/transport failure: {exc}"),
            )


class OpenAICompatibleAIAdapter(AIModelAdapter):
    """Live OpenAI-compatible Chat Completions adapter using local OPENAI_API_KEY env var."""

    name = "openai_compatible"
    is_live = True

    def __init__(self, config: RuntimeConfig) -> None:
        self._config = config
        self.model_name = config.openai_model

    def _api_key(self) -> Optional[str]:
        return RuntimeConfig.get_secret("OPENAI_API_KEY")

    def readiness(self) -> Dict[str, Any]:
        has_key = bool(self._api_key())
        return {
            "provider": self.name,
            "model": self.model_name,
            "base_url": self._config.openai_base_url,
            "is_live": True,
            "status": "READY" if has_key else "BLOCKED",
            "credentials_present": has_key,
            "required_env": ["OPENAI_API_KEY"],
            "note": (
                "Live OpenAI-compatible endpoint ready."
                if has_key
                else "BLOCKED: OPENAI_API_KEY is unset; live calls will not fabricate mock output."
            ),
        }

    async def generate(self, request: AIRequest) -> AIResponse:
        t0 = time.perf_counter()
        api_key = self._api_key()
        if not api_key:
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=True,
                status="BLOCKED",
                error_code=AIErrorCode.BLOCKED_MISSING_CREDENTIALS,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message="BLOCKED: OPENAI_API_KEY not found in local environment.",
            )

        url = f"{self._config.openai_base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are the ZYD HALO smart glasses AI assistant. Reply concisely "
                        "in 1-2 short sentences suitable for audio TTS and HUD display."
                    ),
                },
                {"role": "user", "content": request.prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 180,
        }
        try:
            async with httpx.AsyncClient(timeout=request.timeout_sec) as client:
                resp = await client.post(url, headers=headers, json=payload)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            if resp.status_code == 429:
                return AIResponse(
                    request_id=request.request_id,
                    provider=self.name,
                    model=self.model_name,
                    is_live=True,
                    status="ERROR",
                    error_code=AIErrorCode.RATE_LIMITED,
                    latency_ms=latency_ms,
                    error_message="OpenAI-compatible endpoint returned HTTP 429.",
                )
            if resp.status_code >= 400:
                return AIResponse(
                    request_id=request.request_id,
                    provider=self.name,
                    model=self.model_name,
                    is_live=True,
                    status="ERROR",
                    error_code=AIErrorCode.PROVIDER_ERROR,
                    latency_ms=latency_ms,
                    error_message=sanitize_text(
                        f"OpenAI-compatible HTTP {resp.status_code}: {resp.text[:240]}"
                    ),
                )
            body = resp.json()
            choices = body.get("choices") or []
            text = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
            if not text:
                return AIResponse(
                    request_id=request.request_id,
                    provider=self.name,
                    model=self.model_name,
                    is_live=True,
                    status="ERROR",
                    error_code=AIErrorCode.MALFORMED_RESPONSE,
                    latency_ms=latency_ms,
                    error_message="OpenAI-compatible API returned empty content.",
                )
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=True,
                status="OK",
                error_code=AIErrorCode.OK,
                full_text=text,
                hud_text=format_hud_text(text, request.max_hud_chars),
                speech_text=text,
                latency_ms=latency_ms,
                usage=body.get("usage") or {},
            )
        except httpx.TimeoutException as exc:
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=True,
                status="TIMEOUT",
                error_code=AIErrorCode.TIMEOUT,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message=f"OpenAI-compatible request timed out: {exc}",
            )
        except Exception as exc:
            return AIResponse(
                request_id=request.request_id,
                provider=self.name,
                model=self.model_name,
                is_live=True,
                status="ERROR",
                error_code=AIErrorCode.NETWORK_ERROR,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message=sanitize_text(f"OpenAI-compatible transport error: {exc}"),
            )


class AIModelRegistry:
    """Registry allowing hot-swapping AI providers without touching app orchestration."""

    def __init__(self, config: RuntimeConfig) -> None:
        self._adapters: Dict[str, AIModelAdapter] = {}
        self.register(DeterministicMockAIAdapter())
        self.register(GeminiAIAdapter(config))
        self.register(OpenAICompatibleAIAdapter(config))
        self._active_provider = (
            config.default_ai_provider
            if config.default_ai_provider in self._adapters
            else "mock_deterministic"
        )

    def register(self, adapter: AIModelAdapter) -> None:
        self._adapters[adapter.name] = adapter

    @property
    def active_provider_name(self) -> str:
        return self._active_provider

    def select_provider(self, provider_name: str) -> AIModelAdapter:
        if provider_name not in self._adapters:
            raise KeyError(f"Unknown AI provider: {provider_name}")
        self._active_provider = provider_name
        return self._adapters[provider_name]

    def get(self, provider_name: Optional[str] = None) -> AIModelAdapter:
        name = provider_name or self._active_provider
        if name not in self._adapters:
            raise KeyError(f"Unknown AI provider: {name}")
        return self._adapters[name]

    def list_providers(self) -> List[Dict[str, Any]]:
        result: List[Dict[str, Any]] = []
        for name, adapter in self._adapters.items():
            info = adapter.readiness()
            info["active"] = name == self._active_provider
            result.append(info)
        return result

    async def invoke_with_timeout(
        self,
        request: AIRequest,
        provider_name: Optional[str] = None,
    ) -> AIResponse:
        try:
            adapter = self.get(provider_name)
        except KeyError as exc:
            return AIResponse(
                request_id=request.request_id,
                provider=provider_name or self._active_provider,
                model="unknown",
                is_live=False,
                status="ERROR",
                error_code=AIErrorCode.UNKNOWN_PROVIDER,
                error_message=str(exc),
            )

        t0 = time.perf_counter()
        try:
            return await asyncio.wait_for(adapter.generate(request), timeout=request.timeout_sec)
        except asyncio.TimeoutError:
            return AIResponse(
                request_id=request.request_id,
                provider=adapter.name,
                model=adapter.model_name,
                is_live=adapter.is_live,
                status="TIMEOUT",
                error_code=AIErrorCode.TIMEOUT,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message=f"AI model call exceeded timeout of {request.timeout_sec:.2f}s.",
            )
        except asyncio.CancelledError:
            return AIResponse(
                request_id=request.request_id,
                provider=adapter.name,
                model=adapter.model_name,
                is_live=adapter.is_live,
                status="CANCELLED",
                error_code=AIErrorCode.CANCELLED,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                error_message="AI model call was cancelled.",
            )
