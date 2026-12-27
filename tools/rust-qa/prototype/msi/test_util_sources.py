"""Portable controls for the historical WiX action source review. No upstream files required."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import util_sources as u


class UtilSourceTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_select_whole_native_sources_including_unlisted_headers(self):
        self.assertTrue(u.selected(u.CA + 'utilca.h'))
        self.assertTrue(u.selected('src/ext/caDecor.h'))
        self.assertTrue(u.selected(u.PROJECTS['dutil'] + 'inc/sczutil.h'))
        self.assertTrue(u.selected(u.PROJECTS['wcautil'] + 'wcautil.nuspec'))
        for name in ['../attack.h', 'sub/test.cpp', 'libx.lib', 'test.dll', 'test.pdb', 'test.obj',
                     'test.cub', 'test.snk', 'test.nupkg', 'in\\test.h']:
            self.assertFalse(u.selected(u.CA + name))
        self.assertFalse(u.selected('src/wix/wixnative/x64/mergemod.dll'))

    def test_reject_binary_payloads_in_text_members(self):
        self.assertEqual(u.text(b'\xef\xbb\xbfsource'), 'source')
        for raw in [b'MZfake', b'PK\x03\x04', b'!<arch>', b'source\x00tail', b'\x90']:
            with self.assertRaises(ValueError):
                u.text(raw)

    def test_original_and_symbol_pins_checked_first(self):
        path = self.base / 'dummy'
        path.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            u.sources(path)
        with self.assertRaisesRegex(ValueError, 'Wrong release'):
            u.retained_symbols(path, {})

    def test_source_pdb_mapping_preserves_bytes_and_checks_both_header_packages(self):
        files = {u.CA + 'CloseApps.cpp': b'C\n'}
        records = {'d:/wix/wix/src/ext/util/ca/closeapps.cpp': u.sha(b'C\r\n')}
        for lib in ('wcautil', 'dutil'):
            files[u.PROJECTS[lib] + 'inc/x.h'] = b'X\r\n'
            records[f'c:/.nuget/packages/wixtoolset.{lib}/6.0.2/build/native/include/x.h'] = u.sha(b'X\r\n')
        self.assertEqual(set(u.pdb_files(records, files)), {n.lower() for n in files})
        self.assertEqual(files[u.CA + 'CloseApps.cpp'], b'C\n')
        files[u.CA + 'CloseApps.cpp'] = b'changed'
        with self.assertRaisesRegex(ValueError, 'missing PDB source'):
            u.pdb_files(records, files)

    def test_unrecognized_or_conflicting_pdb_source_is_fatal(self):
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            u.pdb_files({'c:/.nuget/packages/wixtoolset.dutil/5.0.0/inc/x.h': 'x'}, {})
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            u.pdb_files({'d:/wix/wix/src/a.h': 'a', 'c:/wix/wix/src/a.h': 'b'}, {})

    def test_both_symbol_sets_must_reach_the_recorded_count(self):
        nested = BytesIO()
        with ZipFile(nested, 'w') as archive:
            for arch in ('x64', 'ARM64'):
                archive.writestr(arch + '/utilca.pdb', arch.encode())
        path = self.base / 'dummy.zip'
        with ZipFile(path, 'w') as archive:
            archive.writestr('wix-pdbs.1.0.0.zip', nested.getvalue())
        files = {f'src/{i}.h': b'X' for i in range(130)}
        records = {'c:/wix/wix/' + name: u.sha(raw) for name, raw in files.items()}

        def mock_files(streams):
            return [], records if streams == [b'x64'] else arm, {}, {}

        arm = records.copy()
        with (patch.object(u.linked_inputs, 'ARTIFACTS', u.sha(path.read_bytes())),
              patch.object(u.linked_inputs, 'pdb_streams', side_effect=lambda raw: [raw]),
              patch.object(u.linked_inputs, 'modules_and_files', side_effect=mock_files)):
            self.assertEqual(set(u.retained_symbols(path, files)), {'x64', 'ARM64'})
            arm.popitem()
            with self.assertRaisesRegex(ValueError, 'file count'):
                u.retained_symbols(path, files)

    def test_project_checks_undeclared_headers_and_missing_units(self):
        prefix = u.PROJECTS['wcautil']
        notice = b'Copyright (c) .NET Foundation and contributors. Microsoft Reciprocal License'
        files = {prefix + str(n) + '.cpp': notice for n in range(8)}
        files[prefix + 'inc/x.h'] = notice
        entries = ''.join(f'<ClCompile Include="{i}.cpp"/>' for i in range(8))
        files[prefix + 'wcautil.vcxproj'] = (b'<!--' + notice + b'--><Project><ItemGroup>'
                                               + entries.encode() + b'</ItemGroup></Project>')
        self.assertEqual(u.project(files, 'wcautil')['additionalHeaders'], ['inc/x.h'])
        files[prefix + 'inc/x.h'] = b'missing notice'
        with self.assertRaisesRegex(ValueError, 'notice'):
            u.project(files, 'wcautil')
        files.pop(prefix + '0.cpp')
        with self.assertRaisesRegex(ValueError, 'compilation units'):
            u.project(files, 'wcautil')

    def test_immutable_output_and_companion_comparison(self):
        target = self.base / 'private.zip'
        members = {'LICENSE.TXT': b'a'}
        with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
            u.save(target, members)
        self.assertFalse(target.exists())
        ref = self.base / 'ref.zip'
        u.write(ref, members)
        with patch.object(u, 'ARCHIVE', u.sha(ref.read_bytes())):
            u.save(target, members)
            with self.assertRaises(FileExistsError):
                u.save(target, members)
            with self.assertRaisesRegex(ValueError, 'Unexpected Util'):
                u.verify(target, {'LICENSE.TXT': b'changed'})
