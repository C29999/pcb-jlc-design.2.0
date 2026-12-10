"""Offline net inventory, trace width calculation, and CLI checks."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from plan_trace_widths import plan


class TraceWidthTests(unittest.TestCase):
    power = dict(kind="power", layerId=1, layerType="external", copperUm=35, currentA=1,
                 temperatureRiseC=10, ambientC=25, lengthMm=50, maxDropV=0.05)

    def row(self, rule, minimum=4):
        result = plan({"nets": ["N$1"], "minWidthMil": minimum, "constraints": {"N$1": rule}})
        return result["nets"][0]

    def test_signal_and_confirmed_width(self):
        self.assertEqual(self.row({"kind": "signal"})["widthMil"], 6)
        self.assertEqual(self.row({"kind": "signal"}, 7.2)["widthMil"], 7.2)
        override = {"kind": "signal", "widthMil": 5.2, "source": "project rule"}
        self.assertEqual(self.row(override)["widthMil"], 5.2)
        self.assertIsNone(self.row(override, 6)["widthMil"])
        self.assertIsNone(self.row({"kind": "signal", "widthmil": 9})["widthMil"])

    def test_power_thermal_and_dc_limits(self):
        dc_limited = self.row(self.power)
        self.assertAlmostEqual(dc_limited["voltageDropMil"], 20.5358, places=3)
        self.assertEqual(dc_limited["widthMil"], 21)
        thermal = self.row(dict(self.power, maxDropV=0.25))
        self.assertAlmostEqual(thermal["thermalMil"], 11.8262, places=3)
        self.assertEqual(thermal["widthMil"], 12)
        self.assertEqual(self.row(self.power, 25.2)["widthMil"], 26)

    def test_internal_return(self):
        row = self.row(dict(self.power, kind="return", layerType="internal", layerId=15))
        self.assertEqual((row["widthMil"], row["layerId"]), (31, 15))
        self.assertIsNone(self.row(dict(self.power, layerType="internal"))["widthMil"])

    def test_missing_power_conditions(self):
        for key in ("currentA", "copperUm", "temperatureRiseC", "ambientC", "lengthMm",
                    "maxDropV", "layerType", "layerId"):
            with self.subTest(key=key):
                rule = self.power.copy()
                del rule[key]
                self.assertIsNone(self.row(rule)["widthMil"])
        self.assertIsNone(self.row(dict(self.power, maxDropV=0))["widthMil"])
        self.assertIsNone(self.row(dict(self.power, currentA=float("nan")))["widthMil"])

    def test_impedance_geometry_is_exact(self):
        rule = {"kind": "impedance", "widthMil": 4.75, "layerId": 2, "source": "stackup R7 L2"}
        self.assertEqual(self.row(rule)["widthMil"], 4.75)
        for overrides in ({"widthMil": 3.9}, {"source": ""}, {"layerId": None}, {"layerId": 3}):
            self.assertIsNone(self.row(dict(rule, **overrides))["widthMil"])

    def test_inventory_is_explicit(self):
        config = {"nets": ["CLK", "GND"], "minWidthMil": 4, "constraints": {"CLK": {"kind": "signal"}}}
        result = plan(config)
        self.assertFalse(result["ok"])
        self.assertEqual([r["widthMil"] for r in result["nets"]], [6, None])
        with self.assertRaises(ValueError):
            plan(dict(config, nets=["CLK", "CLK"]))
        with self.assertRaises(ValueError):
            plan(dict(config, nets=["GND"]))

    def test_native_snapshot_union_and_consistency(self):
        header = {"type": "NET", "id": json.dumps(["NET", "unpopulated"])}
        source = json.dumps(header) + "||{}|"
        snap = {"ok": True, "source": source,
                "netlist": {"components": {"U1": {"pinInfoMap": {"1": "logic", "2": None}}}},
                "components": [{"pads": [{"net": "pad"}, {"net": ""}]}]}
        config = {"minWidthMil": 4}
        result = plan(config, {"ok": True, "value": snap})
        self.assertEqual([r["net"] for r in result["nets"]], ["logic", "pad", "unpopulated"])
        self.assertEqual(result["sourceSha256"], hashlib.sha256(source.encode()).hexdigest())
        for changed in ({"ok": False, "value": snap}, dict(snap, ok=False), dict(snap, source="bad")):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                plan(config, changed)
        with self.assertRaises(ValueError):
            plan(dict(config, nets=["logic", "pad"]), snap)

    def test_cli_pending_and_input_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "constraints.json"
            path.write_text('{"minWidthMil":4,"nets":["CLK"]}', encoding="utf-8")
            before = path.read_bytes()
            dest = path.with_name("plan.json")
            cli = [sys.executable, str(SCRIPTS / "plan_trace_widths.py"), str(path), "--out"]
            pending = subprocess.run([*cli, str(dest)], capture_output=True)
            self.assertEqual(pending.returncode, 1, pending.stderr)
            self.assertIsNone(json.loads(dest.read_bytes())["nets"][0]["widthMil"])
            self.assertEqual(subprocess.run([*cli, str(path)], capture_output=True).returncode, 2)
            self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
