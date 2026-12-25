"""Check the resolved first-party packages of the independent desktop consumer."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GENERIC = {
    'desktop-tray': ROOT/'rust/desktop-tray',
    'desktop-lifecycle': ROOT/'rust/crates/desktop-lifecycle',
    'desktop-platform-log': ROOT/'rust/crates/desktop-platform-log',
    'safe-fs': ROOT/'rust/crates/safe-fs',
}
TEXT = ROOT/'tools/rust-qa/gui/artifacts/text'


def metadata(folder, target, env, cargo, registry):
    command = [cargo, 'metadata', '--format-version', '1', '--frozen',
               '--filter-platform', target, '--manifest-path', str(folder/'Cargo.toml')]
    if registry:
        command.extend(['--config', 'source.crates-io.replace-with="reviewed"',
                        '--config', 'source.reviewed.directory='+json.dumps(str(registry))])
    return json.loads(subprocess.check_output(command, cwd=ROOT, env=env))


def verify(target, env=None, cargo='cargo', registry=None):
    graph = metadata(HERE, target, env, cargo, registry)
    by_id = {p['id']: p for p in graph['packages']}
    edges = {n['id']: n['dependencies'] for n in graph['resolve']['nodes']}
    root = graph['resolve']['root']
    todo, reached = [root], set()
    while todo:
        node = todo.pop()
        if node not in reached:
            reached.add(node)
            todo.extend(edges[node])
    expected = {**GENERIC, by_id[root]['name']: HERE}
    for name in ('egui', 'epaint', 'unicode-bidi'):
        expected[name] = TEXT/name
    local = {by_id[k]['name']: Path(by_id[k]['manifest_path']).resolve().parent
             for k in reached if by_id[k]['source'] is None}
    if local != expected or by_id[root]['name'] != 'job-notebook':
        raise ValueError(f'Unexpected local package set on {target}: {local}')
    product = metadata(ROOT/'rust/desktop', target, env, cargo, registry)
    reviewed = {n['id']: set(n['features']) for n in product['resolve']['nodes']}
    external = {}
    for node in graph['resolve']['nodes']:
        pkg = by_id[node['id']]
        if node['id'] not in reached or pkg['name'] in GENERIC or node['id'] == root:
            continue
        if node['id'] not in reviewed or not set(node['features']) <= reviewed[node['id']]:
            raise ValueError(f"Unreviewed consumer package or feature: {pkg['name']} {pkg['version']}")
        external[pkg['name']+'@'+pkg['version']] = sorted(node['features'])
    first_party = {}
    for name, folder in {**GENERIC, 'job-notebook': HERE}.items():
        sources = [folder/'Cargo.toml', *sorted((folder/'src').rglob('*.rs'))]
        first_party[name] = {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources
        }
    return dict(target=target, root=by_id[root]['name'], packages=len(reached),
                reviewedExternalFeatures=external, firstParty=first_party)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target')
    parser.add_argument('--cargo', default='cargo')
    parser.add_argument('--registry', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.target, cargo=args.cargo, registry=args.registry), indent=2))
