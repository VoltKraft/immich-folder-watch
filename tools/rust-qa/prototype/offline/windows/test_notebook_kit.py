"""Portable controls for the Notebook's separate compiler, notice, image and VM evidence."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import notebook_guest as guest
import notebook_kit as kit


class NotebookKitTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_registry_checks_inventory_and_actual_files(self):
        source = self.root / 'file'
        source.write_bytes(b'code')
        hashes = {'file': kit.sha(b'code')}
        raw = (json.dumps(hashes, separators=(',', ':')) + '\n').encode()
        record = dict(originalSha256='original', compilerTreeSha256=kit.sha(raw), files=1)
        checksum = self.root / '.cargo-checksum.json'
        checksum.write_bytes(kit.encode(dict(files=hashes, package='original')))
        self.assertEqual(kit.tree(self.root, record), record['compilerTreeSha256'])
        source.write_bytes(b'other')
        checksum.write_bytes(kit.encode(dict(files={'file': kit.sha(b'other')}, package='original')))
        with self.assertRaisesRegex(ValueError, 'registry source'):
            kit.tree(self.root, record)

    def test_manifest_selection_must_match_the_compiler(self):
        folder = self.root / kit.CONSUMER
        folder.mkdir(parents=True)
        cargo = folder / 'Cargo.toml'
        cargo.write_bytes(b'project')
        lock = folder / 'Cargo.lock'
        lock.write_bytes(b'[[package]]\nname = "job-notebook"\nversion = "0.0.0"\n')
        graph = dict(firstParty={'job-notebook': {kit.CONSUMER + '/Cargo.toml': kit.sha(b'project')}})
        units = dict(units=[dict(package=kit.ROOT)])
        stream = json.dumps(dict(reason='compiler-artifact',
                                 manifest_path=str(kit.PROJECT / kit.CONSUMER / 'Cargo.toml'))).encode()
        with patch.object(kit, 'LOCK', kit.sha(lock.read_bytes())):
            selected = kit.selected_sources(self.root, graph, units, {}, '', stream)
            self.assertEqual(selected[kit.ROOT]['notices'], ['repository/LICENSE'])
            with self.assertRaisesRegex(ValueError, 'manifest set'):
                kit.selected_sources(self.root, graph, units, {}, '', stream.replace(b'Cargo.toml', b'other'))
            cargo.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'project file'):
                kit.selected_sources(self.root, graph, units, {}, '', stream)

    def test_patched_text_files_bind_the_names(self):
        source = self.root / 'file'
        source.write_bytes(b'code')
        record = dict(files=1, sha256=kit.sha(b'file\0' + bytes.fromhex(kit.sha(b'code'))))
        self.assertEqual(kit.tree(self.root, record), record['sha256'])
        source.rename(self.root / 'other')
        with self.assertRaisesRegex(ValueError, 'text source'):
            kit.tree(self.root, record)

    def notices(self, native=True, font=b'typeface'):
        rows = {name: kit.sha(b'credit') for name in kit.CREDITS.values()}
        runtime = dict(notices=[kit.CREDITS['LICENSE'] if native else 'absent'])
        face = dict(assetSha256=kit.sha(b'typeface'), notice=kit.CREDITS['OFL-1.1.txt'], license='OFL-1.1')
        data = dict(notices=rows, nativeComponents={'runtime': runtime}, fonts={kit.FONT: face})
        with ZipFile(io.BytesIO(), 'w') as archive:
            for path in rows:
                archive.writestr(path, b'credit')
            archive.writestr('manifest.json', kit.encode(data))
            archive.writestr('NOTICE.txt', 'test')
            archive.writestr('portable.spdx.json', '{}')
            return kit.notices(archive, b'PE' + font, b'typeface')

    def test_font_must_reach_executable(self):
        self.notices()
        with self.assertRaisesRegex(ValueError, 'embedded font'):
            self.notices(font=b'other')

    def test_unavailable_native_terms(self):
        with self.assertRaisesRegex(ValueError, 'native terms'):
            self.notices(native=False)

    def test_zip_repeatability_and_pin(self):
        files = {guest.BINARY: b'PE', 'NOTICE.txt': b'credit'}
        receipt = dict(target=kit.book.TARGET, distributionApproved=False,
                       files={name: kit.sha(data) for name, data in files.items()})
        files['compiler.json'] = kit.encode(receipt)
        a, b = self.root / 'a.zip', self.root / 'b.zip'
        output = kit.write(files, a)
        self.assertEqual(kit.write(dict(reversed(list(files.items()))), b), output)
        with patch.multiple(guest, IMAGE=kit.sha(b'PE'), ARCHIVE=output['archiveSha256'],
                            COMPILER=output['compilerSha256']):
            self.assertEqual(guest.verify_zip(a), {name: kit.sha(data) for name, data in files.items()})
            a.write_bytes(a.read_bytes() + b'modified')
            with self.assertRaisesRegex(ValueError, 'test ZIP'):
                guest.verify_zip(a)
        with self.assertRaises(FileExistsError):
            kit.write(files, b)


class NotebookGuestTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.exe = r'C:\VM\job-notebook.exe'
        self.ucrt = r'C:\Windows\System32\ucrtbase.dll'
        self.events = ['Settings saved: long batches', guest.START, 'Window hidden', guest.FINISH, 'Window opened']
        self.restored = [guest.START, guest.FINISH]

    def compare(self, *, extra=(), ucrt=None):
        def activity(events):
            messages = ['Application started', *events, 'Application stopped']
            return ''.join(f'123.000 UTC [Information] Job Notebook: {m}\r\n' for m in messages).encode()
        first = activity(self.events)
        second = first + activity(self.restored)
        runs = [dict(pid=pid, exit=0, settings=kit.sha(guest.SAVED), activity=kit.sha(log), exe=self.exe,
                     modules=[self.exe, ucrt or self.ucrt, *extra]) for pid, log in enumerate([first, second], 1)]
        evidence = dict(archive=guest.ARCHIVE, files={}, standardUser=True, architecture='AMD64',
                        runs=runs, windows=r'C:\Windows')
        for path, data in [('runs.json', kit.encode(evidence)), ('first.log', first),
                           ('activity.log', second), ('settings.txt', guest.SAVED)]:
            (self.folder / path).write_bytes(data)
        return guest.verify_return(self.folder, {})

    def test_loaded_vc_library_requires_review(self):
        module = r'C:\Windows\System32\VCRUNTIME140.dll'
        self.assertEqual(self.compare(extra=[module])['observedVCModules'], [[module], [module]])

    def test_wrong_ucrt_directory(self):
        with self.assertRaisesRegex(ValueError, 'UCRT'):
            self.compare(ucrt=r'C:\VM\ucrtbase.dll')

    def test_completed_before_reopening(self):
        self.assertEqual(self.compare()['jobResults'], [22140, 22140])
        self.events.insert(3, 'Window opened')
        with self.assertRaisesRegex(ValueError, 'activity'):
            self.compare()

    def test_restore_cannot_be_simulated_by_saving_again(self):
        self.restored.insert(0, 'Settings saved: long batches')
        with self.assertRaisesRegex(ValueError, 'restored'):
            self.compare()
