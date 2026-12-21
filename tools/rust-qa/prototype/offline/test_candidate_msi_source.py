"""Exercise the two installer uploads with inert files and a disposable Git history."""
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import candidate_msi_source as msi


class InstallerDirections(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(msi, 'ROOT', self.root))
        subprocess.run(['git', 'init', '-q', '--template=', self.root], check=True)
        license_file = self.root / 'LICENSE'
        license_file.write_bytes(b'project terms\n')
        subprocess.run(['git', '-c', 'core.autocrlf=false', 'add', 'LICENSE'], cwd=self.root, check=True)
        for subject in ('first', 'product'):
            subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                            '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', subject],
                           cwd=self.root, check=True)
        self.revision = msi.git('rev-parse', 'HEAD').decode().strip()
        self.records = {}
        self.package(msi.PROJECT, {'LICENSE': license_file.read_bytes()})
        license_file.write_bytes(b'project terms\r\n')
        source = self.records[msi.PROJECT]
        self.enterContext(patch.dict(os.environ, GITHUB_SHA=self.revision, SOURCE_DIGEST='sha256:' + source['sha256'],
                                     SOURCE_ID=str(source['id']), GITHUB_RUN_ID=str(source['run'])))

    def package(self, name, members, link=None):
        path = self.root / f'{name}-{self.revision}.zip'
        with ZipFile(path, 'w') as archive:
            for key, data in members.items():
                info = ZipInfo(key)
                if key == link:
                    info.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(info, data)
        self.records[name] = dict(archive=path.name, run=789, id=321 + len(self.records),
                                  sha256=msi.digest(path.read_bytes()), bytes=path.stat().st_size)

    def inputs(self, arch, **change):
        directory = self.root / arch
        directory.mkdir(exist_ok=True)
        image = b'inert ' + arch.encode()
        build = dict(revision=self.revision, architecture=arch, experimental=arch == 'arm64', version='0.2.2',
                     sha256=msi.digest(image), repeatedSha256=msi.digest(image))
        (directory / 'prototype.msi').write_bytes(image)
        (directory / 'build.json').write_bytes(json.dumps(build | change).encode() + b'\r\n')
        for name in ('sdk.json', 'host.json'):
            (directory / name).write_bytes(b'{}')
        return directory

    def downloads(self, *, change=None, bad_manifest=False, link=None):
        for arch, label in msi.LABELS.items():
            directory = self.inputs(arch)
            msi.stage('stage', arch, directory)
            msi.stage('verify', arch, directory)
            linked = {p.name: p.read_bytes() for p in directory.iterdir()}
            self.package('windows-linked-' + arch, linked, link)
            final = {**linked, 'companion.zip': b'companion', **(change or {})}
            sums = ''.join(f'{msi.digest(final[name])}  {name}\n' for name in msi.FINAL)
            final['SHA256SUMS'] = (sums.split('  SOURCE.txt')[0] if bad_manifest else sums).encode()
            self.package('private-rust-msi-' + label, final)

    def check(self):
        return msi.check(self.root, self.records, self.revision)

    def test_both_downloads_use_the_original_project_and_committed_license(self):
        self.downloads()
        report = self.check()
        for arch in ('x64', 'arm64'):
            root = self.root / arch
            text = (root / 'SOURCE.txt').read_bytes()
            self.assertNotIn(b'\r', text)
            self.assertEqual((root / 'LICENSE').read_bytes(), b'project terms\n')
            for item in ('actions/runs/789/artifacts/321', self.records[msi.PROJECT]['archive'],
                         self.records[msi.PROJECT]['sha256'], 'windows-support-' + arch, 'wix-candidate-rebuild.md',
                         'windows-x64-sources-' if arch == 'x64' else 'arm64-experimental'):
                self.assertIn(item, text.decode())
            self.assertEqual(report[arch], dict(
                revision=self.revision, sourceId=321, version='0.2.2', directionsSha256=msi.digest(text),
                licenseSha256=msi.digest(b'project terms\n'),
                buildSha256=msi.digest((root / 'build.json').read_bytes()),
                msiSha256=msi.digest((root / 'prototype.msi').read_bytes())))

    def test_reject_wrong_build_before_writing(self):
        for change in (dict(version='0.2.1'), dict(revision='a'*40), dict(architecture='arm64'),
                       dict(experimental=True), dict(sha256='a'*64), dict(repeatedSha256='b'*64)):
            root = self.inputs('x64', **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                msi.stage('stage', 'x64', root)
            self.assertEqual({p.name for p in root.iterdir()}, set(msi.LINKED))

    def test_reject_malformed_or_changed_reference_and_refuse_overwrite(self):
        root = self.inputs('arm64')
        for env in (dict(SOURCE_ID='0'), dict(GITHUB_RUN_ID='-1'), dict(SOURCE_DIGEST='invalid')):
            with self.subTest(env=env), patch.dict(os.environ, **env), self.assertRaises(ValueError):
                msi.stage('stage', 'arm64', root)
        msi.stage('stage', 'arm64', root)
        with self.assertRaisesRegex(ValueError, 'Unexpected linked'):
            msi.stage('stage', 'arm64', root)
        with patch.dict(os.environ, SOURCE_ID='322'), self.assertRaisesRegex(ValueError, 'SOURCE.txt'):
            msi.stage('verify', 'arm64', root)
        (root / 'LICENSE').write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError, 'LICENSE'):
            msi.stage('verify', 'arm64', root)

    def test_reject_other_source_and_run_on_import(self):
        self.downloads()
        with patch.dict(self.records[msi.PROJECT], id=999), self.assertRaisesRegex(ValueError, 'directions'):
            self.check()
        with patch.dict(self.records['windows-linked-arm64'], run=999), self.assertRaisesRegex(ValueError, 'run'):
            self.check()

    def test_reject_changed_receipt_before_inventory(self):
        root = self.inputs('arm64')
        msi.stage('stage', 'arm64', root)
        for name in ('host.json', 'sdk.json', 'build.json'):
            path = root / name
            data = path.read_bytes()
            path.write_bytes(data + b'\n')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'SOURCE.txt'):
                msi.stage('verify', 'arm64', root)
            path.write_bytes(data)

    def test_reject_updated_manifest_with_different_link_input(self):
        self.downloads(change={'host.json': b'other'})
        with self.assertRaisesRegex(ValueError, 'linked and final'):
            self.check()

    def test_reject_incomplete_manifest(self):
        self.downloads(bad_manifest=True)
        with self.assertRaisesRegex(ValueError, 'manifest'):
            self.check()

    def test_reject_link_in_first_upload(self):
        self.downloads(link='LICENSE')
        with self.assertRaisesRegex(ValueError, 'members'):
            self.check()
