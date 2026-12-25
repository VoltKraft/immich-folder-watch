"""The Windows sign-in receipt ties the selected watcher to the one new original."""
from copy import deepcopy
import base64
import gzip
import hashlib
import json
from pathlib import Path, PureWindowsPath
import runpy
import tempfile
import unittest

OBSERVERS = Path(__file__).resolve().parents[2] / 'prototype/shipping-handover/windows'
portable = runpy.run_path(str(OBSERVERS / 'portable_update.py'))
peer = runpy.run_path(str(OBSERVERS / 'portable_login_peer.py'))
encode = runpy.run_path(str(OBSERVERS / 'encoded_update.py'))['compress_reply']


class EncodedLogin(unittest.TestCase):
    def test_complete_comparison_fits_the_signin_frame_and_round_trips_over_com1(self):
        from install import serial_records

        row = {'fileId': str(2**128 - 1), 'path': r'C:\Portable Größe 50%=Fotos\album\photo.jpg',
               'sha256': 'e' * 64, 'requests': [['GET', '/api/albums'], ['GET', '/api/assets/asset/original']]}
        matrix = {'cases': [row] * 200}
        report = {'windowsLogin': {'profile': r'C:\Users\ifw-ui\profile'},
                  'encodedInventory': {'previous': matrix, 'updated': matrix}}
        self.assertGreater(len(json.dumps(report, indent=2).encode()), 131072)
        payload = portable['encoded_result_bytes'](report)
        self.assertLessEqual(len(payload), 131072)
        wire = b'IFW-DESKTOP RESULT ' + base64.b64encode(payload) + b'\r\n'
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / 'serial.log').write_bytes(b'IFW-DESKTOP READY {}\r\n' + wire)
            (_, _), (phase, details) = serial_records(root)
        self.assertEqual(phase, b'RESULT')
        self.assertEqual(base64.b64decode(details, validate=True), payload)
        self.assertEqual(json.loads(payload), report)

    def test_returned_asset_id_belongs_to_the_actual_compressed_response(self):
        recorded = {}
        payload = b'{"id":"mapped-photo"}'
        coding, wire = encode(recorded, 'POST', '/api/assets', {'Accept-Encoding':'br, gzip'}, 201, payload)
        self.assertEqual((coding, gzip.decompress(wire)), ('gzip', payload))
        entry = recorded['/api/assets']
        self.assertEqual(entry['assetId'], 'mapped-photo')
        self.assertEqual(entry['wireSha256'], hashlib.sha256(wire).hexdigest())
        self.assertEqual(entry['plainSha256'], hashlib.sha256(payload).hexdigest())

    def test_originals_permission_failures_and_clients_requesting_identity(self):
        recorded = {}
        for route, status, offered in [('/api/assets/id/original', 200, 'gzip'),
                                       ('/api/assets', 400, 'gzip'), ('/api/albums', 200, 'identity')]:
            self.assertEqual(encode(recorded, 'GET', route, {'Accept-Encoding':offered}, status, b'data'),
                             (None, b'data'))
        self.assertEqual(recorded, {})


class SigninProcesses(unittest.TestCase):
    def setUp(self):
        self.editor = PureWindowsPath(r'C:\Portable Größe 50%=Fotos\immich-folder-watch.exe')
        self.worker = self.editor.with_name('immich-folder-watch-worker.exe')
        self.profile = r'C:\Local App Data\Profile One'
        app = f'"{self.editor}" --autostart --profile "{self.profile}"'
        child = f'"{self.worker}" --profile "{self.profile}" watch --progress'
        self.signin = dict(explorer=12, editorPid=13, workerPid=14, parentPid=12,
                           session=2, previousSid='same-user', sid='same-user', editorCommand=app, workerCommand=child)
        sample = dict(explorer=dict(pid=12, started=600, session=2, image=r'C:\Windows\explorer.exe'),
                      editor=dict(pid=13, parent=12, started=610, session=2, image=str(self.editor), command=app),
                      worker=dict(pid=14, parent=13, started=620, session=2, image=str(self.worker), command=child))
        self.signin['processLifetime'] = dict(before=sample, after=deepcopy(sample))

    def verify(self, required=True):
        portable['signin_commands'](self.signin, self.editor, self.profile)
        portable['verify_lifetime'](self.signin, self.editor, self.profile, required)

    def test_same_process_handles_across_transfer(self):
        self.verify()
        self.signin['processLifetime']['after']['worker']['started'] += 1
        with self.assertRaises(AssertionError):
            self.verify()

    def test_wrong_parent_or_wrong_actual_image(self):
        for role, field, value in [('editor', 'parent', 1), ('worker', 'parent', 12),
                                   ('worker', 'image', r'C:\Retired\immich-folder-watch-worker.exe'),
                                   ('worker', 'session', 1), ('explorer', 'started', 611)]:
            with self.subTest(role=role, field=field):
                sample = deepcopy(self.signin['processLifetime']['before'])
                sample[role][field] = value
                with self.assertRaises(AssertionError):
                    portable['process_sample'](sample, self.editor, self.profile)

    def test_legacy_command_still_requires_exact_program_and_profile(self):
        del self.signin['processLifetime']
        self.verify(False)
        with self.assertRaises(KeyError):
            self.verify()
        original = self.signin['workerCommand']
        for variant in (original.replace(str(self.worker), r'C:\Retired\immich-folder-watch-worker.exe'),
                        original.replace(self.profile, self.profile + '-other'),
                        original + ' --PrOfIle="another"'):
            with self.subTest(variant=variant):
                self.signin['workerCommand'] = variant
                with self.assertRaises(AssertionError):
                    self.verify(False)

    def test_editor_rejects_trailing_arguments_and_a_foreign_explorer(self):
        self.signin['parentPid'] = 7
        with self.assertRaises(AssertionError):
            self.verify()
        self.signin['parentPid'] = self.signin['explorer']
        self.signin['editorCommand'] += ' --profile other'
        with self.assertRaises(AssertionError):
            self.verify()


class LoginUpload(unittest.TestCase):
    def setUp(self):
        name = peer['PHOTO']
        self.before = dict(requests=10, uploadCount=3, downloadCount=2)
        self.after = dict(requests=12, uploadCount=4, downloadCount=2, history={'ids': {name: 'new'}},
                          photo={'sha256': '0123'})
        uploads = [dict(name=str(i), id=str(i)) for i in range(3)]
        uploads.append(dict(name=name, id='new', sha256='0123', status=201, result='created'))
        self.server = dict(uploads=uploads, downloads=[{}, {}],
                           requests=[['GET', '/api/albums', 200], ['POST', '/api/assets', 400], ['POST', '/api/assets', 201]])

    def verify(self):
        peer['verify_raw_upload'](self.server, self.before, self.after)

    def test_one_created_original_and_permission_probe(self):
        self.verify()

    def test_extra_successful_duplicate_with_unchanged_summary(self):
        self.server['uploads'].append(dict(self.server['uploads'][-1], result='duplicate', status=200))
        with self.assertRaises(AssertionError):
            self.verify()
        self.server['uploads'].pop()
        self.server['requests'].append(['POST', '/api/assets', 200])
        with self.assertRaises(AssertionError):
            self.verify()

    def test_mismatched_asset_or_upload_before_checkpoint(self):
        self.server['uploads'][-1]['id'] = 'another'
        with self.assertRaises(AssertionError):
            self.verify()
        self.server['uploads'][-1]['id'] = 'new'
        self.server['requests'].reverse()
        with self.assertRaises(AssertionError):
            self.verify()


if __name__ == '__main__':
    unittest.main()
