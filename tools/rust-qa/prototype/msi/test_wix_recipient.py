"""Portable controls for the direct binder source subset and assembly checks."""
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

import wix_recipient as cli


class RecipientTests(unittest.TestCase):
    def test_selects_only_direct_project_inputs(self):
        for name in ('LICENSE.TXT', 'OSMFEULA.txt', 'notices/SimpleJson.txt',
                     'src/wix/WixToolset.Core.Burn/Bind.cs', 'src/dtf/WixToolset.Dtf.Resources/Data.cs',
                     'src/libs/dutil/WixToolset.DUtil/inc/header.h', 'src/wix/wixnative/native.cpp',
                     'src/wix/wixnative/wixnative.vcxproj', 'adapted/' + cli.source.GENERATOR,
                     cli.source.CONFIG, 'adapted/' + cli.source.CONFIG):
            self.assertTrue(cli.include(name), name)
        for name in (cli.source.ICON, cli.source.ERRORS + '.resources', cli.source.ERRORS + '.txt',
                     'src/dtf/WixToolset.Dtf.WindowsInstaller/Installer.cs', 'src/wix/WixToolset.BuildTasks/A.cs',
                     'src/wix/wixnative/mergemod.dll', 'src/wix/wixnative/A.cs',
                     'src/burn/stub/main.cpp', 'src/wix/wixExtra/test.cs'):
            self.assertFalse(cli.include(name), name)

    def test_requires_exact_projection_before_read_or_compilation(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            changed = folder / 'changed.zip'
            changed.write_bytes(b'other selection')
            with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
                cli.trial(changed, folder, folder)

    def test_restore_copyright_and_reject_another_version(self):
        notice = b'<!-- Copyright ACME. Microsoft Reciprocal License. -->\n'
        source = notice + b'<configuration><runtime/></configuration>'
        metadata = {'lib': {'token': 'a' * 16}}
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'wix.exe.config'
            path.write_bytes(source)
            changes = {'lib': '1.0.0.0'}
            cli.sdk.apply_bindings(path, metadata, changes)
            generated = path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            expected = notice + generated[generated.index(b'<configuration>'):]
            path.write_bytes(source)
            cli.redirect_config(path, expected, metadata, changes)
            self.assertEqual(path.read_bytes(), expected)
            self.assertEqual(ET.fromstring(expected).find('.//{*}bindingRedirect').get('newVersion'), '1.0.0.0')
            path.write_bytes(source)
            with self.assertRaisesRegex(ValueError, 'notices or redirects'):
                cli.redirect_config(path, expected, metadata, {'lib': '2.0.0.0'})

    def test_changed_assembly_identity_and_absent_dependency_fail(self):
        metadata = {'entry': {'refs': {'System': '4.0.0.0'}, 'version': '1.0.0.0'}}
        expected = dict(count=1, newerLocalVersions={},
                        metadataSha256=cli.sha(json.dumps(metadata, sort_keys=True).encode()))
        self.assertEqual(cli.confirm_bindings(metadata, {'System'}, expected), {})
        with self.assertRaisesRegex(ValueError, 'Missing System'):
            cli.confirm_bindings(metadata, set(), expected)
        metadata['entry']['version'] = '2.0.0.0'
        with self.assertRaisesRegex(ValueError, 'identities'):
            cli.confirm_bindings(metadata, {'System'}, expected)

    def test_windows_sources_allow_only_config_repair_and_declared_missing_helper(self):
        old = {'wix.exe': 'same', 'wix.exe.config': 'old', 'wixnative.exe': 'same'}
        repaired = dict(old, **{'wix.exe.config': cli.CONFIG})
        self.assertEqual(cli.compare(repaired, old, True, True), ['wix.exe.config'])
        del repaired['wixnative.exe']
        self.assertEqual(cli.compare(repaired, old, True, False), ['wix.exe.config'])
        with self.assertRaisesRegex(ValueError, 'layout'):
            cli.compare(repaired, old, True, True)
        with self.assertRaisesRegex(ValueError, 'Linux reconstruction'):
            cli.compare(repaired, old, False, False)
        for name in ('wix.exe', 'wix.exe.config'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Changed Windows'):
                cli.compare({**repaired, name: 'changed'}, old, True, False)
