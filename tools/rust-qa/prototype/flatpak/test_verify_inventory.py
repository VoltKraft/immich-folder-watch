"""Mutation tests for the independent read-only x64 inventory comparison."""
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tempfile
import unittest
from unittest import mock
import zipfile

import verify_inventory as audit


REVISION = 'dab7a4d5637924fb013f96e0e300b31bbb11ae06'


def packed(entries):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for name, value in entries:
            archive.writestr(name, value)
    return data.getvalue()


class LocalBuildTests(unittest.TestCase):
    def test_require_exact_revision_before_reading_any_payload(self):
        for revision in ('HEAD', 'd382227f', 'a' * 40 + ':LICENSE'):
            with self.subTest(revision=revision), self.assertRaisesRegex(ValueError, 'full source revision'):
                audit.verify_payload(revision, b'', b'', b'')


class RebuiltTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.paths = [self.out / name for name in ('portable/immich-folder-watch-linux-x64.tar.gz',
                                                   'flatpak/build.json', 'flatpak/immich-folder-watch.flatpak')]
        self.payload = (b'portable', b'receipt', b'bundle')
        for path, data in zip(self.paths, self.payload, strict=True):
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        self.revision = audit.PINS['ARCHIVED']
        self.enterContext(mock.patch.dict(audit.PINS['OUTPUTS'], {self.revision: tuple(map(audit.sha, self.payload))}))

    def test_direct_replay_files_without_actions_archives(self):
        with mock.patch.object(audit, 'verify_payload') as verify:
            audit.verify(self.out, self.revision, rebuilt=True)
            verify.assert_called_once_with(self.revision, *self.payload, reject_critical=True)
        with self.assertRaises(FileNotFoundError):
            audit.verify(self.out, self.revision)

    def test_local_revision_requires_direct_files_and_strict_import(self):
        revisions = ('239ac522b75e520faef213caf4c8eb60f67006d4', '55eead6822509b025979cf925052a50540d51928')
        for pair in zip(*(audit.LOCAL_OUTPUTS[r] for r in revisions), strict=True):
            self.assertNotEqual(*pair)
        self.assertTrue(audit.LOCAL_OUTPUTS.keys().isdisjoint(audit.PINS['OUTPUTS']))
        self.assertTrue(audit.LOCAL_OUTPUTS.keys().isdisjoint(audit.PINS['INPUTS']))
        digests = tuple(map(audit.sha, self.payload))
        for revision in revisions:
            with self.subTest(revision=revision):
                with self.assertRaisesRegex(ValueError, 'requires --rebuilt'):
                    audit.verify(self.out, revision)
                with self.assertRaisesRegex(ValueError, 'independent replay pins'):
                    audit.verify(self.out, revision, rebuilt=True)
                with mock.patch.dict(audit.LOCAL_OUTPUTS, {revision: digests}), \
                        mock.patch.object(audit, 'verify_payload') as verify:
                    audit.verify(self.out, revision, rebuilt=True)
                    verify.assert_called_once_with(revision, *self.payload, reject_critical=True)

    def test_all_three_pins_checked_before_parsing(self):
        with mock.patch.object(audit, 'verify_payload') as verify:
            for path, data in zip(self.paths, self.payload, strict=True):
                path.write_bytes(data + b'changed')
                with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, 'independent replay pins'):
                    audit.verify(self.out, self.revision, rebuilt=True)
                path.write_bytes(data)
            verify.assert_not_called()


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.stderr = io.BytesIO()
        self.enterContext(mock.patch.object(audit.sys, 'stderr', mock.Mock(buffer=self.stderr)))
        self.run_process = self.enterContext(mock.patch.object(subprocess, 'run'))

    def test_preserve_diagnostics_and_reject_critical_even_on_success(self):
        for domain in (b'GLib', b'OSTree'):
            data = b'prefix\n(flatpak build-import-bundle:350): ' + domain + b'-CRITICAL **: message\nend\n'
            self.run_process.return_value = subprocess.CompletedProcess([], 0, stderr=data)
            offset = self.stderr.tell()
            with self.subTest(domain=domain), self.assertRaisesRegex(ValueError, 'CRITICAL'):
                audit.import_bundle('.', {}, reject_critical=True)
            self.assertEqual(self.stderr.getvalue()[offset:], data)

    def test_accept_warning_but_keep_nonzero_exit_and_timeout_fatal(self):
        warning = b'GLib-WARNING **: test\n'
        self.run_process.return_value = subprocess.CompletedProcess([], 0, stderr=warning)
        audit.import_bundle('.', {}, reject_critical=True)
        self.run_process.return_value = subprocess.CompletedProcess([], 1, stderr=b'failure\n')
        with self.assertRaises(subprocess.CalledProcessError):
            audit.import_bundle('.', {}, reject_critical=True)
        self.run_process.side_effect = subprocess.TimeoutExpired([], 90, stderr=b'partial\n')
        with self.assertRaises(subprocess.TimeoutExpired):
            audit.import_bundle('.', {}, reject_critical=True)
        self.assertEqual(self.stderr.getvalue(), warning + b'failure\npartial\n')

    def test_historical_import_still_inherits_stderr(self):
        with mock.patch.object(subprocess, 'check_output') as original:
            audit.import_bundle('.', {}, reject_critical=False)
            original.assert_called_once_with(
                ('flatpak', 'build-import-bundle', '--no-update-summary', 'repo', 'original.flatpak'),
                cwd='.', env={}, timeout=90)
        self.run_process.assert_not_called()


class TreeTests(unittest.TestCase):
    def setUp(self):
        files = {k: k.encode() for k in (*audit.PROGRAMS, 'LICENSE', 'REVISION.txt', 'compiler.json', audit.NOTICE)}
        files[audit.NOTICE] = packed([('NOTICE.txt', b'old format')])
        self.files = files
        self.expected = audit.expected_files(files, lambda p: (
            b'[Desktop Entry]\nExec=immich-folder-watch %U\nStartupWMClass=immich-folder-watch\n'
            if p.endswith('.desktop') else p.encode()))
        parents = {str(parent) for path in self.expected for parent in PurePosixPath(path).parents}
        rows = [f'd00755 0 0 0 {{ @a(ayay) [] }} {p}' for p in sorted(parents)]
        for path, data in self.expected.items():
            mode = '-00755' if path.startswith('/files/bin/') else '-00644'
            rows.append(f'{mode} 0 0 {len(data):6} {{ @a(ayay) [] }} {path}')
        self.listing = '\n'.join(rows)

    def test_altered_plain_license_inputs_are_rejected(self):
        archive = packed([
            ('repository/rust/audit/notices/reconstructed-supplement.md', b'credits'),
            ('NOTICE.txt', b'KWin blur LGPL-2.1-or-later ports-supplement.md'),
            ('crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/LICENSES/LGPL-2.1-or-later.txt', b'other'),
            ('repository/tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools', b'other')])
        with self.assertRaisesRegex(ValueError, 'Different installed license'):
            audit.expected_files({**self.files, audit.NOTICE: archive}, lambda p: (
                b'[Desktop Entry]\nExec=immich-folder-watch %U\nStartupWMClass=immich-folder-watch\n' if p.endswith('.desktop') else b'x'))

    def test_exact_tree_includes_both_exported_icons_and_desktop(self):
        result = audit.check_tree(self.listing, self.expected.__getitem__, self.expected)
        self.assertEqual(len(result), 13)
        self.assertEqual(result['/metadata'], '743c2647f9d9a66c3af32f8fc83a1cb3c2f3a5a4a7b01200224f52c9faf53365')
        for path in ('applications/' + audit.APP + '.desktop', 'icons/hicolor/512x512/apps/' + audit.APP + '.png',
                     'icons/hicolor/scalable/apps/' + audit.APP + '.svg'):
            self.assertEqual(result['/files/share/' + path], result['/export/share/' + path])

    def test_rejects_replaced_executables_desktop_icons_notices_and_runtime(self):
        for changed, data in self.expected.items():
            other = data.replace(b'26.08', b'26.09') if changed == '/metadata' else bytes([data[0] ^ 1]) + data[1:]
            tree = {**self.expected, changed: other}
            with self.subTest(path=changed), self.assertRaisesRegex(ValueError, 'Different OSTree contents'):
                audit.check_tree(self.listing, tree.__getitem__, self.expected)

    def test_rejects_extra_missing_duplicate_and_unapproved_metadata(self):
        mutations = [
            self.listing + '\n-00755 0 0 1 { @a(ayay) [] } /files/bin/unlisted',
            self.listing + '\nd00755 0 0 0 { @a(ayay) [] } /export/extra',
            self.listing + '\n' + self.listing.splitlines()[0],
            self.listing.rsplit('\n', 1)[0],
            self.listing.replace('-00755', '-00644', 1),
            self.listing.replace('-00644', 'l00777', 1),
            self.listing.replace(' 0 0 ', ' 1 0 ', 1),
            self.listing.replace('@a(ayay) []', "[(b'user.key', b'value')]", 1),
        ]
        for number, listing in enumerate(mutations):
            with self.subTest(case=number), self.assertRaises(ValueError):
                audit.check_tree(listing, self.expected.__getitem__, self.expected)

    def test_rejects_ambiguous_zip_members(self):
        with self.assertWarns(UserWarning):
            duplicate = packed([('notice', b'one'), ('notice', b'two')])
        for raw in (duplicate, packed([('../notice', b'')]), packed([('/notice', b'')])):
            with self.assertRaisesRegex(ValueError, 'Unexpected ZIP entry'):
                audit.members(raw)


@unittest.skipUnless(os.environ.get('IFW_INVENTORY_ARCHIVES'), 'Set IFW_INVENTORY_ARCHIVES for the original control')
class ArchivedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        archives = Path(os.environ['IFW_INVENTORY_ARCHIVES'])
        tar, _, _ = audit.inputs(archives, REVISION)
        cls.files = audit.unpack_portable(tar)
        cls.notices = audit.members(cls.files[audit.NOTICE])
        cls.compiler = json.loads(cls.files['compiler.json'])

    def verify(self, notices):
        files = {**self.files, audit.NOTICE: packed(notices.items())}
        return audit.verify_notices(files, REVISION, self.compiler)

    def test_complete_portable_record(self):
        report = self.verify(self.notices)
        self.assertEqual((report['originalNotices'], report['cargoPackages'], report['spdxPackages'], report['fonts']),
                         (1809, 346, 460, 5))

    def test_rejects_added_deleted_replaced_or_incorrectly_hashed_notice(self):
        manifest = json.loads(self.notices['manifest.json'])
        name = next(iter(manifest['notices']))
        manifest['notices'][name] = 'f' * 64
        removed = self.notices.copy()
        del removed[name]
        for case in (removed, {**self.notices, name: b'new'}, {**self.notices, 'extra': b'unaccounted'},
                     {**self.notices, 'manifest.json': json.dumps(manifest).encode()}):
            with self.assertRaisesRegex(ValueError, 'Nested notice digests differ'):
                self.verify(case)

    def test_rejects_compiler_and_executable_substitutions(self):
        for name in (*audit.PROGRAMS, 'compiler.json'):
            changed = {**self.files, name: self.files[name] + b'new'}
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, 'Executable evidence'):
                audit.verify_notices(changed, REVISION, self.compiler)

    def test_rejects_wrong_spdx_image_even_with_renewed_namespace(self):
        doc = json.loads(self.notices['portable.spdx.json'])
        image = next(p for p in doc['packages'] if p['primaryPackagePurpose'] == 'APPLICATION')
        image['checksums'][0]['checksumValue'] = '0' * 64
        namespace = doc.pop('documentNamespace').rsplit('-', 1)[0]
        body = (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
        doc['documentNamespace'] = namespace + '-' + audit.sha(body)
        with self.assertRaisesRegex(ValueError, 'Executable evidence'):
            self.verify({**self.notices, 'portable.spdx.json': json.dumps(doc).encode()})


if __name__ == '__main__':
    unittest.main()
