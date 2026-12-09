// Apply an observed placement plan without changing nets, identities or locks.
// Coordinates are API data-origin mil. No automatic placement or routing.
const args = __CLI__.args;
if (args.coordinateSystem !== 'data-mil' || typeof args.apply !== 'boolean' ||
    !Array.isArray(args.moves) || !args.moves.length)
  throw new Error('Require coordinateSystem:data-mil, apply:boolean and nonempty moves');
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (current?.documentType !== 3) throw new Error('Activate the intended PCB first');
const fields = {primitiveId: 'PrimitiveId', designator: 'Designator', uniqueId: 'UniqueId',
  component: 'Component', footprint: 'Footprint', layer: 'Layer', x: 'X', y: 'Y',
  rotation: 'Rotation', primitiveLock: 'PrimitiveLock'};
const canonical = value => JSON.stringify(sort(value));
function sort(value) {
  if (Array.isArray(value)) return value.map(sort);
  if (value && typeof value === 'object')
    return Object.fromEntries(Object.keys(value).sort().map(k => [k, sort(value[k])]));
  return value;
}
function placement(c) {
  if (!c) throw new Error('Component no longer exists');
  return Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, c['getState_' + v]() ?? null]));
}
async function padNets(id) {
  const pads = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  if (!Array.isArray(pads)) throw new Error('Pad readback unavailable');
  return pads.map(p => [p.getState_PrimitiveId(), p.getState_PadNumber(), p.getState_Net() ?? null])
    .sort((a, b) => canonical(a).localeCompare(canonical(b)));
}
async function guard() {
  const active = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (active?.uuid !== current.uuid || active.parentProjectUuid !== current.parentProjectUuid)
    throw new Error('Active document changed');
}
let stage = 'preflight';
const changed = [], attempts = [], nets = new Map(), seen = new Set();
try {
  for (const move of args.moves) {
    const b = move?.before, a = move?.after;
    if (!b || !a || typeof b.primitiveId !== 'string' || !b.primitiveId || seen.has(b.primitiveId) ||
        canonical(Object.keys(b).sort()) !== canonical(Object.keys(fields).sort()))
      throw new Error('Each before must be a complete, unique placement from read-pcb');
    if (b.primitiveLock !== false) throw new Error('Locked or unknown-lock components require a separate decision');
    if (!b.footprint) throw new Error('Resolve the footprint before placement');
    if (!Object.keys(a).length || Object.keys(a).some(k => !['x', 'y', 'rotation', 'layer'].includes(k)) ||
        Object.values(a).some(v => !Number.isFinite(v)) ||
        ('layer' in a && ![1, 2].includes(a.layer)))
      throw new Error('after only accepts finite x/y/rotation and top/bottom layer 1/2');
    seen.add(b.primitiveId);
    await guard();
    const actual = placement(await eda.pcb_PrimitiveComponent.get(b.primitiveId));
    if (canonical(actual) !== canonical(b)) throw new Error('Placement baseline changed: ' + b.primitiveId);
    nets.set(b.primitiveId, await padNets(b.primitiveId));
  }
  if (!args.apply) return {ok: true, applied: false, count: args.moves.length, document: current};
  for (const move of args.moves) {
    const id = move.before.primitiveId;
    stage = 'recheck';
    await guard();
    if (canonical(placement(await eda.pcb_PrimitiveComponent.get(id))) !== canonical(move.before) ||
        canonical(await padNets(id)) !== canonical(nets.get(id)))
      throw new Error('Component or pad nets changed before write: ' + id);
    stage = 'modify';
    attempts.push(id); // A throw may follow a partial editor change.
    await eda.pcb_PrimitiveComponent.modify(id, move.after);
    stage = 'readback';
    await guard();
    const actual = placement(await eda.pcb_PrimitiveComponent.get(id));
    if (canonical(actual) !== canonical({...move.before, ...move.after}) ||
        canonical(await padNets(id)) !== canonical(nets.get(id)))
      throw new Error('Placement or pad-net readback mismatch: ' + id);
    changed.push(actual);
  }
  return {ok: true, applied: true, changed, attempts, document: current,
          scope: 'Specified positions applied and pad nets preserved. Check clearance, body geometry, routability and save.'};
} catch (error) {
  return {ok: false, stage, changed, attempts, document: current,
          error: {name: error.name, message: error.message},
          recovery: 'Partial changes may exist. Read back; do not replay the whole plan or overwrite user edits.'};
}
