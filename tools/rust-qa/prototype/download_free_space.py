"""Compare the released worker and Rust download on one resized, private Linux tmpfs."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
import tempfile

import download_order
import missing_named_album
from overlapping_uploads import compile_oracle, digest


RESERVE = 1 << 30
NAME, ASSET = 'small.jpg', 'asset-free-space'
DATA = bytes.fromhex('ffd8ffe00004ffff') + b'isolated original' + bytes.fromhex('ffd9')
ENGLISH = 'The download would exhaust the configured free-space reserve.'
OLD = 'Immich request failed (Transport)'
ENGLISH_GUIDANCE = ENGLISH + ' Free up space on the destination drive so at least 1 GiB remains free after the download.'
GERMAN = ('Zu wenig freier Speicherplatz. Gib auf dem Ziellaufwerk so viel Speicherplatz frei, '
          'dass nach dem Download mindestens 1 GiB frei bleibt.')


class Peer(missing_named_album.Peer):
    def reply(self, status, value):
        if self.path == '/api/assets/' + ASSET + '/original':
            assert status == 200 and value == DATA
            super().reply(status, value)
            self.server.bodies.append(dict(path=self.path, status=status, length=len(value),
                                           sha256=hashlib.sha256(value).hexdigest()))
            return
        return super().reply(status, value)


@contextmanager
def serve():
    with missing_named_album.albums.running_peer(Peer) as peer:
        missing_named_album.initialize(peer)
        peer.bodies = []
        yield peer


def prepare(worker, home, media, peer, language='en'):
    session = download_order.Session(worker, home, peer, [media], batch=1, selection=('One',))
    draft, = session.call('describe')
    draft['localization']['language'] = language
    session.call('save', payload=draft)
    peer.assets = {ASSET: dict(download_order.asset('one', NAME, 2024, 2024), bytes=DATA)}
    return session


def media_state(media):
    entries, files = [], {}
    for path in sorted(media.rglob('*')):
        info = path.lstat()
        name = path.relative_to(media).as_posix()
        entries.append(name)
        if stat.S_ISREG(info.st_mode):
            files[name] = dict(sha256=digest(path), length=info.st_size, fileId=info.st_ino, mtimeNs=info.st_mtime_ns)
        else:
            assert stat.S_ISDIR(info.st_mode), path
    return dict(entries=entries, files=files)


def snapshot(database, media):
    observed = media_state(media)
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as sql:
        sql.row_factory = sqlite3.Row
        sql.execute('BEGIN')
        mappings = [dict(r) for r in sql.execute('SELECT rowid, source_path, relative_path, asset_id, file_size, direction, status, '
                          'last_write_time_utc, last_synchronized_at_utc FROM sync_entries ORDER BY rowid')]
        clocks = [dict(r) for r in sql.execute('SELECT account_scope, last_successful_sync_utc '
                                               'FROM sync_account_status ORDER BY account_scope')]
    return dict(observed, mappings=mappings, clocks=clocks)


def verify_empty(state):
    assert not state['files'] and not state['mappings'] and not state['clocks'], state
    verify_directories(state)


def verify_directories(state):
    # The Rust worker keeps its empty private staging directory between transfers.
    # Inspect the complete tree, including staging, so partial content cannot be hidden.
    assert all(re.fullmatch(r'\.ifw-internal-[0-9a-f]{32}', name)
               for name in set(state['entries']) - set(state['files'])), state


def verify_saved(state):
    verify_directories(state)
    assert list(state['files']) == [NAME], state
    entry = state['files'][NAME]
    assert entry['fileId'] and entry['length'] == len(DATA) and entry['sha256'] == hashlib.sha256(DATA).hexdigest()
    row, = state['mappings']
    assert (row['relative_path'], row['asset_id'], row['file_size'], row['direction'], row['status']) == (
        NAME, ASSET, len(DATA), 1, 0), row
    assert row['rowid'] and row['last_write_time_utc'] and row['last_synchronized_at_utc']
    clock, = state['clocks']
    assert clock['account_scope'] and clock['last_successful_sync_utc']


def namespaced(command):
    return ['unshare', '--user', '--map-current-user', '--keep-caps', '--mount', '--propagation', 'private',
            '--net', '--', sys.executable, '-B', str(Path(__file__).resolve()), '--enter',
            os.readlink('/proc/self/ns/mnt'), os.readlink('/proc/self/ns/net'), *command]


def initialize_namespace(mount, net, command):
    assert os.readlink('/proc/self/ns/mnt') != mount and os.readlink('/proc/self/ns/net') != net
    subprocess.run(['ip', 'link', 'set', 'lo', 'up'], check=True)
    env = dict(os.environ, IFW_RESERVE_PARENT_MOUNT=mount, IFW_RESERVE_PARENT_NET=net)
    os.execvpe(command[0], command, env)


class Volume:
    def __init__(self, path):
        self.path = path

    def info(self):
        row, = [line.split() for line in Path('/proc/self/mountinfo').read_text().splitlines()
                if line.split()[4] == str(self.path)]
        assert row[row.index('-') + 1] == 'tmpfs' and row[3] == '/'
        space = os.statvfs(self.path)
        return dict(mountId=int(row[0]), device=self.path.stat().st_dev, freeBytes=space.f_bavail * space.f_frsize,
                    capacityBytes=space.f_blocks * space.f_frsize)

    def grow(self):
        before = self.info()
        assert before['freeBytes'] < RESERVE
        subprocess.run(['mount', '-t', 'tmpfs', '-o', 'remount,size=1536m,nodev,nosuid,noexec',
                        'tmpfs', self.path], check=True)
        after = self.info()
        assert after['freeBytes'] > RESERVE + len(DATA)
        assert before['mountId'] == after['mountId'] and before['device'] == after['device']
        return after


@contextmanager
def small_volume(path):
    assert os.readlink('/proc/self/ns/mnt') != os.environ['IFW_RESERVE_PARENT_MOUNT']
    assert os.readlink('/proc/self/ns/net') != os.environ['IFW_RESERVE_PARENT_NET']
    assert path.is_absolute() and path.resolve() == path and path.is_relative_to(Path('/tmp'))
    path.mkdir()
    subprocess.run(['mount', '-t', 'tmpfs', '-o', 'size=128m,nodev,nosuid,noexec', 'tmpfs', path], check=True)
    try:
        volume = Volume(path)
        assert volume.info()['capacityBytes'] == 128 << 20
        yield volume
    except BaseException:
        # A failed desktop assertion can leave its watcher open until the outer harness exits.
        subprocess.run(['umount', '--lazy', path], check=False)
        raise
    else:
        subprocess.run(['umount', path], check=True)


def worker_trial(worker, home, volume, peer, previous, oracle):
    media = volume.path
    session = prepare(worker, home, media, peer)
    config = home / 'profile/active/config.yaml'
    database = home / 'shipping.db' if oracle else config.with_name('sync-state.db')
    original_config = digest(config)
    result = {}
    for phase in ('below', 'above', 'restart'):
        if phase == 'above':
            volume.grow()
        start = len(peer.bodies)
        before = volume.info()
        if oracle:
            raw = subprocess.check_output([*oracle, config, database, '--download-status'],
                                          env=session.env, text=True, timeout=25)
            report = json.loads(raw)
        else:
            report, = session.call('scan', ok=phase != 'below')
            assert report['failed'] == int(phase == 'below') and report['downloaded'] == int(phase == 'above')
            assert not report['uploaded'] and not report['pending']
        state = snapshot(database, media)
        assert not peer.uploads and not peer.trash and not peer.mutations
        assert digest(config) == original_config
        received = peer.bodies[start:]
        assert len(received) == (0 if phase == 'restart' else 1), received
        if phase == 'below':
            expected = OLD if previous and not oracle else ENGLISH
            assert report['syncError'].endswith(expected) and not report['lastSuccessfulSync'], report
            if not oracle:
                assert len(report['errors']) == 1 and NAME in report['errors'][0] and expected in report['errors'][0]
            verify_empty(state)
        else:
            assert report['syncError'] is None and report['lastSuccessfulSync']
            verify_saved(state)
            if phase == 'restart':
                assert state == result['above']['state']
        result[phase] = dict(volume=before, report=report, replies=received, state=state)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='expect the transport error from e581dd7')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--private', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('Supply the SDK and the signed Flatpak payload together')
    if not args.private:
        subprocess.run(namespaced([sys.executable, '-B', str(Path(__file__).resolve()), *sys.argv[1:], '--private']),
                       check=True)
        return
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=digest(worker), reserveBytes=RESERVE, originalSha256=hashlib.sha256(DATA).hexdigest())
    with tempfile.TemporaryDirectory(prefix='ifw-reserve-', dir='/tmp') as tmp:
        area = Path(tmp)
        programs = [('rust', None)]
        if args.sdk:
            command, result['shippingAssemblies'] = compile_oracle(args.sdk.resolve(), args.signed_package.resolve(), area/'oracle')
            programs.append(('shipping', command))
        for engine, command in programs:
            home = area / engine
            home.mkdir()
            with small_volume(home/'media') as volume, serve() as peer:
                result[engine] = worker_trial(worker, home, volume, peer, args.previous, command)
    encoded = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(encoded, encoding='utf-8')
    else:
        print(encoded, end='')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--enter']:
        initialize_namespace(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        main()
