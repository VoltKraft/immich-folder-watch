from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import compiler_rt as rt


class CompilerRuntimeEvidenceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.grant = b'Copyright (c) 2009-2015\n\nExample explicit permission.\n'
        self.credits = b'partial list\n' + b''.join(f'N: Contributor {n}\n'.encode() for n in range(6))
        legacy = b'University of Illinois/NCSA\n' + self.grant + b'\n===\n'
        current = (b'MIT License\n\nExample explicit\npermission.\n---\n'
                   b'Copyright (c) 2009-2016 by the contributors listed in CREDITS.TXT\n')
        self.texts = {}
        for key, path, pin in rt.inputs():
            if path.endswith('CREDITS.TXT'):
                self.texts[key] = self.credits
            elif pin in (rt.CURRENT, rt.BUILTINS['2024-after'][1]):
                self.texts[key] = current
            else:
                self.texts[key] = legacy

    def test_compare_literal_grants_across_snapshots_and_reflowed_new_permission(self):
        with patch.object(rt, 'MIT', rt.sha(self.grant)):
            names, result = rt.grants(self.texts)
            self.assertEqual(len(names), 6)
            self.assertEqual(result, self.grant)
            for key, altered in [
                    ('llvm-23.1.8/CREDITS.TXT', self.credits + b'N: Another\n'),
                    ('llvm-2019-after/LICENSE.TXT', b'other'),
                    ('builtins-2025/LICENSE.txt', self.texts['builtins-2025/LICENSE.txt'].replace(b'2016', b'2015')),
                    ('builtins-2024-after/LICENSE.txt', self.texts['builtins-2024-after/LICENSE.txt'].replace(
                        b'permission', b'prohibition'))]:
                with self.subTest(key=key), self.assertRaises(ValueError):
                    rt.grants({**self.texts, key: altered})

    def test_private_zip_preserves_the_original_grant_and_credits_once(self):
        data = rt.supplement(self.texts, self.grant)
        self.assertEqual(data, rt.supplement(dict(reversed(self.texts.items())), self.grant))
        with ZipFile(BytesIO(data)) as archive:
            self.assertEqual(archive.read('MIT-legacy.txt'), self.grant)
            self.assertEqual(archive.read('CREDITS.TXT'), self.credits)
            self.assertEqual(len([name for name in archive.namelist() if name.endswith('CREDITS.TXT')]), 1)

    def test_changed_cached_snapshot_is_refused_before_any_download(self):
        _, path, _ = next(rt.inputs())
        cache = self.root / path.split('/')[2]
        cache.mkdir()
        (cache / 'CREDITS.TXT').write_bytes(b'different')
        with patch.object(rt.subprocess, 'run') as command, self.assertRaisesRegex(ValueError, 'Wrong upstream'):
            rt.sources(self.root, True)
        command.assert_not_called()

    def test_each_application_must_select_the_exact_rust_runtime_archive(self):
        archive = self.root / 'windows-rust-std-notices.zip'
        with ZipFile(archive, 'w') as notes:
            notes.writestr('library/compiler-builtins/LICENSE.txt', b'example')
        record = dict(revision='c' * 40, pairedCompilerArtifacts=True, rustCommit=rt.RUST['commit'],
                      rustSrcSha256=rt.SOURCE, supplementSha256=rt.sha(archive.read_bytes()),
                      packages={'compiler_builtins': {'version': '0.1.160'}}, targets={})
        for label, (name, pin) in rt.LIBRARIES.items():
            programs = {role: dict(libraries={'compiler_builtins': name}) for role in ('desktop', 'worker')}
            record['targets'][label] = dict(librarySha256={name: pin}, programs=programs)

        def bind():
            (self.root / 'windows-rust-std.json').write_text(json.dumps(record))
            return rt.bind(self.root)

        with self.assertRaisesRegex(ValueError, 'license'):
            bind()
        with patch.object(rt, 'CURRENT', rt.sha(b'example')):
            self.assertTrue(bind()['pairedCompilerArtifacts'])
            record['targets']['arm64']['programs']['desktop']['libraries']['compiler_builtins'] = rt.LIBRARIES['x64'][0]
            with self.assertRaisesRegex(ValueError, 'arm64'):
                bind()
