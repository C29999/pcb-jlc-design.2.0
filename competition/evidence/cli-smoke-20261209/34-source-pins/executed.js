const __pcbSource = {"pageName": "P1", "schematicName": "Schematic1", "projectId": "2e672d36159c47e49aebd9a875062e8f"};

if (!(await eda.dmt_Project.waitForReady(__pcbSource.projectId, 20000)))
  throw new Error('PCB_CLI_PROJECT_MISMATCH: target project is not ready');
const __pcbSchematics = await eda.dmt_Schematic.getAllSchematicsInfo();
const __pcbMatches = __pcbSchematics.filter(s => s.parentProjectUuid === __pcbSource.projectId && s.name === __pcbSource.schematicName);
if (__pcbMatches.length !== 1 || !Array.isArray(__pcbMatches[0].page) ||
    __pcbMatches[0].page.filter(p => p.name === __pcbSource.pageName).length !== 1)
  throw new Error('PCB_CLI_SOURCE_TARGET_MISMATCH: schematic/page is missing or ambiguous');
return await (async (__CLI__) => {
const target = __CLI__.target;
const pins = await eda.sch_SourcePin.getGeometry({...target,primitiveId:__CLI__.args.primitiveId});
return {ok:pins.ok,target,pins};

})({args: JSON.parse("{\"primitiveId\": \"89cf75d1c25f1150\"}"), target: __pcbSource});
