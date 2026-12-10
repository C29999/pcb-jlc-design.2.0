"""Run the native autorouter template against an isolated API mock."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = r"""
const fs = require('node:fs');
const {scenario, code} = JSON.parse(fs.readFileSync(0,'utf8'));
const fn = new (Object.getPrototypeOf(async function(){}).constructor)('eda','__CLI__',code);
const doc = {documentType:3,uuid:'b',parentProjectUuid:'p'};
const plus='SIG+[0]*?', minus='USB/N', other='SIG_00';
const rows = [{net:plus,widthMil:6,layerId:1},{net:minus,widthMil:6,layerId:1},{net:other,widthMil:null}];
const args = {action:'preview',baseline:{document:doc,source:'pcb'},plan:{nets:rows},
  scopeNets:[plus,minus],layerIds:[1,2],pairGapsMil:{USB:5}};
const calls = [];
let pcbSource='pcb', lines=[],ratlines=[];
const primitive = fields => Object.fromEntries(Object.entries(fields).map(([k,v])=>['getState_'+k,()=>v]));
const line = (id,net,width) => primitive({PrimitiveId:id,Net:net,Layer:1,StartX:0,StartY:0,EndX:10,EndY:10,LineWidth:width});
const eda = {
  dmt_SelectControl:{getCurrentDocumentInfo:async()=>doc},sys_FileManager:{getDocumentSource:async()=>pcbSource},
  pcb_Net:{getAllNetsName:async()=>rows.map(r=>r.net)},pcb_Layer:{getAllLayers:async()=>[1,2].map(id=>({id,type:'SIGNAL',layerStatus:1,locked:false}))},
  pcb_Drc:{getAllDifferentialPairs:async()=>[{name:'USB',positiveNet:plus,negativeNet:minus}]},
  pcb_PrimitiveLine:{getAll:async()=>lines},pcb_PrimitiveArc:{getAll:async()=>[]},pcb_PrimitiveVia:{getAll:async()=>[]},
  pcb_Document:{startAutoRouting:async cfg=>{calls.push(cfg);return {jobId:'job'};},
    getAutoJobStatus:async jobId=>({jobId,state:scenario==='running'?'running':'completed'}),
    getRatlines:async()=>({hasMore:false,items:ratlines,total:ratlines.length})}
};
(async()=>{
 if(scenario==='hashed') args.plan.sourceSha256=require('node:crypto').createHash('sha256').update('pcb').digest('hex');
 if(scenario==='mixed-widths') {
   rows[2].widthMil=22;
   rows[2].layerId=2;
   args.scopeNets=[plus,minus,other];
 }
 if (scenario==='stale') args.baseline.source='another';
 if (scenario==='bad-hash') args.plan.sourceSha256='0'.repeat(64);
 if (scenario==='half-pair') args.scopeNets=[plus];
 if (scenario==='no-gap') args.pairGapsMil={};
 if (scenario==='wrong-layer') args.layerIds=[2];
 if (scenario==='unknown') args.scopeNets.push(other);
 const run=a=>fn(eda,{args:a});
 const preview=await run(args);
 if(!preview.ok || ['preview','hashed','mixed-widths'].includes(scenario)) {
   const cfg=preview.config?.engineConfig;
   const patternMatches=(pattern,text)=>new RegExp(pattern.slice(1,-1)).test(text);
   const selected=cfg && cfg.classes.map(c=>rows.filter(r=>patternMatches(c.nets[0],r.net)).map(r=>r.net));
   console.log(JSON.stringify({preview,selected,calls}));return;
 }
 lines=[line('legacy',other,9)];
 const start=await run({...args,action:'start'});
 lines.push(line('a',plus,scenario==='wrong-width'?5:6));
 lines.push(line('b',minus,6));
 if(scenario==='outside')lines.push(line('x',other,9));
 if(scenario==='legacy-change')lines[0]=line('legacy',other,8);
 if(scenario==='ratline')ratlines.push({net:plus});
 pcbSource='routed';
 const result=await run({action:'status',receipt:start.receipt});
 console.log(JSON.stringify({result,calls}));
})().catch(e=>{console.error(e);process.exitCode=1;});
"""


@unittest.skipUnless(shutil.which("node"), "Node is required to run the EDA template")
class NativeAutorouter(unittest.TestCase):
    def run_scenario(self, scenario):
        code = (ROOT / "assets/cli/autoroute-widths.js").read_text(encoding="utf8")
        result = subprocess.run(["node", "-e", HARNESS], input=json.dumps({"scenario": scenario, "code": code}),
                                capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    def test_preview_encodes_exact_width_and_scope(self):
        run = self.run_scenario("preview")
        cfg = run["preview"]["config"]
        self.assertEqual(run["calls"], [])
        self.assertEqual(cfg["existingPrimitiveMode"], "keep")
        self.assertEqual(cfg["optimization"], 2)
        self.assertEqual(run["selected"], [["SIG+[0]*?"], ["USB/N"]])
        engine = cfg["engineConfig"]
        self.assertEqual(engine["skipNets"], ["/^SIG_00$/"])
        self.assertEqual(engine["pairClasses"][0]["gap"], 5)
        self.assertEqual(engine["classes"][0]["widths"], [6])
        self.assertEqual(engine["classes"][0]["neck"], 6)
        self.assertEqual(engine["classes"][0]["layers"], [1])

    def test_preflight_refuses_ambiguous_inputs(self):
        for scenario in ["bad-hash", "stale", "half-pair", "no-gap", "wrong-layer", "unknown"]:
            with self.subTest(scenario=scenario):
                run = self.run_scenario(scenario)
                self.assertFalse(run["preview"]["ok"])
                self.assertEqual(run["calls"], [])

    def test_mixed_widths_and_hash_binding(self):
        self.assertTrue(self.run_scenario("hashed")["preview"]["ok"])
        config = self.run_scenario("mixed-widths")["preview"]["config"]["engineConfig"]
        self.assertEqual([c["width"] for c in config["classes"]], [6, 6, 22])
        self.assertEqual(config["classes"][2]["layers"], [2])

    def test_audits_actual_copper_and_outstanding_connections(self):
        for scenario in ["ok", "wrong-width", "outside", "legacy-change", "ratline"]:
            with self.subTest(scenario=scenario):
                run = self.run_scenario(scenario)
                self.assertEqual(len(run["calls"]), 1)
                result = run["result"]
                self.assertTrue(result["done"])
                self.assertEqual(result["ok"], scenario == "ok")
                self.assertGreaterEqual(len(result["changes"]), 2)

    def test_poll_does_not_submit_again(self):
        run = self.run_scenario("running")
        self.assertFalse(run["result"]["done"])
        self.assertEqual(len(run["calls"]), 1)
