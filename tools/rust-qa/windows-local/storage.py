"""Run a native storage compiler archive and the shipping C# store on the local Windows x64 guest."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

QA = Path(__file__).resolve().parents[1]
ROOT = QA.parents[1]
sys.path.insert(0, str(QA / 'storage'))
sys.path.insert(0, str(QA))
from evidence import relative_member, sha256, verify_fixture, write_json
from product_albums import observation as album_observation
from product_backup import observation as backup_observation
from product_clock import run as run_clock
from product_initialization import run as run_initialization
from product_mappings import run as run_mappings
from product_recovery import run as run_recovery
from product_repairs import observation as repair_observation
from product_source_reads import run as run_source_reads
from product_startup import run as run_startup
from realtime.guest import verify_host, verify_sources
from workspace_sources import mapping_hashes

TARGET = 'x86_64-pc-windows-msvc'
EXE = 'ifw-sqlite-assessment.exe'
WRITER = 'album_operations.exe'
READER = 'snapshot_rows.exe'
REPAIRS = 'repair_operations.exe'
BACKUP = 'wal_snapshot.exe'
INITIALIZER = 'initialize_profile.exe'
CLOCK = 'account_history.exe'
MAPPINGS = 'mapping_operations.exe'
READS = 'source_reads.exe'
STARTUP = 'storage_startup.exe'
WORKER_BACKUP = 'worker_snapshot.exe'
WORKER_VALIDATOR = 'worker_activity_backup.exe'
PROGRAMS = {EXE, WRITER, READER, REPAIRS, BACKUP, INITIALIZER, CLOCK, MAPPINGS, READS, STARTUP, WORKER_BACKUP, WORKER_VALIDATOR}
WORKER_TESTS = 'worker-tests/ImmichFolderWatch.Tests.Core.dll'
DLL = 'dotnet/StorageReadback.dll'
DOTNET = '21a46f1e5235cf4e844b9de5429f0e198b9c97a41f0503a66442f1d639ca3ee6'
SDK_SHA512 = ('24b670ad3d923bfcf47df6c3b034152398b42f6dbc388e10d783aee1cfb5e5817'
              'd399fc0ae2a12cfa822a55e61d34830ccb15c50ef6efee437ab874bb7c79430')


def unpack(archive, expected, revision, fixtures, scratch):
    inputs = json.loads((QA / 'storage/inputs.json').read_bytes())
    with archive.open('rb') as original:
        if not re.fullmatch('[0-9a-f]{64}', expected) or hashlib.file_digest(original, 'sha256').hexdigest() != expected:
            raise ValueError('The compiler archive differs from the original Actions digest')
        with ZipFile(original) as kit:
            index = json.loads(kit.read('storage-build.json'))
            files = index['files']
            names = [i.filename for i in kit.infolist() if not i.is_dir()]
            if (index['revision'] != revision or index['target'] != TARGET or not index['compilerRun'].isdecimal()
                    or index['fixtureManifestSha256'] != sha256(fixtures / 'manifest.json')
                    or index['lockSha256'] != sha256(QA / 'storage/Cargo.lock')
                    or sorted(names) != sorted([*files, 'storage-build.json'])
                    or not PROGRAMS <= files.keys()
                    or files[EXE] != index['rustExecutableSha256'] or files[DLL] != index['csharpAssemblySha256']):
                raise ValueError('Native compiler or test corpus identity differs')
            for name, checksum in files.items():
                path = scratch / relative_member(name)
                if (path == scratch or not path.resolve().is_relative_to(scratch)
                        or name not in PROGRAMS
                        and not name.startswith(('compiler/', 'dotnet/', 'worker-tests/'))):
                    raise ValueError('Unexpected native compiler output')
                path.parent.mkdir(parents=True, exist_ok=True)
                with kit.open(name) as src, path.open('xb') as dest:
                    shutil.copyfileobj(src, dest)
                if sha256(path) != checksum:
                    raise ValueError('Compiler member digest mismatch: ' + name)
            sources = json.loads(kit.read('compiler/first-party-source-hashes.json'))
            verify_sources(ROOT, sources)
            if not mapping_hashes().items() <= sources.items():
                raise ValueError('Missing reviewed mapping tables or Unicode notice in the compiler input record')
            startup = {'rust/apps/immich-folder-watch/examples/storage_startup.rs',
                       'rust/apps/immich-folder-watch/src/storage_session.rs', 'tools/rust-qa/storage/product_startup.py',
                       'tools/rust-qa/storage/dotnet/ProductStartup.cs'}
            reads = {'rust/crates/ifw-persistence/examples/source_reads.rs', 'rust/crates/ifw-persistence/src/mapping_read.rs',
                     'rust/crates/ifw-persistence/src/mapping_read/repairs.rs', 'tools/rust-qa/storage/product_journal_reads.py',
                     'tools/rust-qa/storage/product_source_reads.py', 'tools/rust-qa/storage/dotnet/ProductSourceReads.cs'}
            repairs = {'rust/crates/ifw-persistence/examples/repair_operations.rs',
                       'rust/crates/ifw-persistence/src/worker/repair_write.rs', 'rust/crates/ifw-persistence/src/worker.rs',
                       'tools/rust-qa/storage/product_repairs.py', 'tools/rust-qa/storage/dotnet/ProductRepairTransactions.cs',
                       'tools/rust-qa/legacy/InvariantUppercaseProfile.cs'}
            if not repairs <= sources.keys():
                raise ValueError('Missing native queued repair sources in the compiler input record')
            if not reads <= sources.keys():
                raise ValueError('Missing product source read or shipping observer compiler inputs')
            if not startup <= sources.keys():
                raise ValueError('Missing application storage startup or shipping observer compiler inputs')
            if json.loads(kit.read('compiler/native-graph.json')) != inputs['target_graphs'][TARGET]:
                raise ValueError('The Windows compiler graph differs from the selected profile')
    return index, inputs


def verify_compiler_inputs(area, files):
    worker_files = {WORKER_TESTS, 'compiler/activity-reference-build.log',
                    'worker-tests/ImmichFolderWatch.Tests.Core.deps.json',
                    'worker-tests/ImmichFolderWatch.Tests.Core.runtimeconfig.json',
                    'worker-tests/ImmichFolderWatch.Core.dll', 'worker-tests/ImmichFolderWatch.Immich.dll',
                    'worker-tests/ImmichFolderWatch.App.Shared.dll', 'worker-tests/testhost.dll',
                    'worker-tests/xunit.runner.visualstudio.testadapter.dll'}
    if not worker_files.issubset(files):
        raise ValueError('Missing shipping worker test or compiler inputs')
    for exe, project, log in ((CLOCK, 'ifw-persistence', 'product-build.log'),
                              (MAPPINGS, 'ifw-persistence', 'product-build.log'),
                              (READS, 'ifw-persistence', 'product-build.log'),
                              (STARTUP, 'immich-folder-watch', 'app-storage-build.log'),
                              (INITIALIZER, 'ifw-persistence', 'product-build.log'),
                              (WORKER_BACKUP, 'ifw-persistence', 'product-build.log'),
                              (WORKER_VALIDATOR, 'storage', 'worker-backup-build.log')):
        name = Path(exe).stem
        matches = []
        for line in (area / 'compiler' / log).read_bytes().splitlines():
            if line.startswith(b'{'):
                row = json.loads(line)
                if (row.get('reason') == 'compiler-artifact' and row.get('executable')
                        and row['target']['name'] == name and row['target']['kind'] == ['example']):
                    matches.append(row)
        if len(matches) != 1:
            raise ValueError(f'Missing unique native compiler record for {exe}')
        row = matches[0]
        cargo = PureWindowsPath(row['manifest_path'])
        if (cargo.parts[-2:] != (project, 'Cargo.toml') or PureWindowsPath(row['executable']).name != exe
                or PureWindowsPath(row['target']['src_path']) != cargo.parent / 'examples' / f'{name}.rs'
                or row['profile']['opt_level'] != '3' or row['profile']['test']):
            raise ValueError(f'Unexpected native compiler output for {exe}')


def worker_restarts(output, area, revision, sdk_archive, env):
    from run import run_worker_activities
    from worker_activity import SCENARIOS, replay

    sdk = area / 'worker-sdk'
    with sdk_archive.open('rb') as original:
        if hashlib.file_digest(original, 'sha512').hexdigest() != SDK_SHA512:
            raise ValueError('Expected the original Microsoft .NET SDK 10.0.401 win-x64 ZIP')
        with ZipFile(original) as package:
            package.extractall(sdk)
    host = sdk / 'dotnet.exe'
    vstest = sdk / 'sdk/10.0.401/vstest.console.dll'
    if sha256(host) != DOTNET or not vstest.is_file():
        raise ValueError('Missing original Windows x64 SDK host or VSTest')
    worker_env = dict(env, DOTNET_ROOT=str(sdk), PATH=str(sdk) + os.pathsep + env['PATH'],
                      DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1', DOTNET_NOLOGO='1')
    product, validator = area / WORKER_BACKUP, area / WORKER_VALIDATOR
    folder = output / 'worker-restarts'
    folder.mkdir()
    result = {'source': revision}
    run_worker_activities(folder, result, validator, product, area / WORKER_TESTS, str(host), worker_env, TARGET)
    for kind in SCENARIOS:
        case = 'worker-activity' if kind == 'download' else f'worker-{kind}-activity'
        readback = replay(folder / case, TARGET, revision, kind=kind,
                          product_executable=product, validator_executable=validator)
        field = 'readback' if kind == 'download' else kind + 'Readback'
        if readback != result['workerActivity'][field] or 'productBackup' not in readback:
            raise ValueError(f'The shipping {kind} restart or original product backup differs on replay')
    return {**result['workerActivity'], 'sdkArchiveSha512': SDK_SHA512, 'vstestSha256': sha256(vstest)}


def native_results(databases, inputs):
    rust = json.loads((databases / 'result.json').read_bytes())
    csharp = json.loads((databases / 'csharp-readback.json').read_bytes())
    journal = rust['FinalizedRollbackJournal']
    actual = {p.name: sha256(p) for p in (databases / 'newer-with-finalized-journal').iterdir() if p.is_file()}
    if (actual.keys() != {'state.db', 'state.db-journal'} or journal['RejectedVersion'] != 99
            or journal['SourceBefore'] != actual or journal['SourceAfter'] != actual):
        raise ValueError('The refused schema or finalized rollback journal bytes differ')
    protected = rust['ReadOnlyExisting']
    actual = {p.name: sha256(p) for p in (databases / 'supported-read-only').iterdir() if p.is_file()}
    if (protected['Observed'] is not True or 'state.db' not in actual
            or protected['SourceBefore'] != actual or protected['SourceAfter'] != actual):
        raise ValueError('The supported read-only database or its original bytes differ')
    supported = [row for row in rust['QuiescentWalPreflight'] if row['Case'] == 'supported-without-index']
    if len(supported) != 1 or supported[0]['OpenedValue'] != 1 or supported[0]['WriteRolledBack'] is not True:
        raise ValueError('The writable WAL profile did not roll back its provisional update')
    expected = [{'Case': name, 'Version': version, 'Value': version} for name, version in
                [('newer-with-index', 99), ('newer-without-index', 99), ('supported-without-index', 1)]]
    if (rust['Os'] != 'windows' or rust['Arch'] != 'x86_64' or rust['SQLiteSourceId'] != inputs['sqlite']['source_id']
            or csharp['OperatingSystem'] != 'windows' or csharp['Runtime'] != '10.0.12' or csharp['Assertions'] != 40
            or (csharp['OSArchitecture'], csharp['Architecture']) != ('X64', 'X64') or csharp['QuiescentWalPreflight'] != expected):
        raise ValueError('The guest did not return the native Rust and 40 C# comparisons including WAL readback')
    return rust, csharp


def run(archive, expected, output, dotnet, worker_sdk):
    if os.environ.get('GITHUB_ACTIONS') or platform.node().casefold() != 'ifw-qa25':
        raise ValueError('Use the disposable local Windows x64 VM')
    verify_host()
    if output == ROOT / 'artifacts/rust' or not output.is_relative_to(ROOT / 'artifacts/rust'):
        raise ValueError('Choose a new local output below checkout artifacts/rust')
    if dotnet.name.lower() != 'dotnet.exe' or sha256(dotnet) != DOTNET:
        raise ValueError('The explicit runtime is not the reviewed 10.0.12 win-x64 host')
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    fixtures = ROOT / 'rust/tests/fixtures/legacy/windows'
    verify_fixture(fixtures, 'windows')
    output.mkdir(parents=True, exist_ok=False)
    databases = output / 'databases'
    with TemporaryDirectory(dir=output) as tmp:
        area = Path(tmp)
        build, inputs = unpack(archive, expected, revision, fixtures, area)
        verify_compiler_inputs(area, build['files'])
        machine = runpy.run_path(str(QA / 'windows-performance/build.py'))['pe_machine']
        if any(machine(path) != 0x8664 for path in [dotnet, *(area / name for name in PROGRAMS)]):
            raise ValueError('The native programs require AMD64 PE images')
        env = {k: v for k, v in os.environ.items() if k.upper() in
               {'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PROCESSOR_ARCHITECTURE'}}
        env.update(PATH=str(dotnet.parent) + os.pathsep + str(Path(env['SYSTEMROOT']) / 'System32'),
                   TEMP=tmp, TMP=tmp, DOTNET_ROOT=str(dotnet.parent), DOTNET_MULTILEVEL_LOOKUP='0',
                   DOTNET_CLI_HOME=tmp, DOTNET_CLI_TELEMETRY_OPTOUT='1', IFW_ORACLE_EXPECT_ARCH='x64')
        destination = output / 'product-albums'
        for label, command in [('rust', [area / EXE, fixtures, databases]), ('csharp', [dotnet, area / DLL, databases]),
                               ('product-albums', [dotnet, area / DLL, '--product-albums', area / WRITER, area / READER, destination]),
                               ('product-repairs', [dotnet, area / DLL, '--product-repairs', area / REPAIRS, output / 'product-repairs']),
                               ('product-worker-repairs', [dotnet, area / DLL, '--product-worker-repairs', area / REPAIRS,
                                                           output / 'product-worker-repairs']),
                               ('product-backup', [dotnet, area / DLL, '--product-backup', area / BACKUP, output / 'product-backup'])]:
            with (output / (label + '.log')).open('xb') as log:
                subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=120, check=True)
        albums = album_observation(destination, area / WRITER, area / READER, 'windows', 'x64')
        repairs = repair_observation(output / 'product-repairs', area / REPAIRS, 'windows', 'x64')
        worker_repairs = repair_observation(output / 'product-worker-repairs', area / REPAIRS, 'windows', 'x64',
                                             queued=True, assembly=area / DLL)
        backups = backup_observation(output / 'product-backup', area / BACKUP, area / DLL,
                                     area / 'dotnet/ImmichFolderWatch.Core.dll', 'windows', 'x64')
        initialization = run_initialization(output / 'product-initialization', area / INITIALIZER, area / DLL,
                                            str(dotnet), env, 'windows', 'x64')
        recovery = run_recovery(output / 'product-recovery', area / INITIALIZER, area / DLL,
                                str(dotnet), env, 'windows', 'x64')
        startup = run_startup(output / 'product-startup', area / STARTUP, area / INITIALIZER, area / DLL,
                              str(dotnet), env, 'windows', 'x64')
        clocks = run_clock(output / 'product-clock', area / CLOCK, area / DLL, str(dotnet), env, 'windows', 'x64')
        mappings = run_mappings(output / 'product-mappings', area / MAPPINGS, area / DLL, str(dotnet), env, 'windows', 'x64')
        reads = run_source_reads(output / 'product-source-reads', area / READS, area / DLL, str(dotnet), env, 'windows', 'x64')
        activities = worker_restarts(output, area, revision, worker_sdk, env)
    rust, csharp = native_results(databases, inputs)
    verify_fixture(fixtures, 'windows')
    write_json(output / 'guest.json', {'revision': revision, 'compilerRun': build['compilerRun'], 'target': TARGET,
               'archiveSha256': expected, 'dotnetSha256': DOTNET, 'host': platform.node(), 'os': platform.platform(),
               'rust': rust, 'csharp': csharp, 'productAlbums': albums, 'productRepairs': repairs,
               'productWorkerRepairs': worker_repairs,
               'productBackup': backups, 'productInitialization': initialization, 'productRecovery': recovery,
               'productClock': clocks, 'productMappings': mappings, 'productSourceReads': reads, 'productStartup': startup,
               'workerActivity': activities,
               'files': {p.relative_to(output).as_posix(): sha256(p)
                                                        for p in sorted(output.rglob('*')) if p.is_file()}})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sha256', help='original Actions artifact digest')
    parser.add_argument('output', type=Path)
    parser.add_argument('--dotnet', required=True, type=Path, help='private original .NET 10.0.12 x64 runtime host')
    parser.add_argument('--worker-sdk', required=True, type=Path, help='original Microsoft .NET SDK 10.0.401 win-x64 ZIP')
    args = parser.parse_args()
    run(args.archive.resolve(strict=True), args.sha256.removeprefix('sha256:'), args.output.resolve(),
        args.dotnet.resolve(strict=True), args.worker_sdk.resolve(strict=True))
