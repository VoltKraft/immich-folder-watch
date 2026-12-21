"""Reproduce the internal Windows x64 workspace ZIP on a disconnected Linux host."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

# The Windows verifier can import these pins without loading any Linux build code.
FORMAT = 'ifw-workspace-gnullvm-v1'
REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
TARGET = 'x86_64-pc-windows-gnullvm'
WORKSPACE = '89fdb2fea25c33ed413574491e66ebd45413ccf614a943181cf8c90e58f73433'
SOURCE = 'e82e18a796b71f9f5e43f78e52f2414c6b1c00e5e4a78743b064550f80b5bf70'
ARCHIVE = 'a57ec9164e73cc9aca7add0d176782a7bd005ce70be8e229f44b18bf65407698'

HOST = 'x86_64-unknown-linux-gnu'
MSVC = 'x86_64-pc-windows-msvc'
HERE = Path(__file__).resolve().parent
PROJECT = Path('/scratch/rebuild/project')
STREAMS = {'debug': 'compiler.jsonl', 'release': 'snapshot-compiler.jsonl'}
HOST_TOOLS = {'cargo': '84d55d77232a921da96bcf2e1f78532ef5c5221803aae4448d9e220d48ebd808',
              'rustc': '5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0'}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verified(path, digest):
    check(sha(path) == digest, 'Different input ' + path.name)
    return digest


def tree(root, expected):
    files = {}
    for path in root.rglob('*'):
        check(not path.is_symlink(), 'Linked source or target input')
        if path.is_file():
            files[path.relative_to(root).as_posix()] = sha(path)
    digest = hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    check(files and digest == expected, 'Different input tree ' + root.name)
    return dict(files=len(files), sha256=digest)


def peer(programs, reference, stream, project):
    """Bind the TLS peer to the selected application test and all reference inputs."""
    matches = [r for r in programs if r['target'] == 'native_http']
    check(len(matches) == 1, 'Expected one native HTTP test')
    peer = matches[0]
    messages = [json.loads(line) for line in stream.splitlines()]
    rows = [r for r in messages if r['reason'] == 'compiler-artifact' and r.get('executable')
            and r['target']['name'] == 'native_http']
    check(len(rows) == 1, 'Expected one compiler record for the TLS peer')
    row = rows[0]
    package = PROJECT / 'rust/apps/immich-folder-watch'
    check(peer['originalName'] == reference['program'] and peer['name'] == Path(row['executable']).name
          and peer['profile'] == 'debug' and tuple(peer['kind']) == tuple(row['target']['kind']) == ('test',)
          and row['profile']['test'] and row['manifest_path'] == str(package / 'Cargo.toml')
          and row['target']['src_path'] == str(package / 'tests/native_http.rs'), 'Wrong TLS peer selection')
    for path, digest in reference['sources'].items():
        verified(project / path, digest)
    return dict(program=peer['name'], sources=reference['sources'])


def compare_sources(host, windows, graphs):
    """Only the filtered YAML reader and the independently resolved graphs may change."""
    reader = 'tools/rust-qa/yaml/prepare.py'
    check(host['target'] == HOST and windows['target'] == MSVC, 'Wrong source targets')
    adjusted = dict(windows['yamlInputs'])
    check(adjusted.get(reader) == 'aba4b8c3fddacddd901518877a419e403be8a5b1718be5ecc4f79f3a088eb263',
          'Unexpected original YAML reader')
    adjusted[reader] = '39eafa9ff05a4508bfe3bd7ce103b8c7dbe563e24e98b0629c28f52652942733'
    current = dict(host, target=TARGET, graph=graphs['ordinary']['metadata'],
                   normalBuildGraph=graphs['ordinary']['normalBuild'], realtimeGraph=graphs['realtime'])
    check(current == dict(windows, target=TARGET, yamlInputs=adjusted), 'Changed Windows source review')


def check_graphs(ws, project, host_bin, worker, windows):
    """Measure gnullvm via Cargo. Use the reviewed x64 MSVC rows as equality constraints."""
    http = ws.http
    storage, yaml, review, realtime = [json.loads(p.read_bytes()) for p in
                                       (ws.STORAGE, ws.YAML, http.REVIEW, http.REALTIME)]
    packages = http.package_reviews(ws.union_packages(storage, yaml), realtime, review)
    root = project / 'rust'
    ws.workspace_inputs(root, packages, storage['sqlite']['flags'])
    ws.read_vendor((root / ws.DIRECTORY).resolve().parent, packages)
    hyper = (root / http.HYPER_PATH).resolve()
    hyper_archive = hyper.parent / 'hyper-util-0.1.21.crate'
    check(http.hyper_util_source.verify(hyper_archive, hyper) == worker['hyperUtil'], 'Different HTTP source')
    prior = ws.union_graph(storage, yaml, MSVC)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(HOME=tmp, PATH=f'{host_bin}:/usr/bin:/bin', LC_ALL='C.UTF-8', CARGO_NET_OFFLINE='true',
                   CARGO_HOME=tmp + '/cargo', CARGO_TARGET_DIR=tmp + '/target')

        def cargo(*args):
            return subprocess.check_output([host_bin / 'cargo', *args], cwd=root, env=env, text=True)

        comparison = {'graphs': {TARGET: review['graphs'][MSVC]}}
        graphs = http.check_graphs(cargo, TARGET, packages, comparison, prior)
    compare_sources(worker, windows, graphs)
    graphs['persistence'] = {'normalBuild': prior}
    return {name: {kind: dict(rows=len(rows), sha256=http.fingerprint(rows)) for kind, rows in result.items()}
            for name, result in graphs.items()}


def compiler(suite, host_bin, inputs, work):
    tools = {name: verified(host_bin / name, digest) for name, digest in HOST_TOOLS.items()}
    files = ['bin/lld', 'bin/clang-23', 'bin/x86_64-w64-mingw32-clang', 'lib/libLLVM-23.so', 'lib/libclang-cpp.so']
    llvm = {name: sha(work / 'llvm' / name) for name in files}
    return dict(host=HOST, tools=tools, llvm=llvm,
                versions={name: subprocess.check_output([host_bin / name, '-vV'], text=True).splitlines()[0]
                          for name in tools},
                llvmArchiveSha256=verified(inputs / 'llvm.tar.xz', suite.PINS['llvm']),
                stdArchiveSha256=verified(inputs / 'x86_64.tar.xz', suite.PINS['std']['x86_64']),
                sysroot=tree(work / 'sysroot', '87d0069a548d762dbd30cf6f7f7079d28c4ef18838f5bd8e1afbfb355b4e66d3'))


def selection(suite, work):
    paths, units = {}, {}
    for profile, filename in STREAMS.items():
        records, programs = suite.units((work / filename).read_bytes(), 'path+file:///scratch/rebuild/project/')
        # Cargo's parallel message order can vary. Preserve multiplicity and every compared field.
        units[profile] = dict(count=records.total(), sha256=hashlib.sha256(encode(sorted(records.elements()))).hexdigest())
        for path in programs.values():
            image = suite.check_executable(work, path, profile)
            check(image.name not in paths, 'Duplicate selected image')
            paths[image.name] = image
    return paths, units


def receipt(suite, ws, plain, observed, kit, original, host, inputs):
    check(not plain.samefile(observed), 'Expected two build directories')
    workspace = suite.verify(plain, observed, kit, original)
    check(hashlib.sha256(encode(workspace)).hexdigest() == WORKSPACE, 'Changed comparison result')
    rebuild = kit.parent / 'rebuild'
    project = rebuild / 'project'
    worker_path = rebuild / 'worker-sources.json'
    verified(worker_path, '04c83efc1ddbbf5caee4b4cab0bb50d49bbd422090ae215c416c9f69cad5122f')
    worker = json.loads(worker_path.read_bytes())
    with ZipFile(original) as archive:
        windows = json.loads(archive.read('workspace-sources.json'))
        reference = json.loads(archive.read('build.json'))['applyPeer']
    for group in ('mappingInputs', 'yamlInputs', 'httpInputs'):
        for name, digest in worker[group].items():
            verified(project / name, digest)
    tools = compiler(suite, host / 'bin', inputs, plain)
    sources = dict(kitSha256=sha(kit / 'kit.json'), projectionSha256=sha(rebuild / 'sources.json'),
                   hostReviewSha256=sha(worker_path), referenceArchiveSha256=suite.ARCHIVE,
                   lockSha256=verified(project / 'rust/Cargo.lock', worker['lockSha256']),
                   vendorSha256=worker['filteredSourceManifestSha256'], httpTreeSha256=worker['hyperUtil']['treeSha256'],
                   rust=tree(project / 'rust', '228d1317dc6f8ac10240a7cc292c11037fd21c5391a06980cf43a3f375630357'),
                   yaml=tree(project / 'tools/rust-qa/yaml', '6a8f65c1760dab336aaeca1dcd93a2c75198985023f401bdaba44027d4c4e8d3'))
    graphs = check_graphs(ws, project, host / 'bin', worker, windows)
    first, units = selection(suite, plain)
    second, repeat = selection(suite, observed)
    check(units == repeat and first.keys() == second.keys(), 'Different repeat compiler receipt')
    check(all(not first[name].samefile(second[name]) for name in first), 'Shared compiler output')
    tools['artifacts'] = units
    peers = [peer(workspace['programs'], reference, (work / STREAMS['debug']).read_bytes(), project)
             for work in (plain, observed)]
    check(peers[0] == peers[1] and len(peers[0]['sources']) == 190, 'Different peer evidence')
    source = dict(format=FORMAT, revision=REVISION, target=TARGET, workspaceSha256=WORKSPACE,
                  distributionApproved=False, applyPeer=peers[0], compiler=tools, graphs=graphs, sources=sources)
    return workspace, source, first, second


def write_zip(path, workspace, source, paths):
    """Write a flat, byte-stable, uncompressed candidate in private scratch space."""
    reports = {'source.json': encode(source), 'workspace.json': encode(workspace)}
    expected = {p['name']: p['sha256'] for p in workspace['programs']}
    check(len(expected) == len(workspace['programs']) and expected.keys() == paths.keys()
          and len({name.lower() for name in paths}) == len(paths)
          and all(re.fullmatch(r'[A-Za-z0-9_-]+\.exe', name) for name in paths),
          'Different or ambiguous program names')
    with ZipFile(path, 'x', allowZip64=False) as archive:
        for name in sorted(paths.keys() | reports.keys()):
            if name in reports:
                data = reports[name]
            else:
                data = paths[name].read_bytes()
                check(hashlib.sha256(data).hexdigest() == expected[name], 'Different selected bytes ' + name)
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100600 << 16
            archive.writestr(entry, data)


def produce(output, workspace, source, first, second):
    check(len(workspace['programs']) == 44 and hashlib.sha256(encode(workspace)).hexdigest() == WORKSPACE
          and hashlib.sha256(encode(source)).hexdigest() == SOURCE, 'Unpinned input receipt')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        left, right = Path(tmp) / 'plain.zip', Path(tmp) / 'observed.zip'
        write_zip(left, workspace, source, first)
        write_zip(right, workspace, source, second)
        check(sha(left) == sha(right) == ARCHIVE, 'Different internal ZIP')
        left.chmod(0o600)
        os.link(left, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--private', required=True, action='store_true', help='Internal QA only')
    for name in ('plain', 'observed', 'kit', 'original', 'host', 'inputs', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    check(sys.platform == 'linux', 'Use the isolated Linux producer')
    sys.path[:0] = [str(HERE), str(HERE.parents[2])]
    try:
        import workspace_gnullvm as suite
        import workspace_sources as ws
    finally:
        del sys.path[:2]
    items = receipt(suite, ws, *(path.absolute() for path in (args.plain, args.observed, args.kit,
                                                             args.original, args.host, args.inputs)))
    produce(args.output, *items)
    print(encode(dict(archiveSha256=ARCHIVE, workspaceSha256=WORKSPACE, sourceSha256=SOURCE,
                      images=44, distributionApproved=False)).decode(), end='')


if __name__ == '__main__':
    main()
