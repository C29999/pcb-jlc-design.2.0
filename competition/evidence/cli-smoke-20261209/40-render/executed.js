const __pcbSource = {"pageName": "P1", "schematicName": "Schematic1", "projectId": "2e672d36159c47e49aebd9a875062e8f"};

if (!(await eda.dmt_Project.waitForReady(__pcbSource.projectId, 20000)))
  throw new Error('PCB_CLI_PROJECT_MISMATCH: target project is not ready');
const __pcbSchematics = await eda.dmt_Schematic.getAllSchematicsInfo();
const __pcbMatches = __pcbSchematics.filter(s => s.parentProjectUuid === __pcbSource.projectId && s.name === __pcbSource.schematicName);
if (__pcbMatches.length !== 1 || !Array.isArray(__pcbMatches[0].page) ||
    __pcbMatches[0].page.filter(p => p.name === __pcbSource.pageName).length !== 1)
  throw new Error('PCB_CLI_SOURCE_TARGET_MISMATCH: schematic/page is missing or ambiguous');
return await (async (__CLI__) => {
const consistent=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:20000});
if(!consistent.ok) return {ok:false,stage:'consistency',consistent};
const result=await eda.sch_Document.renderRegion({...__CLI__.target,region:{minX:420,minY:450,maxX:580,maxY:540},width:1200,format:'png'});
if(!result.ok) return {ok:false,stage:'render',result};
const saved=await eda.sys_FileSystem.saveFileToFileSystem(__CLI__.args.path,result.value);
return {ok:saved===true,saved,size:result.value.size,name:result.value.name,scope:'EDA rendered region, not desktop screenshot'};

})({args: JSON.parse("{\"path\": \"D:/pcb-jlc-validation-20261208/cli-smoke/resistor-native.png\"}"), target: __pcbSource});
