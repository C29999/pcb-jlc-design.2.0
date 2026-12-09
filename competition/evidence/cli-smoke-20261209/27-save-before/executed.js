const __pcbTarget = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!__pcbTarget || __pcbTarget.parentProjectUuid !== "2e672d36159c47e49aebd9a875062e8f") throw new Error('PCB_CLI_PROJECT_MISMATCH: activate the intended project document first');
if (__pcbTarget.uuid !== "d02d297df587089c") throw new Error('PCB_CLI_DOCUMENT_MISMATCH: active document changed');
return await (async (__CLI__) => {
// Export to a new absolute file path whose parent already exists. The caller
// must verify the saved file and reopen a copy; this receipt alone is insufficient.
const args = __CLI__.args;
const format = args.format ?? 'epro';
if (typeof args.exportPath !== 'string' || !args.exportPath.trim() || !['epro', 'epro2'].includes(format)) {
  throw new Error('exportPath and format epro/epro2 are required');
}
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (current?.documentType !== 1) throw new Error('Activate the intended schematic page first');
const consistent = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 20000});
if (!consistent.ok) return {ok: false, stage: 'consistency', consistent};
const saved = await eda.sch_Document.save();
if (!saved) return {ok: false, stage: 'save', saved};
const persisted = await eda.sch_SourceDocument.waitForPersistReady({projectId: current.parentProjectUuid, timeoutMs: 30000});
if (!persisted.ok) return {ok: false, stage: 'persist', saved, persisted};
const file = await eda.sys_FileManager.getProjectFileByProjectUuid(current.parentProjectUuid, 'schematic', undefined, format);
if (!file || !file.size) throw new Error('Export returned no file or empty file');
const exported = await eda.sys_FileSystem.saveFileToFileSystem(args.exportPath, file);
return {ok: exported === true, stage: 'export', saved, persisted, exported, document: current,
        file: {path: args.exportPath, format, name: file.name, size: file.size},
        scope: 'Save/export API receipts only; verify file contents and reopen a copy.'};

})({args: JSON.parse("{\"exportPath\": \"D:/pcb-jlc-validation-20261208/cli-smoke/before-wires.epro\"}"), target: null});
