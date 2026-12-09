"""Regression checks for logical netlist comparison. Uses only the standard library."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare_netlists import compare, normalize


def sample():
    return {"components": {
        "U1": {"device": "same-library-device", "pins": {
            "1": {"net": "SDA", "name": "IO1"},
            "2": {"net": "SCL", "name": "IO2"},
            "3": {"net": None},
            "4": {"net": "NC"},
        }},
        "U2": {"device": "same-library-device", "pins": {"1": "SDA", "2": "SCL"}},
    }}


class CompareTests(unittest.TestCase):
    def test_stable_id_rename_preserves_pin_and_network_correspondence(self):
        before = [{"ref": "J7", "UniqueId": "connector-a", "pins": {"1": "DATA", "2": "GND"}}]
        after = copy.deepcopy(before)
        after[0]["ref"] = "J9"
        report = compare(normalize(before, "stable-id"), normalize(after, "stable-id"))
        self.assertEqual(report["renamed"], [{"stable_id": "connector-a", "before_ref": "J7", "after_ref": "J9"}])
        self.assertEqual(report["added"], [])
        self.assertEqual(report["removed"], [])
        self.assertEqual(report["pin_changes"], [])
        self.assertEqual(report["net_changes"], [])
        self.assertTrue(report["changed"])
        self.assertEqual(report["reference_map"]["after"]["connector-a"], "J9")

    def test_stable_id_rename_does_not_hide_pin_swap(self):
        before = [{"ref": "J7", "props": {"Unique ID": "connector-a"}, "pins": {"1": "DATA", "2": "GND"}}]
        after = copy.deepcopy(before)
        after[0]["ref"] = "J9"
        after[0]["pins"] = {"1": "GND", "2": "DATA"}
        report = compare(normalize(before, "stable-id"), normalize(after, "stable-id"))
        self.assertEqual(len(report["pin_changes"]), 2)
        self.assertEqual(len(report["net_changes"]), 2)
        self.assertEqual(report["added"], [])

    def test_reused_reference_does_not_merge_different_stable_ids(self):
        before = [{"ref": "U3", "uniqueId": "old-instance", "pins": {"1": "GND"}}]
        after = [{"ref": "U3", "uniqueId": "new-instance", "pins": {"1": "GND"}}]
        report = compare(normalize(before, "stable-id"), normalize(after, "stable-id"))
        self.assertEqual(report["added"], ["new-instance"])
        self.assertEqual(report["removed"], ["old-instance"])
        self.assertEqual(report["renamed"], [])

    def test_stable_mode_rejects_missing_duplicate_or_conflicting_ids(self):
        invalid = [
            [{"ref": "J7", "pins": {}}],
            {"components": {"apparently-stable-key": {"ref": "J7", "pins": {}}}},
            [{"ref": "J7", "uniqueId": "a", "Unique ID": "b", "pins": {}}],
            [{"ref": "J7", "uniqueId": "a", "pins": {}}, {"ref": "J9", "uniqueId": "a", "pins": {}}],
            [{"ref": "J7", "uniqueId": "a", "pins": {}}, {"ref": "J7", "uniqueId": "b", "pins": {}}],
        ]
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(ValueError):
                normalize(data, "stable-id")

    def test_extra_unconnected_pad_is_reported_without_inventing_a_shared_net(self):
        before = [{"ref": "M2", "uniqueId": "module-b", "pins": {"1": "GND"}}]
        after = copy.deepcopy(before)
        after[0]["pins"]["0"] = ""
        report = compare(normalize(before, "stable-id"), normalize(after, "stable-id"))
        self.assertEqual(report["pin_changes"], [{"ref": "module-b", "pin": "0", "kind": "added", "before": None, "after": {"net": ""}}])
        self.assertEqual(report["net_changes"], [])

    def test_cannot_mix_matching_modes(self):
        data = [{"ref": "J7", "uniqueId": "a", "pins": {}}]
        with self.assertRaises(ValueError):
            compare(normalize(data), normalize(data, "stable-id"))

    def test_same_device_model_does_not_merge_components(self):
        data = normalize(sample())
        self.assertEqual(set(data), {"U1", "U2"})
        self.assertFalse(compare(data, data)["changed"])

    def test_list_reorder_keeps_stable_identity(self):
        data = [{"ref": ref, **value} for ref, value in sample()["components"].items()]
        self.assertFalse(compare(normalize(data), normalize(list(reversed(data))))["changed"])

    def test_equal_endpoint_count_does_not_hide_swapped_pins(self):
        before = sample()
        after = copy.deepcopy(before)
        after["components"]["U1"]["pins"]["1"]["net"] = "SCL"
        after["components"]["U1"]["pins"]["2"]["net"] = "SDA"
        report = compare(normalize(before), normalize(after))
        self.assertEqual(len(report["pin_changes"]), 2)
        self.assertEqual({item["net"] for item in report["net_changes"]}, {"SDA", "SCL"})

    def test_removing_unconnected_pin_is_reported(self):
        before = sample()
        after = copy.deepcopy(before)
        del after["components"]["U1"]["pins"]["3"]
        report = compare(normalize(before), normalize(after))
        self.assertTrue(report["changed"])
        self.assertEqual(report["pin_changes"][0]["kind"], "removed")
        self.assertEqual(report["pin_changes"][0]["before"], {"net": None})
        self.assertIsNone(report["pin_changes"][0]["after"])

    def test_pin_name_and_empty_net_changes_are_reported(self):
        before = sample()
        after = copy.deepcopy(before)
        after["components"]["U1"]["pins"]["1"]["name"] = "ALT"
        after["components"]["U1"]["pins"]["3"]["net"] = ""
        report = compare(normalize(before), normalize(after))
        self.assertEqual(len(report["pin_changes"]), 2)
        self.assertEqual(report["net_changes"], [])

    def test_nested_properties_do_not_hide_top_level_assembly(self):
        before = sample()
        before["components"]["U1"]["props"] = {"Footprint": "QFN"}
        before["components"]["U1"]["dnp"] = False
        after = copy.deepcopy(before)
        after["components"]["U1"]["dnp"] = True
        report = compare(normalize(before), normalize(after))
        self.assertEqual(report["identity_changes"][0]["ref"], "U1")

    def test_nc_is_not_grouped_as_a_common_net(self):
        before = sample()
        after = copy.deepcopy(before)
        after["components"]["U1"]["pins"]["3"]["net"] = "NC"
        report = compare(normalize(before), normalize(after))
        self.assertTrue(report["pin_changes"])
        self.assertEqual(report["net_changes"], [])

    def test_invalid_or_ambiguous_data_does_not_pass(self):
        bad_inputs = [
            {"components": []},
            {"components": ["invalid"]},
            {"components": [{"pins": {"1": "GND"}}]},
            {"components": {"U1": {"connections": {"1": "GND"}}}},
            {"components": {"U1": {"pins": {"1": {"label": "GND"}}}}},
            [{"ref": "U1", "pins": [{"net": "GND"}]}],
            [{"ref": "U1", "pins": [{"number": 1, "net": "A"}, {"number": 1, "net": "B"}]}],
            [{"ref": "U1", "pins": {}}, {"ref": "U1", "pins": {}}],
            {"components": {"U1": {"pins": {"1": {"net": "A", "network": "B"}}}}},
            {"components": {"U1": {"pins": {"1": {"number": 2, "net": "GND"}}}}},
        ]
        for data in bad_inputs:
            with self.subTest(data=data), self.assertRaises(ValueError):
                normalize(data)

    def test_explicit_empty_pin_map_reports_coverage_warning(self):
        data = normalize({"components": {"H1": {"pins": {}}}})
        self.assertTrue(compare(data, data)["warnings"])

    def test_cli_exit_codes_report_and_input_preservation(self):
        script = Path(__file__).with_name("compare_netlists.py")
        with tempfile.TemporaryDirectory(prefix="pcb-netlist-test-") as directory:
            root = Path(directory)
            before, after, report = (root / name for name in ("before.json", "after.json", "audit.json"))
            payload = json.dumps(sample()).encode("utf-8")
            before.write_bytes(payload)
            after.write_bytes(payload)

            def run(output):
                return subprocess.run(
                    [sys.executable, "-X", "utf8", str(script), str(before), str(after), "--out", str(output)],
                    capture_output=True, encoding="utf-8", check=False,
                )

            self.assertEqual(run(report).returncode, 0)
            self.assertFalse(json.loads(report.read_text(encoding="utf-8"))["changed"])
            changed = sample()
            changed["components"]["U1"]["pins"]["1"]["net"] = "OTHER"
            after.write_text(json.dumps(changed), encoding="utf-8")
            self.assertEqual(run(report).returncode, 1)
            self.assertTrue(json.loads(report.read_text(encoding="utf-8"))["changed"])
            self.assertEqual(run(before).returncode, 2)
            self.assertEqual(before.read_bytes(), payload)
            after.write_text('{"unexpected": true}', encoding="utf-8")
            self.assertEqual(run(report).returncode, 2)

    def test_cli_stable_id_mode_and_input_preservation(self):
        script = Path(__file__).with_name("compare_netlists.py")
        with tempfile.TemporaryDirectory(prefix="pcb-stable-id-test-") as directory:
            root = Path(directory)
            before, after, output = (root / name for name in ("before.json", "after.json", "audit.json"))
            a = [{"ref": "J7", "uniqueId": "a", "pins": {"1": "DATA"}}]
            b = copy.deepcopy(a)
            b[0]["ref"] = "J9"
            before.write_text(json.dumps(a), encoding="utf-8")
            after.write_text(json.dumps(b), encoding="utf-8")
            original = (before.read_bytes(), after.read_bytes())
            result = subprocess.run([sys.executable, "-X", "utf8", str(script), str(before), str(after),
                                     "--match-by", "stable-id", "--out", str(output)],
                                    capture_output=True, encoding="utf-8", check=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["match_by"], "stable-id")
            self.assertEqual(report["renamed"][0]["after_ref"], "J9")
            self.assertEqual((before.read_bytes(), after.read_bytes()), original)


if __name__ == "__main__":
    unittest.main()
