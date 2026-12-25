"""Exchange photos between the running GNOME and Windows desktops on a single disposable Immich server."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from uuid import UUID
import zipfile


FIRST = 'windows-camera.png'
LOCAL = 'remote-camera.png'
LAST = 'local-mirror.png'
NESTED = 'nested-local.png'
REOPENED = '0 uploaded  ·  0 downloaded  ·  3 unchanged  ·  0 pending  ·  0 failed'


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def linux_pair(desktop, revision):
    root = desktop.resolve(strict=True).parent
    assert re.fullmatch('[a-f0-9]{40}', revision) and (root / 'REVISION.txt').read_text().strip() == revision
    assert desktop.resolve().name == 'immich-folder-watch'
    expected = dict(line.split('  ', 1)[::-1] for line in (root / 'SHA256SUMS').read_text().splitlines())
    programs = {name: file_hash(root / name) for name in ('immich-folder-watch', 'immich-folder-watch-worker')}
    assert all(expected[name] == sha for name, sha in programs.items())
    return programs


def photos(directory, inputs):
    files = {name: (directory/name).read_bytes() for name in ('sample.png', LAST, NESTED)}
    assert len(set(files.values())) == 3
    for name, data in files.items():
        assert hashlib.sha256(data).hexdigest() == inputs['files'][name]
    return files


def check_host_reserve():
    available = int(next(row.split()[1] for row in Path('/proc/meminfo').read_text().splitlines()
                         if row.startswith('MemAvailable:'))) * 1024
    if available < 4.8 * 1024**3:
        raise RuntimeError('The paired desktops reached the host memory reserve.')


def write_report(path, data):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, indent=2) + '\n')
    temporary.replace(path)


class PairedDesktop:
    """Run the matching GNOME editor for the Windows mirror's publish and inventory phases."""

    def __init__(self, stack, desktop, output, revision):
        self.exe = desktop.resolve(strict=True)
        self.output = output
        self.logs = output / 'paired-gnome'
        self.logs.mkdir(mode=0o700)
        self.control = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='ifw-paired-desktop-')))
        self.revision = revision
        self.programs = linux_pair(self.exe, revision)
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
        summary = REOPENED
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


def verify_requests(checks, requests, uploads):
    """Count only actual original transfers. A refused invalid-ID permission probe is expected."""
    assert list(checks) == ['upload', 'restart', 'mirror', 'mirror-restart']
    assert [c['uploads'] for c in checks.values()] == [1, 1, 2, 2]
    first, restart, mirror, last = (c['requests'] for c in checks.values())
    assert 0 < first < restart < mirror < last == len(requests)
    originals = checks['mirror']['remote']['originals']
    assert [item['id'] for item in uploads] == [originals[name]['assetId'] for name in (FIRST, LAST)]
    assert all(item['status'] in (200, 201) for item in uploads)
    probe = ['GET', '/api/assets/not-a-valid-id/original', 400]
    downloads = [(i, request) for i, request in enumerate(requests)
                 if request[0] == 'GET' and request[1].endswith('/original') and request != probe]
    (index, incoming), = downloads
    assert restart <= index < mirror
    assert incoming == ['GET', '/api/assets/' + originals[LOCAL]['assetId'] + '/original', 200]
    resumed = requests[mirror:]
    assert ['POST', '/api/search/metadata', 200] in resumed
    return dict(requests=resumed, uploads=len(uploads)-checks['mirror']['uploads'],
                originalDownloads=sum(i >= mirror for i, _ in downloads), permissionProbes=resumed.count(probe))


def verify_windows(inputs, result):
    """Validate the fresh mirror sessions before the supervisor acknowledges normal shutdown."""
    initial = result['observations'][0]['snapshot']
    before, after = result['mirrorObservations']
    snapshot = before['snapshot']
    assert snapshot == after['snapshot']
    assert snapshot['configRevision'] != initial['configRevision'] and snapshot['clock'] > initial['clock']
    rows = snapshot['files']
    assert set(rows) == {FIRST, LOCAL, LAST}
    assert rows[FIRST]['fileId'] == initial['fileId'] and rows[FIRST]['assetId'] == initial['assetId']
    assert rows[FIRST]['sha256'] == inputs['files']['sample.png']
    assert rows[LAST]['sha256'] == inputs['files'][LAST]
    assert len({str(UUID(r['assetId'])) for r in rows.values()}) == 3
    assert len({r['sha256'] for r in rows.values()}) == 3
    for name, row in rows.items():
        assert row['album'] == 'Windows Camera' and row['direction'] == int(name == LOCAL)
    ignored = snapshot['ignored']
    assert ignored['name'] == NESTED and ignored['sha256'] == inputs['files'][NESTED]
    ids = {row['fileId'] for row in [*rows.values(), ignored]}
    assert len(ids) == 4 and all(ids)
    ui, reopened = before['ui'], after['ui']
    assert ui['exit'] == reopened['exit'] == 0
    for name in ('editorPid', 'workerPid'):
        assert ui[name] and reopened[name] and ui[name] != reopened[name]
    heading = result['observations'][0]['ui']['scanHeading']
    assert ui['scanHeading'] == heading == reopened['scanHeading']
    if heading == 'Letzter Durchlauf':
        named = 'Nur Dateien direkt im ausgewählten Ordner werden mit diesem Album synchronisiert.'
        library = ('Immich-Alben werden mit Unterordnern synchronisiert. '
                   'Dateien ohne Album werden mit dem ausgewählten Ordner synchronisiert.')
        labels = ('hochgeladen', 'heruntergeladen', 'unverändert', 'ausstehend', 'gelöscht', 'fehlgeschlagen')
    else:
        assert heading == 'Last scan'
        named = 'Only files in the selected folder sync with this album.'
        library = 'Immich albums sync to subfolders. Unassigned files sync in the selected folder.'
        labels = ('uploaded', 'downloaded', 'unchanged', 'pending', 'deleted', 'failed')
    assert ui['scope'] == dict(namedAlbum=named, withoutAlbum=library) and reopened['reopenedHint'] == named
    for text, counts in [(ui['downloadOverview'], (0, 1, 1)), (ui['overview'], (1, 0, 2)),
                         (reopened['overview'], (0, 0, 3))]:
        parts = [f'{n} {label}' for n, label in zip((*counts, 0, 0, 0), labels, strict=True)]
        assert text in ('  ·  '.join(parts), '  ·  '.join(parts[:4] + parts[5:])), text


def verify_exchange(run, attempt, desktop, package):
    """Replay the independent guest, relay, GNOME and package receipts after guest cleanup."""
    def read(path):
        return json.loads(path.read_bytes())

    inputs = read(run/'inputs.json')
    installation = read(run/'installation.json')
    guest = read(run/'result.json')
    server = read(attempt/'server.json')
    assert inputs['trial'] == installation['trial'] == 'paired-desktops'
    assert installation['completed'] and installation['uiResultAccepted'] and installation['network'] == 'none'
    assert installation['productObserverAccepted']
    assert installation['storage'] == 'encrypted-local' and installation['scratchRemoved']
    assert installation['shutdownAcknowledged'] and any(e['guest'] and e['reason'] == 'guest-shutdown'
                                                        for e in installation['shutdownEvents'])
    disk = installation['encryptedDisk']
    assert disk['format'] == 'qcow2' and disk['encryption'] == 'luks' and disk['keyDestroyed'] and disk['removed']
    assert installation['ramMiB'] in (2048, 3072, 4096)
    assert installation['qemuMemory']['base-memory'] == installation['ramMiB'] * 1024**2
    assert not installation['qemuMemory'].get('plugged-memory')
    assert file_hash(run/'native-com1-result.json') == installation['nativeDesktopSha256']
    assert read(run/'native-com1-result.json') == guest
    supervisor = runpy.run_path(str(Path(__file__).resolve().parents[1]/'windows-local/desktop-connection/install.py'))
    supervisor['validate_result'](inputs, installation['desktop'], guest)
    revision = inputs['revision']
    assert file_hash(package) == inputs['packageSha256'] == server['packageSha256']
    with zipfile.ZipFile(package) as archive:
        prefix = 'immich-folder-watch-windows-x64/'
        assert archive.read(prefix+'REVISION.txt').decode().strip() == revision
        for name, digest in guest['sha256'].items():
            assert hashlib.sha256(archive.read(prefix+name)).hexdigest() == digest
    assert photos(run, inputs) == photos(attempt, inputs)
    assert all(server[key] == value for key, value in read(attempt/'ready.json').items())
    assert server['sampleSha256'] == inputs['files']['sample.png'] and server['sourceRevision'] == revision
    assert [server['version'][name] for name in ('major', 'minor', 'patch')] == [3, 4, 2]
    checks = server['checks']
    assert verify_requests(checks, server['requests'], server['uploads']) == server['windowsMirrorRestart']
    for (phase, check), observation in zip(checks.items(), guest['observations']+guest['mirrorObservations'], strict=True):
        assert read(attempt/(phase+'.json')) == check and check['local'] == observation['snapshot']
    initial = checks['upload']['remote']
    final = checks['mirror']['remote']
    assert initial == checks['restart']['remote'] and final == checks['mirror-restart']['remote']
    assert initial['albumId'] == final['albumId'] and initial['albumName'] == 'Windows Camera'
    assert initial['members'] == [initial['assetId']] and initial['assetCount'] == 1
    assert initial['sha256'] == server['sampleSha256'] and initial['originalBytes'] == (run/'sample.png').stat().st_size
    rows = checks['mirror']['local']['files']
    expected = {}
    for name, row in rows.items():
        path = attempt / ('sample.png' if name == FIRST else name)
        assert file_hash(path) == row['sha256']
        expected[name] = dict(assetId=row['assetId'], sha256=row['sha256'], bytes=path.stat().st_size)
    assert initial['assetId'] == expected[FIRST]['assetId']
    assert final['originals'] == expected and final['assetCount'] == 3
    assert final['members'] == sorted(r['assetId'] for r in expected.values())
    gnome = read(attempt/'paired-gnome/result.json')
    assert dict(gnome, revision=revision, sha256=linux_pair(desktop, revision)) == server['gnome']
    assert gnome['albumId'] == final['albumId'] and gnome['originals'] == expected
    assert gnome['reopenedScan'] == REOPENED and gnome['repeatedTransfers'] == 0 and gnome['transferClock']
    assert set(gnome['mappings']) == set(gnome['fileIdentities']) == set(rows)
    assert len({tuple(identity[:2]) for identity in gnome['fileIdentities'].values()}) == 3
    for name, row in gnome['mappings'].items():
        assert row[1:6] == [rows[name]['assetId'], 'Windows Camera', expected[name]['bytes'], int(name != LOCAL), 0]
    assert all(len(set(gnome[k])) == len(gnome[k]) == 2 for k in ('desktopPids', 'workerPids'))
    for t, name in zip(gnome['transfers'], (FIRST, LOCAL, LAST), strict=True):
        assert t['sha256'] == expected[name]['sha256'] and t['id'] == expected[name]['assetId']
        assert (t['method'], t['status']) == (('POST', 201) if name == LOCAL else ('GET', 200))
    assert gnome['transfers'][1]['result'] == 'created'
    return dict(revision=revision, albumId=final['albumId'], originals=expected, windows=guest['sha256'],
                gnome=server['gnome']['sha256'], guestMemoryMiB=installation['ramMiB'], cleanShutdown=True,
                windowsMirrorRestart=server['windowsMirrorRestart'], gnomeRestartTransfers=gnome['repeatedTransfers'],
                guestSha256=installation['nativeDesktopSha256'], serverSha256=file_hash(attempt/'server.json'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Verify a completed fresh paired-desktops trial.')
    for field in ('run', 'attempt', 'desktop', 'package'):
        parser.add_argument(field, type=Path)
    if not __debug__:
        parser.error('Verification requires Python assertions.')
    print(json.dumps(verify_exchange(**vars(parser.parse_args())), indent=2))
