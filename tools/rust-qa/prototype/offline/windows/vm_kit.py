"""Reproduce the separate six-tool Windows x64 VM archive on an offline Linux x64 host."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

# No Linux dependencies when the Windows consumer reads the format and pins.
FORMAT = 'ifw-vm-gnullvm-v1'
REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
TARGET = 'x86_64-pc-windows-gnullvm'
VM = '733bad1984210bae1cd42deefce7bce1c0684588c40900c3bea01b1e50c1053f'
SOURCE = '83d92c2e0156f52e8dc8b703d5aa2e3d87a5d92731e2852618dfae08d1f96468'
ARCHIVE = 'da7217e59def69275235f4d139ea72ce03aae3b2ae777fca8b4be1eebd8e510e'
NAMES = {
    'worker': 'immich-folder-watch-worker.exe',
    'upgrade': 'immich-folder-watch-upgrade.exe',
    'endpoint': 'msi-session-endpoint.exe',
    'http': 'ifw-http-unit.exe',
    'unit': 'ifw-realtime-unit.exe',
    'probe': 'ifw-realtime-probe.exe',
}
HERE = Path(__file__).resolve().parent
CRLF = ('tools/rust-qa/audit-graph.py', 'tools/rust-qa/check-toolchain.py')
PATCHED = ('tools/rust-qa/audit-graph.py', 'tools/rust-qa/yaml/prepare.py')


def check(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_maps(project, reference, filtered):
    """Distinguish two original CRLF files from the two changes in the filtered source kit."""
    realtime = reference.copy()
    crlf = {}
    for path in CRLF:
        raw = subprocess.check_output(['git', 'show', REVISION + ':' + path], cwd=project)
        check(b'\r' not in raw and digest(raw.replace(b'\n', b'\r\n')) == reference[path],
              'Unexpected Windows line endings ' + path)
        crlf[path] = reference[path]
        realtime[path] = digest(raw)
    actual = {name: sha(project / name) for name in realtime}
    changes = {name: value for name, value in actual.items() if value != realtime[name]}
    check(changes == {name: filtered[name] for name in PATCHED}, 'Changed filtered realtime inputs')
    return realtime, crlf, changes


def transport_rows(graph):
    """Keep distinct normal/build feature sets, including the empty set."""
    return [dict(name=p['name'], version=p['version'], features=features)
            for p in graph['packages'] for features in p['featureSets']]


def check_transport(ws, project, host_bin, graph):
    """Resolve the separate transport manifest with the workspace's verified directory source."""
    import tomllib
    root = project / 'rust'
    manifest = project / 'tools/rust-qa/realtime/Cargo.toml'
    lock = manifest.with_name('Cargo.lock')
    check(graph['target'] == 'x86_64-pc-windows-msvc' and not graph['excludedPackagesOrFeatures']
          and graph['lockSha256'] == sha(lock), 'Unexpected transport graph or lock')
    locked = {(p['name'], p['version']): p['checksum'] for p in
              tomllib.loads(lock.read_text(encoding='utf-8'))['package'] if 'source' in p}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(HOME=tmp, PATH=f'{host_bin}:/usr/bin:/bin', LC_ALL='C.UTF-8', CARGO_NET_OFFLINE='true',
                   CARGO_HOME=tmp + '/cargo', CARGO_TARGET_DIR=tmp + '/target')

        def cargo(*args):
            return subprocess.check_output([host_bin / 'cargo', *args, '--manifest-path', manifest],
                                           cwd=root, env=env, text=True)

        md = json.loads(cargo('metadata', '--frozen', '--filter-platform', TARGET, '--format-version', '1'))
        packages = {(p['name'], p['version']): p for p in md['packages']}
        normal = ws.http.normal_graph(cargo, TARGET, packages.keys(), ['--workspace'])
    check(normal == transport_rows(graph) and len(packages) == len(md['packages']) == len(graph['packages']),
          'Different transport packages or features')
    for row in graph['packages']:
        key = row['name'], row['version']
        package = packages[key]
        check(package['source'] == row['source'], 'Changed transport package source')
        if row['source']:
            check(locked[key] == row['archiveSha256'], 'Different transport dependency archive')
            expected = root / ws.DIRECTORY / '-'.join(key) / 'Cargo.toml'
        elif row['name'] == 'hyper-util':
            expected = root / ws.http.HYPER_PATH / 'Cargo.toml'
        elif row.get('assessmentWorkspaceMember'):
            expected = manifest
        else:
            expected = project / row['repositoryManifest']
        check(Path(package['manifest_path']).resolve() == expected.resolve(), 'Different transport input path')
    return dict(rows=len(normal), sha256=ws.http.fingerprint(normal), lockSha256=sha(lock))


def select(vm, work, report, worker):
    paths, compilers = {}, {}
    for role, name in NAMES.items():
        check(vm.PROGRAMS[role][1] + '.exe' == name, 'Unexpected VM tool alias')
        if role == 'endpoint':
            image = work / 'msi_session_endpoint.exe'
        else:
            stream = (work / (role + '.jsonl')).read_bytes()
            if role in ('unit', 'http'):
                units, programs = vm.suite.units(stream, 'path+file:///scratch/rebuild/project/')
                path, = programs.values()
                image = vm.suite.check_executable(work, path, 'debug')
                count, evidence = units.total(), sorted(units.elements())
            else:
                evidence = vm.portable_units.from_messages(stream, TARGET, name)
                count = len(evidence['units'])
                if role == 'worker':
                    vm.worker_units(stream, worker)
                image = vm.suite.check_executable(work, vm.suite.WORK / 'target' / TARGET / 'release' / name, 'release')
            check(count == report['programs'][role]['cargoArtifacts'], 'Different VM compiler count')
            compilers[role] = dict(count=count, sha256=digest(encode(evidence)))
        check(image.name == report['programs'][role]['name'] and not image.is_symlink()
              and image.resolve().is_relative_to(work.resolve()), 'Different VM executable')
        paths[role] = image
    return paths, compilers


def receipt(vm, wk, ws, plain, observed, kit, extra, host, inputs):
    check(not plain.samefile(observed), 'Expected two distinct VM builds')
    report = vm.verify(plain, observed, kit, extra)
    check(digest(encode(report)) == VM, 'Different VM comparison')
    rebuild = kit.parent / 'rebuild'
    project = rebuild / 'project'
    worker_path = rebuild / 'worker-sources.json'
    wk.verified(worker_path, '04c83efc1ddbbf5caee4b4cab0bb50d49bbd422090ae215c416c9f69cad5122f')
    worker = json.loads(worker_path.read_bytes())
    for group in ('mappingInputs', 'yamlInputs', 'httpInputs'):
        for name, expected in worker[group].items():
            wk.verified(project / name, expected)
    with ZipFile(extra / vm.PROGRAMS['worker'][0]) as z:
        review = z.read('sources.json')
        compiler = json.loads(z.read('build.json'))['compilerUnits']
    with ZipFile(extra / vm.PROGRAMS['endpoint'][0]) as z:
        endpoint = json.loads(z.read('build.json'))['sources']
    with ZipFile(extra / vm.PROGRAMS['probe'][0]) as z:
        check(z.read('http-unit-sources.json') == review, 'Different HTTP and worker source reviews')
        graph = json.loads(z.read('graph.json'))
        reference = json.loads(z.read('result.json'))['sourceFiles']
    realtime, crlf, changes = source_maps(project, reference, vm.FILTERED)
    origins = dict(originals=vm.ORIGINALS, kitSha256=sha(kit / 'kit.json'), projectionSha256=sha(rebuild / 'sources.json'),
                   hostReviewSha256=sha(worker_path), windowsReviewSha256=digest(review),
                   lockSha256=wk.verified(project / 'rust/Cargo.lock', worker['lockSha256']),
                   rust=wk.tree(project / 'rust', '228d1317dc6f8ac10240a7cc292c11037fd21c5391a06980cf43a3f375630357'),
                   yaml=wk.tree(project / 'tools/rust-qa/yaml', '6a8f65c1760dab336aaeca1dcd93a2c75198985023f401bdaba44027d4c4e8d3'))
    tools = wk.compiler(vm.suite, host / 'bin', inputs, plain)
    graphs = wk.check_graphs(ws, project, host / 'bin', worker, json.loads(review))
    graphs['transport'] = check_transport(ws, project, host / 'bin', graph)
    first, units = select(vm, plain, report, compiler)
    second, repeat = select(vm, observed, report, compiler)
    check(units == repeat and all(not first[k].samefile(second[k]) for k in first), 'Different or shared VM builds')
    tools['artifacts'] = units
    source = dict(format=FORMAT, revision=REVISION, target=TARGET, vmSha256=VM, distributionApproved=False,
                  names=NAMES, sources=dict(endpoint=endpoint, realtime=realtime), windowsCrlf=crlf,
                  filtered=changes, compiler=tools, graphs=graphs, origins=origins)
    return report, source, first, second


def write_zip(path, report, source, paths):
    check(paths.keys() == report['programs'].keys() == NAMES.keys() and source['names'] == NAMES,
          'Different VM roles or aliases')
    files = {'source.json': encode(source), 'vm.json': encode(report)}
    for role, name in NAMES.items():
        raw = paths[role].read_bytes()
        check(digest(raw) == report['programs'][role]['sha256'], 'Different VM tool ' + role)
        files[name] = raw
    with ZipFile(path, 'x', allowZip64=False) as archive:
        for name, raw in sorted(files.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100600 << 16
            archive.writestr(entry, raw)


def produce(output, report, source, first, second):
    check(digest(encode(report)) == VM and digest(encode(source)) == SOURCE, 'Unpinned VM receipt')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        left, right = Path(tmp) / 'plain.zip', Path(tmp) / 'observed.zip'
        write_zip(left, report, source, first)
        write_zip(right, report, source, second)
        check(sha(left) == sha(right) == ARCHIVE, 'Different VM ZIP')
        left.chmod(0o600)
        os.link(left, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--private', required=True, action='store_true', help='Internal QA only')
    for name in ('plain', 'observed', 'kit', 'extra', 'host', 'inputs', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    check(sys.platform == 'linux', 'Use the isolated Linux producer')
    sys.path[:0] = [str(HERE), str(HERE.parents[2])]
    try:
        import vm_gnullvm as vm
        import workspace_kit as wk
        import workspace_sources as ws
    finally:
        del sys.path[:2]
    items = receipt(vm, wk, ws, *(path.absolute() for path in (args.plain, args.observed, args.kit,
                                                              args.extra, args.host, args.inputs)))
    produce(args.output, *items)
    print(encode(dict(archiveSha256=ARCHIVE, vmSha256=VM, sourceSha256=SOURCE,
                      images=6, distributionApproved=False)).decode(), end='')


if __name__ == '__main__':
    main()
