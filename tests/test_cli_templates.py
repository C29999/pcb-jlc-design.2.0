"""Failure-path tests for templates; these mocks are not native EDA evidence."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("node"), "Node executes the JavaScript templates")
class TemplateTests(unittest.TestCase):
    def run_template(self, name, setup, args=None):
        source = (ROOT / "assets/cli" / name).read_text(encoding="utf-8")
        harness = """
const fs=require('fs'),i=JSON.parse(fs.readFileSync(0,'utf8'));
const F=Object.getPrototypeOf(async function(){}).constructor;
const make=new Function(i.setup); const {eda,calls}=make();
(async()=>{let result,error;try{result=await new F('eda','__CLI__',i.source)(eda,{args:i.args})}
catch(e){error=e.message}console.log(JSON.stringify({result,error,calls}))})();
"""
        proc = subprocess.run([shutil.which("node"), "-e", harness],
            input=json.dumps({"source": source, "setup": setup, "args": args or {}}),
            text=True, capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        # create-schematic also logs the newly created project ID.
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def test_export_denial_keeps_save_stage_and_never_writes_a_file(self):
        output = self.run_template("save-schematic.js", """
const calls=[];return {calls,eda:{
dmt_SelectControl:{getCurrentDocumentInfo:async()=>({documentType:1,parentProjectUuid:'p'})},
sch_Document:{waitForAllDocsConsistent:async()=>({ok:true}),save:async()=>true},
sch_SourceDocument:{waitForPersistReady:async()=>({ok:true,value:{notApplicable:true}})},
sys_FileManager:{getProjectFileByProjectUuid:async()=>{calls.push('export');throw new Error('no permission')}},
sys_FileSystem:{saveFileToFileSystem:async()=>{calls.push('write');return true}}
}};
""", {"exportPath": "D:/test/new.epro"})
        result = output["result"]
        self.assertFalse(result["ok"])
        self.assertEqual(result["stage"], "export-project")
        self.assertTrue(result["saved"])
        self.assertTrue(result["persisted"]["value"]["notApplicable"])
        self.assertEqual(output["calls"], ["export"])

    def test_failed_persistence_prevents_export(self):
        output = self.run_template("save-schematic.js", """
const calls=[];return {calls,eda:{
dmt_SelectControl:{getCurrentDocumentInfo:async()=>({documentType:1,parentProjectUuid:'p'})},
sch_Document:{waitForAllDocsConsistent:async()=>({ok:true}),save:async()=>true},
sch_SourceDocument:{waitForPersistReady:async()=>({ok:false,error:{code:'PERSIST_FAILED'}})},
sys_FileManager:{getProjectFileByProjectUuid:async()=>{calls.push('export')}}
}};
""", {"exportPath": "D:/test/new.epro"})
        self.assertEqual(output["result"]["stage"], "persist")
        self.assertFalse(output["result"]["ok"])
        self.assertEqual(output["calls"], [])

    def test_created_project_reuses_its_single_default_schematic(self):
        output = self.run_template("create-schematic.js", """
const calls=[],s={uuid:'s',name:'Schematic1',page:[{uuid:'page',name:'P1'}],parentBoardName:'Board1'};
return {calls,eda:{
dmt_Project:{createProject:async()=> 'p',openProject:async()=>true,waitForReady:async()=>true},
dmt_Schematic:{getAllSchematicsInfo:async()=>[s],getSchematicInfo:async()=>s,
 createSchematic:async()=>{calls.push('unnecessary-create')}},
dmt_EditorControl:{openDocument:async()=> 'tab',waitForDocumentReady:async()=>true},
dmt_SelectControl:{getCurrentDocumentInfo:async()=>({parentProjectUuid:'p',uuid:'page'})}
}};
""", {"projectName": "controlled test"})
        self.assertTrue(output["result"]["ok"])
        self.assertEqual(output["result"]["sourceTarget"], {"projectId": "p", "schematicName": "Schematic1", "pageName": "P1"})
        self.assertEqual(output["calls"], [])

    def test_empty_netlist_cannot_be_a_successful_readback(self):
        output = self.run_template("read-schematic.js", """
const calls=[];return {calls,eda:{
dmt_SelectControl:{getCurrentDocumentInfo:async()=>({documentType:1})},
sch_Document:{waitForAllDocsConsistent:async()=>({ok:true})},
sch_Netlist:{getNetlist:async()=>JSON.stringify({components:{}})},
sch_Drc:{check:async()=>{calls.push('drc');return []}}
}};
""")
        self.assertIn("no components", output["error"])
        self.assertEqual(output["calls"], [])


if __name__ == "__main__":
    unittest.main()
