"""Small inert fixtures for independent inspection of the mixed x64 source download."""
from io import BytesIO
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import candidate_windows_kit as kit
from candidate_windows_kit import digest, encoded


def tar(entries):
    data = BytesIO()
    with tarfile.open(fileobj=data, mode='w:') as archive:
        for name, raw in entries:
            entry = tarfile.TarInfo(name)
            if raw is None:
                entry.type = tarfile.SYMTYPE
                entry.linkname = 'outside'
                archive.addfile(entry)
            else:
                entry.size = len(raw)
                archive.addfile(entry, BytesIO(raw))
    return data.getvalue()


class WindowsKit(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.revision = '4' * 40
        self.records = {}
        self.parts = {'project.pack': b'pack', 'inputs/archive': b'input', 'README.md': b'guide',
                      'replay.py': b'code', **{name: name.encode() for name in kit.VENDORS}}
        self.enterContext(patch.object(kit, 'git', side_effect=lambda *args: self.parts_original[args[-1].split('/')[-1]]))
        self.enterContext(patch.object(kit, 'VENDORS', {k: digest(self.parts[k]) for k in kit.VENDORS}))
        self.enterContext(patch.object(kit, 'input_record', side_effect=lambda rev, files: dict(files=files)))
        self.compiler = {}
        entries = {'third-party-notices.zip': digest(b'texts')}
        self.parts['reference/third-party-notices.zip'] = b'texts'
        for role, name in kit.PROGRAMS.items():
            raw = encoded(dict(revision=self.revision, target=kit.STARTER if role == 'starter' else kit.TARGET,
                               registryReceiptSha256=kit.kit_fixtures.RECEIPT))
            self.parts['reference/' + role + '.json'] = raw
            path = {'starter': 'worker/launcher-compiler.json', 'desktop': 'desktop/compiler.json',
                    'worker': 'worker/build.json'}[role]
            self.compiler['prototype-' + path] = raw
            entries[name + '-compiler.json'] = digest(raw)
            entries[name + '.exe'] = digest(name.encode())
        worker = encoded(dict(target=kit.input_set.TARGET,
                              filteredSourceManifestSha256=kit.VENDORS['reference/worker-vendor.json']))
        self.compiler['prototype-worker/sources.json'] = worker
        self.parts['reference/worker-sources.json'] = worker
        self.archives = dict(package='p', desktop='d', worker='w')
        self.receipt = dict(revision=self.revision, entries=entries, packageSha256='p', repeatSha256='p',
                            comparison='two portable assemblies from one compiler pair',
                            compilerInputs=dict(desktop=dict(digest='sha256:d'), worker=dict(digest='sha256:w')),
                            inventory=dict(sha256='spdx', boundPrograms={k: v for k, v in entries.items()
                                                                         if k.endswith('.exe')}))
        self.parts['reference/portable-package.json'] = encoded(self.receipt)
        self.parts_original = self.parts.copy()
        self.report = dict(revision=self.revision, sources={kit.KIT: {'sha256': {'project.pack': digest(b'pack')}}},
                           dependencies={kit.KIT: dict(pathsSha256=digest(encoded({'inputs/archive': digest(b'input')})))},
                           windowsBinaries={'x64': dict(files=entries | {'SHA256SUMS': 's'}, portableSpdxSha256='spdx')},
                           installers={'x64': dict(portableSha256='p')})

    def write(self, name, files):
        path = self.home / name
        with ZipFile(path, 'w') as archive:
            for key, raw in files.items():
                archive.writestr(key, raw)
        self.records[name] = dict(archive=name, sha256=digest(path.read_bytes()))

    def check(self, **overrides):
        manifest = dict(revision=self.revision, target=kit.TARGET, starterTarget=kit.STARTER,
                        compilerArchives=self.archives, inputs=dict(files={'archive': dict(bytes=5, sha256=digest(b'input'))}),
                        files={key: digest(value) for key, value in self.parts.items()})
        raw = tar([*self.parts.items(), ('kit.json', encoded(manifest | overrides))])
        self.report['windowsKit'] = {'desktop.zip': 'd', 'worker.zip': 'w', kit.KIT + '.tar': digest(raw)}
        self.write(kit.KIT, {kit.KIT + '.tar': raw})
        self.write('windows-compiler-x64', self.compiler)
        self.write('windows-payload-x64', {'windows-package.json': encoded(self.receipt)})
        return kit.check(self.home, self.records, self.report)

    def test_kit_cannot_supply_its_own_missing_installer_check(self):
        del self.report['installers']
        with self.assertRaisesRegex(ValueError, 'Verify both Windows installer downloads'):
            self.check()

    def test_self_consistent_repacking_cannot_substitute_any_input_or_reference(self):
        self.assertEqual(self.check()['files'], len(self.parts) + 1)
        for name in self.parts:
            with self.subTest(name=name), patch.dict(self.parts, {name: b'changed'}), self.assertRaises(ValueError):
                self.check()
        for name in ('../outside', 'extra', 'inputs/other'):
            with self.subTest(name=name), patch.dict(self.parts, {name: b'extra'}), self.assertRaises(ValueError):
                self.check()
        del self.parts['worker-vendor.tar']
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_recipe_and_jointly_changed_receipts(self):
        for key in ('target', 'starterTarget', 'inputs', 'revision', 'compilerArchives'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(**{key: 'wrong'})
        self.receipt['inventory']['sha256'] = 'another SPDX'
        self.parts['reference/portable-package.json'] = encoded(self.receipt)
        with self.assertRaisesRegex(ValueError, 'portable receipt'):
            self.check()

    def test_wrong_worker_tree_even_when_the_kit_matches_the_compiler(self):
        raw = encoded(dict(target=kit.input_set.TARGET, filteredSourceManifestSha256='other'))
        self.parts['reference/worker-sources.json'] = self.compiler['prototype-worker/sources.json'] = raw
        with self.assertRaisesRegex(ValueError, 'worker source tree'):
            self.check()

    def test_reject_links_duplicates_and_trailing_archives_even_with_new_digest(self):
        good = ('file', b'bytes')
        for raw in (tar([good, good]), tar([('link', None)]), tar([good]) * 2):
            with self.assertRaises(ValueError):
                kit.read_tar(BytesIO(raw), digest(raw))
