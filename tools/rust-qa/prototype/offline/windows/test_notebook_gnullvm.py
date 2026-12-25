"""Synthetic controls for the offline LLVM-MinGW Job Notebook observer."""
import hashlib
import io
import json
import unittest
from zipfile import ZipFile

import notebook_gnullvm as book


class NotebookGnullvmTests(unittest.TestCase):
    def test_only_the_windows_import_crate_changes(self):
        old = dict(target='x86_64-pc-windows-msvc', firstParty={'source': 'fixed'},
                   reviewedExternalFeatures={'windows_x86_64_msvc@0.52.6': [], 'test': []})
        new = dict(old, target=book.TARGET,
                   reviewedExternalFeatures={'windows_x86_64_gnullvm@0.52.6': [], 'test': []})
        book.check_graph(old, new)
        for changed in (old, dict(new, firstParty={}), dict(new, reviewedExternalFeatures={
                'windows_x86_64_gnullvm@0.52.6': [], 'test': ['extra']})):
            with self.assertRaisesRegex(ValueError, 'graph'):
                book.check_graph(old, changed)

    def test_replay_preserves_only_the_requested_notebook_output(self):
        args = ['-machine:x64', '-out:job_notebook.exe', '-lldmap:/work/source.map', 'input.o']
        checked, binary = book.arguments(args, {'input.o'})
        self.assertIn('-out:job_notebook.exe', checked)
        self.assertEqual(binary, 'job_notebook.exe')
        for change in (args[1:], args + [args[1]], args + ['-out:immich_folder_watch.exe'],
                       args + ['-out:elsewhere.exe'], args[:-1]):
            with self.assertRaises(ValueError):
                book.arguments(change, {'input.o'})

    def test_retained_native_objects_need_the_known_origin_and_bytes(self):
        row = dict(library='libmingw32.a', object='one.o', objectSha256='fixed', mappedBytes=25)
        self.assertEqual(book.check_objects([row], [row]), {'libmingw32.a': 1})
        for change in (dict(row, objectSha256='changed'), dict(row, library='other.a'),
                       dict(row, mappedBytes=0), dict(row, object='other.o')):
            with self.assertRaisesRegex(ValueError, 'object'):
                book.check_objects([change], [row])

    def test_import_counts_do_not_confuse_ucrt_with_vc(self):
        image = {'VCRUNTIME140.dll': ['a'], 'api-ms-win-crt-locale-l1-1-0.dll': ['b', 'c'],
                 'kernel32.dll': ['d']}
        self.assertEqual(book.imports(image), dict(total=4, vc=1, ucrt=2))

    def test_changed_license_or_unreviewed_feature_stops_comparison(self):
        package = 'test v1.0.0'
        unit = dict(package=package, compiledFor=[book.TARGET], kinds=['lib'], targetName='test', features=[])
        units = dict(target=book.TARGET, rootPackage='job-notebook v0.0.0', binary=book.BINARY, units=[unit])
        manifest = dict(packages={package: dict(notices=['LICENSE'])},
                        notices={'LICENSE': hashlib.sha256(b'fixed').hexdigest()})
        with ZipFile(io.BytesIO(), 'w') as archive:
            archive.writestr('manifest.json', json.dumps(manifest))
            archive.writestr('LICENSE', b'changed')
            with self.assertRaisesRegex(ValueError, 'Changed notice'):
                book.check_units(units, [unit], archive)
            with self.assertRaisesRegex(ValueError, 'consumer unit'):
                book.check_units(dict(units, units=[dict(unit, features=['extra'])]), [unit], archive)
