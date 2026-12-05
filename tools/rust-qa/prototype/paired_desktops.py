"""Exchange photos between the running GNOME and Windows desktops on a single disposable Immich server."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from uuid import UUID


FIRST = 'windows-camera.png'
LOCAL = 'remote-camera.png'
LAST = 'local-mirror.png'


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_report(path, data):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, indent=2) + '\n')
    temporary.replace(path)


class PairedDesktop:
    """Host side of the unchanged Windows mirror DVD's publish and inventory phases."""

    def __init__(self, stack, desktop, output, revision):
        self.exe = desktop.resolve(strict=True)
        self.output = output
        self.logs = output / 'paired-gnome'
        self.logs.mkdir(mode=0o700)
        self.control = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='ifw-paired-desktop-')))
        root = self.exe.parent
        self.revision = (root / 'REVISION.txt').read_text().strip()
        assert self.revision == revision and self.exe.name == 'immich-folder-watch'
        expected = dict(line.split('  ', 1)[::-1] for line in (root / 'SHA256SUMS').read_text().splitlines())
        self.programs = {name: file_hash(root / name) for name in ('immich-folder-watch', 'immich-folder-watch-worker')}
        assert all(expected[name] == sha for name, sha in self.programs.items())
        self.child = None
        stack.callback(self.close)

    def start(self, api, key, first):
        assert self.child is None
        write_report(self.control / 'settings.json', dict(url=api.url, key=key, first=first,
                     windowsPhotoSha256=file_hash(self.output / LAST)))
        with (self.logs / 'launcher.log').open('x') as log:
            self.child = subprocess.Popen([sys.executable, '-B', Path(__file__).with_name('gnome_desktop.py'),
                '--exe', self.exe, '--output', self.logs, '--paired-desktops', self.control],
                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    def publish(self, check_host):
        (self.control / 'publish').touch(exist_ok=False)
        receipt = self.control / 'published.json'
        deadline = time.monotonic() + 85
        while not receipt.exists():
            check_host()
            if self.child.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError(f'GNOME did not publish its original. See {self.logs}')
            time.sleep(.1)
        return str(UUID(json.loads(receipt.read_text())['id']))

    def finish(self, server):
        if self.child.wait(timeout=115):
            raise RuntimeError(f'The GNOME desktop check failed. See {self.logs}')
        result = json.loads((self.logs / 'result.json').read_text())
        assert result['albumId'] == server['albumId']
        assert result['originals'] == server['originals']
        result.update(revision=self.revision, sha256=self.programs)
        return result

    def close(self):
        if self.child is not None and self.child.poll() is None:
            os.killpg(self.child.pid, signal.SIGTERM)
            try:
                self.child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.child.pid, signal.SIGKILL)
                self.child.wait(timeout=5)


def gnome_trial(app, ui, media, profile, control, output, sensitive):
    from download_free_space import snapshot, verify_directories
    from duplicate_names import state
    from gnome_named_mirror import observe_transfers
    from immich_server import png

    settings = json.loads((control / 'settings.json').read_text())
    first = settings['first']
    key = settings['key']
    sensitive.append(key)
    expected_hash = {FIRST: first['sha256'], LAST: settings['windowsPhotoSha256']}
    with observe_transfers(SimpleNamespace(url=settings['url'])) as (url, transfers, album_reads):
        chosen = ui.choose(media, media)
        ui.select('Synchronization mode', 'Bidirectional sync')
        ui.tap(0xff1b)
        ui.type('Immich album', first['albumName'])
        ui.click('Connection')
        ui.type('Immich API URL', url)
        ui.type('API key', key)
        ui.click('Allow an unencrypted HTTP connection')
        ui.click('Save and apply')
        ui.control('Connection verified and configuration applied', ('label',))
        watcher = ui.wait(ui.watcher, 'GNOME mirror watcher after saving')
        ui.wait(lambda: FIRST in state(profile)[0], 'download of the initial Windows photo', 45)
        assert state(profile)[0][FIRST][1] == first['assetId'] and file_hash(media / FIRST) == expected_hash[FIRST]
        ui.click('Overview')
        ui.wait((control / 'publish').exists, 'request from the running Windows mirror', 150)
        local = media / LOCAL
        local.write_bytes(png())
        expected_hash[LOCAL] = file_hash(local)
        assert len(set(expected_hash.values())) == 3
        ui.wait(lambda: LOCAL in state(profile)[0], 'GNOME upload with its album assignment', 55)
        (output.parent / LOCAL).write_bytes(local.read_bytes())
        write_report(control / 'published.json', {'id': state(profile)[0][LOCAL][1]})
        ui.wait(lambda: LAST in state(profile)[0], 'download from the running Windows mirror', 80)
        rows, clock = state(profile)
        assert set(rows) == set(expected_hash) and clock
        originals, identities = {}, {}
        for name, row in rows.items():
            path = media / name
            info = path.stat()
            assert file_hash(path) == expected_hash[name]
            assert row[2:6] == [first['albumName'], info.st_size, int(name != LOCAL), 0]
            originals[name] = dict(assetId=str(UUID(row[1])), sha256=expected_hash[name], bytes=info.st_size)
            identities[name] = [info.st_dev, info.st_ino, info.st_mtime_ns]
        assert len({v['assetId'] for v in originals.values()}) == 3
        assert [(t['method'], t['id'], t['sha256']) for t in transfers] == [
            (method, originals[name]['assetId'], expected_hash[name])
            for method, name in [('GET', FIRST), ('POST', LOCAL), ('GET', LAST)]]
        assert transfers[1]['result'] == 'created' and [r['status'] for r in transfers] == [200, 201, 200]
        ui.snapshot('bothDesktopsExchangedPhotos')
        ui.click('Quit')
        assert app.wait(timeout=15) == 0
        requests = list(transfers)
        initial_reads = album_reads.count(first['albumId'])
        assert initial_reads
        reopened = ui.restart()
        next_watcher = ui.wait(ui.watcher, 'GNOME watcher after desktop restart')
        assert app.pid != reopened.pid and watcher != next_watcher
        ui.wait(lambda: album_reads.count(first['albumId']) > initial_reads, 'fresh post-restart album inventory', 45)
        summary = '0 uploaded  ·  0 downloaded  ·  3 unchanged  ·  0 pending  ·  0 failed'
        ui.control(summary, ('label',))
        ui.snapshot('bothDesktopsAfterRestart')
        ui.click('Quit')
        assert reopened.wait(timeout=15) == 0
        assert state(profile) == (rows, clock) and requests == transfers
        final_tree = snapshot(profile / 'active/sync-state.db', media)
        verify_directories(final_tree)
        assert set(final_tree['files']) == set(rows)
        for name, identity in identities.items():
            path = media / name
            info = path.stat()
            assert [info.st_dev, info.st_ino, info.st_mtime_ns] == identity and file_hash(path) == expected_hash[name]
        result = dict(albumId=first['albumId'], originals=originals, fileIdentities=identities, transferClock=clock,
                      transfers=requests, repeatedTransfers=0, mappings=rows, reopenedScan=summary,
                      desktopPids=[app.pid, reopened.pid], workerPids=[watcher, next_watcher], chooser=chosen,
                      desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip())
        write_report(output / 'result.json', result)
