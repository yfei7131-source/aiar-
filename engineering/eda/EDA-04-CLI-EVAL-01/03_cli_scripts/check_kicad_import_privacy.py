#!/usr/bin/env python3
"""Static + synthetic-public dynamic check of whether JLCEDA Pro 4.1.126 KiCad import is local or cloud-uploaded."""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(r"D:\lceda-pro\resources\app\assets")


def main() -> int:
    findings = []
    for sub in ("pro-mgr", "pro-versions", "pro-api", "pro-pcb", "pro-sch", "js"):
        pdir = ROOT / sub
        if not pdir.exists():
            continue
        for p in sorted(pdir.rglob("*.js")):
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for kw in (
                "/PrjDB/project/convert/upload",
                "importProjectByProjectFile",
                "Offline Client Local Path",
                "KiCad",
            ):
                if kw not in txt:
                    continue
                for idx, m in enumerate(re.finditer(re.escape(kw), txt)):
                    if idx >= 3:
                        break
                    s = max(0, m.start() - 180)
                    e = min(len(txt), m.end() + 320)
                    snip = txt[s:e].replace("\n", " ").replace("\r", " ")
                    findings.append({
                        "file": str(p.relative_to(ROOT)),
                        "keyword": kw,
                        "snippet": snip,
                    })
    out = pathlib.Path(r"C:\Users\Admin（无密码）\.gemini\antigravity\brain\001a7b63-ac6e-4410-ad57-506c6b45994e\scratch\eda04_kicad_import_static_audit.json")
    out.write_text(json.dumps(findings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"TOTAL_SNIPPETS={len(findings)}")
    for f in findings:
        if any(k in f["snippet"] for k in ("importProjectByProjectFile", "convert/upload", "KiCad", "Offline Client")):
            print(f"[{f['file']} | {f['keyword']}] {f['snippet'][:280]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
