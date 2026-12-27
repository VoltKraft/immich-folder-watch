"""Compare two ordinary Rust watcher launches with a signed .NET changed-content restart trace."""
import argparse
from contextlib import ExitStack
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS / 'RustCompatibilityOracle/installed/interop'))
import changed_content_restart as oracle

PHASES = [('original', oracle.ORIGINAL), ('restarted', oracle.RESTARTED)]


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + '\n')


def trace(posts, root):
    transfers, created = {}, {}
    for post in posts:
        if post['kind'] == 'matched-image':
            parts = oracle.fields(post['contentType'], (root / post['bodyFile']).read_bytes())
            name = post['filename']
            timestamp = parts.pop('fileCreatedAt').decode()
            assert created.setdefault(name, timestamp) == timestamp
            media = parts.pop('assetData')
            fields = {k: v.decode() for k, v in parts.items()}
            assert fields['isFavorite'] == 'false' and fields['filename'] == name
            transfers.setdefault(post['phase'], {}).setdefault(name, []).append(
                dict(status=post['status'], mediaSha256=oracle.digest(media), bytes=len(media), fields=fields))
    return transfers, created


def watcher(argv, revision, phase, out):
    log = out / (phase + '.jsonl')
    expected = 2 if phase == 'original' else 1
    with log.open('wb') as stdout, (out / (phase + '.stderr')).open('wb') as stderr:
        # Match the native editor's Action::Watch arguments, including the saved settings revision.
        with subprocess.Popen([*argv, 'watch', '--progress', '--connection-status', '--connection-details',
                               '--expect-revision', revision], stdin=subprocess.PIPE, stdout=stdout, stderr=stderr) as proc:
            try:
                deadline = time.monotonic() + 30
                while True:
                    reports = [json.loads(line) for line in log.read_bytes().splitlines(keepends=True)
                               if line.endswith(b'\n')]
                    final = next((r for r in reports if r.get('uploaded') == expected and r['pending'] == 0
                                  and not r['failed'] and r['unchanged'] == 2 - expected), None)
                    if final is not None and any(r.get('serverReachable') is True for r in reports):
                        break
                    if proc.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError(f'{phase} watcher did not complete its scan and loopback check; see {log.name}')
                    time.sleep(.05)
                proc.stdin.write(b'stop\n')
                proc.stdin.flush()
                assert proc.wait(timeout=25) == 0
                return dict(pid=proc.pid, exit=proc.returncode, finalReport=final)
            finally:
                if proc.poll() is None:
                    proc.kill()


def compare():
    out, ref, binary = Path('/output'), Path('/reference'), Path('/subject/immich-folder-watch-worker')
    original = read(ref / 'result.json')
    control = original['changedContentRestart']
    assert original['passed'] and original['nativeMachine'] == 'x86_64' and control['passed']
    assert original['verifiedSigningKey'] == '4ED65AC1C14D559C721C7A8B44B33451708EAD7D'
    assert sha(ref / 'inputs.json') == original['inputs']
    inputs = read(ref / 'inputs.json')
    assert sha(ref / 'observer-source.zip') == inputs['observerArchive']
    assert inputs['ostree'] == 'abeebe13b83cc4b8246fb4a8715daddce7f3dd4bf52861ae4ca33b06755104da'
    assert inputs['signatureSha256'] == '739b5ddb83a090eab38111bdeb5a7a55e7dbb803622bf883061136adbca8b426'
    assert sha(ref / 'original.commit') == inputs['ostree']
    assert sha(Path('/public-key.asc')) == inputs['publicKeySha256']
    assert Path.home() == Path('/tmp/home') and not Path.home().exists() and not Path('/proc/net/route').read_text().splitlines()[1:]
    media = Path('/tmp/home/.var/app/io.github.voltkraft.immich-folder-watch/data/restart-media')
    assert str(media) == control['media']
    media.mkdir(parents=True)
    subprocess.run(['gpg', '--batch', '--no-options', '--dearmor', '--output', '/tmp/keyring.gpg', '/public-key.asc'], check=True)
    checked = subprocess.check_output(['gpgv', '--status-fd=1', '--keyring', '/tmp/keyring.gpg',
                                       ref/'commit.sig', ref/'original.commit'], text=True)
    assert '[GNUPG:] VALIDSIG ' + original['verifiedSigningKey'] + ' ' in checked
    profile = Path('/tmp/rust-profile')
    argv = [str(binary), '--profile', str(profile)]
    origins = {}
    for phase, files in PHASES:
        oracle.verify_posts(control['assetPosts'], phase, files, media, ref)
        entries, clock = oracle.snapshot(ref / (phase+'.db'), Path('/tmp') / (phase+'.db'))
        witness = control['launches'][phase]
        assert witness['entries'] == entries and witness['lastSync'] == clock and witness['exit'] == 0
        origins[phase] = dict(entries=entries, lastSync=clock)
    oracle.verify_snapshots(origins['original'], origins['restarted'])
    def command(verb, draft=None):
        reply = subprocess.run([*argv, verb], input=json.dumps(draft) if draft is not None else '',
                               capture_output=True, text=True, timeout=20, check=True)
        return json.loads(reply.stdout)

    report = dict(passed=False, workerSha256=sha(binary), referenceResultSha256=sha(ref / 'result.json'),
                  referenceRelease=inputs['tag'], referenceSource=inputs['release'], referenceArchive=inputs['asset'],
                  referenceFlatpakCommit=inputs['ostree'], referenceSigningKey=original['verifiedSigningKey'],
                  referencePlatform=inputs['platform']['commit'], referenceGL=inputs['glCommit'],
                  referenceObserverArchiveSha256=inputs['observerArchive'],
                  media=str(media), launches={}, fixtures={}, assetPosts=[])
    try:
        with ExitStack() as stack:
            server = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), oracle.LegacyPeer))
            server.daemon_threads = False
            server.output, server.posts, server.post_lock = out, report['assetPosts'], threading.Lock()
            server.received, server.release = threading.Event(), threading.Event()
            server.release.set()
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            draft = command('describe')
            draft.update(serverUrl=f'http://127.0.0.1:{server.server_port}/api', apiKey=oracle.TEST_KEY,
                         allowInsecureHttp=True, batchIntervalSeconds=1,
                         sources=[dict(path=str(media), mode='uploadAll', extensions=['.png'])])
            revision = command('save', draft)['revision']
            saved = sha(profile / 'active/config.yaml')
            db = profile / 'active/sync-state.db'
            for phase, files in PHASES:
                server.phase, server.uploads = phase, []
                server.assets = {name: (data, asset) for name, (data, asset, _) in files.items()}
                report['fixtures'][phase] = oracle.phase_files(phase, files, media, out)
                launch = watcher(argv, revision, phase, out)
                entries, clock = oracle.snapshot(db, out / (phase + '.db'))
                launch.update(databaseIdentity=[db.stat().st_dev, db.stat().st_ino], entries=entries, lastSync=clock)
                report['launches'][phase] = launch
                assert sha(profile / 'active/config.yaml') == saved
                oracle.verify_posts(server.posts, phase, files, media, out)
        first, second = report['launches'].values()
        oracle.verify_snapshots(first, second)
        assert first['pid'] != second['pid'] and first['databaseIdentity'] == second['databaseIdentity']
        initial, edited = report['fixtures'].values()
        assert initial[oracle.CONTROL] == edited[oracle.CONTROL]
        before, after = initial[oracle.EDITED], edited[oracle.EDITED]
        assert before['inode'] == after['inode'] and before['size'] == after['size']
        assert after['mtimeNs'] - before['mtimeNs'] == 60_000_000_000 and before['sha256'] != after['sha256']
        expected, report['referenceFileCreatedAt'] = trace(control['assetPosts'], ref)
        report['mediaRequests'], report['workerFileCreatedAt'] = trace(report['assetPosts'], out)
        assert report['mediaRequests'] == expected
        report['referencePermissionProbes'] = sum(r['kind'] == 'permission-probe' for r in control['assetPosts'])
        report['workerPermissionProbes'] = sum(r['kind'] == 'permission-probe' for r in report['assetPosts'])
        report['passed'] = True
    finally:
        write(out / 'result.json', report)


def run(args):
    archive, reference, output = args.archive.resolve(), args.reference.resolve(), args.output.resolve()
    assert platform.machine() == 'x86_64' and sha(archive) == args.archive_sha256
    assert sha(reference / 'result.json') == args.reference_sha256
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as area, tarfile.open(archive, 'r:gz') as package:
        prefix = 'immich-folder-watch-linux-x64/'
        name = 'immich-folder-watch-worker'
        info = json.load(package.extractfile(prefix + 'compiler.json'))
        revision = package.extractfile(prefix + 'REVISION.txt').read().decode().strip()
        assert info['revision'] == revision and info['target'] == 'x86_64-unknown-linux-gnu'
        worker = Path(area) / name
        worker.write_bytes(package.extractfile(prefix + name).read())
        assert sha(worker) == info['executables'][name]['sha256']
        worker.chmod(0o500)
        command = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
                   '--ro-bind', '/usr', '/usr', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
                   '--ro-bind', str(TOOLS), '/tools', '--ro-bind', str(worker), '/subject/'+name,
                   '--ro-bind', str(TOOLS.parent/'packaging/flatpak/repository-signing-key.asc'), '/public-key.asc',
                   '--ro-bind', str(reference), '/reference', '--bind', str(output), '/output',
                   '--ro-bind', str(Path('/etc/ssl/certs/ca-certificates.crt').resolve(strict=True)), '/etc/ssl/certs/ca-certificates.crt',
                   '--setenv', 'HOME', '/tmp/home', '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'LC_ALL', 'C.UTF-8']
        for item in ('lib', 'lib64', 'bin'):
            path = Path('/') / item
            if path.is_symlink():
                command += ['--symlink', os.readlink(path), str(path)]
            elif path.exists():
                command += ['--ro-bind', str(path), str(path)]
        write(output / 'inputs.json', dict(revision=revision, archiveSha256=sha(archive), workerSha256=sha(worker),
              reference=str(reference), referenceSha256=args.reference_sha256, observerSha256=sha(Path(__file__))))
        subprocess.run([*command, '--chdir', '/tmp', '--', '/usr/bin/python3', '-B',
                        '/tools/rust-qa/prototype/legacy_edit_restart.py', '--inside'], check=True, timeout=110)
    print(output / 'result.json')


if __name__ == '__main__':
    if sys.argv[1:] == ['--inside']:
        compare()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--archive', type=Path, required=True)
        parser.add_argument('--archive-sha256', required=True)
        parser.add_argument('--reference', type=Path, required=True)
        parser.add_argument('--reference-sha256', required=True)
        parser.add_argument('--output', type=Path, required=True)
        run(parser.parse_args())
