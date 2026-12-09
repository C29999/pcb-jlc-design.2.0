// Run only in a separate CLI-created session with --allow-project-change.
// Creates a NEW project and its first schematic page; never reuse this to retry
// an unknown outcome. Read the returned UUIDs/logs before any subsequent action.
const args = __CLI__.args;
if (typeof args.projectName !== 'string' || !args.projectName.trim()) {
  throw new Error('projectName is required');
}
const outcome = {ok: false, stage: 'create_project'};
try {
  outcome.projectUuid = await eda.dmt_Project.createProject(args.projectName);
  if (!outcome.projectUuid) throw new Error('createProject returned no UUID');
  console.log(JSON.stringify({stage: 'created', projectUuid: outcome.projectUuid}));
  outcome.stage = 'open_project';
  if (!(await eda.dmt_Project.openProject(outcome.projectUuid))) throw new Error('openProject failed');
  if (!(await eda.dmt_Project.waitForReady(outcome.projectUuid, 20000))) throw new Error('Project not ready');
  outcome.stage = 'create_schematic';
  const initial = await eda.dmt_Schematic.getAllSchematicsInfo();
  if (initial.length > 1) throw new Error('New project has multiple schematics; select explicitly before continuing');
  // Some clients already create a board and its schematic. Reuse that single
  // default instead of creating an unrelated schematic alongside an empty PCB.
  if (initial.length === 1) {
    outcome.schematicUuid = initial[0].uuid;
  } else {
    outcome.schematicUuid = await eda.dmt_Schematic.createSchematic();
    if (!outcome.schematicUuid) throw new Error('createSchematic returned no UUID');
    if (!(await eda.dmt_Project.waitForReady(outcome.projectUuid, 20000))) throw new Error('Tree not ready');
  }
  const schematic = await eda.dmt_Schematic.getSchematicInfo(outcome.schematicUuid);
  if (!schematic || schematic.page?.length !== 1) throw new Error('Expected exactly one initial page');
  outcome.documentUuid = schematic.page[0].uuid;
  outcome.parentBoardName = schematic.parentBoardName ?? null;
  outcome.sourceTarget = {projectId: outcome.projectUuid, schematicName: schematic.name, pageName: schematic.page[0].name};
  outcome.stage = 'open_document';
  const tab = await eda.dmt_EditorControl.openDocument(outcome.documentUuid);
  if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000))) throw new Error('Document not ready');
  const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (current?.parentProjectUuid !== outcome.projectUuid || current?.uuid !== outcome.documentUuid) {
    throw new Error('Created document is not the active target');
  }
  outcome.ok = true;
  outcome.stage = 'ready';
} catch (error) {
  outcome.error = String(error?.message ?? error);
}
return outcome;
