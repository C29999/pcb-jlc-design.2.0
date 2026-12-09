"""Offline SDK mocks; these tests do not query EDA or validate a circuit."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "assets/preferred-parts.json"
EVIDENCE = ROOT / "assets/library-evidence/passives-20261208.json"


@unittest.skipUnless(shutil.which("node"), "Node executes the JavaScript template")
class PreferredPartsTests(unittest.TestCase):
    def setUp(self):
        self.parts = json.loads(CATALOG.read_text(encoding="utf-8"))["parts"]
        self.responses = {entry["id"]: entry["result"] for entry in
                          json.loads(EVIDENCE.read_text(encoding="utf-8"))["value"]}

    def run_lookup(self, parts, responses=None, errors=None):
        harness = """
const fs=require('fs'), input=JSON.parse(fs.readFileSync(0,'utf8')), calls=[];
const eda={lib_Device:{getByLcscIds:async id=>{
 calls.push(id); if(input.errors[id])throw new Error(input.errors[id]);
 return input.responses[id];
}}};
const F=Object.getPrototypeOf(async function(){}).constructor;
(async()=>{const result=await new F('eda','__CLI__',input.source)(eda,{args:{parts:input.parts}});
 console.log(JSON.stringify({result,calls}));})().catch(e=>{console.error(e);process.exitCode=1});
"""
        payload = {"parts": parts, "responses": self.responses if responses is None else responses,
                   "errors": errors or {}, "source":
                   (ROOT / "assets/cli/resolve-preferred-parts.js").read_text(encoding="utf-8")}
        proc = subprocess.run([shutil.which("node"), "-e", harness], input=json.dumps(payload),
                              text=True, capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_historical_records_match_and_have_traceable_evidence(self):
        digest = hashlib.sha256(EVIDENCE.read_bytes()).hexdigest()
        for part in self.parts:
            self.assertEqual(part["evidence"]["sha256"], digest)
            self.assertEqual(ROOT / part["evidence"]["path"], EVIDENCE)
            self.assertEqual(part["pin_to_pad_status"], "not_verified")
        output = self.run_lookup(self.parts)
        self.assertTrue(output["result"]["ok"])
        self.assertEqual(set(output["calls"]), set(self.responses))

    def test_repeated_components_need_one_lookup_per_part_number(self):
        output = self.run_lookup([self.parts[0]] * 8 + [self.parts[2]] * 4)
        self.assertTrue(output["result"]["ok"])
        self.assertEqual(output["result"]["requestedCount"], 12)
        self.assertEqual(output["calls"], [self.parts[0]["lcsc"], self.parts[2]["lcsc"]])

    def test_changed_identity_or_ratings_are_rejected(self):
        paths = [("uuid",), ("symbol", "libraryUuid"), ("footprint", "uuid"),
                 ("symbolUuid",), ("footprintUuid",), ("otherProperty", "Supplier Part"),
                 ("otherProperty", "Manufacturer Part"), ("otherProperty", "Supplier Footprint"),
                 ("otherProperty", "Value"), ("otherProperty", "Power(Watts)")]
        for path in paths:
            with self.subTest(path=path):
                responses = copy.deepcopy(self.responses)
                target = responses[self.parts[0]["lcsc"]]
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = "unexpected"
                result = self.run_lookup([self.parts[0]], responses)["result"]
                self.assertFalse(result["ok"])
                self.assertEqual(result["results"][0]["status"], "catalog_mismatch")

    def test_missing_or_ambiguous_responses_are_not_accepted(self):
        code = self.parts[0]["lcsc"]
        for response in [None, [], [self.responses[code]], {}]:
            with self.subTest(response=response):
                result = self.run_lookup([self.parts[0]], {code: response})["result"]
                self.assertFalse(result["ok"])
                self.assertEqual(result["results"][0]["status"], "missing_or_unsupported_response")

    def test_rate_limit_is_recorded_without_retry_or_lost_siblings(self):
        code = self.parts[0]["lcsc"]
        output = self.run_lookup(self.parts, errors={code: "429 Too Many Requests"})
        self.assertFalse(output["result"]["ok"])
        self.assertEqual(output["calls"].count(code), 1)
        self.assertEqual(output["result"]["results"][0]["error"], "429 Too Many Requests")
        self.assertTrue(all(r["ok"] for r in output["result"]["results"][1:]))

    def test_conflicting_or_incomplete_inputs_make_no_calls(self):
        conflict = copy.deepcopy(self.parts[0])
        conflict["footprint_uuid"] = "another"
        missing = copy.deepcopy(self.parts[0])
        del missing["mpn"]
        for parts in [[], None, [missing], [self.parts[0], conflict]]:
            with self.subTest(parts=parts):
                output = self.run_lookup(parts)
                self.assertFalse(output["result"]["ok"])
                self.assertEqual(output["result"]["stage"], "input")
                self.assertEqual(output["calls"], [])


if __name__ == "__main__":
    unittest.main()
