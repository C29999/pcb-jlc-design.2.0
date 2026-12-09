// Read-only exact lookup. Run inside the existing lceda_cli.py target guard.
// Identity matches do not certify pin/pad mapping or electrical suitability.
const parts = __CLI__.args?.parts;
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const fields = ['lcsc', 'mpn', 'manufacturer', 'device_uuid', 'library_uuid',
  'symbol_uuid', 'symbol_library_uuid', 'footprint_uuid', 'footprint_library_uuid'];
const scope = 'Cached identity and listed properties only; no placement, pin/pad, electrical or persistence validation.';
if (!Array.isArray(parts) || parts.length === 0) {
  return {ok: false, stage: 'input', error: 'parts must be a nonempty array', scope};
}
const unique = new Map();
for (const part of parts) {
  if (!object(part) || fields.some(key => typeof part[key] !== 'string' || !part[key].trim()) ||
      !/^C\d+$/.test(part.lcsc) || !object(part.expected_properties) ||
      Object.keys(part.expected_properties).length === 0 ||
      Object.values(part.expected_properties).some(value => typeof value !== 'string' || !value.trim())) {
    return {ok: false, stage: 'input', error: 'Each part needs exact identity fields and nonempty expected_properties', scope};
  }
  const signature = JSON.stringify([
    ...fields.map(key => part[key]),
    Object.entries(part.expected_properties).sort(([a], [b]) => a.localeCompare(b)),
  ]);
  const previous = unique.get(part.lcsc);
  if (previous && previous.signature !== signature) {
    return {ok: false, stage: 'input', error: 'Conflicting expectations for ' + part.lcsc, scope};
  }
  unique.set(part.lcsc, {part, signature});
}
async function lookup(part) {
  try {
    const device = await eda.lib_Device.getByLcscIds(part.lcsc);
    if (!object(device) || !object(device.otherProperty)) {
      return {lcsc: part.lcsc, ok: false, status: 'missing_or_unsupported_response'};
    }
    const props = device.otherProperty;
    const actual = {
      lcsc: props['Supplier Part'], mpn: props['Manufacturer Part'], manufacturer: props.Manufacturer,
      device_uuid: device.uuid, library_uuid: device.libraryUuid,
      symbol_uuid: device.symbol?.uuid, symbol_library_uuid: device.symbol?.libraryUuid,
      footprint_uuid: device.footprint?.uuid, footprint_library_uuid: device.footprint?.libraryUuid,
    };
    const mismatches = [];
    function check(field, expected, observed) {
      if (expected !== observed) mismatches.push({field, expected, actual: observed ?? null});
    }
    for (const key of fields) check(key, part[key], actual[key]);
    check('symbolUuid', part.symbol_uuid, device.symbolUuid);
    check('footprintUuid', part.footprint_uuid, device.footprintUuid);
    for (const [key, value] of Object.entries(part.expected_properties)) {
      check('property.' + key, value, props[key]);
    }
    if (mismatches.length) return {lcsc: part.lcsc, ok: false, status: 'catalog_mismatch', mismatches};
    return {lcsc: part.lcsc, ok: true, status: 'identity_match', device};
  } catch (error) {
    return {lcsc: part.lcsc, ok: false, status: 'lookup_error', error: String(error?.message ?? error)};
  }
}
const selected = [...unique.values()].map(item => item.part);
const results = [];
for (let offset = 0; offset < selected.length; offset += 4) {
  results.push(...await Promise.all(selected.slice(offset, offset + 4).map(lookup)));
}
return {ok: results.every(item => item.ok), stage: 'lookup', requestedCount: parts.length,
  uniqueCount: selected.length, results, scope};
