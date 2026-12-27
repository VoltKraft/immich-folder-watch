"""Private paired desktop receipt tests without launching Windows, GNOME or Immich."""
import base64
from contextlib import nullcontext
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import UUID
import zipfile

import install

PAIR = runpy.run_path(str(install.QA/'paired_desktops.py'))
WINDOWS = install.QA/'shipping-handover/windows'
with patch.object(sys, 'path', [str(WINDOWS), *sys.path]):
    PEER = runpy.run_path(str(WINDOWS/'first_launch_peer.py'))
FIRST, LOCAL, LAST = (PAIR[key] for key in ('FIRST', 'LOCAL', 'LAST'))
NAMES = (FIRST, LOCAL, LAST)
PROBE = ['GET', '/api/assets/not-a-valid-id/original', 400]
SEARCH = ['POST', '/api/search/metadata', 200]


def save(path, data):
    path.write_text(json.dumps(data))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class PairedTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        root = Path(area.name)
        self.run_dir = root/'guest'
        self.attempt = root/'attempt-1'
        self.desktop = root/'immich-folder-watch'
        self.package = root/'win.zip'
        self.run_dir.mkdir()
        self.attempt.mkdir()
        revision = 'e'*40
        programs = ('immich-folder-watch', 'immich-folder-watch-worker')
        (root/'REVISION.txt').write_text(revision)
        hashes = {}
        with zipfile.ZipFile(self.package, 'x') as z:
            prefix = 'immich-folder-watch-windows-x64/'
            z.writestr(prefix+'REVISION.txt', revision)
            for name in programs:
                (root/name).write_bytes(name.encode())
                z.writestr(prefix+name+'.exe', name.encode())
                hashes[name+'.exe'] = digest(name.encode())
        (root/'SHA256SUMS').write_text(''.join(f'{hashes[n+".exe"]}  {n}\n' for n in programs))
        for name in install.PAIRED_PHOTOS:
            (self.run_dir/name).write_bytes(name.encode())
        files = install.observer_files(root/'job', 'paired-desktops', self.run_dir)
        files.update({'app/'+name:sha for name, sha in hashes.items()})
        package = PAIR['file_hash'](self.package)
        self.inputs = dict(revision=revision, files=files, trial='paired-desktops', packageSha256=package)
        self.images = PAIR['photos'](self.run_dir, self.inputs)
        self.images[LOCAL] = LOCAL.encode()
        photos = {n:self.images['sample.png' if n == FIRST else n] for n in NAMES}
        self.originals = {n:dict(assetId=str(UUID(int=i)), sha256=digest(data), bytes=len(data))
                          for i, (n, data) in enumerate(photos.items(), 1)}
        first = self.originals[FIRST]
        original = dict(filename=FIRST, fileId=1, album='Windows Camera', configRevision='a', clock='1',
                        assetId=first['assetId'], sha256=first['sha256'])
        rows = {n:dict(assetId=o['assetId'], sha256=o['sha256'], fileId=i, direction=int(n == LOCAL),
                       album=original['album']) for i,(n,o) in enumerate(self.originals.items(), 1)}
        mirror = dict(files=rows, configRevision='b', clock='2',
                      ignored=dict(name='nested-local.png', fileId=4, sha256=files['nested-local.png']))
        self.before = dict(albumId='x', assetId=first['assetId'], members=[first['assetId']], albumName=original['album'],
                           assetCount=1, sha256=first['sha256'], originalBytes=first['bytes'])
        self.after = dict(albumId='x', originals=self.originals, members=[r['assetId'] for r in rows.values()], assetCount=3)

        def session(pid, snapshot, uploaded, unchanged):
            return dict(snapshot=deepcopy(snapshot), ui=dict(editorPid=pid, workerPid=pid+10, exit=0,
                        scanHeading='Last scan', overview=f'{uploaded} uploaded  ·  0 downloaded  ·  {unchanged} unchanged  ·  0 pending  ·  0 failed'))

        first_pair = [session(1, original, 1, 0), session(2, original, 0, 1)]
        last_pair = [session(3, mirror, 1, 2), session(4, mirror, 0, 3)]
        named = 'Only files in the selected folder sync with this album.'
        library = 'Immich albums sync to subfolders. Unassigned files sync in the selected folder.'
        last_pair[0]['ui'].update(scope=dict(namedAlbum=named, withoutAlbum=library),
                                  downloadOverview='0 uploaded  ·  1 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed')
        last_pair[1]['ui'].update(reopenedHint=named)
        self.guest = dict(observations=first_pair, mirrorObservations=last_pair, packageSha256=package, sha256=hashes,
                          standardUser=True, architecture='AMD64', sourceRevision=revision)
        desktop = dict(fs='NTFS', label='IFWDesktop', user='ifw-ui', administrator=False, session=1, explorer=11,
                       preparationMediumAbsent=True, logonCleanup=True)
        self.stats = dict(desktop=desktop, completed=True, storage='encrypted-local', network='none',
                          trial='paired-desktops', ramMiB=3072, qemuMemory={'base-memory':3072*1024**2},
                          shutdownAcknowledged=True, shutdownEvents=[dict(guest=True,reason='guest-shutdown')],
                          scratchRemoved=True, encryptedDisk=dict(format='qcow2', encryption='luks', keyDestroyed=True, removed=True))

    def test_only_the_first_album_inventory_after_a_transfer_waits(self):
        guest = runpy.run_path(str(WINDOWS/'real_immich_guest.py'))
        main = guest['fresh_main']
        editor = self.run_dir/guest['WIN']['GUI']
        for name in self.guest['sha256']:
            (self.run_dir/name).write_bytes(Path(name).stem.encode())
        (self.run_dir/'REVISION.txt').write_text(self.inputs['revision'])
        save(self.run_dir/'manifest.json', dict(self.inputs, mode='paired-desktops',
             sourceRevision=self.inputs['revision'], packageExecutables=self.guest['sha256']))
        server = SimpleNamespace(server_port=1, publish_path='/publish')
        delay = Mock()
        argv = ['guest', str(editor), '--output', str(self.run_dir/'result.json')]
        admin = Mock()
        admin.windll.shell32.IsUserAnAdmin.return_value = False
        overrides = dict(sys=SimpleNamespace(platform='win32'), ctypes=admin, os=SimpleNamespace(environ={'USERNAME':'ifw-ui'}),
                         platform=SimpleNamespace(machine=lambda: 'AMD64'), time=SimpleNamespace(sleep=delay),
                         Path=lambda path: self.run_dir if path == WINDOWS.anchor else Path(path),
                         bridge=Mock(return_value=nullcontext(server)), first_launch=Mock(return_value=[{}]),
                         mirror_observations=Mock(return_value=[]))
        with patch.object(sys, 'argv', argv), patch.dict(main.__globals__, overrides):
            main()
            hook = server.after_forward
            hook('GET', PROBE[1], b'', {'status':400})
            hook('POST', '/api/assets', b'', {'status':503})
            hook('GET', '/api/albums', b'', {'status':200})
            delay.assert_not_called()
            for method, path, status in [('GET', '/api/assets/1/original', 200), ('POST', '/api/assets', 201)]:
                hook(method, path, b'', {'status':status})
                hook('POST', '/api/search/metadata', b'', {'status':200})
                delay.assert_not_called()
                for _ in range(2):
                    hook('GET', '/api/albums', b'', {'status':200})
                delay.assert_called_once_with(2)
                delay.reset_mock()

    def test_isolated_mode_and_separate_job(self):
        for mode, extras in [('qcow2', {}), ('ram-zstd', {}), ('encrypted-local', dict(service_rdp_guard=True))]:
            with self.assertRaisesRegex(ValueError, 'standalone encrypted-local'):
                install.prepare(None, None, None, None, None, mode, 'paired-desktops', None, **extras)
        ordinary = install.observer_files(self.run_dir/'ordinary', 'real-immich', self.run_dir)
        additions = self.inputs['files'].keys() - ordinary.keys()
        self.assertIn('tools/rust-qa/prototype/shipping-handover/windows/real_immich_pair.ps1', additions)
        self.assertTrue({LAST, 'nested-local.png'} <= additions)
        with self.assertRaises(AssertionError):
            PAIR['linux_pair'](self.desktop, 'f'*40)

    def test_missing_scope_or_changed_mappings_preserve_the_rejected_packet(self):
        before, after = self.guest['mirrorObservations']
        for target, change in [(before['ui'], dict(scope={})), (after['snapshot'], dict(clock='3')),
                               (after['ui'], dict(overview=before['ui']['overview']))]:
            with patch.dict(target, change), self.assertRaises((AssertionError, KeyError)):
                install.validate_result(self.inputs, self.stats['desktop'], self.guest)
        after['snapshot']['files'][LAST]['fileId'] = 1
        payload = json.dumps(self.guest).encode()
        install.save_result(self.run_dir, self.inputs, self.stats, base64.b64encode(payload))
        self.assertEqual((self.run_dir/'native-com1-result.json').read_bytes(), payload)
        self.assertFalse(self.stats['uiResultAccepted'])
        with self.assertRaises(RuntimeError):
            install.require_combined_checks(self.inputs, self.stats)

    def test_german_scope_and_scan_after_restart(self):
        labels = dict(uploaded='hochgeladen', downloaded='heruntergeladen', unchanged='unverändert',
                      pending='ausstehend', failed='fehlgeschlagen')
        for observation in self.guest['observations'] + self.guest['mirrorObservations']:
            ui = observation['ui']
            ui['scanHeading'] = 'Letzter Durchlauf'
            for name in ('overview', 'downloadOverview'):
                if name in ui:
                    for english, german in labels.items():
                        ui[name] = ui[name].replace(english, german)
        first, again = self.guest['mirrorObservations']
        named = 'Nur Dateien direkt im ausgewählten Ordner werden mit diesem Album synchronisiert.'
        library = ('Immich-Alben werden mit Unterordnern synchronisiert. '
                   'Dateien ohne Album werden mit dem ausgewählten Ordner synchronisiert.')
        first['ui']['scope'] = dict(namedAlbum=named, withoutAlbum=library)
        again['ui']['reopenedHint'] = named
        install.validate_result(self.inputs, self.stats['desktop'], self.guest)
        again['ui']['reopenedHint'] = library
        with self.assertRaises(AssertionError):
            install.validate_result(self.inputs, self.stats['desktop'], self.guest)

    def test_relay_and_independent_replay(self):
        def request(method, path, status):
            return dict(method=method, path=path, status=status)

        upload = request('POST', '/api/assets', 201)
        first, restart = self.guest['observations']
        mirror, last = self.guest['mirrorObservations']
        remote = self.originals[LOCAL]['assetId']
        frames = [upload, dict(check='upload', snapshot=first['snapshot']), request(*SEARCH),
                  dict(check='restart', snapshot=restart['snapshot']), dict(publishRemote=True),
                  request('GET', '/api/assets/'+remote+'/original', 200), upload,
                  dict(check='mirror', snapshot=mirror['snapshot']), request(*PROBE), request(*SEARCH),
                  dict(check='mirror-restart', snapshot=last['snapshot'])]
        stream = io.BytesIO(b''.join(PEER['PREFIX']+json.dumps(frame).encode()+b'\n' for frame in frames))
        receipt = dict(sourceRevision=self.inputs['revision'], packageSha256=self.inputs['packageSha256'],
                       sampleSha256=self.before['sha256'], version=dict(major=3,minor=4,patch=2))
        save(self.attempt/'ready.json', receipt)
        api = SimpleNamespace(url='http://127.0.0.1:1234/api')
        pair = Mock()
        pair.publish.return_value = remote
        pair.finish.return_value = self.gnome_result()
        ids = iter([self.before['assetId'], self.originals[LAST]['assetId']])

        def forward(origin, key, msg, uploads):
            if msg == upload:
                uploads.append(dict(status=201, id=next(ids)))
            return dict(status=msg['status'])

        observe = PEER['paired_attempt']
        with patch.dict(observe.__globals__, ready_server=lambda *_: nullcontext((api, None, receipt)),
                        forward=forward, verify=Mock(return_value=self.before), mirror_inventory=Mock(return_value=self.after)):
            self.assertTrue(observe(Mock(), stream, self.images['sample.png'], self.inputs, self.attempt,
                                    socket_path=None, desktop=self.desktop, photos=self.images,
                                    paired=dict(PAIR, PairedDesktop=Mock(return_value=pair))))
        pair.start.assert_called_once_with(api, None, self.before)
        pair.finish.assert_called_once_with(self.after)
        save(self.run_dir/'inputs.json', self.inputs)
        install.save_result(self.run_dir, self.inputs, self.stats, base64.b64encode(json.dumps(self.guest).encode()))
        save(self.run_dir/'installation.json', self.stats)
        def verify():
            return PAIR['verify_exchange'](self.run_dir, self.attempt, self.desktop, self.package)

        self.assertEqual(verify()['windowsMirrorRestart']['permissionProbes'], 1)
        server = json.loads((self.attempt/'server.json').read_bytes())
        for change in (['GET', '/api/assets/'+remote+'/original', 200], ['GET', PROBE[1], 200]):
            server['requests'][-2] = change
            with self.assertRaises((AssertionError, ValueError)):
                PAIR['verify_requests'](server['checks'], server['requests'], server['uploads'])
        self.stats['encryptedDisk']['removed'] = False
        save(self.run_dir/'installation.json', self.stats)
        with self.assertRaises(AssertionError):
            verify()

    def gnome_result(self):
        rows = {n:[i, o['assetId'], 'Windows Camera', o['bytes'], int(n != LOCAL), 0]
                for i,(n,o) in enumerate(self.originals.items(), 1)}
        transfers = [dict(method='POST' if n == LOCAL else 'GET', status=201 if n == LOCAL else 200,
                          result='created', id=o['assetId'], sha256=o['sha256']) for n,o in self.originals.items()]
        result = dict(albumId='x', originals=self.originals, mappings=rows, transfers=transfers, transferClock='2',
                      fileIdentities={n:[1,i,3] for i,n in enumerate(NAMES, 1)}, repeatedTransfers=0, reopenedScan=PAIR['REOPENED'],
                      desktopPids=[1,2], workerPids=[3,4])
        (self.attempt/'paired-gnome').mkdir()
        save(self.attempt/'paired-gnome/result.json', result)
        return dict(result, revision=self.inputs['revision'], sha256=PAIR['linux_pair'](self.desktop, self.inputs['revision']))


if __name__ == '__main__':
    unittest.main()
