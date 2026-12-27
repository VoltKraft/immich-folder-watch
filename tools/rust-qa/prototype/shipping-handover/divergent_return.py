"""Check the first writable successor and its return to the signed .NET readers."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import checkpoint
from overlapping_uploads import KEY
from successor_wal import sha, stopped_rows
from successor_worker import contents


SIGNED_CORE = '22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03'


class WritableReturn:
    def __init__(self, peer, dotnet, reader):
        self.peer = peer
        self.dotnet = dotnet.resolve(strict=True)
        self.reader = reader.resolve(strict=True)
        assert self.reader.name == 'StorageReadback.dll'
        assert sha(self.reader.with_name('ImmichFolderWatch.Core.dll')) == SIGNED_CORE

    def prepare(self, config, rust_photo):
        self.config = config.read_bytes()
        self.media = rust_photo.parent
        self.home = self.media.parent
        # A file mapped only in the retired database is a new arrival to its successor.
        # Model explicit reconciliation before switching and retain its original inode.
        self.retired = self.home / rust_photo.name
        self.identity = rust_photo.stat()
        assert not self.retired.exists()
        rust_photo.rename(self.retired)
        self.visible = contents(self.media)
        assert set(self.visible) == {Path('both.jpg')}

    def update(self, change, index, yaml, db):
        if change == 'yaml':
            data, n = re.subn(rb'maxAttempts: 1\b', f'maxAttempts: {index + 1}'.encode(), self.config)
            assert n == 1
            yaml.write_bytes(data)
        else:
            # Keep the WAL writer's fork outside the process that runs the loopback HTTP thread.
            command = ("import runpy,sys; from pathlib import Path; "
                       "runpy.run_path(sys.argv[1])['change_wal'](Path(sys.argv[2]), int(sys.argv[3]))")
            subprocess.run([sys.executable, '-IB', '-c', command, Path(__file__).with_name('successor_wal.py'),
                            db, str(index)], check=True, timeout=15)
            assert db.with_name(db.name + '-wal').is_file()

    def readback(self, pair, scope, clock, attempts):
        # The signed reader queries the selected source. Give it a complete export,
        # including the fixture's unrelated account, album and repair records.
        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
            copy = Path(tmp) / 'sync-state.db'
            shutil.copyfile(pair / copy.name, copy)
            state = checkpoint.database(copy)
            for name in ('sync_entries', 'sync_account_status'):
                state[name] = [row for row in state[name] if row['account_scope'] == scope]
            assert [r['rowid'] for r in state['sync_entries']] == [5, 6]
            assert len(state['sync_account_status']) == 1
            checked = checkpoint.shipping_readback(self.dotnet, self.reader, Path(tmp), pair, scope,
                                                   self.media, state, attempts)
        assert checked['coreSha256'] == SIGNED_CORE and checked['runtime'] == '10.0.12'
        assert checked['outcomes'] == ['list', 'repairs', 'point', 'point']
        assert checked['clockUtcTicks'] == checkpoint.utc_ticks(clock)
        return checked

    def check(self, run, reopen, profile, accepted, latest, seal):
        active = profile / 'active'
        db = active / 'sync-state.db'
        args = ('--profile', profile, '--expect-profile', accepted['selection'])
        draft = run(*args, 'describe')
        revision = draft['revision']
        assert sha(active / 'config.yaml') == revision == accepted['importedProfile']['configSha256']
        peer = self.peer
        scope = hashlib.sha256(f'http://127.0.0.1:{peer.server_port}/api\n{KEY}'.encode()).hexdigest()
        mapped = latest['sync_entries'][-1]
        assert mapped[0:3] == (5, scope, str(self.media)) and mapped[4:7] == ('both.jpg', 'both.jpg', 'id-both.jpg')
        assert contents(self.media) == self.visible and stopped_rows(db) == latest
        new = self.media / 'arrival.jpg'
        peer.originals[new.name] = hashlib.sha256(b'new photo after handover').digest()
        new.write_bytes(peer.originals[new.name])
        media = contents(self.media)
        expected = ['root.jpg', 'both.jpg', new.name]
        first = run(*args, 'scan')
        assert first['uploaded'] == first['unchanged'] == 1
        after = stopped_rows(db)
        assert after['sync_entries'][:-1] == latest['sync_entries']
        arrival = after['sync_entries'][-1]
        assert arrival[:4] == (6, *mapped[1:4]) and arrival[4:6] == (new.name, new.name)
        assert arrival[6:9] == ('id-' + new.name, 'Parent', len(peer.originals[new.name]))
        assert arrival[10:12] == (0, 0) and arrival[13] is None
        clock = first['lastSuccessfulSync']
        assert arrival[12] == clock and clock > latest['sync_account_status'][-1][2]
        assert after['sync_account_status'] == [*latest['sync_account_status'][:-1],
                                                 (*latest['sync_account_status'][-1][:2], clock)]
        for table in ('owned_albums', 'sync_timestamp_repairs'):
            assert after[table] == latest[table]
        assert peer.posts == expected and not peer.unexpected
        marker = json.loads((profile / 'import-mapping-checkpoint-v1.json').read_bytes())
        assert marker['reserved'] is True and marker['profile'] == draft['profileId']
        assert marker['donor'] == accepted['importedProfile']['sourceGeneration']
        initial = seal(profile, marker['sequence'], draft['profileId'], revision, latest)
        reopen(profile, accepted, after)
        second = run(*args, 'scan')
        assert second['uploaded'] == 0 and second['unchanged'] == 2 and second['lastSuccessfulSync'] == clock
        for scan in (first, second):
            assert not any(scan[k] for k in ('failed', 'pending', 'downloaded'))
        assert stopped_rows(db) == after and peer.posts == expected

        receipt = run(*args, 'export-for-dotnet', '--expect-revision', revision)['dotnetExport']
        sequence = int(receipt['sequence'])
        assert sequence > marker['sequence'] and receipt['lastSuccessfulSync'] == clock
        assert receipt['scanScope'] == 'activeAccountAndSelectedFiles' and not receipt['cleanupHistoryIncluded']
        final = seal(profile, sequence, draft['profileId'], revision, after)
        pair = Path(receipt['directory'])
        assert pair.resolve(strict=True) == profile / f'ifw-restored-{sequence:016x}'
        assert set(pair.iterdir()) == {pair / 'config.yaml', pair / db.name}
        assert sha(pair / 'config.yaml') == receipt['configSha256'] == revision
        assert sha(pair / db.name) == receipt['databaseSha256'] == final['databaseSha256']
        assert stopped_rows(pair / db.name) == after == stopped_rows(db)
        before = contents(pair)
        checked = self.readback(pair, scope, clock, draft['maxAttempts'])
        assert contents(pair) == before and contents(self.media) == media
        assert self.retired.stat().st_ino == self.identity.st_ino
        assert self.retired.read_bytes() == peer.originals[self.retired.name]
        assert peer.posts == expected and not peer.unexpected
        assert peer.membership == {('Parent', name) for name in expected}
        return dict(uploads=peer.posts, oldPhotoSetAside=True, sourceRowIds=[mapped[0], arrival[0]],
                    scans=[{k: row[k] for k in ('uploaded', 'unchanged', 'failed', 'pending', 'downloaded')}
                           for row in (first, second)], initial=initial, final=final,
                    allTablesAndRowIdsMatched=True, shippingReadback=checked)
