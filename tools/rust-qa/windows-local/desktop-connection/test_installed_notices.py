"""Run only the read-only x64 receipt comparison against a synthetic directory."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
import zipfile

import candidate_msi_pair as pair
import prototype_msi_disc as disc

PWSH = os.environ.get('IFW_TEST_PWSH') or shutil.which('pwsh')
OBSERVER = (disc.HERE / disc.INSTALLED_CHECK).read_text(encoding='utf-8')


class InstalledObserver(unittest.TestCase):
    def test_guest_pins_both_originals(self):
        for key in ('new.msi', 'new-build.json'):
            self.assertEqual(OBSERVER.count(pair.UPDATE_2526[key]), 1)


@unittest.skipUnless(PWSH, 'Requires PowerShell 7')
class InstalledCredits(unittest.TestCase):
    def run_observer(self, root):
        return subprocess.run(
            [PWSH, '-NoProfile', '-NonInteractive', '-File', root / disc.INSTALLED_CHECK],
            cwd=root, env=dict(os.environ, ProgramFiles=str(root), CommonProgramFiles=str(root), HOME=str(root)),
            capture_output=True, text=True, timeout=60)

    def check_installation_faults(self, root, installed, dll):
        def reject(message):
            result = self.run_observer(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(message, result.stderr)

        for filename in ('prototype.msi', 'build.json'):
            path = root / filename
            contents = path.read_bytes()
            path.write_bytes(contents + b' ')
            with self.subTest(modified=filename):
                reject('installer input')
            path.write_bytes(contents)
        for filename in ('extra.dll', '.hidden'):
            path = installed / filename
            path.write_bytes(b'extra')
            with self.subTest(extra=filename):
                reject('file inventory')
            path.unlink()
        if os.name != 'nt':
            # Linux PowerShell exposes links through the same reparse-point attribute.
            for path in (installed / '0', installed, dll, dll.parent):
                moved = root / 'original'
                path.rename(moved)
                path.symlink_to(moved, target_is_directory=moved.is_dir())
                with self.subTest(link=path):
                    reject('linked')
                path.unlink()
                moved.rename(path)

    def test_require_the_installed_credits_even_if_the_outer_zip_matches_its_receipt(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            msi = root / 'prototype.msi'
            msi.write_bytes(b'installer fixture')
            installed = root / 'Immich Folder Watch Rust Prototype'
            shared = root / 'Immich Folder Watch'
            installed.mkdir()
            shared.mkdir()
            dll = shared / 'ImmichFolderWatchMessages.dll'
            dll.write_bytes(b'event fixture')
            for n in range(10):
                (installed / str(n)).write_bytes(b'fixture')
            notices = installed / 'third-party-notices.zip'
            values = dict(revision=disc.NAMED_REVISION, productCode='{A47BC22C-DF79-5202-9C06-FBFCF36AE8DD}',
                          sdkSha256=disc.TEXT_SDK, sourceBinder=disc.TEXT_BINDER, version='0.2.2526',
                          architecture='x64', applicationTarget='x86_64-pc-windows-gnullvm',
                          templateSha256=disc.TEXT_TEMPLATE,
                          processGuard=dict(revision=disc.NAMED_REVISION, sha256=disc.NAMED_GUARD,
                                            repeatedSha256=disc.NAMED_GUARD, importBuilderSha256=disc.IMPORT_BUILDER,
                                            generatedImportSha256=disc.NAMED_IMPORTS, imports={'msi.dll': ['MsiSetPropertyW']}),
                          eventMessages=dict(name=dll.name, sha256=disc.sha(dll)))
            root_dir = disc.HERE.parents[3]
            extra = runpy.run_path(str(root_dir/'tools/rust-qa/prototype/gnullvm_notices.py'))['HASHES']
            division = 'docs/rust/windows-division-notice.txt'
            receipt_faults = ('old-sdk', 'old-compiler', 'missing-generator', 'wrong-generator', 'old-guard', 'old-template',
                              'unexpected-util', 'extra-binder', 'wrong-creator', 'wrong-source',
                              'ordinal', 'sdk-library', 'wrong-builder', 'different-import', 'different-guard')
            for fault in ('none', *receipt_faults, 'missing', 'changed', 'ambiguous', 'missing-runtime', 'changed-llvm',
                          'missing-rust', 'changed-tlp', 'missing-division', 'changed-division',
                          'ambiguous-division', 'renamed-division', 'missing-index', 'unlisted', 'duplicate-line'):
                with self.subTest(fault=fault):
                    with zipfile.ZipFile(notices, 'w') as archive:
                        for path in (*extra, 'rust/audit/notices/rust-runtime-credits.txt',
                                     'rust/audit/notices/native-supplement.md'):
                            if fault == 'missing-rust' and path.endswith('rust-runtime-credits.txt'):
                                continue
                            if fault == 'missing-runtime' and path.endswith('MinGW-w64-runtime.txt'):
                                continue
                            data = (root_dir/path).read_bytes()
                            if fault == 'changed-tlp' and path.endswith('native-supplement.md'):
                                self.assertIn(b'IETF-TLP-4.pdf', data)
                                data = data.replace(b'IETF-TLP-4.pdf', b'changed')
                            if fault == 'changed-llvm' and path.endswith('libunwind-LICENSE.TXT'):
                                data += b'changed'
                            archive.writestr('repository/' + path, data)
                        if fault != 'missing-index':
                            line = 'repository/' + division + '\n'
                            entries = 0 if fault == 'unlisted' else 2 if fault == 'duplicate-line' else 1
                            archive.writestr('NOTICE.txt', 'Attributions\n' + line * entries)
                        if fault != 'missing-division':
                            name = 'repository/' + division
                            data = (root_dir/division).read_bytes()
                            if fault == 'changed-division':
                                self.assertIn(b'Copyright (c) 2013, Jacob Wells', data)
                                data = data.replace(b'2013, Jacob Wells', b'2013')
                            if fault == 'renamed-division':
                                name = name.upper()
                            archive.writestr(name, data)
                            if fault == 'ambiguous-division':
                                archive.writestr(name.replace('/', '\\'), data)
                        for crate in ('pxfm', 'vello'):
                            path = f'rust/audit/notices/{crate}-credits.txt'
                            contents = (root_dir/path).read_bytes()
                            if crate == 'pxfm' and fault == 'missing':
                                continue
                            if crate == 'vello' and fault == 'changed':
                                contents += b'changed'
                            archive.writestr('repository/' + path, contents)
                            if crate == 'vello' and fault == 'ambiguous':
                                archive.writestr('repository/' + path.upper(), contents)
                    values['files'] = {p.name: disc.sha(p) for p in installed.iterdir()}
                    record = dict(values, sourceBinder=disc.TEXT_BINDER.copy())
                    guard = record['processGuard'] = values['processGuard'].copy()
                    if fault == 'ordinal':
                        guard['imports'] = {'msi.dll': ['#145']}
                    if fault == 'sdk-library':
                        guard['sdkImportLibrarySha256'] = {}
                    if fault == 'wrong-builder':
                        guard['importBuilderSha256'] = '0' * 64
                    if fault == 'different-import':
                        guard['generatedImportSha256'] = {**disc.NAMED_IMPORTS, 'msi.dll': '0' * 64}
                    if fault == 'different-guard':
                        guard['repeatedSha256'] = '0' * 64
                    if fault == 'old-sdk':
                        record['sdkSha256'] = disc.SOURCE_SDK
                    if fault == 'old-compiler':
                        record['sourceBinder']['compilerSha256'] = disc.SOURCE_BINDER['compilerSha256']
                    if fault == 'missing-generator':
                        del record['sourceBinder']['generatorSha256']
                    if fault == 'wrong-generator':
                        record['sourceBinder']['generatorSha256'] = '0' * 64
                    if fault == 'old-guard':
                        record['processGuard'] = dict(revision=disc.TEXT_REVISION)
                    if fault == 'old-template':
                        record['templateSha256'] = '0' * 64
                    if fault == 'unexpected-util':
                        record['utilSha256'] = '0' * 64
                    if fault == 'extra-binder':
                        record['sourceBinder']['other'] = 'unexpected'
                    if fault == 'wrong-creator':
                        record['sourceBinder']['creator'] = 'other'
                    if fault == 'wrong-source':
                        record['sourceBinder']['sourceSha256'] = '0' * 64
                    receipt = root / 'build.json'
                    receipt.write_text(json.dumps(record), encoding='utf-8')
                    # Replace only the outer pins in a disposable copy so inner checks still run.
                    script = OBSERVER.replace(pair.UPDATE_2526['new.msi'], disc.sha(msi))
                    script = script.replace(pair.UPDATE_2526['new-build.json'], disc.sha(receipt))
                    (root / disc.INSTALLED_CHECK).write_text(script, encoding='utf-8')
                    result = self.run_observer(root)
                    if fault == 'none':
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(result.stdout.strip(), 'All twelve installed files match the verified build receipt.')
                        self.check_installation_faults(root, installed, dll)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        expected = 'installer receipt' if fault in receipt_faults else 'installed attribution'
                        self.assertIn(expected, result.stderr)
