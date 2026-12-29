"""Build exact factory custom-parameter schemas from isolated SDK inventory.

The runtime compares every tuple's original name and label. A component name
alone never grants permission to translate user-defined menu choices.
"""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path


def canonical(tuplets):
    pairs = sorted(tuplets)
    if not pairs or len(pairs) > 4096:
        raise ValueError('Factory schema tuple count exceeds runtime limits')
    if len({name for name, label in pairs}) != len(pairs):
        raise ValueError('Duplicate parameter tuple name')
    parts = []
    for name, label in pairs:
        if not name or '\0' in name + label:
            raise ValueError('Invalid parameter schema')
        for index, value in enumerate((name, label)):
            encoded = value.encode('utf-8')
            if len(encoded) > (1024 if index == 0 else 4096):
                raise ValueError('Factory schema field exceeds runtime limit')
            parts.append(str(len(encoded)).encode('ascii') + b':' + encoded)
    return b''.join(parts)


def build(metadata, destination):
    data = json.loads(metadata.read_text('utf-8'))
    if data.get('errors') or len(data['components']) != data['catalogCount']:
        raise ValueError('Factory inventory is incomplete')
    schemas = set()
    for component in data['components']:
        tuples = component['tuplets']
        if tuples:
            schema = canonical(tuples)
            if len(schema) > 65536:
                raise ValueError('Factory schema exceeds runtime limit')
            schemas.add(schema)
    if not schemas:
        raise ValueError('Factory inventory contains no usable custom-parameter schemas')
    destination.write_text('TDCH_FACTORY_UI_V1\n' + ''.join(
        value.hex() + '\n' for value in sorted(schemas)), encoding='ascii', newline='\n')
    print(json.dumps({'components': len(data['components']), 'distinctSchemas': len(schemas)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    build(args.metadata, args.output)
