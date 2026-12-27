"""Host checks for the two event-log MSI generations and the shared message file."""
from copy import deepcopy
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

import prototype_msi_disc as disc


class EventUpdateTests(unittest.TestCase):
    def test_optimized_python_cannot_verify_either_msi_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('prototype_msi_disc.py', 'prototype_msi_events.py'):
                with self.subTest(script=name):
                    code = "import runpy, sys; runpy.run_path(sys.argv[1])['verify_trial'](None)"
                    result = subprocess.run([sys.executable, '-IBO', '-c', code, disc.HERE / name],
                                            cwd=tmp, capture_output=True, text=True, timeout=15)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('MSI observer assertions', result.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_shortcut_and_report_must_identify_the_returned_package(self):
        images = {'Start-Immich-Folder-Watch.exe': 'a', 'immich-folder-watch.exe': 'b',
                  'immich-folder-watch-worker.exe': 'c'}
        build = dict(productCode='installed', revision='previous', files={**images, 'LICENSE': 'd'})
        generation = dict(productCode='installed', entry=dict(productCode='installed'),
                          revision='previous', images=images)
        disc.verify_shortcut_installation(generation, build)
        for replacement in [dict(productCode='other', entry=dict(productCode='other')),
                            dict(revision='other'), dict(images={k:v for k,v in images.items()
                                                               if not k.startswith('Start-')})]:
            with self.subTest(replacement=replacement), self.assertRaises(AssertionError):
                disc.verify_shortcut_installation({**generation, **replacement}, build)

    def test_combined_template_matches_original_windows_output(self):
        recipe = runpy.run_path(str(disc.BUILDER/'build_event_update.py'))
        with tempfile.TemporaryDirectory() as work:
            digest = disc.windows_event_template(recipe['_base_recipe'](), Path(work))
        self.assertEqual(digest, '8844f3df423247fd31a32e5448c7e336f9510a534bf2c847873c9c0f67ce13b0')

    def test_old_build_cannot_supply_its_own_pin(self):
        with tempfile.TemporaryDirectory() as work:
            directory = Path(work)
            (directory/'prototype.msi').write_bytes(b'another package')
            (directory/'build.json').write_bytes(b'{}')
            media = {'old.msi': disc.sha(directory/'prototype.msi'), 'old-build.json': disc.sha(directory/'build.json')}
            with self.assertRaises(AssertionError):
                disc.verify_old_event_inputs(directory, media)

    def test_identical_message_bytes_need_the_active_owner_and_exact_registration(self):
        build = dict(productCode='current', eventMessages=dict(name=disc.EVENT_DLL, sha256='86'*32))
        path = r'C:\Program Files\Common Files\Immich Folder Watch\ImmichFolderWatchMessages.dll'
        observed = dict(clients=['current'], values={'EventMessageFile': ['String', path], 'TypesSupported': ['DWord', 7]},
                        formatted=dict(module=disc.EVENT_DLL, sha256='86'*32, eventId=1,
                                       locale=1033, text='Native event resource: Grüße 二'))
        disc.verify_event_provider(observed, build)
        for section, field, value in [(None, 'clients', ['previous']), (None, 'clients', ['previous', 'current']),
                                      ('values', 'EventMessageFile', ['String', r'C:\other\ImmichFolderWatchMessages.dll']),
                                      ('values', 'TypesSupported', ['String', '7']), ('formatted', 'sha256', '40'*32),
                                      ('formatted', 'eventId', 2), ('formatted', 'text', 'missing message'),
                                      ('formatted', 'locale', 0)]:
            changed = deepcopy(observed)
            record = changed[section] if section else changed
            record[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(AssertionError):
                disc.verify_event_provider(changed, build)

    def test_uninstall_must_release_the_event_source_and_its_owner(self):
        empty = dict(clients=[], values={}, formatted=None)
        disc.verify_event_provider(empty, None)
        for retained in [dict(clients=['previous']), dict(values={'TypesSupported': ['DWord', 7]}), dict(formatted={})]:
            with self.subTest(retained=retained), self.assertRaises(AssertionError):
                disc.verify_event_provider({**empty, **retained}, None)


if __name__ == '__main__':
    unittest.main()
