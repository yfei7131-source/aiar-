#!/usr/bin/env python3
"""Runnable QA-02 Python API example: atomic patch admission, normalized DRC diff, and SPICE zero-proof."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parent.parent
if str(QA_ROOT) not in sys.path:
    sys.path.insert(0, str(QA_ROOT))

from tests.fixtures_factory import write_clean_board_suite  # noqa: E402
from zyd_qa import (  # noqa: E402
    ValidationReport,
    admit_patch_atomic,
    compare_drc_normalized,
    compute_target_bundle_hashes,
)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="zyd_qa02_ex_") as td:
        td_p = Path(td)
        suite = write_clean_board_suite(td_p / "base")
        expected_hashes = compute_target_bundle_hashes(suite["pcb"])

        # 1. Valid additive routing patch on approved whitelist net 'CMP_OUT_RB'
        good_cand = td_p / "good_cand.kicad_pcb"
        orig_txt = suite["pcb"].read_text(encoding="utf-8")
        good_txt = orig_txt.replace(
            '(via (at 7.0 5.0)',
            '(segment (start 5.3 5.0) (end 7.0 4.5) (width 0.12) (layer "F.Cu") (net 1) (uuid "ex_s1"))\n  (via (at 7.0 5.0)',
        )
        good_cand.write_text(good_txt, encoding="utf-8")

        base_drc = td_p / "base_drc.json"
        cand_drc = td_p / "cand_drc.json"
        base_drc.write_text(json.dumps({"violations": [], "unconnected_items": [{"description": "u1", "items": []}], "schematic_parity": []}), encoding="utf-8")
        cand_drc.write_text(json.dumps({"violations": [], "unconnected_items": [], "schematic_parity": []}), encoding="utf-8")

        promoted = td_p / "promoted_board.kicad_pcb"
        checks, meta = admit_patch_atomic(
            base_pcb=suite["pcb"],
            candidate_pcb_or_builder=good_cand,
            final_output_pcb=promoted,
            expected_hashes=expected_hashes,
            whitelist_nets=["CMP_OUT_RB"],
            locked_copper_nets=["GND", "VCC_CMP_RB"],
            board_name="ExampleBoard",
            base_drc_json=base_drc,
            cand_drc_json=cand_drc,
        )

        # 2. Normalized DRC diff standalone check
        diff_chk = compare_drc_normalized(base_drc, cand_drc, board_name="ExampleBoard")
        report = ValidationReport(
            command="example_qa02_admission",
            checks=checks + [diff_chk],
            provenance=meta,
        )
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
