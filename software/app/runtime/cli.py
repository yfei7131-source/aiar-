"""Command-line entrypoint for ZYD HALO SW-01 companion runtime."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from typing import Optional

import uvicorn

from .ai_adapter import AIRequest
from .config import RuntimeConfig
from .orchestrator import HaloAppOrchestrator
from .protocol_port import DeviceProtocolPort
from .server import create_app


def _try_build_protocol_port(config: RuntimeConfig) -> Optional[DeviceProtocolPort]:
    """Load Agent 2 protocol binding if available in runtime.protocol_fw01."""
    try:
        from .protocol_fw01 import build_default_fw01_port  # type: ignore

        return build_default_fw01_port(config)
    except ImportError:
        return None


async def _run_live_check(provider: str, timeout_sec: float) -> int:
    config = RuntimeConfig.from_env()
    orch = HaloAppOrchestrator(config=config)
    res = await orch.models.invoke_with_timeout(
        AIRequest(
            request_id="cli-live-check",
            prompt="Confirm live ZYD HALO SW-01 model connectivity in one concise sentence.",
            timeout_sec=timeout_sec,
        ),
        provider_name=provider,
    )
    print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
    # 0 = OK, 2 = BLOCKED (honest missing credentials), 1 = ERROR/TIMEOUT
    if res.status == "OK":
        return 0
    if res.status == "BLOCKED":
        return 2
    return 1


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="ZYD HALO SW-01 Companion Runtime CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    serve_cmd = sub.add_parser("serve", help="Start loopback HTTP/WebSocket companion runtime")
    serve_cmd.add_argument("--host", default=None)
    serve_cmd.add_argument("--port", type=int, default=None)

    live_cmd = sub.add_parser("live-check", help="Run independent real AI model call check")
    live_cmd.add_argument("--provider", default="gemini", choices=["gemini", "openai_compatible"])
    live_cmd.add_argument("--timeout", type=float, default=15.0)

    args = parser.parse_args(argv)
    config = RuntimeConfig.from_env()

    if args.command == "serve":
        port_binding = _try_build_protocol_port(config)
        app = create_app(protocol_port=port_binding)
        host = args.host or config.host
        port = args.port or config.port
        uvicorn.run(app, host=host, port=port, log_level="info")
        return 0

    if args.command == "live-check":
        return asyncio.run(_run_live_check(args.provider, args.timeout))

    return 1


if __name__ == "__main__":
    sys.exit(main())
