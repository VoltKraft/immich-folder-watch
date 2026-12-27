"""Synthetic source packages for SQLite and Jim Tcl."""
import io
import tarfile
import unittest
from unittest.mock import patch
import zipfile

import sqlite_helpers as helpers


def jim_tar(members):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz') as archive:
        for path, content in members.items():
            entry = tarfile.TarInfo(helpers.JIM_ROOT + path)
            entry.size = len(content)
            archive.addfile(entry, io.BytesIO(content))
    return data.getvalue()


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.shared = {'autosetup/' + item: item.encode() for item in helpers.COMMON}
        self.members = {**self.shared, **{item: item.encode() for item in helpers.INPUTS},
                        'LICENSE': b'Jim grant', 'tcl.license.terms': b'Tcl grant',
                        'unexpected': b'not selected'}
        content = io.BytesIO()
        with zipfile.ZipFile(content, 'w') as archive:
            for name, raw in self.shared.items():
                helpers.write_file(archive, helpers.sqlite.ROOT + name, raw)
        self.source = content.getvalue()
        self.jim = jim_tar(self.members)
        tls = io.BytesIO()
        with zipfile.ZipFile(tls, 'w') as archive:
            helpers.write_file(archive, 'tcltls/license.terms', b'TclTLS grant')
            helpers.write_file(archive, 'tcltls/pkgIndex.tcl.in', b'comparison only')
        self.tcltls = tls.getvalue()
        self.credits = b'Fossil and Go\n' * 99
        self.notices = b'outside\n' * 106 + self.credits + b'outside\n'
        sha = helpers.sqlite.sha
        self.enterContext(patch.object(helpers.sqlite, 'UPSTREAM', sha(self.source)))
        self.enterContext(patch.multiple(helpers, JIM=sha(self.jim), GPL=sha(b'GPL'),
                                         TCLTLS=sha(self.tcltls), TLS_TERMS=sha(b'TclTLS grant'),
                                         CREDITS=sha(self.credits), GENERATED=sha(b'generated')))

    def kit(self):
        return helpers.prepare(self.source, self.jim, b'GPL', self.notices, self.tcltls)

    def test_selects_original_sources_and_licenses_without_generated_file(self):
        with zipfile.ZipFile(io.BytesIO(self.kit())) as kit:
            self.assertNotIn(helpers.BOOTSTRAP, kit.namelist())
            self.assertNotIn(helpers.JIM_ROOT + 'unexpected', kit.namelist())
            self.assertEqual(b'GPL', kit.read('COPYING'))
            self.assertEqual(b'TclTLS grant', kit.read('TclTLS-license.terms'))
            self.assertNotIn('tcltls/pkgIndex.tcl.in', kit.namelist())
            self.assertEqual(self.credits, kit.read('SQLite-notices.md'))
            self.assertEqual(b'Jim grant', kit.read(helpers.JIM_ROOT + 'LICENSE'))
            self.assertEqual(b'Tcl grant', kit.read(helpers.JIM_ROOT + 'tcl.license.terms'))
            for name in helpers.INPUTS:
                self.assertEqual(name.encode(), kit.read(helpers.JIM_ROOT + name))

    def test_changed_shared_gnu_script_fails_even_with_a_new_tar_pin(self):
        self.members['autosetup/autosetup-config.sub'] = b'changed'
        self.jim = jim_tar(self.members)
        with patch.object(helpers, 'JIM', helpers.sqlite.sha(self.jim)):
            with self.assertRaisesRegex(ValueError, 'Autosetup mismatch'):
                self.kit()

    def test_missing_credits_or_gpl_fails(self):
        for text, notices in [(b'GPL', b''), (b'', self.notices)]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                helpers.prepare(self.source, self.jim, text, notices, self.tcltls)

    def test_tcltls_grant_is_checked_separately_from_the_jim_tcl_grant(self):
        with patch.object(helpers, 'TLS_TERMS', helpers.sqlite.sha(b'Tcl grant')):
            with self.assertRaisesRegex(ValueError, 'TclTLS notice'):
                self.kit()

    def test_local_reconstruction_passes_only_the_original_inputs_to_jim(self):
        with zipfile.ZipFile(io.BytesIO(self.kit())) as archive:
            with patch.object(helpers, 'bootstrap', return_value=b'generated') as run:
                restored = helpers.restore(archive)
        with zipfile.ZipFile(io.BytesIO(run.call_args.args[0])) as inputs:
            self.assertEqual(helpers.INPUTS, inputs.namelist())
        with zipfile.ZipFile(io.BytesIO(restored)) as tree:
            self.assertEqual(b'generated', tree.read(helpers.BOOTSTRAP))
            self.assertEqual({helpers.sqlite.ROOT + name for name in self.shared}, set(tree.namelist()))

    def test_wrong_bootstrap_fails(self):
        with zipfile.ZipFile(io.BytesIO(self.kit())) as archive:
            with patch.object(helpers, 'bootstrap', return_value=b'changed'):
                with self.assertRaisesRegex(ValueError, 'Jim bootstrap'):
                    helpers.restore(archive)

    def test_unrecognized_kit_cannot_start_a_generator(self):
        with patch.object(helpers.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'helper kit'):
                helpers.replay(self.kit(), b'crate')
            run.assert_not_called()

    def split_fixture(self):
        full = self.kit()
        name = 'autosetup/autosetup-config.sub'
        self.enterContext(patch.multiple(helpers, KIT=helpers.sqlite.sha(full),
                                         TEAISH=helpers.sqlite.sha(b'Teaish grant'), SEPARATE=[name]))
        return full, name

    def test_split_sources_are_disjoint_and_teaish_is_preserved(self):
        full, name = self.split_fixture()
        data, files = helpers.split_kit(full, b'Teaish grant')
        self.assertEqual({name: self.shared[name]}, files)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertNotIn(helpers.sqlite.ROOT + name, archive.namelist())
            self.assertEqual(b'Teaish grant', archive.read('Teaish-LICENSE'))
            line = archive.read('helper-sources.tsv').decode().strip().split('\t')
            self.assertEqual([name, helpers.sqlite.sha(self.shared[name])], line[:2])
            self.assertTrue(line[2].startswith('https://sqlite.org/src/raw/'))
            with patch.object(helpers, 'bootstrap', return_value=b'generated'):
                restored = helpers.restore(archive, files)
        with zipfile.ZipFile(io.BytesIO(restored)) as tree:
            self.assertEqual(self.shared[name], tree.read(helpers.sqlite.ROOT + name))

    def test_missing_extra_or_changed_separate_file_stops_before_generation(self):
        full, name = self.split_fixture()
        data, files = helpers.split_kit(full, b'Teaish grant')
        with zipfile.ZipFile(io.BytesIO(data)) as archive, patch.object(helpers, 'bootstrap') as build:
            for alternative in ({}, {name: b'wrong'}, {**files, 'extra': b'unreviewed'}):
                with self.subTest(files=alternative), self.assertRaisesRegex(ValueError, 'separate'):
                    helpers.restore(archive, alternative)
            build.assert_not_called()

    def test_split_requires_the_original_notice_and_complete_kit(self):
        full, _ = self.split_fixture()
        with self.assertRaisesRegex(ValueError, 'Teaish notice'):
            helpers.split_kit(full, b'other notice')
        with self.assertRaisesRegex(ValueError, 'helper kit'):
            helpers.split_kit(full + b'edit', b'Teaish grant')

    def test_jim_build_is_network_isolated(self):
        with patch.object(helpers.subprocess, 'run') as run:
            helpers.bootstrap(b'input')
        command = run.call_args.args[0]
        self.assertIn('--unshare-all', command)
        self.assertNotIn('--share-net', command)
        self.assertIn('--clearenv', command)
        self.assertNotIn('--bind', command)
        self.assertIn('--ro-bind-data', command)
        self.assertEqual(b'input', run.call_args.kwargs['input'])
        self.assertTrue(run.call_args.kwargs['check'])


if __name__ == '__main__':
    unittest.main()
