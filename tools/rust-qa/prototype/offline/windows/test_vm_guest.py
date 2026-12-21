"""Portable controls for the additional VM archive and returned evidence."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import vm_guest as guest
import vm_transport as transport


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.home / 'guest.zip'
        kit = guest.kit
        self.enterContext(patch.multiple(kit, SOURCE='', ARCHIVE='', VM=''))
        self.data = {name: key.encode() for key, name in kit.NAMES.items()}
        common = dict(revision=kit.REVISION, target=kit.TARGET, distributionApproved=False)
        self.report = dict(common, programs={
            key: dict(sha256=guest.sha(value), originalSha256='other', current=dict(vc=0, ucrt=1))
            for key, value in ((k, self.data[n]) for k, n in kit.NAMES.items())})
        files = {'tools/rust-qa/realtime/verify.py': guest.sha(b'fixture'), 'one': guest.sha(b'a'), 'two': guest.sha(b'b')}
        self.source = dict(common, names=kit.NAMES.copy(), format=kit.FORMAT, sources={'realtime': files},
                           filtered={'one': guest.sha(b'changed'), 'two': guest.sha(b'changed')})
        self.enterContext(patch.object(guest, 'INPUTS', {'realtime': guest.sha(json.dumps(files, sort_keys=True).encode())}))
        path = self.home / 'tools/rust-qa/realtime/verify.py'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'fixture')
        (self.home / 'one').write_bytes(b'a')
        (self.home / 'two').write_bytes(b'b')

    def package(self):
        kit = guest.kit
        self.data['vm.json'] = kit.encode(self.report)
        kit.VM = self.source['vmSha256'] = guest.sha(self.data['vm.json'])
        self.data['source.json'] = kit.encode(self.source)
        kit.SOURCE = guest.sha(self.data['source.json'])
        with ZipFile(self.path, 'w') as archive:
            for name, value in self.data.items():
                archive.writestr(name, value)
        kit.ARCHIVE = guest.digest(self.path)

    def prepare(self, suite=None):
        self.stage = Path(self.enterContext(tempfile.TemporaryDirectory()))
        return guest.prepare(self.path, self.home, self.stage, suite)

    def test_selects_only_requested_programs_after_verification(self):
        self.package()
        with patch('subprocess.run') as child:
            for suite in [None, *guest.SUITES]:
                self.assertEqual(self.prepare(suite)['sourceForm'], 'original')
                self.assertEqual({p.name for p in self.stage.glob('*.exe')},
                                 {guest.kit.NAMES[k] for k in guest.SUITES.get(suite, [])})
                self.assertEqual((self.stage / 'fixtures/verify.py').read_bytes(), b'fixture')
            child.assert_not_called()

    def test_source_pairs_are_indivisible(self):
        self.package()
        (self.home / 'one').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Mixed'):
            self.prepare()
        (self.home / 'two').write_bytes(b'changed')
        self.assertEqual(self.prepare()['sourceForm'], 'filtered')
        self.source['sources']['realtime']['one'] = guest.sha(b'changed')
        self.package()
        with self.assertRaisesRegex(ValueError, 'source selection'):
            self.prepare()

    def test_pins_and_archive_members(self):
        self.package()
        for key in ('ARCHIVE', 'VM', 'SOURCE'):
            with patch.object(guest.kit, key, 'bad'), self.assertRaises(ValueError):
                self.prepare()
        self.data['extra.dll'] = b'other'
        self.package()
        with self.assertRaisesRegex(ValueError, 'members'):
            self.prepare()

    def test_rejects_relabelled_or_different_program_even_when_unused(self):
        with patch.dict(self.source['names'], worker='setup.exe'):
            self.package()
            with self.assertRaisesRegex(ValueError, 'alias'):
                self.prepare()
        self.data[guest.kit.NAMES['worker']] = b'other'
        self.package()
        with self.assertRaisesRegex(ValueError, 'worker'):
            self.prepare('transport')

    def test_no_hosted_guest(self):
        with patch.dict('os.environ', GITHUB_ACTIONS='true'), self.assertRaisesRegex(ValueError, 'guest'):
            guest.require_guest()

    def test_recheck_binds_the_whole_tree(self):
        self.package()
        inputs = self.prepare('system-proxy')
        output = self.home / 'results'
        args = (self.stage, output, 'system-proxy', inputs)

        def fake(suite, fixtures, programs, folder):
            folder.mkdir()
            (folder / 'log').write_bytes(b'observed')
            return {'checked': True}
        with (patch.object(guest, 'require_guest'), patch.object(transport, 'run', side_effect=fake) as run,
              patch.object(transport, 'verify', return_value={'checked': True}), patch('builtins.print')):
            guest.trial(*args, True)
            guest.trial(*args, False)
            (output / 'system-proxy/log').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'evidence'):
                guest.trial(*args, False)
            run.assert_called_once()
