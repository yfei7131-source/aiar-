#!/usr/bin/env python3
"""
ZYD HALO ME-02 — Parametric KiCad PCB Snapshot Extractor & Resync Tool (R6-R2 / SNAP-0 / SNAP-1 / FINAL).
Supports reading KiCad 9 (.kicad_pcb) files directly from a directory OR an immutable MASTER .zip archive
WITHOUT modifying any PCB or archive byte, and outputs a versioned snapshot JSON with full SHA-256 lineage.
"""
import argparse
import hashlib
import json
import re
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_R6R2_ZIP = (
    REPO_ROOT
    / "research"
    / "INT-02"
    / "CR01-R5-R6-R2"
    / "ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_top_blocks(text: str):
    blocks = []
    depth = 0
    start = None
    in_str = False
    for i, c in enumerate(text):
        if c == '"' and (i == 0 or text[i - 1] != "\\"):
            in_str = not in_str
        elif not in_str:
            if c == "(":
                if depth == 1:
                    start = i
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 1 and start is not None:
                    blocks.append(text[start : i + 1])
                    start = None
    return blocks


def parse_pcb(path: Path, board_id: str) -> dict:
    raw = path.read_bytes()
    txt = raw.decode("utf-8")
    blocks = parse_top_blocks(txt)

    edge_primitives = []
    edge_pts = []
    for b in blocks:
        if '"Edge.Cuts"' in b and (
            b.startswith("(gr_rect")
            or b.startswith("(gr_line")
            or b.startswith("(gr_arc")
            or b.startswith("(gr_poly")
        ):
            m_type = re.match(r"\((gr_\w+)", b)
            pts = [
                [float(m.group(1)), float(m.group(2))]
                for m in re.finditer(r"\((?:start|end|mid|xy)\s+([-0-9.]+)\s+([-0-9.]+)\)", b)
            ]
            edge_pts.extend(pts)
            edge_primitives.append({"type": m_type.group(1) if m_type else "unknown", "points": pts})

    xs = [p[0] for p in edge_pts] if edge_pts else [0.0]
    ys = [p[1] for p in edge_pts] if edge_pts else [0.0]
    bbox = {
        "x_min_mm": round(min(xs), 4),
        "x_max_mm": round(max(xs), 4),
        "y_min_mm": round(min(ys), 4),
        "y_max_mm": round(max(ys), 4),
        "length_x_mm": round(max(xs) - min(xs), 4),
        "height_y_mm": round(max(ys) - min(ys), 4),
    }

    mounting_holes = []
    footprints = []
    for b in blocks:
        if not b.startswith("(footprint "):
            continue
        m_fp = re.match(r'\(footprint\s+"([^"]+)"', b)
        m_layer = re.search(r'\(layer\s+"([^"]+)"\)', b)
        m_at = re.search(r"\(at\s+([-0-9.]+)\s+([-0-9.]+)(?:\s+([-0-9.]+))?\)", b)
        m_ref = re.search(r'\((?:fp_text\s+reference|property\s+"Reference")\s+"([^"]+)"', b)
        m_val = re.search(r'\((?:fp_text\s+value|property\s+"Value")\s+"([^"]+)"', b)

        pads = re.findall(
            r'\(pad\s+"([^"]*)"\s+(\w+)\s+(\w+)\s+\(at\s+([-0-9.]+)\s+([-0-9.]+)(?:\s+([-0-9.]+))?\)\s+\(size\s+([-0-9.]+)\s+([-0-9.]+)\)',
            b,
        )
        pxmin, pxmax, pymin, pymax = 1e9, -1e9, 1e9, -1e9
        for p in pads:
            px, py, sx, sy = float(p[3]), float(p[4]), float(p[6]), float(p[7])
            pxmin = min(pxmin, px - sx / 2.0)
            pxmax = max(pxmax, px + sx / 2.0)
            pymin = min(pymin, py - sy / 2.0)
            pymax = max(pymax, py + sy / 2.0)
            if p[1] == "np_thru_hole":
                mounting_holes.append(
                    {
                        "ref": m_ref.group(1) if m_ref else "HOLE",
                        "x_mm": float(m_at.group(1)) + px if m_at else px,
                        "y_mm": float(m_at.group(2)) + py if m_at else py,
                        "diameter_mm": sx,
                    }
                )

        fpid = m_fp.group(1) if m_fp else ""
        footprints.append(
            {
                "ref": m_ref.group(1) if m_ref else "UNKNOWN",
                "value": m_val.group(1) if m_val else "",
                "footprint": fpid,
                "footprint_short": fpid.split(":")[-1] if ":" in fpid else fpid,
                "layer": m_layer.group(1) if m_layer else "F.Cu",
                "x_mm": round(float(m_at.group(1)), 4) if m_at else 0.0,
                "y_mm": round(float(m_at.group(2)), 4) if m_at else 0.0,
                "rot_deg": round(float(m_at.group(3)), 2) if (m_at and m_at.group(3)) else 0.0,
                "pad_count": len(pads),
                "pad_span_x_mm": round(pxmax - pxmin, 4) if pads else 0.0,
                "pad_span_y_mm": round(pymax - pymin, 4) if pads else 0.0,
            }
        )

    m_thick = re.search(r"\(thickness\s+([-0-9.]+)\)", txt)
    thickness_mm = float(m_thick.group(1)) if m_thick else 0.80

    return {
        "board_id": board_id,
        "source_file": path.name,
        "source_size_bytes": len(raw),
        "source_sha256": sha256_bytes(raw),
        "thickness_mm": thickness_mm,
        "layer_count": 6,
        "outline_bbox": bbox,
        "edge_primitives": edge_primitives,
        "mounting_holes": mounting_holes,
        "footprint_count": len(footprints),
        "footprints": footprints,
    }


def extract_from_source(source: Path, zip_prefix: str = "01_hardware_kicad/kicad_project"):
    if source.is_file() and source.suffix.lower() == ".zip":
        archive_sha = sha256_file(source)
        archive_size = source.stat().st_size
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            with zipfile.ZipFile(source, "r") as zf:
                if zf.testzip() is not None:
                    raise RuntimeError(f"CRC check failed on {source}")
                for member in zf.namelist():
                    if member.startswith(zip_prefix) and member.endswith(".kicad_pcb"):
                        zf.extract(member, tmp_dir)
            pcb_dir = tmp_dir / zip_prefix
            boards = _load_boards_from_dir(pcb_dir)
        return boards, {"type": "archive_zip", "path": source.name, "size_bytes": archive_size, "sha256": archive_sha, "zip_prefix": zip_prefix}
    else:
        boards = _load_boards_from_dir(source)
        return boards, {"type": "directory", "path": str(source)}


def _load_boards_from_dir(pcb_dir: Path) -> dict:
    boards = {}
    for bid in ("PCB1", "PCB2", "PCB3"):
        matches = sorted(pcb_dir.glob(f"{bid}*.kicad_pcb"))
        if not matches:
            raise FileNotFoundError(f"Could not locate {bid}*.kicad_pcb in {pcb_dir}")
        boards[bid] = parse_pcb(matches[0], bid)
    return boards


def main():
    parser = argparse.ArgumentParser(description="Extract KiCad PCB snapshot for ME-02 parametric CAD")
    parser.add_argument("--source", type=Path, default=DEFAULT_R6R2_ZIP, help="Path to MASTER .zip or KiCad project directory")
    parser.add_argument("--zip-prefix", type=str, default="01_hardware_kicad/kicad_project")
    parser.add_argument("--snapshot-tag", type=str, default="R5-R6-R2_MASTER_ANCHOR_366076e")
    parser.add_argument("--mutability", type=str, default="R6R2_PRE_SNAP1_BASELINE_WAIT_SNAP1")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent / "pcb_layout_snapshot_r6r2.json",
    )
    args = parser.parse_args()

    boards, prov = extract_from_source(args.source, args.zip_prefix)
    payload = {
        "schema_version": "ME02_PCB_SNAPSHOT_v2.0",
        "snapshot_tag": args.snapshot_tag,
        "mutability_status": args.mutability,
        "extracted_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_provenance": prov,
        "total_footprints": sum(b["footprint_count"] for b in boards.values()),
        "boards": boards,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"SYNC_SNAPSHOT_OK | Tag={args.snapshot_tag} | TotalFPs={payload['total_footprints']} | "
        f"PCB1={boards['PCB1']['source_sha256'][:12]} | PCB2={boards['PCB2']['source_sha256'][:12]} | "
        f"PCB3={boards['PCB3']['source_sha256'][:12]} -> {args.out.name}"
    )


if __name__ == "__main__":
    main()
