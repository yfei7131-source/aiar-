"""Independent live AI model verification test for ZYD HALO SW-01.

Policy:
- Reads credentials ONLY from local environment variables (`GEMINI_API_KEY` / `GOOGLE_API_KEY`,
  `OPENAI_API_KEY`).
- When credentials are NOT configured, asserts that the live model adapter explicitly returns
  status='BLOCKED' and error_code='BLOCKED_MISSING_CREDENTIALS' with empty text (never
  fabricating a mock response) and records a BLOCKED report.
- When credentials ARE configured, performs an actual HTTPS model call and asserts a non-empty
  real response.
"""

from __future__ import annotations

import asyncio
import json
import sys
import unittest
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from runtime.ai_adapter import AIErrorCode, AIModelRegistry, AIRequest
from runtime.config import RuntimeConfig


class LiveModelVerificationTests(unittest.IsolatedAsyncioTestCase):
    async def test_gemini_live_or_honest_blocked(self) -> None:
        config = RuntimeConfig.from_env()
        reg = AIModelRegistry(config)
        secrets = RuntimeConfig.secret_status()
        res = await reg.invoke_with_timeout(
            AIRequest(
                request_id="live-verify-gemini",
                prompt="Reply with OK in one short sentence for ZYD HALO SW-01.",
                timeout_sec=15.0,
            ),
            provider_name="gemini",
        )
        if not secrets["GEMINI_API_KEY"]:
            self.assertEqual(res.status, "BLOCKED")
            self.assertEqual(res.error_code, AIErrorCode.BLOCKED_MISSING_CREDENTIALS)
            self.assertEqual(res.full_text, "")
            self.assertTrue(res.is_live)
        else:
            self.assertEqual(res.status, "OK", f"Live Gemini call failed: {res.to_dict()}")
            self.assertTrue(bool(res.full_text.strip()))

    async def test_openai_compatible_live_or_honest_blocked(self) -> None:
        config = RuntimeConfig.from_env()
        reg = AIModelRegistry(config)
        secrets = RuntimeConfig.secret_status()
        res = await reg.invoke_with_timeout(
            AIRequest(
                request_id="live-verify-openai",
                prompt="Reply with OK in one short sentence for ZYD HALO SW-01.",
                timeout_sec=15.0,
            ),
            provider_name="openai_compatible",
        )
        if not secrets["OPENAI_API_KEY"]:
            self.assertEqual(res.status, "BLOCKED")
            self.assertEqual(res.error_code, AIErrorCode.BLOCKED_MISSING_CREDENTIALS)
            self.assertEqual(res.full_text, "")
            self.assertTrue(res.is_live)
        else:
            self.assertEqual(res.status, "OK", f"Live OpenAI-compatible call failed: {res.to_dict()}")
            self.assertTrue(bool(res.full_text.strip()))


def run_and_export_report(out_path: Path) -> dict:
    async def _collect() -> dict:
        config = RuntimeConfig.from_env()
        reg = AIModelRegistry(config)
        secrets = RuntimeConfig.secret_status()
        results = {}
        for provider in ("gemini", "openai_compatible"):
            res = await reg.invoke_with_timeout(
                AIRequest(
                    request_id=f"live-report-{provider}",
                    prompt="Confirm live ZYD HALO SW-01 model connectivity in one sentence.",
                    timeout_sec=15.0,
                ),
                provider_name=provider,
            )
            results[provider] = res.to_dict()
        overall = (
            "PASS"
            if any(r["status"] == "OK" for r in results.values())
            else "BLOCKED"
            if all(r["status"] == "BLOCKED" for r in results.values())
            else "ERROR"
        )
        return {
            "overall_status": overall,
            "secrets_present": secrets,
            "note": (
                "No live model API credentials configured in local environment; live calls "
                "honestly marked BLOCKED without fabricating mock responses."
                if overall == "BLOCKED"
                else "Live model verification executed with configured local API credentials."
            ),
            "providers": results,
        }

    report = asyncio.run(_collect())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    unittest.main(verbosity=2)
