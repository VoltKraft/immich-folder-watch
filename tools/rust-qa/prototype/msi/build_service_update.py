"""Bind the current native x64 kit to the isolated service upgrade trial."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import zipfile


HERE = Path(__file__).resolve().parent
BASE = '828db2ed75ff5488b37a4963532649b1e724fd0a0c702aff86d0bffd04910120'


def load_base():
    path = HERE / 'build.py'
    if hashlib.sha256(path.read_bytes()).hexdigest() != BASE:
        raise ValueError('Different service installer base recipe')
    spec = importlib.util.spec_from_file_location('service_msi_base', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = load_base()
FILES, EXES, digest = base.FILES, base.EXES, base.digest
WIX, UTIL = base.WIX, base.UTIL


def service_inventory(record):
    """Recognize the archived packaging flag or the current offline kit's explicit file bindings."""
    inventory = record['inventory']
    if 'standardPackaging' in inventory:
        return inventory['standardPackaging'] is True
    files = record.get('entries', {})
    inputs = record.get('compilerInputs', {})
    return (set(inventory) == {'sha256', 'boundPrograms'}
            and record.get('comparison') == 'two portable assemblies from one compiler pair'
            and set(files) == FILES - {'SHA256SUMS'}
            and all(re.fullmatch('[a-f0-9]{64}', value) for value in [*files.values(), inventory['sha256']])
            and inventory['boundPrograms'] == {stem + '.exe': files[stem + '.exe'] for stem in EXES}
            and set(inputs) == {'desktop', 'worker'}
            and all(re.fullmatch('sha256:[a-f0-9]{64}', row.get('digest', '')) for row in inputs.values()))


def verify_service_notices(path, record):
    with zipfile.ZipFile(path) as notices:
        if notices.namelist().count('portable.spdx.json') != 1:
            raise ValueError('Expected one portable SPDX inventory')
        data = notices.read('portable.spdx.json')
    expected = record['inventory']
    if hashlib.sha256(data).hexdigest() != expected['sha256']:
        raise ValueError('The portable SPDX digest differs from the original receipt')
    document = json.loads(data)
    observed = [(row['name'], item['checksumValue']) for row in document['packages']
                if row['name'] in expected['boundPrograms'] for item in row.get('checksums', [])
                if item['algorithm'] == 'SHA256']
    if (document['name'] != 'immich-folder-watch-windows-x64-' + record['revision']
            or sorted(observed) != sorted(expected['boundPrograms'].items())):
        raise ValueError('The portable SPDX inventory identifies a different service successor')


def service_package(authorization):
    receipt, pin = authorization
    if not re.fullmatch('[a-f0-9]{64}', pin) or digest(receipt) != pin:
        raise ValueError('Expected the Windows portable package receipt pinned on the private test media.')
    record = json.loads(receipt.read_bytes())
    if (not re.fullmatch('[0-9a-f]{40}', record['revision'])
            or not re.fullmatch('[0-9a-f]{64}', record['packageSha256'])
            or record['packageSha256'] != record['repeatSha256']
            or not service_inventory(record)):
        raise ValueError('Expected the verified, repeated x64 portable build.')
    return record


def prepare(archive, directory, *, service, **options):
    record = service_package(service)
    facts = base_prepare(archive, directory, service=service, **options)
    if 'standardPackaging' not in record['inventory']:
        verify_service_notices(directory / 'third-party-notices.zip', record)
    facts['serviceBuilderSha256'] = digest(Path(__file__))
    return facts


# Keep the original byte-pinned 0.1.4 builder unchanged. Only this
# service-specific module instance understands the new receipt format.
base_prepare = base.prepare
base.service_package = service_package
base.prepare = prepare


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive', 'sdk', 'extension', 'output', 'receipt'):
        parser.add_argument(name, type=Path)
    parser.add_argument('pin')
    args = parser.parse_args()
    base.build(args.archive, args.sdk, args.extension, args.output, service=(args.receipt, args.pin))
