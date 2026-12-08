"""Inspect the shipped native snapshot without changing or importing it into EDA."""
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path(__file__).resolve().parents[1]
archive = ROOT / 'native/boat-controller-20261204.epro'
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None, 'ZIP integrity failure'
    names = set(z.namelist())
    assert len(names) == len(z.infolist()), 'Duplicate archive entries'
    assert all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts for n in names)
    project = json.loads(z.read('project.json'))
    for key, directory, suffix in [('symbols', 'SYMBOL', 'esym'), ('footprints', 'FOOTPRINT', 'efoo')]:
        for uuid in project[key]:
            assert f'{directory}/{uuid}.{suffix}' in names, f'Missing library object: {uuid}'
    for board in project['boards'].values():
        sch = project['schematics'][board['schematic']]
        for sheet in sch['sheets']:
            assert f'SHEET/{board["schematic"]}/{sheet["id"]}.esch' in names
        assert f'PCB/{board["pcb"]}.epcb' in names
    for device in project['devices'].values():
        for attr, registry in [('Symbol', 'symbols'), ('Footprint', 'footprints')]:
            value = device.get('attributes', {}).get(attr)
            if value:
                assert value in project[registry], f'Missing {attr} reference: {value}'
    counts = {}
    u902 = None
    for name in sorted(names):
        if not name.endswith(('.esch', '.epcb', '.esym', '.efoo', '.epan')):
            continue
        rows = [json.loads(line) for line in z.read(name).decode('utf-8-sig').splitlines() if line.strip()]
        assert rows and rows[0][0] == 'DOCTYPE', name
        if name.endswith(('.esch', '.epcb')):
            counts[name.split('/')[0]] = dict(Counter(row[0] for row in rows))
        if name.endswith('.esch'):
            attrs = {}
            for row in rows:
                if row[0] == 'ATTR':
                    attrs.setdefault(row[2], {})[row[3]] = row[4]
            for item in attrs.values():
                if item.get('Designator') == 'U902':
                    u902 = project['devices'][item['Device']]['attributes']['Manufacturer Part']
    assert u902 == 'TPS563201DDCR', f'Unexpected U902: {u902}'
result = {
    'archive': archive.relative_to(ROOT).as_posix(),
    'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
    'archive_entries': len(names), 'u902': u902, 'object_counts': counts,
    'status': 'passed',
    'scope': 'ZIP, JSON lines, document/library references and U902 identity only; not EDA import, ERC, DRC, 3D availability or manufacturing acceptance',
}
(ROOT/'reports').mkdir(exist_ok=True)
(ROOT/'reports/native-archive-check.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
