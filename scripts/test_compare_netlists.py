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


if __name__ == "__main__":
    unittest.main()
