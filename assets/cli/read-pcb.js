// Native readback, including physical pad nets and ALL ratline pages.
// This collects evidence; it deliberately does not declare routing readiness.
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (current?.documentType !== 3) throw new Error('Activate the intended PCB first');
let stage = 'source';
const snapshot = {document: current};
try {
  const source = await eda.sys_FileManager.getDocumentSource();
  if (typeof source !== 'string' || !source.trim()) throw new Error('PCB source is missing');
  snapshot.source = source;
  stage = 'components';
  const components = await eda.pcb_PrimitiveComponent.getAll();
  if (!Array.isArray(components) || !components.length) throw new Error('PCB contains no components');
  snapshot.components = [];
  for (const c of components) {
    const fields = {primitiveId: 'PrimitiveId', designator: 'Designator', uniqueId: 'UniqueId',
      component: 'Component', footprint: 'Footprint', layer: 'Layer', x: 'X', y: 'Y',
      rotation: 'Rotation', primitiveLock: 'PrimitiveLock'};
    const placement = Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, c['getState_' + v]() ?? null]));
    if (!placement.primitiveId) throw new Error('Component primitive ID is missing');
    const pads = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(placement.primitiveId);
    if (!Array.isArray(pads)) throw new Error('Pad readback is unavailable');
    snapshot.components.push({placement, pads: pads.map(p => ({
      primitiveId: p.getState_PrimitiveId(), parentId: p.getState_ParentComponentPrimitiveId(),
      number: p.getState_PadNumber(), net: p.getState_Net() ?? null,
      x: p.getState_X(), y: p.getState_Y(), layer: p.getState_Layer(),
      rotation: p.getState_Rotation(), shape: p.getState_Pad(), hole: p.getState_Hole() ?? null
    }))});
  }
  stage = 'netlist';
  snapshot.netlist = JSON.parse(await eda.pcb_Net.getNetlist('JLCEDA'));
  if (!snapshot.netlist?.components || !Object.keys(snapshot.netlist.components).length)
    throw new Error('PCB netlist contains no components');
  stage = 'rules';
  snapshot.rules = await eda.pcb_Drc.getCurrentRuleConfiguration();
  if (!snapshot.rules || typeof snapshot.rules !== 'object' || !Object.keys(snapshot.rules).length)
    throw new Error('Rule configuration is missing or empty');
  stage = 'ratlines';
  snapshot.ratlines = [];
  const cursors = new Set();
  let cursor;
  for (let pageNumber = 0; ; pageNumber++) {
    if (pageNumber >= 1000) throw new Error('Ratline page limit reached; snapshot is incomplete');
    const page = await eda.pcb_Document.getRatlines({limit: 200, ...(cursor ? {cursor} : {})});
    if (!page || !Array.isArray(page.items) || typeof page.hasMore !== 'boolean')
      throw new Error('Invalid ratline page');
    snapshot.ratlines.push(...page.items);
    if (!page.hasMore) {
      if (page.total !== undefined && page.total !== snapshot.ratlines.length)
        throw new Error('Ratline total differs from the collected items');
      break;
    }
    if (typeof page.nextCursor !== 'string' || !page.nextCursor || cursors.has(page.nextCursor))
      throw new Error('Ratline pagination did not advance');
    cursor = page.nextCursor;
    cursors.add(cursor);
  }
  stage = 'drc';
  snapshot.drc = await eda.pcb_Drc.checkDetailed({includeGroups: true});
  const drc = snapshot.drc;
  if (!drc || !['passed', 'failed'].includes(drc.state) || drc.failedItems !== 0 ||
      !Array.isArray(drc.violations) || drc.totalCount !== drc.violations.length)
    throw new Error('DRC is incomplete; do not treat it as zero violations');
  stage = 'snapshot-consistency';
  const active = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (active?.uuid !== current.uuid || active.parentProjectUuid !== current.parentProjectUuid ||
      await eda.sys_FileManager.getDocumentSource() !== source)
    throw new Error('PCB changed during readback; capture a new snapshot');
  return {ok: true, ...snapshot,
          scope: 'Complete readback, not electrical, placement or persistence approval. Classify every DRC violation.'};
} catch (error) {
  return {ok: false, stage, ...snapshot, error: {name: error.name, message: error.message},
          scope: 'Partial readback; missing evidence is not a pass.'};
}
