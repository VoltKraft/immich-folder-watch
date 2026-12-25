"""Both service routes deliver the opted-in guard observers and require their evidence."""
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
INSTALL = runpy.run_path(str(HERE/'install.py'))
SERVICE = runpy.run_path(str(HERE/'service_migration_candidate.py'))
OBSERVERS = {'service_migration_first_start.py', 'service_migration_first_start.ps1', 'service_migration_repeat.py'}


class ServiceProfileGuardTests(unittest.TestCase):
    def test_quarantine_requires_specific_diagnostic_and_observed_failure(self):
        check = runpy.run_path(str(HERE/'service_migration_first_start.py'))['check_quarantine_refusal']
        expected = 'The original database was quarantined. Recover it before importing.'
        check(dict(exit=1, diagnostic=expected))
        for code, message in [(0, expected), (None, expected), (True, expected),
                              (1, ''), (1, 'Another profile is active.')]:
            with self.subTest(code=code, message=message), self.assertRaisesRegex(
                    ValueError, 'Expected quarantine refusal') as failure:
                check(dict(exit=code, diagnostic=message))
            self.assertIn(repr(message), str(failure.exception))

    def test_selected_observers_are_hashed_on_both_media_and_kept_out_of_the_default(self):
        for media in ('service-portable.json', 'service-successor.json'):
            for enabled in (False, True):
                with self.subTest(media=media, enabled=enabled), tempfile.TemporaryDirectory() as tmp:
                    base = Path(tmp)
                    (base/'sample.png').write_bytes(b'private sample')
                    job = base/'job'
                    job.mkdir()
                    files = INSTALL['observer_files'](job, 'prototype-msi', base, service_inputs={'legacy-service.msi', media},
                                                      service_profile_guards=enabled)
                    inputs = dict(trial='prototype-msi', revision='fixture', packageSha256='package',
                                  files={'app/'+n: n for n in INSTALL['PACKAGE_FILES']})
                    if enabled:
                        inputs['serviceProfileGuards'] = True
                    manifest = INSTALL['manifest'](inputs, files)
                    self.assertEqual(enabled, manifest.get('serviceProfileGuards', False))
                    self.assertEqual(OBSERVERS if enabled else set(), set(manifest['files']) & OBSERVERS)
                    for name in set(files) & OBSERVERS:
                        self.assertEqual((HERE/name).read_bytes(), (job/name).read_bytes())
                        self.assertEqual(files[name], hashlib.sha256((job/name).read_bytes()).hexdigest())

    def test_historical_success_cannot_satisfy_opted_in_trial(self):
        SERVICE['verify_profile_guards']({}, {})
        with self.assertRaises(KeyError):
            SERVICE['verify_profile_guards']({'serviceProfileGuards': True}, {'desktop': {}})


if __name__ == '__main__':
    unittest.main()
