"""Check the staged registry against the restored project's reviewed source archives."""
from pathlib import Path
import runpy

REGISTRY = 'artifacts/rust/assessment-cache/registry/cache/reviewed'


def verify(manifest):
    # Both kit assemblers and both offline replays hash every regular file first.
    # Include alternate names and locations when looking for retained originals.
    review = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'kit_sources.py'))
    inputs = manifest['inputs']
    expected = {key + '.crate': value for key, value in review['DERIVED'].items()}
    if inputs.get('projectedArchives') != expected or inputs['registry'] != REGISTRY:
        raise ValueError('Different projected archive selection')
    known = set(review['PINS'].values()) | set(expected.values())
    observed = {path: value for path, value in manifest['files'].items() if value in known}
    if observed != {f'inputs/{REGISTRY}/{name}': value for name, value in expected.items()}:
        raise ValueError('Missing, duplicate or unfiltered archive in the source kit')
    archives = [key for key in manifest['files'] if key.startswith(f'inputs/{REGISTRY}/') and key.endswith('.crate')]
    if len(archives) != inputs['registryArchives']:
        raise ValueError('Different registry archive count')
    for name, value in expected.items():
        if inputs['files'].get(f'{REGISTRY}/{name}', {}).get('sha256') != value:
            raise ValueError('Input record differs from the projected archive for ' + name)
