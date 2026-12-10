// Execute approved straight-segment paths in API data-origin mil.
// Bind to the same complete read-pcb snapshot used to plan the paths.
const args = __CLI__.args;
const baseline = args.baseline;
const attempts = [], verified = [], segments = [];
let stage = 'baseline', expectedSource = baseline?.source;

function ensure(condition, message) {
  if (!condition) throw new Error(message);
}
async function checkDocument() {
  const active = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  const intended = baseline?.document;
  ensure(intended?.documentType === 3 && intended.uuid && intended.parentProjectUuid &&
    active?.documentType === 3 && active.uuid === intended.uuid &&
    active.parentProjectUuid === intended.parentProjectUuid, 'Wrong active PCB or project');
}
async function readSource() {
  await checkDocument();
  const source = await eda.sys_FileManager.getDocumentSource();
  await checkDocument();
  ensure(typeof source === 'string' && source.trim(), 'PCB source unavailable');
  return source;
}
async function checkSource() {
  ensure(await readSource() === expectedSource, 'PCB changed; inspect and replan from the current source');
}
function geometryKey(layerId, start, end) {
  const points = [start, end].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  return JSON.stringify([layerId, ...points]);
}
function validPoint(point) {
  return Array.isArray(point) && point.length === 2 && point.every(Number.isFinite);
}
function readLine(line) {
  return {
    id: line.getState_PrimitiveId(), net: line.getState_Net(), layerId: line.getState_Layer(),
    start: [line.getState_StartX(), line.getState_StartY()],
    end: [line.getState_EndX(), line.getState_EndY()], widthMil: line.getState_LineWidth(),
  };
}
function matches(line, segment) {
  return line.net === segment.net && line.widthMil === segment.widthMil &&
    geometryKey(line.layerId, line.start, line.end) === geometryKey(segment.layerId, segment.start, segment.end);
}
try {
  await checkSource();
  stage = 'preflight';
  ensure(args.coordinateSystem === 'data-mil' && typeof args.apply === 'boolean',
    'Require coordinateSystem:data-mil and apply:boolean');
  ensure(Array.isArray(args.allowedNets) && args.allowedNets.length, 'Require the authorized nets');
  ensure(Array.isArray(args.widthPlan?.nets) && Array.isArray(args.routes) && args.routes.length,
    'Require widthPlan.nets and nonempty routes');
  if ('sourceSha256' in args.widthPlan) {
    const hash = args.widthPlan.sourceSha256;
    ensure(typeof hash === 'string' && /^[a-f0-9]{64}$/i.test(hash), 'Invalid width plan sourceSha256');
    ensure(typeof globalThis.crypto?.subtle?.digest === 'function' && typeof TextEncoder === 'function',
      'This host cannot verify the width plan source SHA-256');
    const bytes = new TextEncoder().encode(expectedSource);
    const digest = await globalThis.crypto.subtle.digest('SHA-256', bytes);
    const actual = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
    ensure(actual === hash.toLowerCase(), 'Width plan source SHA-256 differs from this PCB snapshot');
  }
  const widths = new Map();
  for (const row of args.widthPlan.nets) {
    ensure(typeof row?.net === 'string' && row.net.trim() && !widths.has(row.net),
      'Each width plan entry needs a unique net');
    widths.set(row.net, row);
  }
  const nativeNets = new Set(await eda.pcb_Net.getAllNetsName());
  const allowed = new Set(args.allowedNets);
  const layers = await eda.pcb_Layer.getAllLayers();
  const available = new Set(layers.filter(l => l.type === 'SIGNAL' &&
    [1, 2].includes(l.layerStatus) && l.locked === false).map(l => l.id));
  const existing = new Map();
  for (const primitive of await eda.pcb_PrimitiveLine.getAll()) {
    const line = readLine(primitive);
    const key = geometryKey(line.layerId, line.start, line.end);
    const occupants = existing.get(key) || [];
    occupants.push(line);
    existing.set(key, occupants);
  }
  const planned = new Set();
  for (const route of args.routes) {
    const {net, layerId, points} = route;
    ensure(allowed.has(net) && nativeNets.has(net), 'Unknown or unauthorized PCB net: ' + net);
    const row = widths.get(net);
    ensure(Number.isFinite(row?.widthMil) && row.widthMil > 0, 'Width unresolved: ' + net);
    ensure(Number.isInteger(layerId) && available.has(layerId) &&
      (row.layerId == null || row.layerId === layerId), 'Layer unavailable or outside width plan: ' + net);
    ensure(Array.isArray(points) && points.length >= 2 && points.every(validPoint),
      'Require at least two finite [x,y] points per path');
    for (let index = 1; index < points.length; index++) {
      const start = points[index - 1], end = points[index];
      ensure(start[0] !== end[0] || start[1] !== end[1], 'Zero-length segment: ' + net);
      const key = geometryKey(layerId, start, end);
      ensure(!planned.has(key), 'Duplicate path geometry: ' + net);
      planned.add(key);
      const segment = {net, layerId, start, end, widthMil: row.widthMil};
      const occupants = existing.get(key);
      if (occupants) {
        ensure(occupants.length === 1 && matches(occupants[0], segment),
          'Existing line conflicts with planned geometry: ' + net);
        segment.existingId = occupants[0].id;
        ensure(typeof segment.existingId === 'string' && segment.existingId, 'Existing line ID unavailable');
      }
      segments.push(segment);
    }
  }
  await checkSource();
  if (!args.apply) return {ok: true, applied: false, segments};
  for (const segment of segments) {
    stage = 'recheck';
    await checkSource();
    let id = segment.existingId;
    if (!id) {
      stage = 'create';
      const attempt = {net: segment.net, layerId: segment.layerId, start: segment.start, end: segment.end};
      attempts.push(attempt);
      const line = await eda.pcb_PrimitiveLine.create(segment.net, segment.layerId,
        ...segment.start, ...segment.end, segment.widthMil);
      id = line?.getState_PrimitiveId();
      ensure(typeof id === 'string' && id, 'Missing native ID after line creation');
      attempt.id = id;
    }
    stage = 'readback';
    await checkDocument();
    const actual = readLine(await eda.pcb_PrimitiveLine.get(id));
    ensure(actual.id === id && matches(actual, segment), 'Native line readback mismatch: ' + id);
    verified.push({...actual, reused: Boolean(segment.existingId)});
    if (!segment.existingId) expectedSource = await readSource();
  }
  await checkSource();
  return {ok: true, applied: true, verified, attempts};
} catch (error) {
  return {ok: false, stage, verified, attempts, error: {message: error.message},
    recovery: attempts.length ? 'Inspect attempted segments and PCB source before continuing.' : 'Review preflight and current PCB.'};
}
