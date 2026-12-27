"""Check the staged registry against the restored project's reviewed source archives."""
from pathlib import Path
import runpy

REGISTRY = 'artifacts/rust/assessment-cache/registry/cache/reviewed'


def verify(manifest, *, filtered_base64=True, filtered_fixtures=True):
    # Both kit assemblers and both offline replays hash every regular file first.
    # Include alternate names and locations when looking for retained originals.
    review = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'kit_sources.py'))
    inputs = manifest['inputs']
    expected = {key + '.crate': value for key, value in review['DERIVED'].items()}
    known = set(review['PINS'].values())
    if filtered_base64:
        base = runpy.run_path(str(Path(__file__).with_name('kit_base64.py')))
        expected[base['FILE']] = base['FILTERED']
        known.add(base['ORIGINAL'])
    if filtered_fixtures:
        if not filtered_base64:
            raise ValueError('Different projected archive generation')
        fixtures = runpy.run_path(str(Path(__file__).with_name('kit_fixtures.py')))
        expected.update(fixtures['REDUCED'])
        known.update(fixtures['ORIGINALS'].values())
    if inputs.get('projectedArchives') != expected or inputs['registry'] != REGISTRY:
        raise ValueError('Different projected archive selection')
    known.update(expected.values())
    observed = {path: value for path, value in manifest['files'].items() if value in known}
    if observed != {f'inputs/{REGISTRY}/{name}': value for name, value in expected.items()}:
        raise ValueError('Missing, duplicate or unfiltered archive in the source kit')
    archives = [key for key in manifest['files'] if key.startswith(f'inputs/{REGISTRY}/') and key.endswith('.crate')]
    if len(archives) != inputs['registryArchives']:
        raise ValueError('Different registry archive count')
    for name, value in expected.items():
        if inputs['files'].get(f'{REGISTRY}/{name}', {}).get('sha256') != value:
            raise ValueError('Input record differs from the projected archive for ' + name)
