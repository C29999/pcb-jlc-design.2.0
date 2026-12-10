"""Exercise the native-line adapter with a stateful offline editor."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import unittest

TEMPLATE = Path(__file__).resolve().parents[1] / "assets/cli/route-widths.js"
NODE = shutil.which("node")
RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const {args, setup} = input;
let source = 'snapshot';
let doc = {documentType:3, uuid:'pcb', parentProjectUuid:'project'};
const lines = new Map(), calls = [];
const model = values => Object.fromEntries(Object.entries(values).map(
  ([key,value])=>['getState_'+key,()=>value]));
const layers = [{id:1,type:'SIGNAL',locked:false,layerStatus:1},
  {id:2,type:'SIGNAL',locked:false,layerStatus:2}, {id:15,type:'SIGNAL',locked:true,layerStatus:1},
  {id:3,type:'SILKSCREEN',locked:false,layerStatus:1}];
const editor = {
  dmt_SelectControl:{getCurrentDocumentInfo:async()=>doc},
  sys_FileManager:{getDocumentSource:async()=>source},
  pcb_Net:{getAllNetsName:async()=>['SDA','VCC']},
  pcb_Layer:{getAllLayers:async()=>layers},
  pcb_PrimitiveLine:{
    getAll:async()=>[...lines.values()].map(model), get:async id=>model(lines.get(id)),
    create:async(net,layer,x,y,u,v,width)=>{
      calls.push([net,layer,x,y,u,v,width]);
      const id='t'+calls.length;
      const state={PrimitiveId:id,Net:net,Layer:layer,StartX:x,StartY:y,EndX:u,EndY:v,LineWidth:width};
      lines.set(id,state); source+='|'+id; return model(state);
    }
  }
};
eval(setup);
const F = Object.getPrototypeOf(async function(){}).constructor;
(async()=>{
  const run=()=>new F('eda','__CLI__',input.code)(editor,{args});
  const results=[await run()];
  if(input.retry) {
    args.baseline.source=source;
    results.push(await run());
  }
  console.log(JSON.stringify({calls,results}));
})();
"""


@unittest.skipUnless(NODE, "Node executes JavaScript templates")
class RouteWidths(unittest.TestCase):
    def setUp(self):
        self.args = {
            "coordinateSystem": "data-mil", "apply": True,
            "baseline": {"document": {"uuid": "pcb", "parentProjectUuid": "project",
                                      "documentType": 3}, "source": "snapshot"},
            "allowedNets": ["SDA", "VCC"],
            "widthPlan": {"nets": [{"net": "SDA", "widthMil": 6},
                                   {"net": "VCC", "widthMil": 25.5, "layerId": 2}]},
            "routes": [{"net": "SDA", "layerId": 1, "points": [[0, 0], [20, 0], [40, 20]]},
                       {"net": "VCC", "layerId": 2, "points": [[2, 10], [30, 10]]}],
        }

    def run_plan(self, setup="", retry=False):
        data = {"args": self.args, "code": TEMPLATE.read_text(encoding="utf8"),
                "setup": setup, "retry": retry}
        process = subprocess.run([NODE, "-e", RUNNER], input=json.dumps(data),
                                 text=True, capture_output=True, timeout=10, check=True)
        return json.loads(process.stdout)

    def test_readback_and_retry_use_the_actual_plan_width(self):
        result = self.run_plan(retry=True)
        self.assertEqual([call[-1] for call in result["calls"]], [6, 6, 25.5])
        first, retry = result["results"]
        self.assertTrue(first["ok"])
        self.assertEqual([line["widthMil"] for line in first["verified"]], [6, 6, 25.5])
        self.assertTrue(retry["ok"])
        self.assertTrue(all(line["reused"] for line in retry["verified"]))
        self.assertFalse(retry["attempts"])

    def test_preflight_and_out_of_scope_paths_do_not_write(self):
        self.args["apply"] = False
        dry = self.run_plan()
        self.assertTrue(dry["results"][0]["ok"])
        self.assertFalse(dry["calls"])
        self.args["apply"] = True
        for setup in ["source='changed'", "doc.uuid='other'", "args.allowedNets.pop()",
                      "args.routes[1].net='absent'", "args.widthPlan.nets[1].widthMil=null",
                      "args.routes[1].layerId=1", "args.routes[0].layerId=3",
                      "args.routes[0].layerId=15", "args.routes[1].points[1]=args.routes[1].points[0]",
                      "args.routes.push({...args.routes[1],points:args.routes[1].points.slice().reverse()})"]:
            with self.subTest(setup=setup):
                result = self.run_plan(setup)
                self.assertFalse(result["results"][0]["ok"])
                self.assertFalse(result["calls"])

    def test_plan_hash_must_match_utf8_snapshot_before_creating_lines(self):
        source = "原生 PCB\r\nVCC +3.3V"
        self.args["baseline"]["source"] = source
        setup = "source=args.baseline.source"
        self.args["widthPlan"]["sourceSha256"] = hashlib.sha256(source.encode("utf-8")).hexdigest()
        self.assertTrue(self.run_plan(setup)["results"][0]["ok"])
        for change in ["args.widthPlan.sourceSha256='0'.repeat(64)",
                       "args.widthPlan.sourceSha256=null",
                       "Object.defineProperty(globalThis,'crypto',{value:undefined})"]:
            with self.subTest(change=change):
                outcome = self.run_plan(setup + ";" + change)
                self.assertFalse(outcome["results"][0]["ok"])
                self.assertFalse(outcome["calls"])

    def test_readback_failure_keeps_attempted_segment_and_stops(self):
        for mismatch in ["LineWidth:9", "Net:'other'", "Layer:2", "EndX:999", "PrimitiveId:'wrong'"]:
            with self.subTest(mismatch=mismatch):
                result = self.run_plan("editor.pcb_PrimitiveLine.get=async id=>model("
                                       "id==='t2'?{...lines.get(id)," + mismatch + "}:lines.get(id))")
                outcome = result["results"][0]
                self.assertFalse(outcome["ok"])
                self.assertEqual(outcome["stage"], "readback")
                self.assertEqual(len(outcome["verified"]), 1)
                self.assertEqual(len(outcome["attempts"]), 2)
                self.assertEqual(len(result["calls"]), 2)

    def test_existing_geometry_with_conflicting_width_stops_whole_batch(self):
        result = self.run_plan("""lines.set('existing',{PrimitiveId:'existing',Net:'VCC',Layer:2,
            StartX:30,StartY:10,EndX:2,EndY:10,LineWidth:6})""")
        self.assertFalse(result["results"][0]["ok"])
        self.assertFalse(result["calls"])


if __name__ == "__main__":
    unittest.main()
