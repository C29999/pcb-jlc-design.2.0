"""Synthetic evidence tests; these never count as real model or EDA runs."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import agent_evidence as evidence


class AgentEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.inputs = self.base / "case-inputs"
        self.inputs.mkdir()
        for name in ("prompt.txt", "replay.md", "design-input.md"):
            (self.inputs / name).write_text("Synthetic test input, not a hardware design.\n", encoding="utf-8")
        self.output = self.base / "run"
        self.source = {"commit": "a" * 40, "dirty": False,
                       "files": [{"path": "SKILL.md", "sha256": "b" * 64}]}

    def prepare(self):
        with patch.object(evidence, "source_snapshot", return_value=self.source):
            return evidence.prepare("A", self.inputs, self.output)

    def complete_fixture(self):
        self.prepare()
        record = evidence.read_json(self.output / "run.json")
        record.update(status="passed", started_at=evidence.now(), finished_at=evidence.now())
        folder = self.output / "evidence"
        folder.mkdir()
        proof = folder / "synthetic-proof.txt"
        proof.write_text("SYNTHETIC: only tests file references; not genuine execution evidence.\n", encoding="utf-8")
        proof_ref = evidence.ref(proof, self.output)
        record["model"].update(execution_status="completed", provider="test-vendor", name="test-model",
                               version="test-version", host="test-host", host_version="test-host-version",
                               identity_evidence=proof_ref, execution_log=proof_ref)
        record["tools"].update(eda_version="test-only", cli_version="test-only", run_mode="test-only")
        record["commands"] = [{"argv": ["test-only", "command"], "exit_code": 0, "log": proof_ref}]
        record["observed_checks"] = [{"id": c["id"], "status": "passed", "evidence": [proof_ref],
                                      "detail": "Synthetic observation to exercise validator."}
                                     for c in record["expected_checks"]]
        native_dir = self.output / "outputs" / "synthetic.eprj3"
        native_dir.mkdir(parents=True)
        (native_dir / "test.txt").write_text("SYNTHETIC; not a native project", encoding="utf-8")
        record["native_evidence"].update(status="passed", project_path="outputs/synthetic.eprj3",
                                         project_file_hashes=[evidence.ref(native_dir / "test.txt", self.output)],
                                         screenshots=[proof_ref])
        for name in evidence.NATIVE_FILES:
            record["native_evidence"][name] = proof_ref
        record["artifacts"] = [proof_ref]
        evidence.write_json(self.output / "run.json", record)
        return record

    def check_record(self, record):
        evidence.write_json(self.output / "run.json", record)
        return evidence.check(self.output / "run.json")

    def test_prepare_keeps_inputs_and_does_not_claim_execution(self):
        before = {p.name: p.read_bytes() for p in self.inputs.iterdir()}
        self.assertEqual(self.prepare()["status"], "prepared")
        record = evidence.read_json(self.output / "run.json")
        self.assertEqual(record["status"], "not_run")
        self.assertEqual(record["model"]["execution_status"], "not_run")
        self.assertIsNone(record["started_at"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.inputs.iterdir()})
        for item in record["source"]["input_files"]:
            self.assertEqual(evidence.sha256(self.output / item["path"]), item["sha256"])
        report = evidence.check(self.output / "run.json")
        self.assertEqual(report["evidence_check"], "incomplete")
        self.assertEqual(report["recorded_case_status"], "not_run")

    def test_refuses_existing_output_and_nested_output(self):
        self.output.mkdir()
        marker = self.output / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.prepare()
        self.assertEqual(marker.read_text(), "keep")
        with self.assertRaises(ValueError):
            evidence.prepare("A", self.inputs, self.inputs / "run")

    def test_missing_case_input_fails_before_creation(self):
        (self.inputs / "design-input.md").unlink()
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(self.output.exists())

    def test_file_changes_during_capture_do_not_produce_run_record(self):
        original = evidence.shutil.copyfile

        def changing_copy(src, dest):
            result = original(src, dest)
            if src.name == "design-input.md":
                src.write_text("Changed concurrently", encoding="utf-8")
            return result

        with patch.object(evidence.shutil, "copyfile", side_effect=changing_copy):
            with self.assertRaises(ValueError):
                self.prepare()
        self.assertFalse((self.output / "run.json").exists())

    def test_complete_means_completeness_only_and_check_is_read_only(self):
        self.complete_fixture()
        before = {p.relative_to(self.output): p.read_bytes() for p in self.output.rglob("*") if p.is_file()}
        report = evidence.check(self.output / "run.json")
        self.assertEqual(report["evidence_check"], "complete", report["issues"])
        self.assertIn("Authenticity", report["scope"])
        self.assertEqual(before, {p.relative_to(self.output): p.read_bytes() for p in self.output.rglob("*") if p.is_file()})

    def test_incomplete_and_false_success_claims_are_rejected(self):
        original = self.complete_fixture()
        changes = [
            lambda r: r["model"].update(execution_status="not_run"),
            lambda r: r["model"].update(version=None),
            lambda r: r["native_evidence"].update(save_receipt=None),
            lambda r: r["native_evidence"].update(reopen_evidence=None),
            lambda r: r["source"].update(dirty=True),
            lambda r: r["observed_checks"][0].update(status="failed"),
            lambda r: r["observed_checks"].pop(),
            lambda r: r["expected_checks"].pop(),
            lambda r: r.update(status="blocked"),
            lambda r: r["commands"][0].update(exit_code=True),
            lambda r: r.update(finished_at="2000-01-01T00:00:00+00:00"),
        ]
        for change in changes:
            record = copy.deepcopy(original)
            change(record)
            with self.subTest(change=change):
                self.assertEqual(self.check_record(record)["evidence_check"], "incomplete")

    def test_tampered_input_and_unlisted_native_file_are_detected(self):
        self.complete_fixture()
        (self.output / "inputs/design-input.md").write_text("tampered", encoding="utf-8")
        (self.output / "outputs/synthetic.eprj3/extra.txt").write_text("extra", encoding="utf-8")
        issues = evidence.check(self.output / "run.json")["issues"]
        self.assertTrue(any("SHA-256 mismatch" in issue for issue in issues))
        self.assertTrue(any("must exactly cover the saved project" in issue for issue in issues))

    def test_absolute_and_parent_paths_are_rejected(self):
        original = self.complete_fixture()
        for path in ("../outside.txt", "C:/outside.txt", "/outside.txt", "inputs\\prompt.txt"):
            record = copy.deepcopy(original)
            record["model"]["execution_log"] = {"path": path, "sha256": "a" * 64}
            self.assertTrue(any("relative path" in issue for issue in self.check_record(record)["issues"]))

    def test_empty_project_marker_is_allowed_but_empty_execution_log_is_not(self):
        record = self.complete_fixture()
        marker = self.output / "outputs/synthetic.eprj3/empty-marker"
        marker.touch()
        record["native_evidence"]["project_file_hashes"].append(evidence.ref(marker, self.output))
        self.assertEqual(self.check_record(record)["evidence_check"], "complete")
        record["model"]["execution_log"] = evidence.ref(marker, self.output)
        self.assertEqual(self.check_record(record)["evidence_check"], "incomplete")

    def test_offline_summary_cannot_be_relabelled_as_model_evidence(self):
        self.output.mkdir()
        evidence.write_json(self.output / "run.json", {"schema_version": 1, "record_kind": "offline_tool_cases", "status": "passed"})
        with self.assertRaises(ValueError):
            evidence.check(self.output / "run.json")

    def test_cli_json_ok_does_not_hide_connection_or_session_failures(self):
        good = {"connected": True, "versionMatch": True, "resultChannel": True}
        cases = [(good, [{"sessionId": "test"}], "ready_for_selection"),
                 ({"connected": True, "versionMatch": True}, [{"sessionId": "test"}], "ready_for_selection"),
                 ({**good, "resultChannel": None}, [{"sessionId": "test"}], "ready_for_selection"),
                 ({**good, "connected": False}, [{"sessionId": "test"}], "blocked"),
                 ({**good, "versionMatch": False}, [{"sessionId": "test"}], "blocked"),
                 ({**good, "resultChannel": False}, [{"sessionId": "test"}], "blocked"),
                 (good, [], "blocked")]
        for index, (doctor, sessions, status) in enumerate(cases):
            def mocked(argv, **kwargs):
                value = doctor if argv[-1] == "doctor" else sessions
                return subprocess.CompletedProcess(argv, 0, json.dumps({"ok": True, "value": value}), "")
            with patch.object(evidence.subprocess, "run", side_effect=mocked) as call:
                result = evidence.probe(self.base / f"probe-{index}", "fake-cli")
            self.assertEqual(result["status"], status)
            self.assertEqual(result["native_eda_execution"], "not_run")
            self.assertEqual([c.args[0][1:] for c in call.call_args_list], [["doctor"], ["session", "list"]])

    def test_cli_missing_timeout_or_malformed_output_is_blocked(self):
        with patch.object(evidence.shutil, "which", return_value=None):
            self.assertEqual(evidence.probe(self.base / "missing")["status"], "blocked")
        with patch.object(evidence.subprocess, "run", side_effect=subprocess.TimeoutExpired("fake", 15)):
            self.assertEqual(evidence.probe(self.base / "timeout", "fake")["status"], "blocked")
        with patch.object(evidence.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")):
            self.assertEqual(evidence.probe(self.base / "empty", "fake")["status"], "blocked")

    def test_probe_timeout_preserves_partial_output(self):
        failure = subprocess.TimeoutExpired("fake", 15, output=b"partial", stderr=b"warning")
        with patch.object(evidence.subprocess, "run", side_effect=failure):
            result = evidence.probe(self.base / "partial", "fake")
        self.assertEqual(len(result["commands"]), 2)
        self.assertIsNone(result["commands"][0]["exit_code"])
        self.assertEqual((self.base / "partial/doctor.stdout.txt").read_text(), "partial")


if __name__ == "__main__":
    unittest.main()
