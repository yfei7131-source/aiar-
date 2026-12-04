"""Provenance tracking: SHA-256 hashing, Git commit probing, MANIFEST verification, archiving, and ZIP packing."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(path: Path, base: Optional[Path] = None) -> Dict[str, Any]:
    p = path.resolve()
    rec: Dict[str, Any] = {
        "path": str(p),
        "exists": p.exists(),
    }
    if base is not None:
        try:
            rec["relpath"] = p.relative_to(base.resolve()).as_posix()
        except ValueError:
            pass
    if p.is_file():
        rec["size_bytes"] = p.stat().st_size
        rec["sha256"] = sha256_file(p)
    return rec


def collect_input_records(paths: Iterable[Path], base: Optional[Path] = None) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    seen = set()
    for p in paths:
        if p is None:
            continue
        rp = str(p.resolve())
        if rp in seen:
            continue
        seen.add(rp)
        records.append(file_record(p, base=base))
    return records


def probe_git_info(path: Path) -> Dict[str, Any]:
    """Safely query git repository metadata for a directory or file without mutating state."""
    target = path if path.is_dir() else path.parent
    info: Dict[str, Any] = {
        "is_git_repo": False,
        "repo_root": None,
        "commit": None,
        "branch": None,
        "dirty": None,
        "remote_origin": None,
    }
    if not target.exists():
        return info

    def _run(args: List[str]) -> Optional[str]:
        try:
            r = subprocess.run(
                ["git", "-C", str(target)] + args,
                capture_output=True,
                text=True,
                timeout=10,
            )
            if r.returncode == 0:
                return r.stdout.strip()
        except Exception:
            return None
        return None

    root = _run(["rev-parse", "--show-toplevel"])
    if not root:
        return info
    info["is_git_repo"] = True
    info["repo_root"] = root
    info["commit"] = _run(["rev-parse", "HEAD"])
    info["branch"] = _run(["rev-parse", "--abbrev-ref", "HEAD"])
    info["remote_origin"] = _run(["remote", "get-url", "origin"])
    status_out = _run(["status", "--porcelain"])
    info["dirty"] = bool(status_out) if status_out is not None else None
    return info


def verify_manifest_json(pkg_root: Path, manifest_name: str = "MANIFEST.json") -> Dict[str, Any]:
    """Verify SHA-256 of all files listed in MANIFEST.json (supports R5-R6-R1 MASTER format)."""
    mf = pkg_root / manifest_name
    if not mf.exists():
        return {
            "status": "MISSING_MANIFEST",
            "manifest_path": str(mf),
            "checked": 0,
            "missing": [],
            "mismatches": [],
        }
    try:
        data = json.loads(mf.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "status": "PARSE_ERROR",
            "manifest_path": str(mf),
            "error": str(exc),
            "checked": 0,
            "missing": [],
            "mismatches": [],
        }

    files = data.get("files", [])
    missing: List[str] = []
    mismatches: List[Dict[str, str]] = []
    checked = 0
    for item in files:
        if isinstance(item, dict) and "path" in item and "sha256" in item:
            rel = item["path"]
            expected = str(item["sha256"]).lower()
            p = pkg_root / rel
            checked += 1
            if not p.exists():
                missing.append(rel)
            else:
                actual = sha256_file(p).lower()
                if actual != expected:
                    mismatches.append({"path": rel, "expected": expected, "actual": actual})

    ok = (checked > 0) and (not missing) and (not mismatches)
    return {
        "status": "PASS" if ok else "FAIL",
        "manifest_path": str(mf),
        "manifest_sha256": sha256_file(mf),
        "package_id": data.get("package_id"),
        "inherited_repo": data.get("inherited_repo"),
        "inherited_commit": data.get("inherited_commit"),
        "checked": checked,
        "missing": missing,
        "mismatches": mismatches,
    }


def archive_executed_inputs(
    pkg_root: Path,
    dest_dir: Path,
    subpaths: Iterable[str],
) -> Dict[str, Any]:
    """Copy exact executed input subtrees/files into dest_dir and record their SHA-256 hashes."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    archived: List[Dict[str, Any]] = []
    skipped: List[str] = []
    for rel in subpaths:
        src = pkg_root / rel
        if not src.exists():
            skipped.append(rel)
            continue
        dst = dest_dir / rel
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
            for fp in sorted(dst.rglob("*")):
                if fp.is_file():
                    archived.append(
                        {
                            "relpath": fp.relative_to(dest_dir).as_posix(),
                            "size_bytes": fp.stat().st_size,
                            "sha256": sha256_file(fp),
                        }
                    )
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            archived.append(
                {
                    "relpath": dst.relative_to(dest_dir).as_posix(),
                    "size_bytes": dst.stat().st_size,
                    "sha256": sha256_file(dst),
                }
            )
    return {
        "dest_dir": str(dest_dir.resolve()),
        "archived_file_count": len(archived),
        "skipped_subpaths": skipped,
        "files": archived,
    }


def write_sha256sums(root_dir: Path, output_name: str = "RESULTS_SHA256SUMS.txt") -> Path:
    lines: List[str] = []
    for p in sorted(root_dir.rglob("*")):
        if p.is_file() and p.name != output_name:
            rel = p.relative_to(root_dir).as_posix()
            lines.append(f"{sha256_file(p)}  {rel}")
    out_path = root_dir / output_name
    out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return out_path


def pack_results_zip(run_dir: Path, zip_path: Path) -> Tuple[Path, int, str]:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(run_dir.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(run_dir).as_posix())
    return zip_path, zip_path.stat().st_size, sha256_file(zip_path)


def to_wsl_path(path: Path) -> str:
    """Convert a Windows path (e.g. D:\\foo\\bar) to WSL /mnt/d/foo/bar, or pass POSIX paths through."""
    s = str(path.resolve()) if os.name != "nt" else str(path)
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        rest = s[2:].replace("\\", "/").lstrip("/")
        return f"/mnt/{drive}/{rest}"
    return s.replace("\\", "/")
