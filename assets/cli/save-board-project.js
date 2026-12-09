// Save all schematic pages + the paired PCB in a single-board project, then
// optionally export the WHOLE project. Caller supplies a new absolute path.
// This cannot certify local persistence or independent reopening.
const args = __CLI__.args;
const format = args.format ?? 'epro2';
if (!['epro', 'epro2'].includes(format) ||
    typeof args.schematicUuid !== 'string' || !args.schematicUuid.trim() ||
    typeof args.pcbUuid !== 'string' || !args.pcbUuid.trim())
  throw new Error('Require schematicUuid, pcbUuid and format epro/epro2');
if (args.exportPath !== undefined && (typeof args.exportPath !== 'string' ||
    !/^(?:[A-Za-z]:[\\/]|\/|\\\\)/.test(args.exportPath) ||
    !args.exportPath.toLowerCase().endsWith('.' + format)))
  throw new Error('exportPath must be a new absolute path with the matching extension');
const initial = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!initial?.parentProjectUuid) throw new Error('Activate the intended project document first');
const projectUuid = initial.parentProjectUuid;
const saved = [];
let stage = 'inventory', persisted = null;
try {
  if (!(await eda.dmt_Project.waitForReady(projectUuid, 20000))) throw new Error('Project tree is not ready');
  const schematics = await eda.dmt_Schematic.getAllSchematicsInfo();
  const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
  if (!Array.isArray(schematics) || !Array.isArray(pcbs) || schematics.length !== 1 || pcbs.length !== 1)
    throw new Error('Template covers single-board projects only; review all documents for a larger project');
  const s = schematics[0], p = pcbs[0];
  if (s.uuid !== args.schematicUuid || p.uuid !== args.pcbUuid ||
      s.parentProjectUuid !== projectUuid || p.parentProjectUuid !== projectUuid ||
      !s.parentBoardName || s.parentBoardName !== p.parentBoardName ||
      !Array.isArray(s.page) || !s.page.length)
    throw new Error('Observed schematic/PCB association does not match the requested board');
  const documents = [...s.page.map(page => ({uuid: page.uuid, type: 1})), {uuid: p.uuid, type: 3}];
  if (documents.some(d => typeof d.uuid !== 'string' || !d.uuid) ||
      new Set(documents.map(d => d.uuid)).size !== documents.length)
    throw new Error('Invalid document inventory');
  for (const doc of documents) {
    stage = 'open-document';
    const tab = await eda.dmt_EditorControl.openDocument(doc.uuid);
    if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab)))
      throw new Error('Document is not ready: ' + doc.uuid);
    const check = async () => {
      const active = await eda.dmt_SelectControl.getCurrentDocumentInfo();
      if (active?.uuid !== doc.uuid || active.documentType !== doc.type || active.parentProjectUuid !== projectUuid)
        throw new Error('Active document changed during save');
    };
    await check();
    if (doc.type === 1) {
      stage = 'consistency';
      const consistent = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 20000});
      if (!consistent?.ok) throw new Error('Schematic consistency failed');
      await check();
    }
    stage = 'save-document';
    const ok = await (doc.type === 1 ? eda.sch_Document.save() : eda.pcb_Document.save());
    saved.push({...doc, ok});
    if (ok !== true) throw new Error('Document save did not return true: ' + doc.uuid);
    await check();
  }
  stage = 'persist';
  persisted = await eda.sch_SourceDocument.waitForPersistReady({projectId: projectUuid, timeoutMs: 30000});
  if (!persisted?.ok) throw new Error('Schematic persistence wait failed');
  const finalTarget = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (finalTarget?.uuid !== p.uuid || finalTarget.parentProjectUuid !== projectUuid || finalTarget.documentType !== 3)
    throw new Error('Active document changed during persistence wait');
  const receipt = {projectUuid, schematicUuid: s.uuid, pcbUuid: p.uuid, saved, persisted,
    diskVerified: false, reopened: false,
    scope: 'Save/export receipts only. Verify actual files, both documents and libraries by independently reopening a copy.'};
  if (args.exportPath === undefined) return {ok: true, stage: 'saved-unverified', ...receipt};
  stage = 'export-project';
  // The second argument is a filename, NOT a document-type filter.
  const name = args.exportPath.split(/[\\/]/).pop().slice(0, -(format.length + 1));
  const file = await eda.sys_FileManager.getProjectFileByProjectUuid(projectUuid, name, undefined, format);
  if (!file || !file.size) throw new Error('Project export returned no file or an empty file');
  stage = 'write-file';
  const exported = await eda.sys_FileSystem.saveFileToFileSystem(args.exportPath, file);
  return {ok: exported === true, stage, exported, ...receipt,
    file: {path: args.exportPath, format, name: file.name, size: file.size}};
} catch (error) {
  return {ok: false, stage, projectUuid, saved, persisted, diskVerified: false, reopened: false,
          error: {name: error.name, message: error.message}};
}
