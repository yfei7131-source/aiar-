#!/usr/bin/env python3
"""Read-only JSON-RPC probe of JLCEDA Pro 4.1.126 official --mcp stdio server (initialize + tools/list)."""
from __future__ import annotations

import json
import pathlib
import subprocess

EXE = r"D:\lceda-pro\lceda-pro.exe"
OUT = pathlib.Path(r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_mcp_probe.json")


def main() -> int:
    proc = subprocess.Popen(
        [EXE, "--mcp", "stdio"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    msgs = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "zyd-halo-eda04-probe", "version": "1.0.0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    payload = "\n".join(json.dumps(m) for m in msgs) + "\n"
    try:
        stdout, stderr = proc.communicate(payload, timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill()
        stdout, stderr = proc.communicate()

    parsed_lines = []
    for ln in stdout.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            parsed_lines.append(json.loads(ln))
        except Exception:
            parsed_lines.append({"raw": ln})

    res = {
        "returncode": proc.returncode,
        "responses": parsed_lines,
        "stderr": stderr[:1000],
    }
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    summary = {"rc": proc.returncode, "resp_count": len(parsed_lines)}
    for r in parsed_lines:
        if r.get("id") == 1:
            summary["serverInfo"] = (r.get("result") or {}).get("serverInfo")
            summary["protocolVersion"] = (r.get("result") or {}).get("protocolVersion")
        if r.get("id") == 2:
            tools = (r.get("result") or {}).get("tools") or []
            summary["tools_count"] = len(tools)
            summary["tool_names"] = [t.get("name") for t in tools]
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
