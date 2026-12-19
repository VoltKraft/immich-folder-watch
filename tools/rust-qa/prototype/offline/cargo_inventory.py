"""Reconcile cargo-deny license, source and duplicate reports with eight original compiler receipts."""
import argparse
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    from notice_inventory import digest, fiat, fonts, members, originals, require, sha
finally:
    sys.path.pop(0)

ROOT = fonts.ROOT
POLICY = HERE/'cargo-inventory.toml'
DENY = '5e7b8eeebfd444dad8e949ca7ba2148091fd56e5a7e6464dc59c76a2225f81ad'
BOOST = 'c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566'
REGISTRY = 'registry+https://github.com/rust-lang/crates.io-index'
PRIVATE = {
    'immich-folder-watch': 'rust/apps/immich-folder-watch',
    'immich-folder-watch-desktop': 'rust/desktop',
    'ifw-yaml-assessment': 'tools/rust-qa/yaml',
    'desktop-tray': 'rust/desktop-tray',
    **{name: 'rust/crates/' + name for name in (
        'desktop-lifecycle', 'desktop-platform-log', 'ifw-http', 'ifw-immich',
        'ifw-legacy', 'ifw-persistence', 'safe-fs')},
}
LOCAL = {
    **PRIVATE,
    'hyper-util': 'artifacts/rust/realtime-sources/hyper-util',
    **{name: 'tools/rust-qa/gui/artifacts/text/' + name for name in ('egui', 'epaint', 'unicode-bidi')},
}


def sources(metadata):
    private_edges = []
    for package in metadata['packages']:
        name = package['name']
        if package['source'] is None:
            require(name in LOCAL and package['manifest_path'] == '/project/' + LOCAL[name] + '/Cargo.toml',
                    'Unexpected local source ' + name)
            if name in PRIVATE:
                require(package['publish'] == [] and package['license'] == 'AGPL-3.0-only',
                        'Expected an unpublished project crate ' + name)
        else:
            require(package['source'] == REGISTRY and name not in LOCAL, 'Unexpected registry source ' + name)
        for dep in package['dependencies']:
            if dep['req'] == '*':
                child = dep['name']
                require(name in PRIVATE and child in PRIVATE and dep['source'] is None
                        and dep.get('path') == '/project/' + PRIVATE[child], 'Unexpected wildcard in ' + name)
                private_edges.append([name, child])
    return sorted(private_edges)


def inventory(raw, revision, platform):
    files = members(raw)
    manifest = json.loads(files['manifest.json'])
    require(manifest['revision'] == revision and manifest['platform'] == platform, 'Wrong notice manifest')
    boost = set()
    for key, row in manifest['packages'].items():
        if row.get('reviewedTopLevelLicense') == 'BSL-1.0':
            require(row['licenseDeclared'] == row['licenseConcluded'] == 'BSL-1.0'
                    and any(sha(files[path]) == BOOST for path in row['notices']), 'Missing Boost text ' + key)
            boost.add(key)
    expected = {'clipboard-win v5.4.3', 'error-code v3.4.0'} if platform.startswith('windows-') else set()
    require(boost == expected, 'Different Boost packages')
    return manifest['packages']


def reconcile(listing, receipt, target, binary, packages, allowed):
    require(receipt['target'] == target and receipt['binary'] == binary, 'Wrong compiler receipt')
    actual = set()
    for spec, entry in listing.items():
        name, version, source = spec.split()
        key = name + ' v' + version
        expected = 'path+file:///project/' + LOCAL[name] if name in LOCAL else REGISTRY
        require(source == expected and key in packages and key not in actual, 'Unexpected source or identity ' + spec)
        actual.add(key)
        row = packages[key]
        choice = row.get('reviewedTopLevelLicense', row['licenseConcluded'])
        selected = set(choice.split(' AND '))
        require(selected <= allowed and selected <= set(entry['licenses']), 'Different license choice ' + key)
    require(actual == {unit['package'] for unit in receipt['units']}, 'Different compiler package set')
    return actual


def reports(data):
    lines = [json.loads(line) for line in data.splitlines()]
    summary = lines[-1]['fields']
    require(lines[-1]['type'] == 'summary' and set(summary) == {'licenses', 'bans', 'sources'}
            and all(row['errors'] == 0 for row in summary.values()), 'Incomplete or failed cargo-deny check')
    warnings = [line['fields'] for line in lines[:-1]]
    require(len(warnings) == summary['bans']['warnings']
            and not summary['sources']['warnings'] and not summary['licenses']['warnings']
            and all(w['severity'] == 'warning' and w['code'] == 'duplicate' for w in warnings),
            'Unexpected diagnostics from cargo-deny')
    return [w['message'] for w in warnings]


def policy_for(role, target):
    template = POLICY.read_text()
    if role == 'desktop' and target.endswith(('-pc-windows-msvc', '-pc-windows-gnullvm')):
        return template.replace('# Windows editor only', '"BSL-1.0",')
    return template


def check(program, run, role, target, sources_info):
    run.mkdir(parents=True)
    desktop = role == 'desktop'
    manifest = '/project/rust/' + ('desktop' if desktop else 'apps/immich-folder-watch') + '/Cargo.toml'
    gui = sources_info['desktopRegistry']
    worker = sources_info['workerRegistry']
    require(all(re.fullmatch('[a-f0-9]{64}', value) for value in (gui, worker)), 'Unexpected registry key')
    vendor = f'artifacts/rust/workspace-sources/{worker}/vendor'
    policy = run/'policy.toml'
    policy.write_text(policy_for(role, target))
    command = ['bwrap', '--unshare-all', '--die-with-parent', '--clearenv', '--setenv', 'PATH', '/sdk/bin:/usr/bin',
               '--setenv', 'LANG', 'C.UTF-8', '--setenv', 'HOME', '/tmp', '--setenv', 'CARGO_HOME', '/tmp/cargo',
               '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
               '--symlink', 'usr/lib64', '/lib64', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
               '--ro-bind', ROOT/'artifacts/rust/toolchain', '/sdk', '--ro-bind', program, '/cargo-deny',
               '--ro-bind', policy, '/policy.toml', '--chdir', '/project' if desktop else '/project/rust']
    for path in ('rust', 'tools/rust-qa/yaml', 'tools/rust-qa/gui/artifacts/text', LOCAL['hyper-util'], vendor):
        command.extend(['--ro-bind', ROOT/path, '/project/' + path])
    if desktop:
        config = run/'config.toml'
        config.write_text('[source.crates-io]\nreplace-with = "reviewed-gui"\n'
                          '[source.reviewed-gui]\ndirectory = "/reviewed"\n')
        command.extend(['--ro-bind', ROOT/f'artifacts/rust/gui-registry/{gui}/registry/src/reviewed', '/reviewed',
                        '--ro-bind', config, '/tmp/cargo/config.toml'])
    metadata = run/'metadata.json'
    with metadata.open('xb') as stream:
        subprocess.run([*command, 'cargo', 'metadata', '--format-version', '1', '--manifest-path', manifest,
                        '--filter-platform', target, '--frozen'], stdout=stream, check=True)
    edges = sources(json.loads(metadata.read_bytes()))
    options = [*command, '--ro-bind', metadata, '/metadata.json', '/cargo-deny', '--manifest-path', manifest,
               '--config', '/policy.toml', '--metadata-path', '/metadata.json', '--target', target,
               '--exclude-dev', '--frozen', '--format', 'json']
    with (run/'list.json').open('xb') as listing:
        subprocess.run([*options, 'list', '--format', 'json', '--layout', 'crate'], stdout=listing, check=True)
    with (run/'report.jsonl').open('xb') as report:
        subprocess.run([*options, 'check', '--show-stats', 'licenses', 'bans', 'sources'], stderr=report, check=True)
    return dict(privateEdges=edges, duplicates=reports((run/'report.jsonl').read_bytes()),
                hashes={p.name: digest(p) for p in sorted(run.iterdir())})


def linux(archive, revision, arch, machine):
    suffix = machine if arch == 'x64' else machine + '-experimental'
    prefix = 'immich-folder-watch-linux-' + arch
    with ZipFile(archive('rust-portable-' + suffix)) as source:
        packed = source.read(prefix + '.tar.gz')
    with tarfile.open(fileobj=io.BytesIO(packed), mode='r:gz') as tar:
        files = {}
        for item in tar:
            if item.name in (prefix + '/compiler.json', prefix + '/' + fonts.NOTICE):
                require(item.isfile() and item.name not in files, 'Invalid portable member')
                files[item.name] = tar.extractfile(item).read()
    compiler = json.loads(files[prefix + '/compiler.json'])
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected original revision')
    locks = {p: sha(fiat.provenance.git('cat-file', 'blob', revision + ':rust/' + p))
             for p in ('Cargo.lock', 'desktop/Cargo.lock')}
    require(compiler['revision'] == revision and compiler['target'] == machine + '-unknown-linux-gnu'
            and compiler['locks'] == locks,
            'Different Linux build or Cargo lockfiles')
    return compiler['sources'], compiler['compilerUnits'], files[prefix + '/' + fonts.NOTICE]


def windows(archive, revision, arch, machine):
    prefix = 'immich-folder-watch-windows-' + arch
    with ZipFile(archive('windows-payload-' + arch)) as source:
        packed = source.read(prefix + '.zip')
    target = fonts.application_target('windows-' + arch, revision)
    units = {}
    with ZipFile(io.BytesIO(packed)) as payload, ZipFile(archive('windows-compiler-' + arch)) as source:
        raw = payload.read(prefix + '/' + fonts.NOTICE)
        for path, stem in [('prototype-desktop/compiler.json', 'immich-folder-watch'),
                           ('prototype-worker/build.json', 'immich-folder-watch-worker')]:
            receipt = source.read(path)
            compiler = json.loads(receipt)
            record = compiler['compilerUnits']
            require(compiler['revision'] == revision and compiler['target'] == record['target'] == target
                    and target.startswith(machine + '-') and record['binary'] == stem + '.exe'
                    and payload.read(prefix + '/' + stem + '-compiler.json') == receipt,
                    'Different Windows build')
            units[record['binary']] = record
    return units, raw


def verify(verified, revision, program, output):
    require(re.fullmatch('[a-f0-9]{40}', revision) and digest(program) == DENY, 'Check revision and cargo-deny')
    subprocess.run(['git', 'diff', '--quiet', revision, '--', 'rust', 'tools/rust-qa/gui/artifacts/text',
                    'tools/rust-qa/yaml'], cwd=ROOT, check=True)
    archive, used = originals(verified, revision)
    targets = {}
    output.mkdir(mode=0o700)
    for arch, machine in (('x64', 'x86_64'), ('arm64', 'aarch64')):
        registries, elf, linux_notes = linux(archive, revision, arch, machine)
        pe, windows_notes = windows(archive, revision, arch, machine)
        for platform, target, ext, units, raw in (
                ('linux-', machine + '-unknown-linux-gnu', '', elf, linux_notes),
                ('windows-', pe['immich-folder-watch.exe']['target'], '.exe', pe, windows_notes)):
            packages = inventory(raw, revision, platform + arch)
            record = targets[target] = {}
            covered = set()
            for role, suffix in (('worker', '-worker'), ('desktop', '')):
                binary = 'immich-folder-watch' + suffix + ext
                run = output/target/role
                record[role] = check(program, run, role, target, registries)
                allowed = set(tomllib.loads((run/'policy.toml').read_text())['licenses']['allow'])
                selected = reconcile(json.loads((run/'list.json').read_bytes()), units[binary],
                                     target, binary, packages, allowed)
                record[role]['count'] = len(selected)
                covered.update(selected)
            require(covered == packages.keys(), 'Unmatched Cargo notices')
            record['distinct'] = len(covered)
    return dict(revision=revision, program=DENY, policy=digest(POLICY), archives=used, targets=targets)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('verified', type=Path)
    parser.add_argument('program', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = verify(args.verified, args.revision, args.program.resolve(), args.output.resolve())
    (args.output/'comparison.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
