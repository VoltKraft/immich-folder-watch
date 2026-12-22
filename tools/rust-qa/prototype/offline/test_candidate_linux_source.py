"""Use synthetic program bytes to check both Linux source handoffs."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_linux_source as source


class LinuxSources(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.revision = '1' * 40
        self.records = {}
        self.outputs = {}
        for label, platform, artifact in [('x86_64', 'x64', 111), ('aarch64-experimental', 'arm64', 222)]:
            row = dict(id=artifact, run=789, sha256=sha256(label.encode()).hexdigest())
            self.records['rust-linux-inputs-' + label] = row
            root, data = self.products(label, platform)
            self.stage(label, root, row)
            for name in ('portable', 'flatpak'):
                key = 'rust-' + name + '-' + label
                self.outputs[key] = {p.name: p.read_bytes() for p in (root / name).iterdir()}
                self.write(key, self.outputs[key])
            for name, raw in data.items():
                self.assertEqual((root / name).read_bytes(), raw)

    def products(self, label, platform):
        root = self.root / label
        portable, bundle = b'portable-' + platform.encode(), b'flatpak-' + platform.encode()
        build = dict(revision=self.revision, portableSha256=sha256(portable).hexdigest(),
                     bundleSha256=sha256(bundle).hexdigest(), experimental=platform == 'arm64',
                     ref='app/io.github.voltkraft.immich-folder-watch/' + label.split('-')[0] + '/master')
        data = {f'portable/immich-folder-watch-linux-{platform}.tar.gz': portable,
                'flatpak/immich-folder-watch.flatpak': bundle, 'flatpak/build.json': json.dumps(build).encode()}
        for name, raw in data.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        return root, data

    def stage(self, label, root, row):
        prefix = 'sha256:' if label == 'x86_64' else ''
        with patch.dict(os.environ, GITHUB_SHA=self.revision, GITHUB_RUN_ID=str(row['run']),
                        SOURCE_ID=str(row['id']), SOURCE_DIGEST=prefix + row['sha256']):
            source.stage(label, root)

    def write(self, key, files):
        path = self.root / (key + '-' + self.revision + '.zip')
        with ZipFile(path, 'w') as archive:
            for name, raw in files.items():
                archive.writestr(name, raw)
        self.records[key] = dict(run=789, archive=path.name, sha256=sha256(path.read_bytes()).hexdigest())

    def verify(self):
        return source.check(self.root, self.records, self.revision)

    def test_exact_source_per_architecture_and_both_packages(self):
        checked = self.verify()
        self.assertEqual(set(checked), {'x86_64', 'aarch64-experimental'})
        for label in checked:
            row = self.records['rust-linux-inputs-' + label]
            guide = self.outputs['rust-portable-' + label]['SOURCE.txt']
            self.assertEqual(guide, self.outputs['rust-flatpak-' + label]['SOURCE.txt'])
            self.assertEqual(sha256(guide).hexdigest(), checked[label]['directionsSha256'])
            for text in (f"actions/runs/789/artifacts/{row['id']}", f"rust-linux-inputs-{label}-{self.revision}.zip",
                         row['sha256'], 'candidate/project.pack', 'candidate/originals.tar',
                         'candidate/native-packages.txt', 'candidate/SHA256SUMS', 'docs/rust/regular-fixtures.md'):
                self.assertIn(text.encode(), guide)

    def test_edited_or_missing_text_and_unexpected_members(self):
        for key, files in self.outputs.items():
            original = files['SOURCE.txt']
            rest = {k: v for k, v in files.items() if k != 'SOURCE.txt'}
            link = ZipInfo('SOURCE.txt')
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            for changed in (rest, rest | {'SOURCE.txt': original + b' '}, rest | {link: original},
                            files | {'other': b''}):
                self.write(key, changed)
                with self.subTest(key=key), self.assertRaises(ValueError):
                    self.verify()
            self.write(key, files)

    def test_reject_stale_source_or_mixed_runs(self):
        row = self.records['rust-linux-inputs-x86_64']
        for change in (dict(id=222), dict(id=True), dict(sha256='a' * 64), dict(run=888)):
            with patch.dict(row, change), self.assertRaises(ValueError):
                self.verify()

    def test_reject_replaced_program_and_wrong_flatpak_architecture(self):
        key = 'rust-flatpak-aarch64-experimental'
        files = self.outputs[key]
        build = json.loads(files['build.json'])
        for change in (dict(experimental=False), dict(revision='9' * 40),
                       dict(ref=build['ref'].replace('aarch64', 'x86_64'))):
            self.write(key, files | {'build.json': json.dumps(build | change).encode()})
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'identity'):
                self.verify()
        self.write(key, files | {'immich-folder-watch.flatpak': b'changed'})
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.verify()

    def test_no_partial_stage_if_one_path_taken_or_extra_glob_match(self):
        label = 'x86_64'
        root = self.root / label
        portable, flatpak = root / 'portable/SOURCE.txt', root / 'flatpak/SOURCE.txt'
        portable.unlink()
        row = self.records['rust-linux-inputs-' + label]
        with self.assertRaisesRegex(ValueError, 'fresh'):
            self.stage(label, root, row)
        self.assertFalse(portable.exists())
        flatpak.unlink()
        (root / 'flatpak/extra.flatpak').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'selection'):
            self.stage(label, root, row)
        self.assertFalse(portable.exists() or flatpak.exists())


if __name__ == '__main__':
    unittest.main()
