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

import prototype_msi_disc as disc

PWSH = os.environ.get('IFW_TEST_PWSH') or shutil.which('pwsh')


@unittest.skipUnless(PWSH, 'Requires PowerShell 7')
class InstalledCredits(unittest.TestCase):
    def test_require_the_installed_credits_even_if_the_outer_zip_matches_its_receipt(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            installed = root / 'Immich Folder Watch Rust Prototype'
            shared = root / 'Immich Folder Watch'
            installed.mkdir()
            shared.mkdir()
            dll = shared / 'ImmichFolderWatchMessages.dll'
            dll.write_bytes(b'event fixture')
            for n in range(10):
                (installed / str(n)).write_bytes(b'fixture')
            notices = installed / 'third-party-notices.zip'
            values = dict(revision=disc.DIVISION_REVISION, productCode='{F1C88DA4-F61B-577C-8FC6-FE87C4E0C8BC}',
                          sdkSha256=disc.SOURCE_SDK, sourceBinder=disc.SOURCE_BINDER, version='0.2.2511',
                          architecture='x64', applicationTarget='x86_64-pc-windows-gnullvm',
                          eventMessages=dict(name=dll.name, sha256=disc.sha(dll)))
            root_dir = disc.HERE.parents[3]
            extra = runpy.run_path(str(root_dir/'tools/rust-qa/prototype/gnullvm_notices.py'))['HASHES']
            division = 'docs/rust/windows-division-notice.txt'
            for fault in ('none', 'missing', 'changed', 'ambiguous', 'missing-runtime', 'changed-llvm',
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
                    (root / 'build.json').write_text(json.dumps(values), encoding='utf-8')
                    result = subprocess.run(
                        [PWSH, '-NoProfile', '-NonInteractive', '-File', disc.HERE / disc.INSTALLED_CHECK],
                        cwd=root, env=dict(os.environ, ProgramFiles=work, CommonProgramFiles=work, HOME=work),
                        capture_output=True, text=True, timeout=60)
                    if fault == 'none':
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(result.stdout.strip(), 'All twelve installed files match the verified build receipt.')
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn('installed attribution', result.stderr)
