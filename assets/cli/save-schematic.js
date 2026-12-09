// Export to a new absolute file path whose parent already exists. The caller
// must verify the saved file and reopen a copy; this receipt alone is insufficient.
const args = __CLI__.args;
const format = args.format ?? 'epro';
if (typeof args.exportPath !== 'string' || !args.exportPath.trim() || !['epro', 'epro2'].includes(format)) {
  throw new Error('exportPath and format epro/epro2 are required');
}
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (current?.documentType !== 1) throw new Error('Activate the intended schematic page first');
let stage = 'consistency';
let saved = null, persisted = null, exported = null;
try {
const consistent = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 20000});
if (!consistent.ok) return {ok: false, stage: 'consistency', consistent};
stage = 'save';
saved = await eda.sch_Document.save();
if (!saved) return {ok: false, stage: 'save', saved};
stage = 'persist';
persisted = await eda.sch_SourceDocument.waitForPersistReady({projectId: current.parentProjectUuid, timeoutMs: 30000});
if (!persisted.ok) return {ok: false, stage: 'persist', saved, persisted};
stage = 'export-project';
const file = await eda.sys_FileManager.getProjectFileByProjectUuid(current.parentProjectUuid, 'schematic', undefined, format);
if (!file || !file.size) throw new Error('Export returned no file or empty file');
stage = 'write-file';
exported = await eda.sys_FileSystem.saveFileToFileSystem(args.exportPath, file);
return {ok: exported === true, stage: 'export', saved, persisted, exported, document: current,
        file: {path: args.exportPath, format, name: file.name, size: file.size},
        scope: 'Save/export API receipts only; verify file contents and reopen a copy.'};
} catch (error) {
  return {ok: false, stage, saved, persisted, exported,
          error: {name: error.name, message: error.message}, document: current};
}
