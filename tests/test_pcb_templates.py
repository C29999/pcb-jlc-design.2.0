"""PCB模板的离线失败路径与数据保留检查；不是原生EDA/流水灯验收。"""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

BASE = r"""
const calls=[];
let active={uuid:'pcb',parentProjectUuid:'project',documentType:3};
const schematic={uuid:'sch',parentProjectUuid:'project',parentBoardName:'board',
  page:[{uuid:'page1'},{uuid:'page2'}]};
const pcb={uuid:'pcb',parentProjectUuid:'project',parentBoardName:'board'};
const data={primitiveId:'u1',designator:'U1',uniqueId:'unique1',component:{uuid:'device',libraryUuid:'lib'},
  footprint:{uuid:'fp',libraryUuid:'lib'},layer:1,x:100,y:200,rotation:0,primitiveLock:false};
let states=[data], padNet='GND', source='observed PCB source';
const fields={primitiveId:'PrimitiveId',designator:'Designator',uniqueId:'UniqueId',
  component:'Component',footprint:'Footprint',layer:'Layer',x:'X',y:'Y',rotation:'Rotation',primitiveLock:'PrimitiveLock'};
function comp(state) {
  const copy=JSON.parse(JSON.stringify(state));
  return Object.fromEntries(Object.entries(fields).map(([k,v])=>['getState_'+v,()=>copy[k]]));
}
function pads(id) {
  const p={PrimitiveId:id+'-pad',ParentComponentPrimitiveId:id,PadNumber:'1',Net:padNet,
    X:100,Y:200,Layer:1,Rotation:0,Pad:{shape:'rect'},Hole:null};
  return [Object.fromEntries(Object.entries(p).map(([k,v])=>['getState_'+k,()=>v]))];
}
const eda={
 dmt_SelectControl:{getCurrentDocumentInfo:async()=>({...active})},
 dmt_Project:{waitForReady:async()=>true},
 dmt_Schematic:{getSchematicInfo:async()=>schematic,getAllSchematicsInfo:async()=>[schematic]},
 dmt_Pcb:{getPcbInfo:async()=>pcb,getAllPcbsInfo:async()=>[pcb]},
 dmt_EditorControl:{openDocument:async id=>{active={uuid:id,parentProjectUuid:'project',documentType:id==='pcb'?3:1};return id;},
   waitForDocumentReady:async()=>true},
 sch_Document:{waitForAllDocsConsistent:async()=>({ok:true}),save:async()=>{calls.push(['save',active.uuid]);return true;}},
 sch_SourceDocument:{waitForPersistReady:async()=>({ok:true,value:{notApplicable:true}})},
 pcb_PrimitiveComponent:{getAll:async()=>states.map(comp),get:async id=>{const s=states.find(s=>s.primitiveId===id);return s&&comp(s);},
   getAllPinsByPrimitiveId:async id=>pads(id),
   modify:async(id,props)=>{calls.push(['modify',id,props]);Object.assign(states.find(s=>s.primitiveId===id),props);source+='|move:'+id;return comp(states.find(s=>s.primitiveId===id));}},
 pcb_Document:{getRatlines:async options=>({items:[],hasMore:false,total:0}),
   importChanges:async(...args)=>{calls.push(['import',...args]);states=[data];return true;},
   save:async()=>{calls.push(['save',active.uuid]);return true;}},
 pcb_Net:{getNetlist:async()=>JSON.stringify({components:{u1:{props:{Designator:'U1'}}}})},
 pcb_Drc:{getCurrentRuleConfiguration:async()=>({clearance:{enabled:true}}),
   checkDetailed:async()=>({state:'failed',failedItems:0,totalCount:1,violations:[{rule:'unconnected'}],groups:[{name:'unconnected',count:1}]})},
 sys_FileManager:{getDocumentSource:async()=>source,
   getProjectFileByProjectUuid:async(...args)=>{calls.push(['export',...args]);return {name:'board.epro2',size:12};}},
 sys_FileSystem:{saveFileToFileSystem:async(path,file)=>{calls.push(['write',path]);return true;}}
};
"""

PLACEMENT = {
    "primitiveId": "u1", "designator": "U1", "uniqueId": "unique1",
    "component": {"uuid": "device", "libraryUuid": "lib"},
    "footprint": {"uuid": "fp", "libraryUuid": "lib"},
    "layer": 1, "x": 100, "y": 200, "rotation": 0, "primitiveLock": False,
}
SAVE = {"schematicUuid": "sch", "pcbUuid": "pcb", "exportPath": "D:/new/board.epro2"}


@unittest.skipUnless(shutil.which("node"), "Node executes the JavaScript templates")
class PcbTemplates(unittest.TestCase):
    def run_template(self, name, changes="", args=None):
        harness = r"""
const fs=require('fs'),i=JSON.parse(fs.readFileSync(0,'utf8'));
const F=Object.getPrototypeOf(async function(){}).constructor;
const {eda,calls}=new Function(i.setup)();
(async()=>{let result,error;try{result=await new F('eda','__CLI__',i.source)(eda,{args:i.args});}
catch(e){error=e.message;}console.log(JSON.stringify({result,error,calls}));})();
"""
        proc = subprocess.run([shutil.which("node"), "-e", harness], input=json.dumps({
            "source": (ROOT / "assets/cli" / name).read_text(encoding="utf-8"),
            "setup": BASE + changes + "\nreturn {eda,calls};", "args": args or {},
        }), text=True, capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def moves(self, apply=True):
        return {"coordinateSystem": "data-mil", "apply": apply,
                "baseline": {"document": {"uuid": "pcb", "parentProjectUuid": "project", "documentType": 3},
                             "source": "observed PCB source"},
                "moves": [{"before": PLACEMENT, "after": {"x": 300, "y": 400}}]}

    def test_placement_requires_source_and_document_baseline(self):
        for baseline in [None, {}, {"document": {"uuid": "pcb"}, "source": "observed PCB source"},
                         {"document": {"uuid": "pcb", "parentProjectUuid": "other", "documentType": 3},
                          "source": "observed PCB source"}]:
            with self.subTest(baseline=baseline):
                args = self.moves()
                args["baseline"] = baseline
                out = self.run_template("place-pcb.js", args=args)
                self.assertFalse(out["result"]["ok"])
                self.assertEqual(out["result"]["stage"], "baseline")
                self.assertEqual(out["calls"], [])

    def test_outline_or_fixed_neighbour_change_blocks_unchanged_moving_part(self):
        for change in ["outline resized", "fixed neighbour moved", "rules changed"]:
            for apply in [False, True]:
                with self.subTest(change=change, apply=apply):
                    out = self.run_template("place-pcb.js", "source=" + json.dumps(change) + ";", self.moves(apply))
                    self.assertFalse(out["result"]["ok"])
                    self.assertEqual(out["result"]["attempts"], [])
                    self.assertEqual(out["calls"], [])

    def test_source_change_during_preflight_blocks_all_writes(self):
        out = self.run_template("place-pcb.js", """
const originalPins=eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId;
eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId=async id=>{source='user resized board';return originalPins(id);};
""", self.moves())
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["calls"], [])

    def test_multiple_moves_advance_source_without_rejecting_own_edits(self):
        args = self.moves()
        second = {**PLACEMENT, "primitiveId": "u2", "designator": "U2", "uniqueId": "unique2"}
        args["moves"].append({"before": second, "after": {"rotation": 90}})
        out = self.run_template("place-pcb.js", "states.push(" + json.dumps(second) + ");", args)
        self.assertTrue(out["result"]["ok"])
        self.assertEqual(out["result"]["attempts"], ["u1", "u2"])
        self.assertEqual(len(out["result"]["changed"]), 2)

    def test_external_edit_between_moves_stops_remaining_batch(self):
        args = self.moves()
        second = {**PLACEMENT, "primitiveId": "u2", "designator": "U2", "uniqueId": "unique2"}
        args["moves"].append({"before": second, "after": {"x": 500}})
        setup = "states.push(" + json.dumps(second) + ");" + """
const originalGet=eda.pcb_PrimitiveComponent.get;
eda.pcb_PrimitiveComponent.get=async id=>{
 if(id==='u2' && calls.some(c=>c[0]==='modify')) source+='|user moved fixed connector';
 return originalGet(id);
};
"""
        out = self.run_template("place-pcb.js", setup, args)
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["result"]["stage"], "recheck")
        self.assertEqual(out["result"]["attempts"], ["u1"])
        self.assertEqual(len(out["calls"]), 1)

    def test_missing_source_after_write_reports_partial_change(self):
        out = self.run_template("place-pcb.js", """
const original=eda.pcb_PrimitiveComponent.modify;
eda.pcb_PrimitiveComponent.modify=async(...a)=>{const result=await original(...a);source='';return result;};
""", self.moves())
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["result"]["stage"], "readback")
        self.assertEqual(out["result"]["attempts"], ["u1"])
        self.assertEqual(len(out["result"]["changed"]), 1)

    def test_read_keeps_all_ratline_pages_and_unconnected_drc(self):
        out = self.run_template("read-pcb.js", """
eda.pcb_Document.getRatlines=async o=>{calls.push(['ratlines',o]);return o.cursor?
 {items:[{net:'B'}],hasMore:false,total:2}:{items:[{net:'A'}],hasMore:true,nextCursor:'next'};};
""")
        r = out["result"]
        self.assertTrue(r["ok"])
        self.assertEqual([x["net"] for x in r["ratlines"]], ["A", "B"])
        self.assertEqual(r["drc"]["state"], "failed")
        self.assertEqual(r["components"][0]["pads"][0]["net"], "GND")
        self.assertNotIn("ready_for_routing", r)
        self.assertEqual(out["calls"][1][1]["cursor"], "next")

    def test_repeated_ratline_cursor_is_incomplete(self):
        r = self.run_template("read-pcb.js", """
eda.pcb_Document.getRatlines=async()=>({items:[],hasMore:true,nextCursor:'stuck'});
""")["result"]
        self.assertFalse(r["ok"])
        self.assertEqual(r["stage"], "ratlines")

    def test_failed_drc_rule_is_not_a_zero_error_pass(self):
        r = self.run_template("read-pcb.js", """
eda.pcb_Drc.checkDetailed=async()=>({state:'incomplete',failedItems:1,totalCount:0,violations:[]});
""")["result"]
        self.assertFalse(r["ok"])
        self.assertEqual(r["stage"], "drc")
        self.assertEqual(r["drc"]["failedItems"], 1)

    def test_truncated_drc_details_rejected(self):
        r = self.run_template("read-pcb.js", """
eda.pcb_Drc.checkDetailed=async()=>({state:'failed',failedItems:0,totalCount:2,violations:[{}]});
""")["result"]
        self.assertFalse(r["ok"])

    def test_empty_pcb_and_empty_rules_fail(self):
        for setup, stage in [("states=[];", "components"),
                             ("eda.pcb_Drc.getCurrentRuleConfiguration=async()=>({});", "rules")]:
            with self.subTest(stage=stage):
                r = self.run_template("read-pcb.js", setup)["result"]
                self.assertFalse(r["ok"])
                self.assertEqual(r["stage"], stage)

    def test_design_change_during_readback_is_reported(self):
        r = self.run_template("read-pcb.js", """
let reads=0;eda.sys_FileManager.getDocumentSource=async()=>String(++reads);
""")["result"]
        self.assertFalse(r["ok"])
        self.assertEqual(r["stage"], "snapshot-consistency")

    def test_import_is_explicit_and_checks_instance_identities(self):
        args = {"schematicUuid": "sch", "expectedComponents": [{"designator": "U1", "uniqueId": "unique1"}]}
        out = self.run_template("sync-pcb.js", "states=[];", args)
        self.assertTrue(out["result"]["ok"])
        self.assertEqual(out["calls"], [["import", "sch", True]])
        args["expectedComponents"][0]["uniqueId"] = "wrong"
        r = self.run_template("sync-pcb.js", "states=[];", args)["result"]
        self.assertFalse(r["ok"])
        self.assertTrue(r["imported"])

    def test_import_refuses_existing_pcb_or_wrong_board(self):
        args = {"schematicUuid": "sch", "expectedComponents": [{"designator": "U1", "uniqueId": "unique1"}]}
        for setup in ["", "states=[];pcb.parentBoardName='other';"]:
            with self.subTest(setup=setup):
                out = self.run_template("sync-pcb.js", setup, args)
                self.assertFalse(out["result"]["ok"])
                self.assertEqual(out["calls"], [])

    def test_import_does_not_read_another_pcb_after_tab_switch(self):
        out = self.run_template("sync-pcb.js", """
states=[];const originalImport=eda.pcb_Document.importChanges;
eda.pcb_Document.importChanges=async(...a)=>{await originalImport(...a);active.uuid='other';return true;};
""", {"schematicUuid": "sch", "expectedComponents": [{"designator": "U1", "uniqueId": "unique1"}]})
        self.assertFalse(out["result"]["ok"])
        self.assertTrue(out["result"]["imported"])

    def test_placement_dry_run_and_apply(self):
        out = self.run_template("place-pcb.js", args=self.moves(False))
        self.assertTrue(out["result"]["ok"])
        self.assertFalse(out["result"]["applied"])
        self.assertEqual(out["calls"], [])
        out = self.run_template("place-pcb.js", args=self.moves())
        self.assertTrue(out["result"]["ok"])
        self.assertEqual(out["result"]["changed"][0]["x"], 300)
        self.assertEqual(out["calls"], [["modify", "u1", {"x": 300, "y": 400}]])

    def test_placement_preflights_whole_batch_before_any_write(self):
        args = self.moves()
        args["moves"].append({"before": {**PLACEMENT, "primitiveId": "u2"}, "after": {"x": 5}})
        out = self.run_template("place-pcb.js", args=args)
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["calls"], [])

    def test_placement_rejects_stale_locked_and_extra_fields(self):
        for setup in ["data.x=101;", "data.primitiveLock=true;"]:
            out = self.run_template("place-pcb.js", setup, self.moves())
            self.assertFalse(out["result"]["ok"])
            self.assertEqual(out["calls"], [])
        args = self.moves()
        args["moves"][0]["after"]["uniqueId"] = "replace"
        out = self.run_template("place-pcb.js", args=args)
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["calls"], [])

    def test_placement_detects_changed_pad_network(self):
        out = self.run_template("place-pcb.js", """
const original=eda.pcb_PrimitiveComponent.modify;
eda.pcb_PrimitiveComponent.modify=async(...a)=>{const r=await original(...a);padNet='BAD';return r;};
""", self.moves())
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["result"]["stage"], "readback")
        self.assertEqual(out["result"]["attempts"], ["u1"])

    def test_partial_write_failure_keeps_attempt_and_never_retries(self):
        out = self.run_template("place-pcb.js", """
eda.pcb_PrimitiveComponent.modify=async(id,p)=>{calls.push(['write-attempt',id]);data.x=p.x;throw new Error('interrupted');};
""", self.moves())
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["result"]["attempts"], ["u1"])
        self.assertEqual(out["calls"], [["write-attempt", "u1"]])

    def test_save_all_pages_and_pcb_before_whole_project_export(self):
        out = self.run_template("save-board-project.js", args=SAVE)
        self.assertTrue(out["result"]["ok"])
        self.assertEqual(out["calls"][:3], [["save", "page1"], ["save", "page2"], ["save", "pcb"]])
        self.assertEqual(out["calls"][3], ["export", "project", "board", None, "epro2"])
        self.assertFalse(out["result"]["diskVerified"])
        self.assertFalse(out["result"]["reopened"])

    def test_pcb_save_failure_prevents_export(self):
        out = self.run_template("save-board-project.js", "eda.pcb_Document.save=async()=>false;", SAVE)
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["result"]["stage"], "save-document")
        self.assertFalse(any(c[0] == "export" for c in out["calls"]))

    def test_export_denial_preserves_save_receipts(self):
        out = self.run_template("save-board-project.js", """
eda.sys_FileManager.getProjectFileByProjectUuid=async()=>{throw new Error('permission denied');};
""", SAVE)
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["result"]["stage"], "export-project")
        self.assertEqual(len(out["result"]["saved"]), 3)
        self.assertFalse(any(c[0] == "write" for c in out["calls"]))

    def test_save_stops_if_context_changes_during_persistence(self):
        out = self.run_template("save-board-project.js", """
eda.sch_SourceDocument.waitForPersistReady=async()=>{active.uuid='other';return {ok:true};};
""", SAVE)
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(out["result"]["stage"], "persist")
        self.assertFalse(any(c[0] == "export" for c in out["calls"]))

    def test_save_refuses_ambiguous_board_before_writing(self):
        for setup in ["pcb.parentBoardName='other';",
                      "eda.dmt_Pcb.getAllPcbsInfo=async()=>[pcb,{...pcb,uuid:'other'}];"]:
            out = self.run_template("save-board-project.js", setup, SAVE)
            self.assertFalse(out["result"]["ok"])
            self.assertEqual(out["calls"], [])

    def test_save_only_does_not_claim_a_disk_or_export_result(self):
        out = self.run_template("save-board-project.js", args={"schematicUuid": "sch", "pcbUuid": "pcb"})
        self.assertTrue(out["result"]["ok"])
        self.assertEqual(out["result"]["stage"], "saved-unverified")
        self.assertNotIn("file", out["result"])
        self.assertFalse(out["result"]["diskVerified"])


if __name__ == "__main__":
    unittest.main()
