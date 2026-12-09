"""Synthetic runner tests, not evidence of real EDA/model or hardware acceptance."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lceda_cli as cli


class CliRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.code = self.root / "operation.js"
        self.code.write_text("return {ok:true, value:__CLI__.args.value};", encoding="utf-8")
        self.session = {"sessionId": "chosen", "status": "alive", "origin": "cli"}

    def args(self, *extra):
        return cli.parser().parse_args(["invoke", "--out", str(self.root / "log"),
                                       "--session", "chosen", "--expect-project", "project-1",
                                       "--code-file", str(self.code), *extra])

    def execute(self, args, results):
        responses = iter(results)

        def run(argv, **kwargs):
            item = next(responses)
            if isinstance(item, Exception):
                raise item
            exit_code, envelope = item
            raw = envelope if isinstance(envelope, bytes) else json.dumps(envelope).encode()
            return subprocess.CompletedProcess(argv, exit_code, raw, b"")

        with patch.object(cli, "executable_path", return_value="fake-cli"), patch.object(cli.subprocess, "run", side_effect=run) as calls:
            result = cli.execute(args)
        return result, calls.call_args_list

    def sessions(self, value=None):
        return (0, {"ok": True, "value": [self.session] if value is None else value})

    def test_selected_session_only_and_exact_frozen_code_and_arguments(self):
        arguments = {"value": "中文 `x` $(whoami) ' \" \\ " * 5000, "__proto__": {"preserve": True}}
        args_file = self.root / "params.json"
        args_file.write_text(json.dumps(arguments), encoding="utf-8")
        result, calls = self.execute(self.args("--args-file", str(args_file), "--require-ok"),
                                     [self.sessions(), (0, {"ok": True, "value": {"ok": True}})])
        self.assertEqual(result["status"], "asserted_ok")
        command = calls[1].args[0]
        self.assertIn("--code-file", command)
        self.assertNotIn("--code", command)
        self.assertNotIn("--args", command)
        self.assertIn("chosen", command)
        self.assertIn("eda", command)
        self.assertEqual((self.root / "log/input.js").read_text(), self.code.read_text())
        self.assertEqual(json.loads((self.root / "log/args.json").read_text()), arguments)
        self.assertLess(len(" ".join(command)), 1000)
        receipt = json.loads(Path(result["receipt"]).read_text())
        self.assertEqual(len(receipt["steps"]), 2)
        for item in receipt["inputs"]:
            self.assertEqual(cli.file_ref(self.root / "log" / item["path"], self.root / "log"), item)

    def test_stale_duplicate_dead_sessions_block_before_invocation(self):
        for index, sessions in enumerate(([], [self.session, self.session], [{**self.session, "status": "closed"}], ["malformed"])):
            args = self.args()
            args.out = self.root / str(index)
            result, calls = self.execute(args, [self.sessions(sessions)])
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(len(calls), 1)

    def test_project_change_refuses_user_window(self):
        args = self.args()
        args.expect_project = None
        args.allow_project_change = True
        result, calls = self.execute(args, [self.sessions([{**self.session, "origin": "user"}])])
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(len(calls), 1)

    def test_false_business_results_are_failures_even_with_exit_zero(self):
        for index, value in enumerate((False, {"ok": False}, {"ok": False, "saved": True})):
            args = self.args()
            args.out = self.root / str(index)
            result, _ = self.execute(args, [self.sessions(), (0, {"ok": True, "value": value})])
            self.assertEqual(result["status"], "operation_failed")

    def test_success_envelope_is_not_automatically_business_acceptance(self):
        result, _ = self.execute(self.args(), [self.sessions(), (0, {"ok": True, "value": {"saved": False}})])
        self.assertEqual(result["status"], "executed_unverified")
        args = self.args("--require-ok")
        args.out = self.root / "strict"
        result, _ = self.execute(args, [self.sessions(), (0, {"ok": True, "value": {"saved": False}})])
        self.assertEqual(result["status"], "operation_failed")

    def test_cli_timeout_is_unknown_and_not_retried(self):
        result, calls = self.execute(self.args(), [self.sessions(),
            (1, {"ok": False, "error": {"code": "REQUEST_TIMEOUT", "cause": {"executionState": "running"}}})])
        self.assertEqual(result["status"], "execution_unknown")
        self.assertEqual(len(calls), 2)

    def test_host_timeout_preserves_partial_output_and_intent(self):
        failure = subprocess.TimeoutExpired("fake-cli", 70, output=b"partial stdout", stderr=b"partial stderr")
        result, calls = self.execute(self.args(), [self.sessions(), failure])
        self.assertEqual(result["status"], "execution_unknown")
        self.assertEqual(len(calls), 2)
        self.assertEqual((self.root / "log/02-invoke.stdout.txt").read_bytes(), b"partial stdout")
        self.assertEqual((self.root / "log/02-invoke.stderr.txt").read_bytes(), b"partial stderr")
        record = json.loads(Path(result["receipt"]).read_text())
        self.assertIsNone(record["steps"][1]["exit_code"])
        self.assertIsNotNone(record["finished_at"])

    def test_protocol_error_and_nonzero_exit_cannot_be_success(self):
        for index, response in enumerate(((0, b""), (0, b"log\n{}"), (0, []),
                                          (4, {"ok": True, "value": {"ok": True}}),
                                          (0, {"ok": False, "error": {"code": "API_FAILURE"}}))):
            args = self.args()
            args.out = self.root / str(index)
            result, _ = self.execute(args, [self.sessions(), response])
            self.assertIn(result["status"], {"failed", "protocol_error"})

    def test_existing_output_is_never_overwritten(self):
        folder = self.root / "log"
        folder.mkdir()
        marker = folder / "receipt.json"
        marker.write_text("keep")
        with self.assertRaises(FileExistsError):
            self.execute(self.args(), [])
        self.assertEqual(marker.read_text(), "keep")

    def test_bad_arguments_fail_before_contacting_eda(self):
        file = self.root / "args.json"
        file.write_text("[]")
        with self.assertRaises(ValueError):
            self.execute(self.args("--args-file", str(file)), [])
        self.assertFalse((self.root / "log").exists())

    def test_format_validation_checks_inner_result_and_preserves_source(self):
        source = self.root / "test.esch2"
        source.write_text("malformed source")
        args = cli.parser().parse_args(["validate", "--file", str(source), "--out", str(self.root / "log")])
        result, calls = self.execute(args, [(0, {"ok": True, "value": {"ok": False, "errorCount": 1}})])
        self.assertEqual(result["status"], "operation_failed")
        self.assertNotIn(str(source), calls[0].args[0])
        self.assertEqual((self.root / "log/source.esch2").read_bytes(), source.read_bytes())
        self.assertNotIn("--lenient", calls[0].args[0])
        self.assertNotIn("--no-schema", calls[0].args[0])

    def test_doctor_requires_actual_connection_fields(self):
        args = cli.parser().parse_args(["doctor", "--out", str(self.root / "log")])
        result, _ = self.execute(args, [(0, {"ok": True, "value": {"connected": False, "versionMatch": True, "resultChannel": True}})])
        self.assertEqual(result["status"], "blocked")

    def test_optional_session_status_and_null_error_are_compatible(self):
        result, calls = self.execute(self.args("--require-ok"),
            [self.sessions([{"sessionId": "chosen", "origin": "cli"}]),
             (0, {"ok": True, "error": None, "value": {"ok": True}})])
        self.assertEqual(result["status"], "asserted_ok")
        self.assertEqual(len(calls), 2)

    def test_result_channel_null_or_absent_does_not_mean_disconnected(self):
        for index, extra in enumerate(({}, {"resultChannel": None}, {"resultChannel": False})):
            args = cli.parser().parse_args(["doctor", "--out", str(self.root / str(index))])
            result, _ = self.execute(args, [(0, {"ok": True, "value": {"connected": True, "versionMatch": True, **extra}})])
            self.assertEqual(result["status"], "blocked" if extra.get("resultChannel") is False else "returned")

    def test_bare_api_and_non_json_numbers_rejected_before_contact(self):
        args = cli.parser().parse_args(["api", "--out", str(self.root / "api")])
        with self.assertRaises(ValueError):
            self.execute(args, [])
        file = self.root / "non-json.json"
        file.write_text('{"value": NaN}')
        with self.assertRaises(ValueError):
            self.execute(self.args("--args-file", str(file)), [])

    def test_detector_keeps_top_level_installations_and_does_not_run_eda_commands(self):
        args = cli.parser().parse_args(["detect", "--out", str(self.root / "log")])
        payload = {"ok": True, "installations": [{"distribution": "lceda-pro", "executable": "D:/custom/eda.exe"}]}
        with patch.object(cli, "detector_command", return_value=("shell", ["detector"])):
            result, calls = self.execute(args, [(0, payload)])
        self.assertEqual(result["status"], "returned")
        self.assertEqual(json.loads(Path(result["result"]).read_text()), payload)
        self.assertEqual(calls[0].args[0], ["shell", "detector"])

    @unittest.skipUnless(shutil.which("node"), "Node executes generated guards")
    def test_source_guard_works_without_active_page_and_blocks_wrong_or_duplicate_targets(self):
        target = {"projectId": "p", "schematicName": "sch", "pageName": "P1"}
        good = {"parentProjectUuid": "p", "name": "sch", "page": [{"name": "P1"}]}
        source = cli.invocation_source("eda.mutated++; return __CLI__.target;", {}, source_target=target)
        harness = """
const fs=require('fs'), i=JSON.parse(fs.readFileSync(0,'utf8'));
const eda={mutated:0,dmt_Project:{waitForReady:async id=>i.ready && id==='p'},
 dmt_Schematic:{getAllSchematicsInfo:async()=>i.schematics}};
const F=Object.getPrototypeOf(async function(){}).constructor;
(async()=>{let value,error;try{value=await new F('eda',i.source)(eda)}catch(e){error=e.message}
console.log(JSON.stringify({mutated:eda.mutated,value,error}))})();
"""
        for ready, schematics, count in ((True, [good], 1), (False, [good], 0),
                (True, [], 0), (True, [good, good], 0),
                (True, [{**good, "page": [{"name": "wrong"}]}], 0)):
            proc = subprocess.run([shutil.which("node"), "-e", harness],
                input=json.dumps({"source": source, "ready": ready, "schematics": schematics}),
                capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            output = json.loads(proc.stdout)
            self.assertEqual(output["mutated"], count)
            if count:
                self.assertEqual(output["value"], target)
            else:
                self.assertTrue(output["error"].startswith("PCB_CLI_"))

    def test_source_target_is_frozen_and_validated(self):
        file = self.root / "target.json"
        identity = {"projectId": "p", "schematicName": "s", "pageName": "P1"}
        file.write_text(json.dumps(identity))
        args = self.args()
        args.expect_project = None
        args.source_target = file
        result, _ = self.execute(args, [self.sessions(), (0, {"ok": True, "value": {"ok": True}})])
        self.assertEqual(json.loads((self.root / "log/source-target.json").read_text()), identity)
        file.write_text('{"projectId":"p"}')
        args.out = self.root / "bad"
        with self.assertRaises(ValueError):
            self.execute(args, [])
        self.assertFalse(args.out.exists())

    def test_open_cannot_claim_success_without_session_identity(self):
        args = cli.parser().parse_args(["open", "--out", str(self.root / "log")])
        result, calls = self.execute(args, [(0, {"ok": True, "value": {}})])
        self.assertEqual(result["status"], "protocol_error")
        self.assertIn("--headless", calls[0].args[0])

    @unittest.skipUnless(shutil.which("node"), "Node only needed to execute generated JS guards in this test")
    def test_javascript_guard_rejects_wrong_project_and_document_before_mutation(self):
        # Execute the generated wrapper, not text-match its implementation.
        for doc, expected_calls in ((None, 0), ({"parentProjectUuid": "other", "uuid": "doc"}, 0),
                                    ({"parentProjectUuid": "p", "uuid": "other"}, 0),
                                    ({"parentProjectUuid": "p", "uuid": "doc"}, 1)):
            source = cli.invocation_source("eda.mutated++; return {ok:true, args:__CLI__.args};",
                                           {"value": "引脚 ` $()", "__proto__": {"x": 1}}, "p", "doc")
            harness = """
const fs = require('fs'); const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const eda = {mutated:0,dmt_SelectControl:{getCurrentDocumentInfo:async()=>input.doc}};
const AsyncFunction = Object.getPrototypeOf(async function(){}).constructor;
(async()=>{let result=null,error=null; try { result=await new AsyncFunction('eda', input.source)(eda); }
catch(e){error=e.message;} console.log(JSON.stringify({mutated:eda.mutated,result,error}));})();
"""
            proc = subprocess.run([shutil.which("node"), "-e", harness],
                                  input=json.dumps({"doc": doc, "source": source}),
                                  capture_output=True, text=True, encoding="utf-8", timeout=10)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            output = json.loads(proc.stdout)
            self.assertEqual(output["mutated"], expected_calls)
            if expected_calls:
                self.assertEqual(output["result"]["args"]["__proto__"], {"x": 1})
            else:
                self.assertTrue(output["error"].startswith("PCB_CLI_"))


if __name__ == "__main__":
    unittest.main()
