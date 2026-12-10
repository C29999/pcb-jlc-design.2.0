// Install native Track defaults for interactive routing. All width-plan values are mil.
const {apply, baseline, plan, scopeNets} = __CLI__.args;
const drc = eda.pcb_Drc;
const changes = [];
const attempted = [];
let stage = 'preflight';
const clone = value => JSON.parse(JSON.stringify(value));
function check(condition, message) { if (!condition) throw new Error(message); }
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}
const equal = (a, b) => JSON.stringify(canonical(a)) === JSON.stringify(canonical(b));
const near = (a, b) => Math.abs(a - b) <= 1e-9;
async function guard() {
  const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  check(doc?.documentType === 3 && baseline?.document?.documentType === 3 &&
    doc.uuid && doc.uuid === baseline.document.uuid && doc.parentProjectUuid &&
    doc.parentProjectUuid === baseline.document.parentProjectUuid, 'Wrong PCB or project');
}
async function readState() {
  await guard();
  const rules = await drc.getCurrentRuleConfiguration();
  const bindings = await drc.getNetRules();
  await guard();
  check(rules?.config?.Physics?.Track && Array.isArray(bindings), 'Track rules unavailable');
  return {rules, bindings};
}
async function checkSource() {
  await guard();
  check(typeof baseline.source === 'string' && baseline.source.trim() &&
    await eda.sys_FileManager.getDocumentSource() === baseline.source, 'Stale PCB source');
  await guard();
}
try {
  check(typeof apply === 'boolean' && Array.isArray(scopeNets) && scopeNets.length &&
    new Set(scopeNets).size === scopeNets.length, 'Require apply and a unique nonempty net scope');
  await checkSource();
  if (plan?.sourceSha256 !== undefined) {
    const bytes = new TextEncoder().encode(baseline.source);
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
    check(hex === plan.sourceSha256, 'Width plan belongs to a different PCB source');
  }
  const native = new Set(await eda.pcb_Net.getAllNetsName());
  const allRows = new Map();
  for (const row of plan.nets) {
    check(typeof row.net === 'string' && row.net.trim() && !allRows.has(row.net), 'Invalid or duplicate net');
    allRows.set(row.net, row);
  }
  const selected = new Map(scopeNets.map(net => {
    const row = allRows.get(net);
    check(native.has(net) && Number.isFinite(row?.widthMil) && row.widthMil > 0, 'Unresolved or unknown net: ' + net);
    return [net, row];
  }));
  const layers = (await eda.pcb_Layer.getAllLayers()).filter(l =>
    l.type === 'SIGNAL' && [1, 2].includes(l.layerStatus)).map(l => l.id);
  check(layers.length > 0, 'No active signal layers');
  const before = await readState();
  const next = clone(before);
  const tracks = next.rules.config.Physics.Track;
  const defaults = Object.entries(tracks).filter(([, rule]) => rule.isSetDefault === true);
  check(defaults.length === 1, 'Ambiguous default Track rule');
  const defaultName = defaults[0][0];
  function getRuleName(binding) {
    const name = binding == null || binding === 'default' ? defaultName : binding;
    check(Object.hasOwn(tracks, name), 'Missing Track definition: ' + name);
    return name;
  }
  function widthRule(binding, row) {
    const baseName = getRuleName(binding);
    const rule = clone(tracks[baseName]);
    const unit = String(rule.unit).toLowerCase();
    check(['mm', 'mil'].includes(unit), 'Unsupported Track unit: ' + unit);
    const width = row.widthMil * (unit === 'mm' ? 0.0254 : 1);
    const form = rule.form;
    check(form?.data && [0, 1].includes(form.status), 'Unsupported Track form: ' + baseName);
    const targetLayers = row.layerId == null ? layers : [row.layerId];
    check(targetLayers.every(id => layers.includes(id)), 'Width plan layer unavailable for ' + row.net);
    const shared = form.status === 1;
    const cellFor = id => form.data[shared ? '1' : id];
    for (const id of targetLayers) {
      const cell = cellFor(id);
      check(cell && [cell.minValue, cell.defaultValue, cell.maxValue].every(Number.isFinite),
        'Incomplete native Track limits for ' + row.net + ' on layer ' + id);
      check(width >= cell.minValue - 1e-9 && width <= cell.maxValue + 1e-9,
        'Width outside existing Track limits for ' + row.net + ' on layer ' + id);
    }
    if (targetLayers.every(id => near(cellFor(id).defaultValue, width))) return baseName;
    if (row.kind === 'signal' && row.method === 'ordinary signal / fab minimum' &&
        baseName !== defaultName && !baseName.startsWith('PCB_WIDTH_')) {
      throw new Error('Review existing dedicated Track rule for ' + row.net + ': ' + baseName);
    }
    // Shared-layer rules store one row keyed by "1". Expand only for a layer-specific change.
    if (shared && row.layerId != null && layers.length > 1) {
      const common = form.data['1'];
      for (const id of layers) form.data[id] = clone(common);
      form.status = 0;
    }
    for (const id of targetLayers) form.data[form.status === 1 ? '1' : id].defaultValue = width;
    rule.isSetDefault = false;
    const stem = 'PCB_WIDTH_' + row.widthMil + 'mil_' + (row.layerId == null ? 'all' : 'L' + row.layerId);
    let name = stem;
    for (let seq = 2; Object.hasOwn(tracks, name); seq++) {
      rule.editName = name;
      if (equal(tracks[name], rule)) return name;
      name = stem + '_' + seq;
    }
    rule.editName = name;
    tracks[name] = rule;
    return name;
  }
  const covered = new Set();
  for (const entry of next.bindings) {
    const group = entry.type === 'netClass';
    if (!group && entry.type !== 'net') continue;
    const members = group ? entry.sub : [entry];
    check(Array.isArray(members), 'Invalid net class members');
    const targets = new Set();
    for (const member of members) {
      const row = selected.get(member.name);
      if (!row) continue;
      check(!covered.has(row.net), 'Ambiguous network binding: ' + row.net);
      covered.add(row.net);
      const baseName = getRuleName(entry.Track);
      const target = widthRule(entry.Track, row);
      // A class rule is authoritative. A divergent stored member rule may represent a separate constraint.
      if (group && member.Track != null && member.Track !== 'default') {
        check(getRuleName(member.Track) === baseName || getRuleName(member.Track) === target,
          'Conflicting member Track binding: ' + row.net);
      }
      targets.add(target);
      changes.push({net: row.net, widthMil: row.widthMil, layers: row.layerId == null ? layers : [row.layerId],
        previousRule: baseName, rule: target});
    }
    if (!targets.size) continue;
    check(targets.size === 1, 'Class members require different Track defaults: ' + entry.name);
    const [target] = targets;
    if (target === getRuleName(entry.Track) &&
        (!group || members.every(m => getRuleName(m.Track) === target))) continue;
    check(!group || members.every(m => selected.has(m.name)), 'Partial net class change: ' + entry.name);
    entry.Track = target;
    if (group) for (const member of members) member.Track = target;
  }
  check(covered.size === selected.size, 'Missing selected networks in native bindings');
  const configChanged = !equal(before.rules, next.rules);
  const bindingsChanged = !equal(before.bindings, next.bindings);
  const assertState = async expected => check(equal(await readState(), expected), 'Native rule state changed or readback mismatch');
  await checkSource();
  await assertState(before);
  if (!apply) return {ok: true, applied: false, configChanged, bindingsChanged, changes};

  if (configChanged) {
    stage = 'write-definitions';
    attempted.push(stage);
    check(await drc.overwriteCurrentRuleConfiguration(next.rules.config) === true, 'Track definition write not acknowledged');
  }
  stage = 'verify-definitions';
  await assertState({rules: next.rules, bindings: before.bindings});
  if (bindingsChanged) {
    stage = 'write-bindings';
    attempted.push(stage);
    check(await drc.overwriteNetRules(next.bindings) === true, 'Net binding write not acknowledged');
  }
  stage = 'verify-bindings';
  await assertState(next);
  return {ok: true, applied: true, configChanged, bindingsChanged, changes, attempted};
} catch (error) {
  return {ok: false, stage, attempted, changes, error: error.message};
}
