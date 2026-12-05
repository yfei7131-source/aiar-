"""Credential hygiene and log/evidence sanitization for ZYD HALO SW-02.

Ensures API keys, Bearer tokens, Wi-Fi session passphrases, HMAC proofs, and shared
secrets are NEVER written to logs, API error details, or exported evidence artifacts.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_NAMES = {
    "api_key",
    "apikey",
    "authorization",
    "x-goog-api-key",
    "gemini_api_key",
    "google_api_key",
    "openai_api_key",
    "token",
    "access_token",
    "refresh_token",
    "passphrase",
    "password",
    "secret",
    "shared_secret",
    "proof_hmac",
    "bearer",
}

_TEXT_PATTERNS: List[tuple[re.Pattern[str], str]] = [
    # Bearer tokens (including 64-hex Wi-Fi media tokens and JWTs)
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._~+/=-]{8,}"), rf"\1{REDACTED}"),
    # Google Gemini API keys (AIza...)
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), REDACTED),
    # OpenAI / Anthropic / similar sk-... keys
    (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), REDACTED),
    # GitHub tokens
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), REDACTED),
    # Header or query key assignments
    (
        re.compile(r"(?i)((?:x-goog-api-key|api_key|apikey|token|passphrase|shared_secret|proof_hmac)\s*[:=]\s*[\"']?)([^\"'\s,&}]+)"),
        rf"\1{REDACTED}",
    ),
]


def sanitize_text(text: str) -> str:
    """Scrub secret patterns from arbitrary text before logging or returning errors."""
    if not text:
        return text
    cleaned = text
    for pattern, replacement in _TEXT_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def sanitize_obj(value: Any) -> Any:
    """Recursively sanitize dicts/lists/strings, redacting sensitive keys and token patterns."""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, dict):
        out: Dict[str, Any] = {}
        for k, v in value.items():
            k_str = str(k)
            if k_str.lower() in _SENSITIVE_KEY_NAMES:
                out[k_str] = REDACTED if v not in (None, "") else v
            else:
                out[k_str] = sanitize_obj(v)
        return out
    if isinstance(value, list):
        return [sanitize_obj(item) for item in value]
    if isinstance(value, tuple):
        return tuple(sanitize_obj(item) for item in value)
    return value
