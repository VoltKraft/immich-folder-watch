"""Reconstruct six private source profiles in isolated Linux namespaces without building programs."""
import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile

DONORS = '8bcb78330082df48a599d659bc95b5c984cb87ca77d6fdcbb98c159fe0037a08'
ARCHIVE = 'archives/rust-linux-inputs-x86_64-e2845a6cfe4b4f342c2170cfa41317ab2933a243.zip'
SOURCE = 'fe4bdb4ef1df4b534fafa38f502ac096e3231ebaeda6a87cf8018693dba9c6d4'
ORIGINALS = 'c5e800dadb27feb61e48badde65ef1d8441dc6504a060b18b9bcea1324728a8b'
CACHE = 'ad541a6dfccc53624c1fedd64610de0f068b00402dfe906b62add15c80b35ac2'
TOOLS = {'cargo': '84d55d77232a921da96bcf2e1f78532ef5c5221803aae4448d9e220d48ebd808',
         'rustc': '5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0'}
QA = Path('tools/rust-qa')
ROOT = Path('/scratch')
MSVC = 'x86_64-pc-windows-msvc'
ARM = 'aarch64-pc-windows-msvc'
HOST = 'x86_64-unknown-linux-gnu'


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def donors(path):
    data = path.read_bytes()
    require(sha(data) == DONORS, 'Unexpected donor report')
    return json.loads(data)['comparisons']


def originals(transfer, destination):
    """Select only the authenticated Linux originals TAR. Never restore the later Git pack."""
    with ZipFile(transfer) as outer:
        raw = outer.read(ARCHIVE)
    require(sha(raw) == SOURCE, 'Changed Linux source ZIP')
    with ZipFile(BytesIO(raw)) as archive:
        data = archive.read('candidate/originals.tar')
    require(sha(data) == ORIGINALS, 'Changed input TAR')
    with destination.open('xb') as stream:
        stream.write(data)


def verify_inputs(files):
    """Normalize only the known registry prefix for comparison with the Windows inventory."""
    prefix = 'artifacts/rust/cargo-home/registry/'
    normalized = {name.replace(prefix, 'artifacts/rust/assessment-cache/registry/', 1): value
                  for name, value in files.items()}
    require(len(files) == len(normalized) == 486 and sha(json.dumps(normalized, sort_keys=True).encode()) == CACHE,
            'Source inventory differs from the Windows donor comparison')


def command(*args, **kwargs):
    return subprocess.check_output(args, **kwargs)


def restore(entry):
    """Authenticate and restore a single checkout before running any historical helpers."""
    revision = entry['revision']
    require(Path.cwd() == ROOT and not any(ROOT.iterdir()), 'Use an empty /scratch')
    require(digest(Path('/originals.tar')) == ORIGINALS, 'Unexpected original inputs')
    for tool, expected in TOOLS.items():
        require(digest(Path('/host/bin') / tool) == expected, 'Unexpected Rust installation')
    command('git', 'init', '--quiet', '--template=')
    Path('.git/shallow').write_text(revision + '\n', encoding='ascii')
    with Path('/project.pack').open('rb') as stream:
        command('git', 'index-pack', '--stdin', stdin=stream)
    command('git', '-c', 'core.autocrlf=false', 'checkout', '--quiet', '--detach', revision)
    command('git', 'fsck', '--strict', '--no-reflogs')
    require(command('git', 'rev-list', '--all', 'HEAD').decode().splitlines() == [revision], 'Unexpected history')
    for path, expected in entry['pins'].items():
        require(digest(Path(path)) == expected, 'Changed tracked pin ' + path)
    files = {}
    with tarfile.open('/originals.tar', 'r:') as archive:
        for member in archive:
            require(member.isfile() and member.name not in files, 'Invalid source entry')
            archive.extract(member, filter='data')
            files[member.name] = digest(Path(member.name))
    verify_inputs(files)
    (QA / 'gui/artifacts').mkdir()
    Path('artifacts/rust/toolchain').symlink_to('/host')
    return command('git', 'rev-parse', 'HEAD^{tree}').decode().strip()


def arm_vendor(vendor, registry, output):
    """Match the historical gnullvm_build.sh worker override of exactly one directory."""
    extra = 'windows_aarch64_gnullvm-0.52.6'
    require((vendor / extra).is_dir() and (registry / extra / 'src/lib.rs').is_file(), 'Missing ARM64 override')
    output.mkdir()
    for path in vendor.iterdir():
        (output / path.name).symlink_to((registry / extra if path.name == extra else path).resolve())


def application_graphs(registry, manifest):
    """Resolve the actual application targets without invoking a Windows compiler or linker."""
    def tree(folder, target, *args):
        data = command('cargo', 'tree', '--frozen', '--target', target, '--edges', 'normal,build',
                       '--format', '{p}|{f}', '--prefix', 'none', *args, cwd=folder)
        identities = sorted({row.split('|')[0] for row in data.decode().splitlines() if '|' in row})
        selected = [name for name in identities if name.startswith(('windows_x86_64_', 'windows_aarch64_'))]
        return dict(packages=len(identities), platform=selected, tree=sha(data))

    vendor = ROOT / 'artifacts/rust/workspace-sources' / manifest / 'vendor'
    extra = ROOT / 'arm-vendor'
    arm_vendor(vendor, registry, extra)
    graphs = {}
    for windows in (MSVC, ARM):
        target = windows.replace('msvc', 'gnullvm')
        override = ['--config', f'source.reviewed-workspace.directory="{extra}"'] if windows == ARM else []
        worker = tree('rust', target, '-p', 'immich-folder-watch', *override)
        desktop = tree('.', target, '--manifest-path', 'rust/desktop/Cargo.toml',
                       '--config', 'source.crates-io.replace-with="reviewed-gui"',
                       '--config', f'source.reviewed-gui.directory="{registry}"')
        graphs[target] = dict(worker=worker, desktop=desktop)
    return graphs


def inside(number, applications):
    entry, = (r for r in donors(Path('/donors.json')) if r['number'] == number)
    tree = restore(entry)
    worker = {}
    for target in (HOST, MSVC, ARM):
        result = json.loads(command(sys.executable, '-B', QA / 'workspace_sources.py', target))
        worker[target] = dict(manifest=result['filteredSourceManifestSha256'], files=sum(result['verifiedSourceFiles'].values()),
                              crates=len(result['verifiedSourceFiles']), transport=result['hyperUtil']['treeSha256'],
                              graph=len(result['graph']), realtime=len(result['realtimeGraph']['metadata']),
                              receipt=sha(json.dumps(result, sort_keys=True).encode()))
    registry, _, gui = runpy.run_path('tools/codeql-rust/stage.py')['prepare_gui'](False)
    if applications:
        programs = application_graphs(Path(registry), worker[MSVC]['manifest'])
        command('git', 'diff', '--exit-code', 'HEAD')
        print(json.dumps(dict(number=number, revision=entry['revision'], tree=tree, archiveIds=entry['archiveIds'],
                              worker=worker, gui=gui, applications=programs), sort_keys=True))
        return
    notebook = {}
    targets = [MSVC, ARM]
    if number >= 85:
        targets.extend(t.replace('msvc', 'gnullvm') for t in (MSVC, ARM))
    for target in targets:
        graph = json.loads(command(sys.executable, '-B', QA / 'desktop-consumer/graph.py', target,
                                   '--registry', registry))
        notebook[target] = dict(packages=graph['packages'], graph=sha(json.dumps(graph, sort_keys=True).encode()))
    command(sys.executable, '-B', QA / 'native-notice-input.py', 'cache')
    output = Path('artifacts/rust/combined-profile/runs/candidate')
    command(sys.executable, '-B', QA / 'combined-profile/run.py', '--output', output)
    profile = json.loads((output / 'result.json').read_bytes())
    require(profile['passed'] and profile['revision'] == entry['revision'], 'Incorrect combined source receipt')
    command('git', 'diff', '--exit-code', 'HEAD')
    print(json.dumps(dict(number=number, revision=entry['revision'], tree=tree, archiveIds=entry['archiveIds'],
                          worker=worker, gui=gui, notebook=notebook, combined=profile['outputs']), sort_keys=True))


def recover(report, transfer, toolchain, temporary, applications):
    """Use a new private work tree per revision. Only metadata leaves each namespace."""
    records = donors(report)
    os.environ.update(GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='')
    pack = runpy.run_path(str(Path(__file__).with_name('kit.py')))['git_objects']
    results = []
    with tempfile.TemporaryDirectory(dir=temporary) as base:
        source = Path(base) / 'originals.tar'
        originals(transfer, source)
        for entry in records:
            if applications and entry['number'] < 85:
                continue
            with tempfile.TemporaryDirectory(dir=base) as tmp:
                area = Path(tmp)
                (area / 'scratch').mkdir()
                pack(area, entry['revision'])
                print(f"Restoring run {entry['number']} at {entry['revision']}", file=sys.stderr, flush=True)
                raw = command('bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
                              '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/host/bin:/usr/bin:/bin',
                              '--setenv', 'LC_ALL', 'C.UTF-8', '--setenv', 'CARGO_NET_OFFLINE', 'true',
                              '--setenv', 'CARGO_HOME', '/scratch/artifacts/rust/cargo-home',
                              '--ro-bind', '/usr', '/usr', '--ro-bind', '/etc/alternatives', '/etc/alternatives',
                              '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache', '--symlink', 'usr/bin', '/bin',
                              '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64', '--dev', '/dev',
                              '--proc', '/proc', '--tmpfs', '/tmp', '--ro-bind', toolchain, '/host',
                              '--ro-bind', report, '/donors.json', '--ro-bind', source, '/originals.tar',
                              '--ro-bind', area / 'project.pack', '/project.pack', '--ro-bind', __file__, '/recipe.py',
                              '--bind', area / 'scratch', '/scratch', '--chdir', '/scratch', '--',
                              'python3.13', '-IB', '/recipe.py', '--inside', str(entry['number']),
                              'applications' if applications else 'profile')
                result = json.loads(raw)
                require(result['revision'] == entry['revision'], 'Different run returned from namespace')
                results.append(result)
    return results


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--inside':
        inside(int(sys.argv[2]), sys.argv[3] == 'applications')
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--applications', action='store_true', help='resolve the four GNU-LLVM application pairs only')
        parser.add_argument('report', type=Path)
        parser.add_argument('transfer', type=Path)
        parser.add_argument('toolchain', type=Path)
        parser.add_argument('temporary', type=Path)
        parser.add_argument('output', type=Path)
        args = parser.parse_args()
        data = (json.dumps(recover(args.report, args.transfer, args.toolchain, args.temporary, args.applications), sort_keys=True, indent=2)
                + '\n').encode()
        with args.output.open('xb') as stream:
            stream.write(data)
        print(sha(data))
