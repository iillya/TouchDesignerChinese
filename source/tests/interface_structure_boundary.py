"""Check one shared profile on real inert images, plus independent old bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from inspect_host import PE

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--probe', type=Path, required=True)
parser.add_argument('--old-core', type=Path, required=True)
parser.add_argument('--new-core', type=Path, required=True)
parser.add_argument('--profile', type=Path, required=True)
parser.add_argument('--legacy-profile', type=Path, required=True)
parser.add_argument('--root', type=Path, required=True)
args = parser.parse_args()
args.root.mkdir(parents=True, exist_ok=False)
rows = args.profile.read_text('ascii').splitlines()
legacy = args.legacy_profile.read_text('ascii').splitlines()
roles = [13, 27, 29, 30, 38, 48, 53, 63, 64, 65, 66, 70]
assert len(rows) == len(legacy) == 84
assert [i for i, row in enumerate(rows) if row == '@derive-v1'] == roles
results = []


def probe(name, host, profile, expected):
    output = args.root / (name + '.json')
    completed = subprocess.run([str(args.probe), str(host), str(profile), str(output)],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
    result = json.loads(output.read_text('utf-8')) if output.exists() else None
    assert completed.returncode == expected, (name, completed.returncode, completed.stdout, result)
    if result:
        assert result['readOnly'] and result['passed'] == (expected == 0), (name, result)
    results.append({'case': name, 'exit': completed.returncode, 'report': str(output) if result else None})
    return result


shared_old = probe('old-shared', args.old_core, args.profile, 0)
shared_new = probe('new-shared', args.new_core, args.profile, 0)
legacy_old = probe('old-legacy-assertions', args.old_core, args.legacy_profile, 0)
assert shared_old['resolved'] == legacy_old['resolved']
# The independently preserved old complete byte signatures must identify every
# derived function exactly, catching selection of another legitimate override.
pe = PE(args.old_core)
section = next(s for s in pe.sections if s['name'] == '.text')
code = pe.data[section['raw']:section['raw'] + section['size']]


def reference(index):
    expression = b''.join(b'.' if token == '??' else re.escape(bytes([int(token, 16)]))
                          for token in legacy[index].split())
    found = list(re.finditer(expression, code, re.DOTALL))
    assert len(found) == 1, (index, len(found))
    return section['rva'] + found[0].start()


for name, index in {'table-layout': 13, 'ascii-draw': 27, 'choice-draw': 29, 'choice-binding': 30,
                    'paragraph-record': 38, 'node-viewer-draw': 53, 'font-getter': 63,
                    'default-font': 64, 'font-constructor': 65, 'font-destructor': 66, 'font-update': 70}.items():
    assert shared_old['resolved'][name] == reference(index), name
panel = next(table for table in pe.vtables(r'^\.\?AVPAN_Top@@$', max_methods=512)
             if table['rva'] == shared_old['resolved']['panel-tooltip-table'])
assert any(method['rva'] == reference(48) for method in panel['methods'])
assert shared_old['resolved']['font-object-size'] == 0x168
assert shared_new['resolved']['font-object-size'] == 0x198

for label, host in [('old', args.old_core), ('new', args.new_core)]:
    for role in roles:
        altered = rows.copy()
        altered[role] = 'FE ' + ' '.join(legacy[role].split()[1:])
        profile = args.root / f'{label}-bad-assertion-{role}.sig'
        profile.write_text('\n'.join(altered) + '\n', 'ascii')
        probe(f'{label}-bad-assertion-{role}', host, profile, 5)
    for role, value in [(0, '@derive-v1'), (82, '@derive-v1')] + [
            (role, value) for role in roles for value in ('@derive', '@derive-v2', '@derive-v1 extra', '')]:
        name = f'{label}-malformed-{len(results)}'
        altered = rows.copy()
        altered[role] = value
        profile = args.root / (name + '.sig')
        profile.write_text('\n'.join(altered) + '\n', 'ascii')
        probe(name, host, profile, 4)
summary = {'sharedProfileSHA256': hashlib.sha256(args.profile.read_bytes()).hexdigest(),
           'oldCoreSHA256': hashlib.sha256(args.old_core.read_bytes()).hexdigest(),
           'newCoreSHA256': hashlib.sha256(args.new_core.read_bytes()).hexdigest(),
           'hostEntryPointsExecuted': False, 'checks': len(results), 'results': results}
(args.root / 'summary.json').write_text(json.dumps(summary, indent=2), 'utf-8')
print(f"{len(results)} real-image structural boundary checks passed; shared profile; no host code executed")
