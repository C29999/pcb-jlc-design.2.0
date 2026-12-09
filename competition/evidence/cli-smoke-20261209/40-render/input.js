const consistent=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:20000});
if(!consistent.ok) return {ok:false,stage:'consistency',consistent};
const result=await eda.sch_Document.renderRegion({...__CLI__.target,region:{minX:420,minY:450,maxX:580,maxY:540},width:1200,format:'png'});
if(!result.ok) return {ok:false,stage:'render',result};
const saved=await eda.sys_FileSystem.saveFileToFileSystem(__CLI__.args.path,result.value);
return {ok:saved===true,saved,size:result.value.size,name:result.value.name,scope:'EDA rendered region, not desktop screenshot'};
