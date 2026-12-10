"""Verify the native manual-routing rule template against a stateful DRC mock."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path


TEMPLATE = Path(__file__).resolve().parents[1] / "assets/cli/apply-width-rules.js"
HARNESS = r"""
const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const copy = structuredClone;
const doc = {documentType:3, parentProjectUuid:'project', uuid:'board'};
const config = {Physics:{Track:{copperThickness1oz:{
  editName:'copperThickness1oz', unit:'mm', isSetDefault:true,
  form:{status:1, data:{'1':{minValue:0.127, defaultValue:0.254, maxValue:2.54}}}
}}}, Spacing:{'Safe Spacing':{'saved-rule':{unit:'mm'}}}};
let bindings = ['SDA','VCC','UNUSED'].map(name =>
  ({type:'net', name, Track:'default', 'Via Size':'through'}));
if (input.group) {
  bindings = [{type:'netClass', name:'BUS', Track:'default', 'Via Size':'through',
    sub:bindings.slice(0,2)}, bindings[2]];
}
let activeConfig = copy(config);
if (input.dedicated) {
  activeConfig.Physics.Track.analog = {
    editName:'analog', unit:'mil', isSetDefault:false,
    form:{status:1, data:{'1':{minValue:4, defaultValue:8, maxValue:40}}}
  };
  bindings[0].Track = 'analog';
}
const originalBindings = copy(bindings);
const writes = [];
const eda = {
  dmt_SelectControl:{getCurrentDocumentInfo:async()=>copy(doc)},
  sys_FileManager:{getDocumentSource:async()=>'same-layout'},
  pcb_Layer:{getAllLayers:async()=>[1,2].map(id=>({id,type:'SIGNAL',layerStatus:1,locked:false}))},
  pcb_Net:{getAllNetsName:async()=>['SDA','VCC','UNUSED']},
  pcb_Drc:{
    getCurrentRuleConfiguration:async()=>({name:'board-config',config:copy(activeConfig)}),
    getNetRules:async()=>copy(bindings),
    overwriteCurrentRuleConfiguration:async next=>{
      writes.push('definitions');
      if (input.ignore !== 'definitions') activeConfig=copy(next);
      return true;
    },
    overwriteNetRules:async next=>{
      writes.push('bindings');
      if (input.ignore !== 'bindings') bindings=copy(next);
      return true;
    }
  }
};
const args={apply:true,baseline:{document:doc,source:'same-layout'},plan:{
  nets:[{net:'SDA',kind:'signal',widthMil:6,method:'ordinary signal / fab minimum'},
        {net:'VCC',kind:'power',layerId:1,widthMil:21},
        {net:'UNUSED',widthMil:null}]},scopeNets:['SDA','VCC']};
Object.assign(args, input.args);
if (input.uniform) args.plan.nets[1] = {net:'VCC',kind:'signal',widthMil:6};
if (input.stale) args.baseline.source='earlier-layout';
if (input.badWidth) args.plan.nets[1].widthMil=120;
const fn = new (Object.getPrototypeOf(async function(){}).constructor)('eda','__CLI__', input.code);
(async()=>{
  const results=[await fn(eda,{args})];
  if (input.repeat) results.push(await fn(eda,{args}));
  console.log(JSON.stringify({results,writes,originalBindings,bindings,config,activeConfig}));
})().catch(e=>{console.error(e);process.exitCode=1;});
"""


@unittest.skipUnless(shutil.which("node"), "Node is required for the native template mock")
class ManualRoutingRules(unittest.TestCase):
    def run_fixture(self, **options):
        data = {"code": TEMPLATE.read_text(encoding="utf8"), **options}
        result = subprocess.run(["node", "-e", HARNESS], input=json.dumps(data), text=True,
                                capture_output=True, check=True)
        return json.loads(result.stdout)

    def assert_default_width(self, rule, layer, mil):
        table = rule["form"]
        row = table["data"]["1" if table["status"] == 1 else str(layer)]
        self.assertEqual(rule["unit"], "mm")
        self.assertAlmostEqual(row["defaultValue"], mil * 0.0254)
        self.assertEqual((row["minValue"], row["maxValue"]), (0.127, 2.54))

    def test_preview_does_not_write(self):
        out = self.run_fixture(args={"apply": False})
        self.assertTrue(out["results"][0]["ok"], out["results"])
        self.assertEqual(out["writes"], [])

    def test_bind_rules_and_preserve_other_settings(self):
        out = self.run_fixture(repeat=True)
        self.assertTrue(all(r["ok"] for r in out["results"]), out["results"])
        self.assertEqual(out["writes"], ["definitions", "bindings"])
        tracks = out["activeConfig"]["Physics"]["Track"]
        sda, vcc, unused = out["bindings"]
        self.assert_default_width(tracks[sda["Track"]], 1, 6)
        self.assert_default_width(tracks[sda["Track"]], 2, 6)
        self.assert_default_width(tracks[vcc["Track"]], 1, 21)
        self.assert_default_width(tracks[vcc["Track"]], 2, 10)
        self.assertEqual(unused, out["originalBindings"][2])
        self.assertEqual(sda["Via Size"], "through")
        self.assertEqual(out["config"]["Spacing"], out["activeConfig"]["Spacing"])
        self.assertEqual(tracks["copperThickness1oz"], out["config"]["Physics"]["Track"]["copperThickness1oz"])

    def test_group_binding_updates_parent_and_members(self):
        out = self.run_fixture(group=True, uniform=True)
        self.assertTrue(out["results"][0]["ok"], out["results"])
        group = out["bindings"][0]
        self.assertTrue(all(member["Track"] == group["Track"] for member in group["sub"]))
        self.assert_default_width(out["activeConfig"]["Physics"]["Track"][group["Track"]], 1, 6)

    def test_preflight_rejects_ambiguous_or_stale_inputs(self):
        for options in ({"stale": True}, {"badWidth": True}, {"args": {"scopeNets": ["UNUSED"]}},
                        {"group": True}, {"group": True, "args": {"scopeNets": ["SDA"]}},
                        {"dedicated": True}):
            with self.subTest(options=options):
                out = self.run_fixture(**options)
                self.assertFalse(out["results"][0]["ok"], out["results"])
                self.assertEqual(out["writes"], [])

    def test_success_acknowledgement_requires_native_readback(self):
        for ignored in ("definitions", "bindings"):
            with self.subTest(ignored=ignored):
                out = self.run_fixture(ignore=ignored)
                self.assertFalse(out["results"][0]["ok"], out["results"])
                if ignored == "definitions":
                    self.assertNotIn("bindings", out["writes"])


if __name__ == "__main__":
    unittest.main()
