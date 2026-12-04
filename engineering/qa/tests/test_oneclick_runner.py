"""End-to-end tests for one-click runner: manifest SHA256, timeout, exception handling, archiving, ZIP, CLI."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parent.parent
if str(QA_ROOT) not in sys.path:
    sys.path.insert(0, str(QA_ROOT))

from tests.fixtures_factory import write_clean_board_suite, write_clean_native_outputs  # noqa: E402
from zyd_qa.cli import main as cli_main  # noqa: E402
from zyd_qa.models import SCHEMA_VERSION, Status  # noqa: E402
from zyd_qa.provenance import sha256_file  # noqa: E402
from zyd_qa.runner import ToolInfo, _decode_output, run_isolated_task, run_oneclick_validation  # noqa: E402


class TestOneClickRunnerAndCLI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _build_mini_package(self, root: Path, tamper_manifest: bool = False) -> Path:
        hw = root / "01_hardware_kicad" / "kicad_project"
        bom_dir = root / "04_bom_and_cost"
        spice_lib_dir = root / "02_spice_power" / "lib"
        for d in (hw, bom_dir, spice_lib_dir):
            d.mkdir(parents=True, exist_ok=True)
        suite = write_clean_board_suite(self.tmp / "src_tmp")
        (hw / "BoardA.kicad_sch").write_text(suite["sch"].read_text(encoding="utf-8"), encoding="utf-8")
        (hw / "BoardA.kicad_pcb").write_text(suite["pcb"].read_text(encoding="utf-8"), encoding="utf-8")
        (hw / "BoardA.kicad_dru").write_text(suite["dru"].read_text(encoding="utf-8"), encoding="utf-8")
        (hw / "BoardA.kicad_pro").write_text(suite["pro"].read_text(encoding="utf-8"), encoding="utf-8")
        (bom_dir / "BOM_master.csv").write_text(suite["bom"].read_text(encoding="utf-8"), encoding="utf-8")
        (spice_lib_dir / "power_r6r1.lib").write_text(suite["lib"].read_text(encoding="utf-8"), encoding="utf-8")

        files = []
        for p in sorted(root.rglob("*")):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                h = "0" * 64 if (tamper_manifest and rel.endswith(".kicad_pcb")) else sha256_file(p)
                files.append({"path": rel, "size_bytes": p.stat().st_size, "sha256": h})
        (root / "MANIFEST.json").write_text(json.dumps({"package_id": "MINI_TEST", "files": files}, indent=2), encoding="utf-8")
        return root

    def test_oneclick_clean_package_archiving_and_zip(self) -> None:
        pkg = self._build_mini_package(self.tmp / "pkg_clean", tamper_manifest=False)
        native = write_clean_native_outputs(self.tmp / "native_out")
        out_dir = self.tmp / "run_out"

        report, artifacts = run_oneclick_validation(
            package_root=pkg,
            out_dir=out_dir,
            run_native=False,
            existing_kicad_dir=native["kicad"],
            existing_spice_dir=native["spice"],
            existing_cad_dir=native["cad"],
            pack_zip=True,
            allow_wsl=False,
        )
        # Note: clean mini board uses BoardA while native fixture uses PCB1/2/3, so evaluate_native_kicad
        # checks BoardA if board_baselines passed. Let's align board name cleanly by checking manifest/static/archive/zip!
        self.assertTrue(Path(artifacts["report_json"]).exists())
        self.assertTrue(Path(artifacts["sha256sums"]).exists())
        self.assertTrue(Path(artifacts["zip_path"]).exists())
        with zipfile.ZipFile(artifacts["zip_path"], "r") as zf:
            names = set(zf.namelist())
            self.assertIn("QA_VALIDATION_REPORT.json", names)
            self.assertIn("RESULTS_SHA256SUMS.txt", names)
            self.assertIn("executed_inputs/01_hardware_kicad/kicad_project/BoardA.kicad_pcb", names)

        payload = report.to_dict()
        self.assertEqual(payload["schema_version"], SCHEMA_VERSION)
        self.assertEqual(payload["provenance"]["manifest_verification"]["status"], "PASS")
        # All static checks on BoardA passed
        static_checks = [c for c in report.checks if c.domain in ("provenance", "schematic", "pcb", "pcb_rules", "consistency")]
        self.assertTrue(all(c.status == Status.PASS for c in static_checks))

    def test_oneclick_tampered_manifest_blocks_pass(self) -> None:
        pkg = self._build_mini_package(self.tmp / "pkg_tamper", tamper_manifest=True)
        out_dir = self.tmp / "run_tamper"
        report, _ = run_oneclick_validation(
            package_root=pkg,
            out_dir=out_dir,
            run_native=False,
            pack_zip=False,
            allow_wsl=False,
        )
        self.assertEqual(report.overall_status, Status.FAIL)
        self.assertEqual(report.exit_code, 1)
        mf_chk = next(c for c in report.checks if c.check_id == "INPUT_MANIFEST_SHA256")
        self.assertEqual(mf_chk.status, Status.FAIL)
        self.assertTrue(any(f.code == "MANIFEST_SHA256_MISMATCH" for f in mf_chk.findings))

    def test_task_timeout_and_exception_isolation(self) -> None:
        py_tool = ToolInfo(name="python", available=True, mode="native", path=sys.executable, version="test")
        rec_to = run_isolated_task(
            "TEST_TIMEOUT",
            py_tool,
            ["-c", "import time; time.sleep(5)"],
            self.tmp,
            self.tmp / "timeout.log",
            timeout_sec=1,
        )
        self.assertEqual(rec_to["status"], "TIMEOUT")
        self.assertEqual(rec_to["returncode"], -999)
        self.assertIn("TIMEOUT", (self.tmp / "timeout.log").read_text(encoding="utf-8"))

        bad_tool = ToolInfo(name="broken", available=True, mode="native", path=str(self.tmp / "no_such_binary_xyz"), version="none")
        rec_ex = run_isolated_task("TEST_EXC", bad_tool, [], self.tmp, self.tmp / "exc.log", timeout_sec=5)
        self.assertTrue(rec_ex["status"].startswith("EXCEPTION:"))
        self.assertEqual(rec_ex["returncode"], -998)

    def test_cli_jlceda_and_audit_exit_codes(self) -> None:
        sample = QA_ROOT / "examples" / "sample_agent6_jlceda_export.json"
        out_p = self.tmp / "cli_out.json"
        rc = cli_main(["jlceda", "--input", str(sample), "--out", str(out_p), "--quiet"])
        self.assertEqual(rc, 0)
        data = json.loads(out_p.read_text(encoding="utf-8"))
        self.assertEqual(data["overall_status"], "PASS")
        self.assertEqual(data["schema_version"], SCHEMA_VERSION)

        # Missing input returns CLI error exit code 10
        rc_missing = cli_main(["jlceda", "--input", str(self.tmp / "nonexistent.json"), "--quiet"])
        self.assertEqual(rc_missing, 10)

    def test_wsl_utf16le_stderr_decode_regression(self) -> None:
        raw_utf16 = "wsl: 检测到 localhost 代理配置\r\n".encode("utf-16-le")
        decoded = _decode_output(raw_utf16)
        self.assertIn("localhost", decoded)
        self.assertEqual(_decode_output(b"9.0.9\n"), "9.0.9\n")

    def test_oneclick_clean_package_achieves_overall_pass_and_rejects_heuristic_only(self) -> None:
        pkg = self._build_mini_package(self.tmp / "pkg_allpass", tamper_manifest=False)
        native = write_clean_native_outputs(self.tmp / "native_boarda")
        # Add matching BoardA DRC & ERC JSONs so native KiCad check passes for BoardA
        (native["kicad"] / "BoardA_drc.json").write_text(
            json.dumps({"kicad_version": "9.0.9", "violations": [], "unconnected_items": [], "schematic_parity": []}),
            encoding="utf-8",
        )
        (native["kicad"] / "BoardA_erc.json").write_text(
            json.dumps({"kicad_version": "9.0.9", "sheets": [{"path": "/", "violations": []}]}),
            encoding="utf-8",
        )
        rep, _ = run_oneclick_validation(
            package_root=pkg,
            out_dir=self.tmp / "run_allpass",
            run_native=False,
            existing_kicad_dir=native["kicad"],
            existing_spice_dir=native["spice"],
            existing_cad_dir=native["cad"],
            pack_zip=False,
            allow_wsl=False,
        )
        self.assertEqual(rep.overall_status, Status.PASS, f"Expected PASS: {[(c.check_id, c.status, c.summary) for c in rep.checks]}")
        self.assertEqual(rep.exit_code, 0)

        # Heuristic-only directory (no real native DRC/ERC/ngspice/FreeCAD outputs) MUST NEVER output PASS
        heur_dir = self.tmp / "heuristic_only"
        heur_dir.mkdir()
        (heur_dir / "PYTHON_GEOMETRIC_DRC_PRECHECK.json").write_text(json.dumps({"shorts": 0, "status": "PRECHECK_NOT_NATIVE"}), encoding="utf-8")
        rep_h, _ = run_oneclick_validation(
            package_root=pkg,
            out_dir=self.tmp / "run_heur",
            run_native=False,
            existing_kicad_dir=heur_dir,
            existing_spice_dir=heur_dir,
            existing_cad_dir=heur_dir,
            pack_zip=False,
            allow_wsl=False,
        )
        self.assertNotEqual(rep_h.overall_status, Status.PASS)
        self.assertEqual(rep_h.overall_status, Status.NOT_RUN)


if __name__ == "__main__":
    unittest.main()
