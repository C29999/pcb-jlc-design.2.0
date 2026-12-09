return await (async (__CLI__) => {
const args=__CLI__.args;
const opened=await eda.dmt_Project.openProject(args.projectId);
if(!opened || !(await eda.dmt_Project.waitForReady(args.projectId,20000))) return {ok:false,stage:'project',opened};
const tab=await eda.dmt_EditorControl.openDocument(args.pageId);
if(!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab,20000))) return {ok:false,stage:'document',tab};
const consistent=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:20000});
if(!consistent.ok) return {ok:false,stage:'consistency',consistent};
const netlist=JSON.parse(await eda.sch_Netlist.getNetlist('JLCEDA'));
return {ok:true,opened,tab,consistent,document:await eda.dmt_SelectControl.getCurrentDocumentInfo(),netlist,rules:await eda.sch_Drc.check(true,false,true),scope:'Cloud project reopened in independent session; not exported-file reopen'};

})({args: JSON.parse("{\"pageId\": \"d02d297df587089c\", \"projectId\": \"2e672d36159c47e49aebd9a875062e8f\"}"), target: null});
