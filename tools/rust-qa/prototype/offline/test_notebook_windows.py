"""Reproduce the Windows notice layout from synthetic records without downloading any crate."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import candidate_project
import notebook_inputs as inputs
import notebook_windows as windows


class WindowsTexts(unittest.TestCase):
    def test_portable_member_order_and_hashes(self):
        files = {'repository/LICENSE': b'license', 'crates/a/notice': b'terms'}
        mapping = {'local': ['repository/LICENSE'], 'a': ['crates/a/notice']}
        credits = {'repository/extra': b'source'}
        data = windows.encode(mapping, files, credits)
        self.assertEqual(data, windows.encode(dict(reversed(mapping.items())), dict(reversed(files.items())), credits))
        with ZipFile(BytesIO(data)) as archive:
            self.assertEqual(archive.namelist(), sorted([*files, *credits, 'manifest.json']))
            record = json.loads(archive.read('manifest.json'))
            self.assertEqual(record['packages'], mapping | {windows.ROOT: ['repository/LICENSE']})
            self.assertEqual(record['supplements'], list(credits))
            for name, content in (files | credits).items():
                self.assertEqual(archive.read(name), content)
                self.assertEqual(record['notices'][name], sha256(content).hexdigest())
                self.assertEqual(archive.getinfo(name).create_system, 3)
        for incomplete, extra in [({}, credits), (mapping, files)]:
            with self.assertRaises(ValueError):
                windows.encode(incomplete, files, extra)

    def test_msvc_library_is_checked_but_only_its_notices_are_packaged(self):
        cache = Path(self.enterContext(tempfile.TemporaryDirectory()))
        name = inputs.WINDOWS_X64.crate
        prefix = name + '-0.52.6'
        path = cache / (prefix + '.crate')
        library = 'lib/' + inputs.LIBRARY
        terms = {key: key.encode() for key in inputs.LICENSES}
        for change in (None, library, *terms):
            with tarfile.open(path, 'w:gz') as archive:
                for key, value in (terms | {library: b'import'}).items():
                    content = value if key != change else b'changed'
                    member = tarfile.TarInfo(prefix + '/' + key)
                    member.size = len(content)
                    archive.addfile(member, BytesIO(content))
            item = dict(name=name, version='0.52.6', checksum=sha256(path.read_bytes()).hexdigest())
            pins = {k: sha256(v).hexdigest() for k, v in terms.items()}
            with self.subTest(change=change), patch.object(inputs, 'LICENSES', pins), patch.object(
                    inputs, 'WINDOWS_X64', crate=name, library_sha256=sha256(b'import').hexdigest()):
                if change:
                    with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                        inputs._package(item, [cache], {}, None)
                else:
                    expected = {'crates/' + prefix + '/' + key: value for key, value in terms.items()}
                    self.assertEqual(inputs._package(item, [cache], {}, None), expected)

    def test_recipient_checks_original_bytes_before_preparing_gui(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        archive = work / 'example.crate'
        archive.write_bytes(b'changed source')
        records = {(candidate_project.inputs.REGISTRY / archive.name).as_posix(): ['source', '0' * 64]}
        with patch.object(candidate_project, 'inspect', return_value=records), patch.multiple(
                inputs.source_profile, CACHE=work / 'cache', BUILD_INPUTS=work / 'gui'):
            with self.assertRaisesRegex(ValueError, 'Different input'):
                windows.from_downloads(work, work, work / 'output')
            with self.assertRaisesRegex(ValueError, 'fresh checkout'):
                windows.from_downloads(work, work, work / 'output')
        self.assertFalse((work / 'output').exists())

    def test_rebuild_refuses_unreviewed_registry_before_running_cargo(self):
        profile = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (profile / 'registry-sources.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'Different GUI registry'):
            windows.rebuild(profile, profile / 'out')
        self.assertFalse((profile / 'out').exists())

    def test_no_other_target_or_incomplete_coverage(self):
        with self.assertRaisesRegex(ValueError, 'MSVC'):
            inputs.collect({'windows_x86_64_gnullvm v0.52.6'}, [])
