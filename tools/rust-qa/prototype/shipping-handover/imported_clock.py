"""Restart a Linux import after the first scan ran one hour ahead in an isolated namespace."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from first_claim import ASSET_ID, KEY, PNG, database, private_environment, private_peer, snapshot


WORKER = Path('/worker')
CLOCK = Path('/clock.so')
UNIX_EPOCH = 621355968000000000


def digest(path):
    with path.open('rb') as binary:
        return hashlib.file_digest(binary, 'sha256').hexdigest()


def trial(home, peer, control, checkpoint_first):
    env = private_environment(home)
    seed, media = home/'seed', home/'media'
    media.mkdir(mode=0o700)
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)

    def call(*args, draft=None, ahead=False, collision=False):
        process = subprocess.run([WORKER, *args], env=dict(env, LD_PRELOAD=str(CLOCK)) if ahead else env,
                                 input=json.dumps(draft).encode() if draft is not None else b'',
                                 capture_output=True, timeout=30)
        assert process.returncode == int(collision), (args, process.returncode, process.stderr)
        if collision:
            assert not process.stdout
            error = json.loads(process.stderr)['error']
            assert 'backup destination already exists' in error, error
            return error
        return [json.loads(line) for line in process.stdout.splitlines()]

    initial = ('--profile', seed)
    draft, = call(*initial, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True, apiKey=KEY,
                 batchIntervalSeconds=1, maxBatchSize=1,
                 sources=[dict(mode='uploadAll', path=str(media), albumName='', extensions=['.png'])])
    call(*initial, 'save', draft=draft)
    empty, = call(*initial, 'scan')
    assert not any(empty[k] for k in ('uploaded', 'downloaded', 'pending', 'failed'))
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    with closing(sqlite3.connect((seed/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(donor/'sync-state.db')) as copy:
            source.backup(copy)
            assert not copy.execute('SELECT rowid FROM sync_entries').fetchall()
    original = snapshot(donor)
    proposal, = call('select-profile', '--offer-import')
    offer = proposal['importOffer']
    profile = Path(offer['destination'])
    imported, = call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])
    assert not imported['alreadyImported']
    marker = profile/'import-mapping-checkpoint-v1.json'
    backups = profile/'backups'
    assert not marker.exists() and not any(backups.iterdir())
    photo = media/'one-private-pixel.png'
    photo.write_bytes(PNG)
    images = snapshot(media)
    peer.gates[0].accept_upload.set()

    start = time.time_ns()
    report, = call('scan', ahead=True)
    end = time.time_ns()
    assert report['uploaded'] == 1 and not any(report[k] for k in ('downloaded', 'failed', 'pending'))
    receipt = marker.read_bytes()
    reservation = json.loads(receipt)
    first = reservation['sequence']
    assert reservation['donor'] == imported['importedProfile']['sourceGeneration']
    assert start//100 <= first - UNIX_EPOCH - 3600*10_000_000 <= end//100
    rows, clocks = database(profile)
    assert len(clocks) == len(rows) == 1 and rows[0][1:] == (photo.name, ASSET_ID, len(PNG), 0, 0)
    assert peer.gates[0].upload['sha256'] == digest(photo)

    def generations():
        found = {}
        for folder in backups.iterdir():
            seal = (folder/'recovery.manifest').read_bytes()
            assert len(seal) == 132 and seal[:8] == b'IFWREC01'
            number = int.from_bytes(seal[8:16], 'big')
            assert folder.name == f'ifw-backup-{number:016x}' and seal[16:48].hex() == reservation['profile']
            assert seal[60:92].hex() == digest(folder/'config.yaml')
            assert seal[100:132].hex() == digest(folder/'snapshot.db')
            found[number] = snapshot(folder)
        return found

    history = generations()
    assert list(history) == [first]
    results = []
    for index, checkpoint in enumerate((checkpoint_first, not checkpoint_first, True, False)):
        flags = ('--checkpoint',) if checkpoint else ()
        assert time.time_ns()//100 + UNIX_EPOCH < first
        failed = control and index == 1
        output = call('scan', *flags, collision=failed)
        current = generations()
        assert all(current[key] == value for key, value in history.items())
        assert marker.read_bytes() == receipt and database(profile) == (rows, clocks)
        assert snapshot(media) == images and snapshot(donor) == original
        assert peer.count == 1 and not peer.unexpected.is_set()
        if failed:
            assert current == history and set(current) == set(range(first, first+2+int(checkpoint_first)))
            results.append(dict(error=output, occupied=first+1))
            break
        summary, *rest = output
        assert summary['unchanged'] == 1 and not any(summary[k] for k in ('uploaded', 'downloaded', 'pending', 'failed'))
        added = sorted(current.keys() - history.keys())
        assert len(added) == 1 + len(flags) and added[0] > max(history)
        assert len(rest) == len(flags)
        if checkpoint:
            saved = rest[0]['checkpoint']
            assert int(saved['sequence']) == added[-1] and saved['profileId'] == reservation['profile']
            assert saved['databaseSha256'] == digest(backups/f'ifw-backup-{added[-1]:016x}'/'snapshot.db')
        results.append(dict(checkpoint=checkpoint, sequences=added, unchanged=1))
        history = current
    return dict(firstSequence=first, restarts=results, uploads=peer.count, donorPreserved=True,
                historyPreserved=True, accountClock=clocks[0], generations=len(history))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control', action='store_true', help='require a collision on the second restart')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace and keep Python assertions enabled.')
    result = dict(workerSha256=digest(WORKER), clockSha256=digest(CLOCK), control=args.control)
    for label, checkpoint_first in (('scan', False), ('checkpoint', True)):
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp, private_peer() as peer:
            result[label] = trial(Path(tmp), peer, args.control, checkpoint_first)
    print(json.dumps(result, indent=2))
