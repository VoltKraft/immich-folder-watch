"""Move one stopped synthetic checkpoint trial between two isolated loopback networks."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))

from handover import CHECK, FLOW, database, generate, resume, serving_peer, sha, ticks

DATES = runpy.run_path(str(HERE.parent / 'checkpoint_dates.py'))
ROOT = Path('/qa/run')
LIMIT = 4 * 1024 * 1024
# Only ordinary files from this synthetic trial cross the boundary. The receiver
# creates its own directories and never extracts archive paths, links or modes.
FILES = re.compile(
    r'media/remote\.jpg|witness/local\.jpg|profile/(?:prototype-v1|writer\.lock|'
    r'active/(?:writer\.lock|config\.yaml|sync-state\.db|activity/immich-folder-watch-[0-9]{8}\.log)|'
    r'album-(?:members|removals)-[0-9a-f]{64}-[01]\.pending|backups/settings-[0-9a-f]{64}\.yaml|'
    r'backups/settings-receipt-[0-9a-f]{64}\.json|'
    r'backups/ifw-backup-[0-9a-f]{16}/(?:config\.yaml|snapshot\.db|recovery\.manifest)|'
    r'ifw-restored-[0-9a-f]{16}/(?:config\.yaml|sync-state\.db))')


def docker_command(payload, image):
    """Provide one read-only disposable input tree and two private RAM filesystems."""
    return ['docker', 'run', '--rm', '--pull=never', '--network=none', '--read-only',
            '--user', '65532:65532', '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--memory=650m', '--memory-swap=650m', '--cpus=1', '--pids-limit=96', '--log-driver=none',
            '--env', 'HOME=/tmp', '--env', 'LD_LIBRARY_PATH=/trial/icu',
            '--tmpfs', '/tmp:rw,nodev,nosuid,noexec,size=128m,mode=1777',
            '--tmpfs', '/qa:rw,nodev,nosuid,noexec,size=1536m,mode=0700,uid=65532,gid=65532',
            '--volume', f'{payload}:/trial:ro,Z', image,
            'timeout', '240', 'python', '-IB', '/trial/shipping-handover/uid_checkpoint.py']


def prepare(area, worker, dotnet, reader, icu):
    """Stage private input copies and bind the returned JSON to the desktop run."""
    if reader.name != 'StorageReadback.dll' or not re.fullmatch(r'libicuuc\.so\.[0-9]+', icu.name):
        raise ValueError('Expected StorageReadback.dll and the versioned libicuuc SONAME')
    harness = runpy.run_path(str(HERE.parent / 'checkpoint_container.py'))
    with tempfile.TemporaryDirectory(prefix='ifw-return-') as scratch:
        payload = Path(scratch) / 'trial'
        inputs = harness['stage'](payload, worker, dotnet, reader, icu)
        scripts = payload / 'shipping-handover'
        scripts.mkdir()
        scripts.chmod(0o755)
        for name in ('handover.py', 'uid_checkpoint.py'):
            target = scripts / name
            shutil.copyfile(HERE / name, target)
            target.chmod(0o444)
            inputs[target.relative_to(payload).as_posix()] = sha(target)
        process = subprocess.run(docker_command(payload, harness['IMAGE']), capture_output=True, timeout=270)
        if process.returncode:
            frames = re.findall(r'File "/trial/([a-z_/-]+\.py)", line (\d+)', process.stderr.decode(errors='replace'))
            raise RuntimeError(f'Checkpoint generation exited with {process.returncode} at {frames}')
        # A transport contains the synthetic configuration. Keep it out of logs.
        decode(process.stdout)
        with (area / 'checkpoint.json').open('xb') as stream:
            stream.write(process.stdout)
        return dict(image=harness['IMAGE'], uid=65532, inputs=inputs, sha256=hashlib.sha256(process.stdout).hexdigest())


def peer_state(peer):
    """Capture the actual API fixture after the last Rust request."""
    return dict(assets={k: dict(v, bytes=v['bytes'].hex()) for k, v in peer.assets.items()},
                albums=peer.albums, uploads=[data.hex() for data in peer.uploads],
                originals=peer.originals, trash=peer.trash, deletions=peer.deletions)


def restore_peer(peer, state, requests, result):
    """Rebind only the expected stopped state, including the observed soft deletion."""
    album = FLOW['COLLECTION']
    expected = dict(
        assets={'local-id': dict(name='local.jpg', bytes=FLOW['NEW'].hex(), album=album, trashed=True),
                'remote-id': dict(name='remote.jpg', bytes=FLOW['EXISTING'].hex(), album=album, trashed=False,
                                  created=DATES['CREATED'], modified=DATES['MODIFIED'])},
        albums={album: 'Summer'}, uploads=[FLOW['NEW'].hex()], originals=['remote-id', 'local-id'],
        trash=['local-id'], deletions=[dict(path='/api/assets', body=dict(ids=['local-id'], force=False))])
    reads = [['GET', '/api/albums'], ['POST', '/api/search/metadata'], ['GET', '/api/socket.io/'], ['GET', '/socket.io/']]
    changes = [['GET', '/api/assets/remote-id/original'], ['POST', '/api/assets'],
               ['PUT', f'/api/albums/{album}/assets'], ['GET', '/api/assets/local-id/original'], ['DELETE', '/api/assets']]
    if (json.dumps(state, sort_keys=True) != json.dumps(expected, sort_keys=True)
            or [item for item in requests if item not in reads] != changes
            or result['originalRequests'] != expected['originals'] or result['trashRequests'] != expected['deletions']
            or result['peerOriginalSha256'] != {k: hashlib.sha256(bytes.fromhex(v['bytes'])).hexdigest()
                                                for k, v in expected['assets'].items()}):
        raise ValueError('Unexpected peer history or media at the checkpoint boundary')
    peer.assets = {k: dict(v, bytes=bytes.fromhex(v['bytes'])) for k, v in state['assets'].items()}
    peer.albums = state['albums']
    peer.uploads = [bytes.fromhex(data) for data in state['uploads']]
    peer.originals, peer.trash, peer.deletions = state['originals'], state['trash'], state['deletions']
    peer.requests = list(map(tuple, requests))


def encode(root, peer, result, dates):
    """Capture the stopped donor, byte witnesses and reader settings without directory metadata."""
    files = {}
    for folder in ('profile', 'media', 'witness'):
        for path in sorted((root / folder).rglob('*')):
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                continue
            name = path.relative_to(root).as_posix()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not FILES.fullmatch(name):
                raise ValueError('Unexpected donor file type or path')
            files[name] = base64.b64encode(path.read_bytes()).decode('ascii')
    seq = dates['generation']['receipt']['sequence']
    config = root / ('csharp-' + seq) / 'artifacts/rust/read-config-paths/shipping-result.json'
    attempts = json.loads(config.read_bytes())['normalized']['attempts']
    return json.dumps(dict(port=peer.server_port, peer=peer_state(peer), requests=peer.requests,
                           result=result, dates=dates, files=files, attempts=attempts), allow_nan=False).encode()


def decode(raw):
    """Reject duplicate keys, unexpected paths, oversized output and noncanonical binary fields."""
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError('Duplicate checkpoint key')
        return dict(pairs)

    if len(raw) > LIMIT:
        raise ValueError('Oversized checkpoint')
    data = json.loads(raw, object_pairs_hook=unique)
    if (set(data) != {'port', 'peer', 'requests', 'result', 'dates', 'files', 'attempts'}
            or type(data['port']) is not int or not 1024 <= data['port'] <= 65535
            or type(data['attempts']) is not int or not isinstance(data['files'], dict)
            or not 1 <= len(data['files']) <= 128):
        raise ValueError('Invalid checkpoint header')
    for name, value in data['files'].items():
        if not FILES.fullmatch(name) or not isinstance(value, str):
            raise ValueError('Invalid checkpoint member')
        content = base64.b64decode(value, validate=True)
        if base64.b64encode(content).decode('ascii') != value:
            raise ValueError('Invalid checkpoint encoding')
        data['files'][name] = content
    return data


def verify_donor(data):
    """Derive every path from fixed names and validated unsigned checkpoint sequences."""
    result, dates, files = data['result'], data['dates'], data['files']
    first, deleted = result['generations']
    generations = [first, deleted, dates['generation']]
    url = f"http://127.0.0.1:{data['port']}/api"
    scope = hashlib.sha256((url + '\n' + FLOW['KEY']).encode()).hexdigest()
    config = files['profile/active/config.yaml']
    if (f"  serverApiUrl: '{url}'".encode() not in config.splitlines()
            or b"    path: '/qa/run/media'" not in config.splitlines()
            or files['media/remote.jpg'] != FLOW['EXISTING'] or files['witness/local.jpg'] != FLOW['NEW']
            or dates['fileMtimeNsAfter'] != str(100 * (ticks(DATES['CREATED']) - ticks('1970-01-01T00:00:00.0000000+00:00')))
            or dates['previousSequence'] != deleted['receipt']['sequence']):
        raise ValueError('Incorrect endpoint, media or corrected time')
    last = 0
    for generation in generations:
        receipt = generation['receipt']
        seq = receipt['sequence']
        if not re.fullmatch('[1-9][0-9]{0,19}', seq) or not last < int(seq) < 2**64:
            raise ValueError('Unexpected recovery sequence')
        last = int(seq)
        name = f'ifw-restored-{last:016x}'
        copy, backup = f'profile/{name}', f'profile/backups/ifw-backup-{last:016x}'
        rows = generation['rows']
        if (generation['copy'] != name or receipt['profileId'] != first['receipt']['profileId']
                or not files[f'{backup}/recovery.manifest']
                or files[f'{copy}/config.yaml'] != config or files[f'{backup}/config.yaml'] != config
                or hashlib.sha256(config).hexdigest() != receipt['configSha256']
                or files[f'{copy}/sync-state.db'] != files[f'{backup}/snapshot.db']
                or hashlib.sha256(files[f'{copy}/sync-state.db']).hexdigest() != receipt['databaseSha256']
                or {r['account_scope'] for r in rows['sync_account_status']} != {scope}
                or {(r['account_scope'], r['source_path']) for r in rows['sync_entries']} != {(scope, '/qa/run/media')}):
            raise ValueError('Checkpoint copies, account or source do not match')
    return generations, scope


def writable_return(root, profile, launch, pins):
    """Verify all three restore copies in the desktop namespace before either writable start."""
    if root != ROOT or any(root.iterdir()):
        raise ValueError('The desktop return requires an empty /qa/run')
    dotnet, reader = Path('/runtime/dotnet'), Path('/reader/StorageReadback.dll')
    receipt = pins['checkpointUid']
    raw = (root.parent / 'checkpoint.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt['sha256']:
        raise ValueError('Checkpoint changed before handover')
    data = decode(raw)
    result = data['result']
    if (result['workerSha256'] != pins['workerSha256'] or result['dotnetSha256'] != pins['dotnetSha256']
            or any(sha(p) != receipt['inputs'][str(p).lstrip('/')] for p in (Path('/worker'), dotnet, reader,
                                                                            reader.with_name('ImmichFolderWatch.Core.dll')))):
        raise ValueError('The checkpoint used different worker or reader binaries')
    generations, scope = verify_donor(data)
    with serving_peer(port=data['port']) as peer:
        restore_peer(peer, data['peer'], data['requests'], result)
        for name, content in data['files'].items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with path.open('xb') as stream:
                stream.write(content)
            if path.read_bytes() != content:
                raise ValueError('Checkpoint copy failed')
        stamp = int(data['dates']['fileMtimeNsAfter'])
        os.utime(root / 'media/remote.jpg', ns=(stamp, stamp))
        for generation in generations:
            donor = root / 'profile' / generation['copy']
            seq = generation['receipt']['sequence']
            rows = database(donor / 'sync-state.db')
            if (rows != generation['rows'] or CHECK['shipping_readback'](
                    dotnet, reader, root / ('csharp-' + seq), donor, scope, root / 'media',
                    rows, data['attempts']) != generation['shippingReadback']):
                raise ValueError('Shipping readback changed at the namespace boundary')
        if database(root / 'profile/active/sync-state.db') != generations[-1]['rows']:
            raise ValueError('Unexpected active donor database')
        report = resume(dotnet, reader, root, peer, launch, result, data['dates'], shipping_profile=profile)
    report['checkpointTransfer'] = dict(uid=receipt['uid'], sha256=receipt['sha256'], port=data['port'],
                                        rustRequests=data['requests'], readerComparisons=len(generations),
                                        fileIdentityScope='within each phase only')
    return report


def produce():
    """Run the same deletion and timestamp checks on the independent inotify quota."""
    if (os.getuid(), os.getgid()) != (65532, 65532) or Path('/proc/net/route').read_text().splitlines()[1:]:
        raise RuntimeError('Expected isolated checkpoint UID and loopback')
    os.umask(0o077)
    ROOT.mkdir()
    with serving_peer() as peer:
        result, dates = generate(Path('/trial/worker'), Path('/trial/runtime/dotnet'),
                                 Path('/trial/reader/StorageReadback.dll'), ROOT, peer)
    raw = encode(ROOT, peer, result, dates)
    decode(raw)
    sys.stdout.buffer.write(raw)


if __name__ == '__main__':
    produce()
