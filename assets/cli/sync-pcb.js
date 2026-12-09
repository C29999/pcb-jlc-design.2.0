// First import into a fresh, paired PCB. Existing PCB ECO requires a separate,
// reviewed change plan. Run with --expect-project AND --expect-document.
const args = __CLI__.args;
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (current?.documentType !== 3) throw new Error('Activate the intended PCB first');
if (typeof args.schematicUuid !== 'string' || !args.schematicUuid.trim())
  throw new Error('schematicUuid must identify the schematic entity, not a page');
const expected = args.expectedComponents;
if (!Array.isArray(expected) || !expected.length || expected.some(c =>
  !c || typeof c.designator !== 'string' || !c.designator.trim() ||
  typeof c.uniqueId !== 'string' || !c.uniqueId.trim()) ||
  new Set(expected.map(c => c.designator)).size !== expected.length ||
  new Set(expected.map(c => c.uniqueId)).size !== expected.length)
  throw new Error('Supply unique designator/uniqueId pairs from the reviewed schematic');
let stage = 'association', imported = false;
try {
  if (!(await eda.dmt_Project.waitForReady(current.parentProjectUuid, 20000)))
    throw new Error('Project tree is not ready');
  const schematic = await eda.dmt_Schematic.getSchematicInfo(args.schematicUuid);
  const pcb = await eda.dmt_Pcb.getPcbInfo(current.uuid);
  if (schematic?.uuid !== args.schematicUuid || pcb?.uuid !== current.uuid ||
      schematic.parentProjectUuid !== current.parentProjectUuid ||
      pcb.parentProjectUuid !== current.parentProjectUuid || !pcb.parentBoardName ||
      pcb.parentBoardName !== schematic.parentBoardName)
    throw new Error('Schematic and PCB must belong to the same observed project and Board');
  const before = await eda.pcb_PrimitiveComponent.getAll();
  if (!Array.isArray(before) || before.length !== 0)
    throw new Error('First-import template requires a fresh PCB with no components');
  const active = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (active?.uuid !== current.uuid || active.parentProjectUuid !== current.parentProjectUuid)
    throw new Error('Active document changed before import');
  stage = 'import';
  imported = await eda.pcb_Document.importChanges(args.schematicUuid, true);
  if (imported !== true) throw new Error('Schematic import did not return true');
  stage = 'readback';
  const readTarget = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (readTarget?.uuid !== current.uuid || readTarget.parentProjectUuid !== current.parentProjectUuid)
    throw new Error('Active document changed during import; inspect the original PCB');
  const after = await eda.pcb_PrimitiveComponent.getAll();
  if (!Array.isArray(after)) throw new Error('Component readback is unavailable');
  const actual = after.map(c => ({designator: c.getState_Designator(), uniqueId: c.getState_UniqueId()}));
  const signature = list => JSON.stringify(list.map(c => [c.designator, c.uniqueId]).sort());
  if (signature(actual) !== signature(expected))
    return {ok: false, stage, imported, expected, actual, document: current,
            error: {message: 'Imported component identities differ; inspect before further edits'}};
  return {ok: true, stage, imported, actual, document: current,
          scope: 'First import and component identities only. Check pin-to-pad nets, layout and persistence next.'};
} catch (error) {
  return {ok: false, stage, imported, document: current,
          error: {name: error.name, message: error.message},
          recovery: 'Read the current PCB before retrying; a failed import may have changed it.'};
}
