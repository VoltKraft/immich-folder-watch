"""Reproduce the Windows x64 storage comparison from two Git trees and a fresh ISO."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import zipfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OFFLINE = HERE.parent/'prototype/offline/windows'
sys.path.insert(0, str(OFFLINE))
import guest_media
import guest_vm as vm

REVISION = '659dcc94dbef2d72ad33e375680aad1db17186ba'
BASELINE = '19dcbaf63be583c4cf9071302abeb9ccdc2bd3dc'
RUN = 49117965736
ARTIFACT = 16677538825
ARCHIVE = 'c26ffe6c9fbe1c33faace90b3f0b6cde335699c014fd32ddfd343ec7a55be498'
RUNTIME = 'da3947e6acbb5228e4e987c7585aa40ce2d7000856e3da0804e6ee3771e806dc'
SDK = 'c1b96dea223e1ab2af8a51187e0cc96338d14c68834be1656136be18953cea09'
CRT = 'd1f4225df2cd877dbf130d5668a021dce3f94118455ff5ec952061c30afc9ce7'
DOTNET = '21a46f1e5235cf4e844b9de5429f0e198b9c97a41f0503a66442f1d639ca3ee6'
VSTEST = '91dcbdec96771c30f9473e15f42c38410c78507962fc47d8e7a038c9c545151d'
DVD = '55d7c12222c03161e554a7f3286f7651ef3333a73dcd43cb010c0050fa0fdd07'
MANIFEST = 'd6f32234b2f5a85bdada321f658213e1e54353896c387ff0f6084fa34ec755f6'
TARGET = 'x86_64-pc-windows-msvc'
RAM = 3072
RUNNER = HERE/'storage_guest_run.py'
RETURNED = {'storage.zip', 'stdout.log', 'stderr.log'}


def archive_input(actions):
    """Match the original download, compiler run and Actions record before extracting any bytes."""
    metadata = vm.read(actions/'storage.json')
    run = metadata['workflow_run']
    name = 'rust-storage-windows-x64-' + REVISION
    if (metadata['id'] != ARTIFACT or metadata['expired'] is not False or metadata['name'] != name
            or metadata['digest'] != 'sha256:'+ARCHIVE or run['id'] != RUN or run['head_sha'] != REVISION
            or run['head_branch'] != 'rewrite/rust' or run['repository_id'] != 1152889808):
        raise ValueError('Different Actions artifact or source revision.')
    path = guest_media.checked(actions/(name+'.zip'), ARCHIVE)
    with zipfile.ZipFile(path) as archive:
        receipt = json.loads(archive.read('storage-build.json'))
    if (receipt['revision'], receipt['compilerRun'], receipt['target']) != (REVISION, str(RUN), TARGET):
        raise ValueError('Unexpected native compiler receipt.')
    return path, receipt


def checkout(output):
    """Archive only the two commits and their original trees, without remotes or host settings."""
    def git(*args, cwd=ROOT, data=None):
        return subprocess.check_output(['git', *args], cwd=cwd, input=data, env=env)

    env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
    ids = set()
    for commit in (REVISION, BASELINE):
        ids.update((commit.encode(), git('rev-parse', commit+'^{tree}').strip()))
        for row in git('ls-tree', '-rtz', commit).split(b'\0')[:-1]:
            mode, kind, oid = row.split(b'\t', 1)[0].split()
            if mode not in (b'040000', b'100644', b'100755') or kind not in (b'tree', b'blob'):
                raise ValueError('Only directories and regular Git files are expected.')
            ids.add(oid)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp)
        db = root/'.git'
        packs = db/'objects/pack'
        packs.mkdir(parents=True)
        (db/'refs/heads').mkdir(parents=True)
        data = git('pack-objects', '--stdout', '--threads=1', '--window=0', '--no-reuse-object',
                   '--no-reuse-delta', '--compression=6', data=b'\n'.join(sorted(ids))+b'\n')
        pack = packs/('pack-'+data[-20:].hex()+'.pack')
        pack.write_bytes(data)
        git('index-pack', '-o', pack.with_suffix('.idx'), pack)
        (db/'HEAD').write_text(REVISION+'\n')
        (db/'shallow').write_text(REVISION+'\n'+BASELINE+'\n')
        (db/'config').write_text('[core]\n repositoryformatversion = 0\n bare = false\n autocrlf = true\n')
        git('fsck', '--full', '--no-dangling', cwd=root)
        with zipfile.ZipFile(output, 'x') as kit:
            kit.writestr(zipfile.ZipInfo('.git/refs/heads/'), b'')
            for path in sorted(db.rglob('*')):
                if path.is_file():
                    kit.writestr(zipfile.ZipInfo(path.relative_to(root).as_posix()), path.read_bytes())


def check_checkout(path, archive):
    """Recreate the Windows checkout line endings and replay the original compiler checks on Linux."""
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        root = Path(tmp)
        with zipfile.ZipFile(path) as kit:
            kit.extractall(root)
        subprocess.run(['git', 'restore', '--source=HEAD', '--staged', '--worktree', '--', '.'],
                       cwd=root, check=True, env=dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull))
        subprocess.run([sys.executable, '-IB', '-c', """
from pathlib import Path
import runpy, sys, tempfile
qa = runpy.run_path('tools/rust-qa/windows-local/storage.py')
fixtures = Path('rust/tests/fixtures/legacy/windows')
qa['verify_fixture'](fixtures, 'windows')
with tempfile.TemporaryDirectory(dir='.') as tmp:
    area = Path(tmp).resolve()
    build, inputs = qa['unpack'](Path(sys.argv[1]), sys.argv[2], sys.argv[3], fixtures, area)
    qa['verify_compiler_inputs'](area, build['files'])
""", archive, ARCHIVE, REVISION], cwd=root, check=True)


def prepare(args):
    archive, _ = archive_input(args.actions)
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        stage = Path(tmp)
        for name, path, expected in [('storage.zip', archive, ARCHIVE), ('git.zip', args.mingit, guest_media.MINGIT),
                                     ('dotnet.zip', args.runtime, RUNTIME), ('sdk.zip', args.sdk, SDK),
                                     ('runner.py', RUNNER, vm.SHA(RUNNER))]:
            shutil.copyfile(path, stage/name)
            guest_media.checked(stage/name, expected)
        checkout(stage/'checkout.zip')
        check_checkout(stage/'checkout.zip', stage/'storage.zip')
        record = dict(revision=REVISION, baseline=BASELINE, compilerRun=RUN, artifactId=ARTIFACT, vcRuntime=CRT,
                      files={p.name:vm.SHA(p) for p in sorted(stage.iterdir())})
        vm.SAVE(stage/'inputs.json', record)
        shutil.copyfile(stage/'inputs.json', args.output/'inputs.json')
        iso = guest_media.write_iso(stage, args.output/'storage.iso')
        vm.SAVE(args.output/'media.json', dict(iso=iso, manifest=vm.SHA(stage/'inputs.json')))
        if iso != DVD or vm.SHA(stage/'inputs.json') != MANIFEST:
            raise ValueError('The DVD or its manifest differs from the original reconstruction.')


def verify_history(report, compiled):
    """Match the physical database families and four worker snapshots to native readbacks."""
    files = report['files']
    def unchanged(row, folder, names):
        physical = {k.removeprefix(folder):v for k,v in files.items() if k.startswith(folder)}
        if set(physical) != names or row['SourceBefore'] != physical or row['SourceAfter'] != physical:
            raise ValueError(f'The original {folder} database or sidecars changed.')

    rust = report['rust']
    wal = {row['Case']:row for row in rust['QuiescentWalPreflight']}
    for case in ('newer-with-index', 'newer-without-index'):
        row = wal[case]
        if (row['MainVersion'], row['CommittedVersion'], row['RejectedVersion']) != (1, 99, 99):
            raise ValueError('The newer version committed in the WAL was not refused.')
        names = {'state.db', 'state.db-wal'}
        if case == 'newer-with-index':
            names.add('state.db-shm')
        unchanged(row, 'databases/'+case+'/', names)
    writable = wal['supported-without-index']
    if (len(rust['QuiescentWalPreflight']) != 3 or writable['OpenedValue'] != 1
            or writable['WriteRolledBack'] is not True):
        raise ValueError('Incomplete writable WAL comparison.')
    journal = rust['FinalizedRollbackJournal']
    protected = rust['ReadOnlyExisting']
    if journal['RejectedVersion'] != 99 or protected['Observed'] is not True:
        raise ValueError('Unexpected rollback journal or protected database result.')
    unchanged(journal, 'databases/newer-with-finalized-journal/', {'state.db', 'state.db-journal'})
    unchanged(protected, 'databases/supported-read-only/', {'state.db'})

    activity = report['workerActivity']
    if report['dotnetSha256'] != DOTNET or activity['vstestSha256'] != VSTEST:
        raise ValueError('Different .NET runtime or VSTest host.')
    for key, name in [('productExecutable','worker_snapshot.exe'), ('rustExecutable','worker_activity_backup.exe'),
                      ('testAssembly','worker-tests/ImmichFolderWatch.Tests.Core.dll')]:
        if activity[key] != compiled[name]:
            raise ValueError('Different worker or test executable.')
    for kind in ('', 'upload', 'deletion', 'repair'):
        data = activity[kind+'Readback' if kind else 'readback']
        backup = data['productBackup']
        folder = 'worker-restarts/worker-'+(kind+'-' if kind else '')+'activity/'
        snapshot = 'product/ifw-backup-0000000000000001/snapshot.db'
        if (data['target'] != TARGET or backup['sameFileAtHandoff'] is not True or backup['path'] != snapshot
                or backup['productExecutableSha256'] != activity['productExecutable']
                or backup['validatorExecutableSha256'] != activity['rustExecutable']
                or data['restoredSha256'] != backup['snapshotSha256'] or files[folder+snapshot] != data['restoredSha256']):
            raise ValueError('Worker handoff differs from its closed product snapshot.')


def verify_result(path, compiled):
    """Read the ZIP in place. No returned executable is extracted or run on the host."""
    with zipfile.ZipFile(path) as archive:
        report = json.loads(archive.read('storage/guest.json'))
        expected = ['storage/'+k for k in report['files']] + ['storage/guest.json']
        if sorted(archive.namelist()) != sorted(expected):
            raise ValueError('Missing, duplicate or unrecorded storage output.')
        for name, value in report['files'].items():
            with archive.open('storage/'+name) as member:
                if hashlib.file_digest(member, 'sha256').hexdigest() != value:
                    raise ValueError('Storage output digest mismatch.')
        for key, name in [('rust','result.json'), ('csharp','csharp-readback.json')]:
            if json.loads(archive.read('storage/databases/'+name)) != report[key]:
                raise ValueError('Returned storage report differs from the native observations.')
    if (report['revision'] != REVISION or report['archiveSha256'] != ARCHIVE or report['compilerRun'] != str(RUN)
            or report['host'].upper() != 'IFW-QA25' or report['target'] != TARGET
            or report['rust']['Arch'] != 'x86_64' or report['rust']['Os'] != 'windows'):
        raise ValueError('Different storage build or Windows host.')
    csharp = report['csharp']
    expected = [dict(Case=name, Version=value, Value=value) for name, value in
                [('newer-with-index', 99), ('newer-without-index', 99), ('supported-without-index', 1)]]
    if (csharp['Assertions'] != 40 or csharp['Runtime'] != '10.0.12' or csharp['Architecture'] != 'X64'
            or csharp['OperatingSystem'] != 'windows' or csharp['OSArchitecture'] != 'X64'
            or csharp['QuiescentWalPreflight'] != expected):
        raise ValueError('Incomplete C# comparison.')
    verify_history(report, compiled)
    return dict(revision=REVISION, compilerRun=RUN, archiveSha256=ARCHIVE, resultsSha256=vm.SHA(path),
                files=len(report['files']), csharpAssertions=csharp['Assertions'], wal=expected, workerRestarts=4)


def readback(work, output, report, token, compiled):
    """Read fixed file names from the closed FAT disk and compare them with COM1."""
    dest = output/'returned'
    dest.mkdir()
    def copy(name):
        subprocess.run(['mcopy', '-i', work/'msi-results.fat', '::'+name, dest/name], check=True, capture_output=True)
    copy('BOUND.ID')
    if (dest/'BOUND.ID').read_text() != token or not report:
        raise ValueError('Missing COM1 receipt or different storage output disk.')
    copy('guest.json')
    if (vm.read(dest/'guest.json') != report or report['actor']['token'] != token
            or report['actor']['host'].upper() != 'IFW-QA25' or not set(report['files']) <= RETURNED):
        raise ValueError('The storage report differs between COM1 and the closed disk.')
    for name, sha in report['files'].items():
        copy(name)
        guest_media.checked(dest/name, sha)
    if set(report['files']) != RETURNED or report['exitCode'] != 0:
        raise RuntimeError('The native storage comparison did not complete. Check the returned logs.')
    return verify_result(dest/'storage.zip', compiled)


def seed(work, python, manifest):
    """Use the shared installation answer and a storage-specific standard-user task."""
    folder = work/'seed'
    folder.mkdir()
    vm.DESKTOP['answer'](folder, True)
    answer = folder/'Autounattend.xml'
    xml = answer.read_bytes()
    if xml.count(b'<ComputerName>IFW-DESKTOP-QA</ComputerName>') != 1:
        raise ValueError('Unexpected desktop answer file.')
    answer.write_bytes(xml.replace(b'<ComputerName>IFW-DESKTOP-QA</ComputerName>',
                                   b'<ComputerName>IFW-QA25</ComputerName>'))
    vm.FAT['create_evidence_disk'](work, folder)
    token = (folder/'BOUND.ID').read_text(encoding='ascii')
    template = (HERE/'storage_guest.ps1').read_text(encoding='ascii')
    session = template.replace('@VOLUME_TOKEN@', token).replace('@INPUTS_SHA@', manifest).replace('@RUNNER_SHA@', vm.SHA(RUNNER))
    (folder/'session.ps1').write_text(session, encoding='ascii')
    for path in ('desktop-connection/provision.ps1', 'desktop-connection/clear-logon.ps1', 'core-worker/finish.ps1'):
        shutil.copyfile(HERE/path, folder/Path(path).name)
    shutil.copyfile(python, folder/'python.zip')
    vm.DESKTOP['make_dvd'](work/'seed.iso', 'IFWGUISEED', folder)
    shutil.rmtree(folder)
    return token


def run(args):
    """Use one monitored KVM guest on a new encrypted disk with no NIC or backing file."""
    _, receipt = archive_input(args.actions)
    iso = args.media/'storage.iso'
    manifest = args.media/'inputs.json'
    for path, digest in [(args.windows_iso, vm.BOOT.ISO_SHA), (args.python, vm.BOOT.PYTHON_SHA),
                         (iso, DVD), (manifest, MANIFEST)]:
        if ',' in str(path) or not path.is_file():
            raise ValueError('Expected an ordinary file with no commas in the path.')
        guest_media.checked(path, digest)
    guest_media.checked(RUNNER, vm.read(manifest)['files']['runner.py'])
    drivers = [Path(__file__), RUNNER, HERE/'storage_guest.ps1', OFFLINE/'guest_vm.py', HERE/'guest_slot.py',
               HERE/'publication-powercut/supervisor.py', HERE/'desktop-connection/encrypted_disk.py',
               HERE/'desktop-connection/install.py', HERE/'desktop-connection/provision.ps1',
               HERE/'desktop-connection/clear-logon.ps1', HERE/'desktop-connection/reserve_watch.py',
               HERE/'desktop-connection/prototype_msi_disc.py', HERE/'core-worker/finish.ps1', HERE/'core-worker/unattend.xml']
    vm.SAVE(args.output/'inputs.json', dict(media=vm.read(manifest), dvd=vm.SHA(iso), python=vm.BOOT.PYTHON_SHA,
            windowsIso=vm.BOOT.ISO_SHA, ramMiB=RAM, network='none', drivers={str(p.relative_to(ROOT)):vm.SHA(p) for p in drivers}))
    config = SimpleNamespace(compiler_iso=iso, windows_iso=args.windows_iso, ram=RAM)
    build = SimpleNamespace(manifest=vm.SHA(manifest))
    lifecycle = {}
    with tempfile.TemporaryDirectory(prefix='ifw-storage-', dir='/tmp') as tmp:
        work = Path(tmp)
        vm.DESKTOP['encrypted_headroom'](work, guest_ram_mib=RAM)
        token = seed(work, args.python, build.manifest)
        try:
            with vm.SHARED['SHARED']['shared_slot'](vm.SHARED['SLOT']) as fd:
                with vm.DISK['encrypted_disk'](work, lifecycle) as disk:
                    try:
                        report = vm.native(config, work, args.output, disk, fd, token, build)
                    finally:
                        if (work/'serial.log').exists():
                            shutil.copyfile(work/'serial.log', args.output/'serial.log')
                result = readback(work, args.output, report, token, receipt['files'])
        finally:
            vm.SAVE(args.output/'encrypted-disk.json', lifecycle)
    if (work.exists() or not lifecycle.get('keyDestroyed') or not lifecycle.get('removed')
            or vm.read(args.output/'shutdown-request.json') != dict(acknowledged=True, error=[])):
        raise ValueError('Incomplete guest shutdown or storage cleanup.')
    vm.SAVE(args.output/'verified.json', result)
    print(args.output/'verified.json', vm.SHA(args.output/'verified.json'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='operation', required=True)
    for name, flags in [('prepare', ('mingit', 'sdk', 'runtime')), ('run', ('media', 'windows-iso', 'python'))]:
        mode = modes.add_parser(name)
        for flag in ('actions', 'output', *flags):
            mode.add_argument('--'+flag, type=lambda s: Path(s).resolve(), required=True)
    args = parser.parse_args()
    os.umask(0o077)
    args.output.mkdir(parents=True, exist_ok=False)
    (prepare if args.operation == 'prepare' else run)(args)


if __name__ == '__main__':
    def stop(signum, frame):
        raise InterruptedError(f'Stop requested: {signum}')
    signal.signal(signal.SIGTERM, stop)
    main()
