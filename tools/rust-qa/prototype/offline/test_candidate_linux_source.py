"""Use synthetic program bytes to check both Linux source handoffs."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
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

    def verify(self, version=2):
        with patch.object(source, 'source_format', return_value=version):
            return source.check(self.root, self.records, self.revision)

    def test_select_directions_only_from_the_committed_stager(self):
        import candidate_msi_source
        previous = b'previous observer'
        with patch.object(candidate_msi_source, 'git', return_value=previous) as git, \
                patch.object(source, 'FIRST_READER', sha256(previous).hexdigest()):
            self.assertEqual(source.source_format(self.revision), 1)
            git.return_value = Path(source.__file__).read_bytes()
            self.assertEqual(source.source_format(self.revision), 2)
            git.return_value = b'SOURCE_FORMAT = 3\n'
            with self.assertRaisesRegex(ValueError, 'format'):
                source.source_format(self.revision)

    def test_original_directions_are_exact_and_cannot_replace_the_new_ones(self):
        pins = {'x86_64': 'e6fecb1ded7501fff3b1a38497260dc38e8b0b39936ab34b695dde65399e030f',
                'aarch64-experimental': '0e8cfa82d4634049648126d087975070ad617ee4edc66f5f62dfca449da791b3'}
        for label in pins:
            row = self.records['rust-linux-inputs-' + label]
            build = json.loads(self.outputs['rust-flatpak-' + label]['build.json'])
            old = source.directions(self.revision, label, row, build, build['portableSha256'],
                                    build['bundleSha256'], version=1)
            self.assertEqual(sha256(old).hexdigest(), pins[label])
            for kind in ('portable', 'flatpak'):
                key = 'rust-' + kind + '-' + label
                self.write(key, self.outputs[key] | {'SOURCE.txt': old})
        self.assertEqual(set(self.verify(version=1)), set(pins))
        with self.assertRaisesRegex(ValueError, 'directions'):
            self.verify()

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


@unittest.skipUnless(sys.platform == 'linux', 'The standalone Bash instructions target Linux')
class StandaloneDownload(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.env = dict(PATH='/usr/bin:/bin', HOME=str(self.root), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM='1', GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1',
                        GIT_AUTHOR_NAME='test', GIT_COMMITTER_NAME='test', GIT_AUTHOR_EMAIL='test@example.invalid',
                        GIT_COMMITTER_EMAIL='test@example.invalid')
        self.kit = self.root / 'candidate'
        self.kit.mkdir()

        def git(*args, data=None):
            return subprocess.check_output(['git', *args], cwd=self.root, env=self.env, input=data)

        git('init', '-q', '--template=', '-b', 'rewrite/rust', 'seed')
        blob = git('-C', 'seed', 'hash-object', '-w', '--stdin', data=b'synthetic').strip()
        tree = git('-C', 'seed', 'mktree', data=b'100644 blob ' + blob + b'\tLICENSE\n').strip()
        commit = git('-C', 'seed', 'commit-tree', tree, '-m', 'fixture')
        pack = git('-C', 'seed', 'pack-objects', '--stdout', '--revs', data=commit)
        shutil.rmtree(self.root / 'seed')
        self.revision = commit.decode().strip()
        sums = []
        for name, raw in [('project.pack', pack), ('originals.tar', b'cache'), ('native-packages.txt', b'host')]:
            (self.kit / name).write_bytes(raw)
            sums.append(f'{sha256(raw).hexdigest()}  {name}\n')
        # The three program files are intentionally absent in a source-only delivery.
        for name in ('portable/product.tar.gz', 'flatpak/build.json', 'flatpak/product.flatpak'):
            sums.append('0' * 64 + '  ' + name + '\n')
        (self.kit / 'SHA256SUMS').write_text(''.join(sums))

    def restore(self):
        # Execute only the local reader's Bash instructions against our synthetic pack.
        commands = source.restoration(self.revision, 2).split('\n\n')[1]
        commands += '\ntest "$REVISION" = "$(git -C project rev-parse HEAD)"\n'
        commands += """bash -uc 'test "$REVISION" = "$(git -C project rev-parse HEAD)"'"""
        return subprocess.run(['bash', '-c', commands], cwd=self.root, env=self.env, capture_output=True)

    def test_offline_restore_with_no_other_downloads(self):
        manifest = self.kit / 'SHA256SUMS'
        manifest.write_bytes(b''.join(reversed(manifest.read_bytes().splitlines(keepends=True))))
        result = self.restore()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.kit / 'project/LICENSE').read_bytes(), b'synthetic')
        self.assertNotEqual(self.restore().returncode, 0)

    def test_require_each_source_checksum_once(self):
        manifest = self.kit / 'SHA256SUMS'
        lines = manifest.read_bytes().splitlines(keepends=True)
        for changed in (lines[1:], lines + lines[:1], [lines[0].replace(b'project.pack', b'projectXpack'), *lines[1:]]):
            manifest.write_bytes(b''.join(changed))
            self.assertNotEqual(self.restore().returncode, 0)
            self.assertFalse((self.kit / 'project').exists())

    def test_missing_and_changed_inputs_rejected_before_checkout(self):
        for path in self.kit.iterdir():
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.unlink()
                self.assertNotEqual(self.restore().returncode, 0)
                path.write_bytes(b'changed')
                self.assertNotEqual(self.restore().returncode, 0)
                self.assertFalse((self.kit / 'project').exists())
                path.write_bytes(original)


if __name__ == '__main__':
    unittest.main()
