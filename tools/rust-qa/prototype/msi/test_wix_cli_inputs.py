"""Use inert synthetic DLLs and terms for the direct CLI provenance check."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_cli_inputs as check


class DirectInputs(unittest.TestCase):
    def setUp(self):
        names = {name + '.dll' for name in check.framework.LOCAL}
        names.update(check.REPLACED, check.DIRECT, {'System.IO.Pipelines.dll'})
        self.files = {name: check.sha(name.encode()) for name in names}

    def sdk(self, omit=None):
        data = BytesIO()
        with ZipFile(data, 'w') as archive:
            for name in self.files.keys() - check.DIRECT:
                archive.writestr(check.PREFIX + name, name.encode())
            if omit != 'license':
                archive.writestr('LICENSE.txt', b'license')
            archive.writestr('ThirdPartyNotices.txt', b'other' if omit == 'notices' else b'notices')
        return data

    def test_exact_windows_support_and_both_texts(self):
        with patch.object(check.microsoft, 'TERMS', check.sha(b'license')), \
                patch.dict(check.microsoft.NOTICES, {check.SDK: check.sha(b'notices')}):
            self.assertEqual(len(check.compare_sdk(self.files, self.sdk())), 21)
            for problem in ('license', 'notices'):
                with self.subTest(problem=problem), self.assertRaisesRegex(ValueError, 'SDK member'):
                    check.compare_sdk(self.files, self.sdk(problem))
            with self.assertRaisesRegex(ValueError, 'library set'):
                check.compare_sdk(dict(self.files, **{'extra.dll': 'unknown'}), self.sdk())

    def packages(self, folder, omit=None):
        pins = {}
        for index, name in enumerate(sorted(check.REPLACED | check.DIRECT) + [None, None]):
            package = f'pkg{index}'
            path = folder / (package + '.nupkg')
            with ZipFile(path, 'w') as archive:
                archive.writestr(package + '.nuspec', b'spec')
                if name:
                    archive.writestr('lib/net461/' + name, name.encode() if name in check.DIRECT else b'old')
                    archive.writestr('LICENSE.TXT', b'license')
                    if name != omit:
                        archive.writestr('THIRD-PARTY-NOTICES.TXT', b'notices')
            pins[package] = check.sha(path.read_bytes())
        return patch.object(check.framework, 'PACKAGES', pins)

    def test_distinguish_replaced_and_copied_libraries(self):
        with TemporaryDirectory() as work, self.packages(Path(work)):
            records = check.compare_packages(self.files, Path(work))
            copied = {Path(p).name for r in records.values() for p, d in r['libraries'].items() if d['matchesCli']}
            self.assertEqual(copied, check.DIRECT)
            for name in check.REPLACED | check.DIRECT:
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'DLL origin'):
                    check.compare_packages({**self.files, name: check.sha(b'old' if name in check.REPLACED else b'x')},
                                           Path(work))
            (Path(work) / 'pkg4.nupkg').write_bytes(b'changed reference pack')
            with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
                check.compare_packages(self.files, Path(work))

    def test_missing_notice(self):
        with TemporaryDirectory() as work, self.packages(Path(work), 'System.Reflection.Metadata.dll'):
            with self.assertRaisesRegex(ValueError, 'package terms'):
                check.compare_packages(self.files, Path(work))
