// Standalone JLCEDA CLI script. A start submits one job. A status call only reads.
const args = __CLI__.args;
const positive = n => Number.isFinite(n) && n > 0;
function check(ok, message) { if (!ok) throw new Error(message); }
async function guard(doc) {
  const active = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  check(doc?.uuid && doc.parentProjectUuid && active?.documentType === 3 &&
    active.uuid === doc.uuid && active.parentProjectUuid === doc.parentProjectUuid, 'Wrong active PCB/project');
}
async function source(doc) {
  await guard(doc);
  const value = await eda.sys_FileManager.getDocumentSource();
  await guard(doc);
  check(typeof value === 'string' && value.trim(), 'PCB source unavailable');
  return value;
}
function exactPattern(name) {
  check(typeof name === 'string' && name.trim() && !/[\r\n\u2028\u2029]/.test(name), 'Invalid net or pair name');
  return '/^' + name.replace(/[.*+?^$(){}|[\]\\/]/g, '\\$&') + '$/';
}
async function copper() {
  const rows = [];
  for (const [type, api] of [['line',eda.pcb_PrimitiveLine], ['arc',eda.pcb_PrimitiveArc], ['via',eda.pcb_PrimitiveVia]]) {
    for (const p of await api.getAll()) {
      const net = p.getState_Net();
      if (!net) continue;
      const row = {type, id:p.getState_PrimitiveId(), net};
      if (type === 'via') {
        Object.assign(row, {x:p.getState_X(), y:p.getState_Y(), diameter:p.getState_Diameter(), hole:p.getState_HoleDiameter()});
      } else {
        Object.assign(row, {layerId:p.getState_Layer(), widthMil:p.getState_LineWidth(),
          x1:p.getState_StartX(), y1:p.getState_StartY(), x2:p.getState_EndX(), y2:p.getState_EndY()});
        if (type === 'arc') row.angle = p.getState_ArcAngle();
      }
      check(typeof row.id === 'string' && row.id.length, 'Missing copper primitive ID');
      rows.push(row);
    }
  }
  return rows;
}
async function remaining(scope) {
  const counts = new Map([...scope].map(n => [n,0]));
  const seen = new Set();
  let cursor, total = 0;
  for (;;) {
    const page = await eda.pcb_Document.getRatlines({limit:200, ...(cursor ? {cursor} : {})});
    check(Array.isArray(page?.items) && typeof page.hasMore === 'boolean', 'Incomplete ratline readback');
    total += page.items.length;
    for (const line of page.items) {
      check(typeof line.net === 'string', 'Invalid ratline net');
      if (counts.has(line.net)) counts.set(line.net, counts.get(line.net) + 1);
    }
    if (!page.hasMore) {
      check(page.total === undefined || page.total === total, 'Ratline total changed');
      return Object.fromEntries(counts);
    }
    cursor = page.nextCursor;
    check(typeof cursor === 'string' && cursor && !seen.has(cursor), 'Invalid ratline cursor');
    seen.add(cursor);
  }
}
async function prepare() {
  const {baseline, plan, scopeNets, layerIds, pairGapsMil = {}} = args;
  const doc = baseline?.document;
  check(await source(doc) === baseline.source, 'PCB baseline changed');
  if (plan?.sourceSha256 !== undefined) {
    const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(baseline.source));
    const hash = Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2,'0')).join('');
    check(hash === plan.sourceSha256, 'Width plan belongs to another PCB snapshot');
  }
  const native = new Set((await eda.pcb_Net.getAllNetsName()).filter(n => n !== ''));
  check(Array.isArray(plan?.nets), 'Missing calculated width plan');
  const widths = new Map(plan.nets.map(row => [row.net,row]));
  check(widths.size === plan.nets.length && widths.size === native.size &&
    [...native].every(n => widths.has(n)), 'Width plan inventory differs from board');
  check(Array.isArray(scopeNets) && scopeNets.length && new Set(scopeNets).size === scopeNets.length, 'Invalid net scope');
  check(Array.isArray(layerIds) && layerIds.length && new Set(layerIds).size === layerIds.length, 'Invalid layer scope');
  const layers = await eda.pcb_Layer.getAllLayers();
  for (const id of layerIds) check(layers.some(l => l.id === id && l.type === 'SIGNAL' &&
    [1,2].includes(l.layerStatus) && l.locked === false), 'Layer unavailable: ' + id);
  const scope = new Set(scopeNets);
  const targets = scopeNets.map(net => {
    const row = widths.get(net);
    check(native.has(net) && positive(row?.widthMil), 'Unknown or unresolved net: ' + net);
    check(row.layerId == null || layerIds.includes(row.layerId), 'Plan layer unavailable: ' + net);
    return {net, widthMil:row.widthMil, layers: row.layerId == null ? layerIds : [row.layerId]};
  });
  const byNet = new Map(targets.map(t => [t.net,t]));
  const classes = targets.map(t => ({name:t.net, nets:[exactPattern(t.net)], width:t.widthMil,
    widths:[t.widthMil], neck:t.widthMil, layers:t.layers}));
  const pairClasses = [];
  const gapsUsed = new Set();
  const pairs = await eda.pcb_Drc.getAllDifferentialPairs();
  check(pairs && typeof pairs === 'object', 'Native differential pair inventory unavailable');
  for (const {name, positiveNet, negativeNet} of Object.values(pairs)) {
    check(typeof name === 'string' && positiveNet && negativeNet, 'Invalid native pair');
    if (!scope.has(positiveNet) && !scope.has(negativeNet)) continue;
    const p = byNet.get(positiveNet), n = byNet.get(negativeNet);
    const gap = Object.hasOwn(pairGapsMil,name) ? pairGapsMil[name] : undefined;
    check(p && n && p.widthMil === n.widthMil && positive(gap), 'Require both pair members, matched widths and confirmed gap: ' + name);
    const common = p.layers.filter(l => n.layers.includes(l));
    check(common.length, 'No shared routing layer for pair: ' + name);
    pairClasses.push({name,pairs:[exactPattern(positiveNet)],width:p.widthMil,gap,layers:common});
    gapsUsed.add(name);
  }
  check(Object.keys(pairGapsMil).every(n => gapsUsed.has(n)), 'Gap supplied for unknown/unselected pair');
  const config = {optimization:2, existingPrimitiveMode:'keep', engineConfig:{
    layers:layerIds.map(id => ({id})), keepExisting:true, classes,pairClasses,
    skipNets:[...native].filter(n => !scope.has(n)).map(exactPattern)
  }};
  return {doc,targets,config};
}
async function audit(receipt) {
  const expected = new Map(receipt.targets.map(t => [t.net,t]));
  const before = new Map(receipt.before.map(row => [row.type + ':' + row.id,row]));
  const after = await copper();
  const changes = [], violations = [];
  for (const row of after) {
    const key = row.type + ':' + row.id, old = before.get(key);
    if (old) {
      before.delete(key);
      if (JSON.stringify(row) !== JSON.stringify(old)) violations.push({reason:'existing copper changed',row,old});
      continue;
    }
    changes.push(row);
    const t = expected.get(row.net);
    if (!t) violations.push({reason:'outside authorized nets',row});
    else if (row.type !== 'via' && (!t.layers.includes(row.layerId) || !(Math.abs(t.widthMil - row.widthMil) <= 1e-6)))
      violations.push({reason:'unexpected layer or width',expected:t,row});
  }
  for (const row of before.values()) violations.push({reason:'existing copper removed',row});
  return {changes,violations,remainingRatlines:await remaining(expected.keys())};
}
let stage = args.action;
let receipt = args.receipt;
try {
  if (stage === 'status') {
    check(typeof receipt?.jobId === 'string' && receipt.jobId && Array.isArray(receipt.before) &&
      Array.isArray(receipt.targets) && receipt.targets.length, 'Missing start receipt');
    await guard(receipt.document);
    const status = await eda.pcb_Document.getAutoJobStatus(receipt.jobId);
    check(status?.jobId === receipt.jobId, 'Job status unavailable; do not resubmit');
    if (['running','queued'].includes(status.state)) return {ok:true,done:false,status};
    if (['failed','canceled'].includes(status.state)) return {ok:false,done:true,status};
    check(status.state === 'completed', 'Unknown job state');
    const checkpoint = await source(receipt.document);
    const result = await audit(receipt);
    check(await source(receipt.document) === checkpoint, 'PCB changed during routing audit');
    return {ok:status.partial !== true && result.violations.length === 0 &&
      Object.values(result.remainingRatlines).every(n => n === 0), done:true,status,...result};
  }
  check(stage === 'preview' || stage === 'start','Expected preview, start or status');
  const {doc,targets,config} = await prepare();
  if (stage === 'preview') return {ok:true,applied:false,config,targets};
  const before = await copper();
  check(await source(doc) === args.baseline.source,'PCB changed before submission');
  stage = 'submitting';
  const job = await eda.pcb_Document.startAutoRouting(config);
  check(typeof job?.jobId === 'string' && job.jobId, 'Submission returned no job ID; inspect before retry');
  receipt = {jobId:job.jobId,document:doc,targets,before};
  return {ok:true,done:false,receipt};
} catch (error) {
  return {ok:false,stage,error:String(error.message || error),jobId:receipt?.jobId,
    submissionUnknown:stage === 'submitting'};
}
