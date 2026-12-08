"""Verify case evidence and failure reporting without any model/EDA side effects."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_contest_cases as runner


class ContestCasesTests(unittest.TestCase):
    def test_three_observable_results_and_evidence_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "run"
            result = runner.run(["01", "02", "03"], out)
            self.assertEqual(result["status"], "passed", result["cases"])
            self.assertEqual(len(result["cases"]), 3)
            self.assertEqual(result["model_execution"], "not_run")
            self.assertEqual(result["native_eda_execution"], "not_run")
            self.assertEqual(result["browser_interaction"], "not_run")
            for artifact in result["artifacts"]:
                self.assertEqual(hashlib.sha256((out / artifact["path"]).read_bytes()).hexdigest(),
                                 artifact["sha256"])
            fault = json.loads((out / "03/case-result.json").read_text(encoding="utf-8"))
            self.assertEqual(fault["observed"]["input_circuit_status"], "failed")
            self.assertFalse((out / "03/rejected/schematic.html").exists())

    def test_failure_remains_failure_and_keeps_the_reason(self):
        def broken_case(directory, report):
            raise AssertionError("injected verification failure")
        with tempfile.TemporaryDirectory() as temp, patch.dict(runner.CASES, {"01": ("Failure test", broken_case)}):
            result = runner.run(["01"], Path(temp) / "run")
            self.assertEqual(result["status"], "failed")
            self.assertIn("injected verification failure", result["cases"][0]["error"])

    def test_existing_output_and_input_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            marker = out / "original.json"
            marker.write_text('{"keep":true}', encoding="utf-8")
            with self.assertRaises(FileExistsError):
                runner.run(["01"], out)
            self.assertEqual(marker.read_text(encoding="utf-8"), '{"keep":true}')
            self.assertFalse((out / "01").exists())


if __name__ == "__main__":
    unittest.main()
