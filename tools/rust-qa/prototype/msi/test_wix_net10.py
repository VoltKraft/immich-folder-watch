"""Inert checks for the package-free WiX compiler trial."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wix_net10 as trial


class DirectCompiler(unittest.TestCase):
    def test_exact_registration_only(self):
        start = b'// Original notice\n'
        cache = b'    using WixToolset.Core.ExtensionCache;\n   .AddExtensionCacheManager()\n'
        end = b'    .AddConverter();\n'
        self.assertEqual(trial.without_cache(start + cache + end), start + end)
        for raw in (cache + cache, cache.replace(b'Manager()', b'Manager(true)'), b''):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, 'registration'):
                trial.without_cache(raw)

    def test_only_previously_measured_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            changed = root / 'changed'
            changed.write_bytes(b'fixture')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                trial.trial(changed, changed, root)
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                trial.prepare(changed, root)
            self.assertEqual(list(root.iterdir()), [changed])

    def test_bind_requires_local_windows(self):
        with patch.object(trial.platform, 'machine', return_value='other'), patch.object(trial.sys, 'platform', 'linux'):
            with self.assertRaisesRegex(ValueError, 'Windows x64'):
                trial.trial(None, None, Path.cwd(), bind_fixtures=True)

    def test_no_unexpected_support_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'wix.dll').write_bytes(b'managed')
            expected = trial.combined.inventory(folder)
            trial.check_layout(folder, expected)
            extra = folder / 'NuGet.Common.dll'
            extra.write_bytes(b'unexpected')
            with self.assertRaisesRegex(ValueError, 'layout'):
                trial.check_layout(folder, expected)
            extra.unlink()
            (folder / 'wix.dll').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'layout'):
                trial.check_layout(folder, expected)

    def test_transient_library_id_and_source_path(self):
        template = Path('source.wxs')
        symbol = dict(type='File', ln=dict(file=str(template), line=4), fields=[dict(data='guard')])
        raw = dict(id='a' * 22, sections=[dict(symbols=[symbol])])
        canonical = dict(sections=[dict(symbols=[dict(symbol, ln=dict(line=4))])])
        with patch.dict(trial.IR, {'x64': trial.binding.canonical(canonical)}):
            for key in ('a', 'b'):
                copy = deepcopy(raw)
                copy['id'] = key * 22
                self.assertEqual(trial.verify_ir(copy, template, 'x64')['files'], 1)
            with self.assertRaisesRegex(ValueError, 'source'):
                trial.verify_ir(deepcopy(raw), Path('different.wxs'), 'x64')
            with self.assertRaisesRegex(ValueError, 'identifier'):
                trial.verify_ir(dict(raw, id=''), template, 'x64')
            symbol['fields'][0]['data'] = 'changed'
            with self.assertRaisesRegex(ValueError, 'symbols'):
                trial.verify_ir(deepcopy(raw), template, 'x64')

    def test_refuse_changed_linux_path_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            compiler = root / 'wix/WixToolset.Core/Compiler.cs'
            compiler.parent.mkdir(parents=True)
            compiler.write_bytes(b'Path.GetFileName(source);' * 2)
            with self.assertRaisesRegex(ValueError, 'Linux path'):
                trial.linux_paths(root)

    def test_preserve_credit_and_reuse_only_verified_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            core = root / 'wix/WixToolset.Core'
            validator = core / 'ExtensibilityServices/BundleValidator.cs'
            validator.parent.mkdir(parents=True)
            compiler = core / 'Compiler.cs'
            original = b'Path.GetFileName(source);'
            compiler.write_bytes(original)
            credit = b'// synthetic credit\n'
            diagnostic = b'    first\n    second\n'
            data = credit + b'const string root = @"C:\\";\n' + b'\n' * 167 + diagnostic
            validator.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'BundleValidator'):
                trial.linux_paths(root)
            self.assertEqual(compiler.read_bytes(), original)
            self.assertEqual(validator.read_bytes(), data)
            with patch.object(trial, 'VALIDATOR', trial.sha(data)):
                trial.linux_paths(root)
            result = validator.read_bytes()
            self.assertTrue(result.startswith(credit))
            self.assertTrue(result.endswith(diagnostic))
            self.assertIn(b'        first\n        second\n', result)
            self.assertNotIn(b'@diagnostic@', result)

    def test_full_upstream_terms(self):
        import wix_license
        terms = Path(__file__).with_name('WiX-6.0.2-LICENSE.txt')
        self.assertEqual(trial.sha(terms.read_bytes()), wix_license.MS_RL)
