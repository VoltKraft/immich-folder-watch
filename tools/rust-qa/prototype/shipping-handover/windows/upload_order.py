"""Compare upload admission order on NTFS with the Windows MSI worker and the ordinary Rust desktop."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile

HERE = Path(__file__).resolve().parent
QA = HERE if (HERE / 'windows_editor.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(QA))
sys.path.insert(0, str(HERE))
import remote_time
import windows_editor
import windows_guest


def check_shipping(shipping):
    claim = json.loads((shipping / 'shipping-worker.json').read_bytes())
    assert claim['msiSha256'] == remote_time.MSI and claim['installRecordSha256'] == remote_time.INSTALL_RECORD
    assert remote_time.digest(shipping / 'runtime.zip') == claim['runtimeSha256'] == remote_time.RUNTIME
    assert remote_time.digest(shipping / 'msi-worker.zip') == claim['workerArchiveSha256']
    return claim


def prepare(shipping, sdk, output):
    claim = check_shipping(shipping)
    source = QA / 'dotnet/OverlapReference.cs'
    assert '--observe-queue' in source.read_text()
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=output) as temp:
        refs = sorted((sdk / 'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
        with zipfile.ZipFile(shipping / 'msi-worker.zip') as archive:
            for leaf in ('ImmichFolderWatch.Core.dll', 'ImmichFolderWatch.Immich.dll',
                         'Microsoft.Extensions.Logging.Abstractions.dll', 'Microsoft.Extensions.Hosting.Abstractions.dll'):
                p = Path(archive.extract(leaf, temp))
                assert remote_time.digest(p) == claim['msiFiles'][leaf]
                refs.append(p)
        assembly = output / 'QueueReference.dll'
        subprocess.run([sdk / 'dotnet', sdk / 'sdk/10.0.401/Roslyn/bincore/csc.dll', '-nologo', '-nostdlib',
                        '-deterministic', '-target:exe', '-out:' + str(assembly),
                        *['-reference:' + str(p) for p in refs], source], check=True)
    (output / 'queue-observer.json').write_text(json.dumps(dict(sourceSha256=remote_time.digest(source),
        assemblySha256=remote_time.digest(assembly), msiSha256=claim['msiSha256']), indent=2) + '\n')


@contextmanager
def shipping_command(shipping, observer, area):
    claim = check_shipping(shipping)
    metadata = json.loads((observer / 'queue-observer.json').read_bytes())
    assert metadata['msiSha256'] == claim['msiSha256']
    source = HERE / 'OverlapReference.cs'
    if not source.is_file():
        source = QA / 'dotnet/OverlapReference.cs'
    assert metadata['sourceSha256'] == remote_time.digest(source)
    with zipfile.ZipFile(shipping / 'runtime.zip') as archive:
        archive.extractall(area / 'runtime')
    with zipfile.ZipFile(shipping / 'msi-worker.zip') as archive:
        archive.extractall(area / 'msi')
    assert all(remote_time.digest(area / 'msi' / name) == pin for name, pin in claim['msiFiles'].items())
    stub = area / 'msi/QueueReference.dll'
    shutil.copyfile(observer / stub.name, stub)
    assert remote_time.digest(stub) == metadata['assemblySha256']
    cmd = [area / 'runtime/dotnet.exe', 'exec', '--depsfile', area / 'msi/ImmichFolderWatch.deps.json',
           '--runtimeconfig', area / 'msi/ImmichFolderWatch.runtimeconfig.json', stub]
    yield cmd, dict(msiSha256=claim['msiSha256'], installRecordSha256=claim['installRecordSha256'],
                    runtimeSha256=claim['runtimeSha256'], observer=metadata,
                    workerAssemblies={n:v for n,v in claim['msiFiles'].items() if n.startswith('ImmichFolderWatch.')})


def observed_start(area, sessions, *, gui=None, shipping=None, previous=False):
    if gui:
        ps = ("[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);$ErrorActionPreference='Stop';"
              + windows_editor.EDITOR_INPUT + (HERE / 'launch_controls.ps1').read_text('ascii')
              + (HERE / 'upload_order.ps1').read_text('ascii'))

    @contextmanager
    def start(profile, database, env):
        index = len(sessions)
        stderr, stop = area / f'session-{index}.stderr', area / f'session-{index}.stop'
        if gui:
            command = [*windows_guest.PS, ps]
            env = dict(env, IFW_EDITOR_EXE=str(gui), IFW_EDITOR_PROFILE=str(profile), IFW_QUEUE_STOP=str(stop),
                       IFW_QUEUE_PREVIOUS=str(int(previous)))
        else:
            command = [*shipping, profile / 'active/config.yaml', database, '--observe-queue']
        with stderr.open('wb') as errors, subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                            stderr=errors) as process:
            lines, snapshots = [], []
            def read():
                for raw in process.stdout:
                    line = raw.decode('utf-8-sig', 'replace').rstrip()
                    lines.append(line)
                    if gui:
                        snapshots.append(json.loads(line))
            reader = threading.Thread(target=read, daemon=True)
            reader.start()
            def observation():
                if process.poll() is not None:
                    raise RuntimeError(f'Native observer stopped early ({process.returncode}): {stderr.read_text(errors="replace")[-2000:]}')
                return list(snapshots if gui else lines)
            try:
                yield observation
            except Exception as error:
                error.add_note('Latest native observations: ' + str((snapshots if gui else lines)[-5:])[-1700:])
                raise
            finally:
                if gui:
                    stop.touch()
                elif process.poll() is None:
                    process.stdin.write(b'stop\n')
                    process.stdin.flush()
                try:
                    code = process.wait(timeout=55)
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=10)
                    reader.join(timeout=10)
                assert code == 0 and not reader.is_alive(), (code, stderr.read_text(errors='replace')[-2400:])
            lines_digest = hashlib.sha256('\n'.join(lines).encode()).hexdigest()
            if gui:
                quit_record = snapshots[-1]
                assert quit_record['quit'] == 0 and quit_record['watcherPid']
                sessions.append(dict(editorPid=quit_record['editorPid'], watcherPid=quit_record['watcherPid'],
                                     hwnd=quit_record['window'], samples=len(snapshots)-1, logSha256=lines_digest,
                                     overview=[r for r in snapshots if r.get('operation') or r.get('unchanged')]))
            else:
                sessions.append(dict(pid=process.pid, logSha256=lines_digest, lines=len(lines),
                    queueLog=[line for line in lines if 'Queued file ' in line or 'Upload succeeded for' in line]))
    return start


def run_trial(worker, desktop, area, order, *, shipping=None, previous=False):
    import upload_queue_order as fixture
    home = area / order
    home.mkdir()
    records = []
    start = observed_start(area, records, gui=None if shipping else desktop, shipping=shipping, previous=previous)
    evidence = fixture.trial(worker, home, order, previous=previous, start=start, shipping=bool(shipping))
    assert len(records) == 2, records
    if not shipping:
        assert records[0]['editorPid'] != records[1]['editorPid'] and records[0]['watcherPid'] != records[1]['watcherPid']
        lines = [line for p in sorted((home/'profile/active/activity').glob('immich-folder-watch-*.log'))
                 for line in p.read_text(encoding='utf-8-sig').splitlines() if 'Upload succeeded for ' in line]
        assert lines, 'Expected committed upload entries in the ordinary Windows worker log'
        evidence['activity'] = lines
    return dict(observed=evidence, sessions=records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='operation', required=True)
    build = commands.add_parser('prepare')
    build.add_argument('--shipping', type=Path, required=True)
    build.add_argument('--sdk', type=Path, required=True)
    build.add_argument('--output', type=Path, required=True)
    trial = commands.add_parser('trial')
    trial.add_argument('desktop', type=Path)
    trial.add_argument('worker', type=Path)
    trial.add_argument('--previous', action='store_true')
    trial.add_argument('--shipping', type=Path)
    trial.add_argument('--observer', type=Path)
    args = parser.parse_args()
    if args.operation == 'prepare':
        return prepare(args.shipping.resolve(strict=True), args.sdk.resolve(strict=True), args.output.resolve())
    gui, worker = (p.resolve(strict=True) for p in (args.desktop, args.worker))
    if worker != gui.with_name('immich-folder-watch-worker.exe') or bool(args.shipping) != bool(args.observer):
        parser.error('Supply the paired Windows programs and both MSI input directories when comparing .NET')
    result = dict(preflight=windows_guest.preflight(), executableSha256={p.name:remote_time.digest(p) for p in (gui,worker)})
    with tempfile.TemporaryDirectory(prefix='ifw-queue-order-') as name:
        area = Path(name)
        if args.shipping:
            with shipping_command(args.shipping, args.observer, area) as (command, inputs):
                result['msiInputs'] = inputs
                for order in ('oldestFirst','newestFirst'):
                    case=area/('msi-'+order);case.mkdir()
                    result['msi-'+order] = run_trial(worker, gui, case, order, shipping=command)
        for order in ('oldestFirst','newestFirst'):
            case=area/('rust-'+order);case.mkdir()
            result['rust-'+order] = run_trial(worker, gui, case, order, previous=args.previous)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
