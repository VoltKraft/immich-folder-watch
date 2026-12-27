"""Portable controls for the LLVM-MinGW notice comparison."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import notice_delta as delta


def zipped(parts):
    data = io.BytesIO()
    with ZipFile(data, 'w') as package:
        for path, raw in parts.items():
            package.writestr(path, raw)
    return data.getvalue()


class NoticeDelta(unittest.TestCase):
    def test_exact_member_changes_and_generated_guide(self):
        target = delta.app.candidate.APPLICATION_TARGETS['x64']
        revision = delta.LEGACY_PRODUCT
        old = dict(members={'NOTICE.txt': dict(sha256=delta.digest(delta.REVISION.encode())),
                            'crates/windows_x86_64_msvc-0.52.6/license': {},
                            'unchanged': dict(sha256=delta.digest(b'original'))})
        parts = {'NOTICE.txt': revision + '\n' + delta.app.native.GUIDE,
                 'crates/windows_x86_64_gnullvm-0.52.6/license': b'MIT', 'unchanged': b'original',
                 'repository/extra': b'credits'}

        def compare(parts):
            with delta.archive(zipped(parts)) as package:
                return delta.inventory(package, old, target, revision)

        with patch.object(delta.app.native, 'LICENSES', {'license': delta.digest(b'MIT')}), \
                patch.object(delta.app.native, 'HASHES', {'extra': delta.digest(b'credits')}):
            hashes, removed, added = compare(parts)
            self.assertEqual(hashes.keys(), parts.keys())
            self.assertEqual(len(removed), 1)
            self.assertEqual(len(added), 2)
            for name in (*parts, 'new'):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    compare({**parts, name: b'other'})

    def test_summary_runtime_and_guide_are_one_profile(self):
        target = delta.app.candidate.APPLICATION_TARGETS['x64']
        revision = 'e'*40
        folder = Path(__file__).resolve().parents[4]
        native = (folder/delta.NATIVE.removeprefix('repository/')).read_bytes()
        runtime = (folder/delta.RUNTIME.removeprefix('repository/')).read_bytes()
        marker = delta.notice_portions.AUDIT + 'ports-17.md\n'
        guide = marker + delta.RUNTIME + '\n' + revision + '\n' + delta.app.native.GUIDE
        old = dict(members={'NOTICE.txt': dict(sha256=delta.digest((marker + delta.REVISION).encode())),
                            delta.NATIVE: dict(sha256=delta.digest(b'original'))})
        parts = {'NOTICE.txt': guide, delta.RUNTIME: runtime, delta.NATIVE: native}

        def review(files, *, synthetic=False):
            with delta.archive(zipped(files)) as package:
                return delta.inventory(package, old, target, revision, synthetic=synthetic)

        with patch.object(delta.app.native, 'LICENSES', {}), patch.object(delta.app.native, 'HASHES', {}):
            def embedded():
                return guide.replace(revision, delta.DIVISION + '\n' + revision)
            division = (folder/delta.DIVISION.removeprefix('repository/')).read_bytes()
            with self.assertRaisesRegex(ValueError, 'member changes'):
                review(parts)
            revision = delta.SEPARATE
            parts['NOTICE.txt'] = guide.replace('e'*40, revision)
            runtime = {delta.RUNTIME: delta.notice_collections.RUNTIME}
            self.assertEqual(review(parts)[2], runtime)
            with self.assertRaisesRegex(ValueError, 'member changes'):
                review(parts | {delta.DIVISION: division})
            revision = 'e'*40
            parts.update({'NOTICE.txt': embedded(), delta.DIVISION: division})
            self.assertEqual(review(parts)[2], runtime | {delta.DIVISION: delta.DIVISION_SHA})
            for bad in [guide, embedded().replace(delta.DIVISION, delta.DIVISION + '\n' + delta.DIVISION)]:
                with self.assertRaisesRegex(ValueError, 'division credit index'):
                    review(parts | {'NOTICE.txt': bad})
            with self.assertRaisesRegex(ValueError, 'Different notice'):
                review(parts | {delta.DIVISION: division[:-1]})
            target = delta.app.candidate.APPLICATION_TARGETS['arm64']
            with self.assertRaisesRegex(ValueError, 'member changes'):
                review(parts)
            target = delta.app.candidate.APPLICATION_TARGETS['x64']
            for changed in [{delta.NATIVE: b'original'}, {delta.RUNTIME: b'other'},
                            {'NOTICE.txt': guide.replace(delta.RUNTIME, 'missing')},
                            {delta.NATIVE: native.replace(b'RFC 7230', b'RFC 0000')},
                            {delta.NATIVE: native.replace(b'Neither the name of Internet Society', b'Changed')}]:
                with self.assertRaises(ValueError):
                    review(parts | changed)
            historical = {'NOTICE.txt': guide.replace(delta.RUNTIME + '\n', ''), delta.NATIVE: b'original'}
            self.assertEqual(review(historical, synthetic=True)[2], {})
            with self.assertRaisesRegex(ValueError, 'member changes'):
                review(historical)
            with self.assertRaisesRegex(ValueError, 'Different notice'):
                review(historical | {delta.NATIVE: native}, synthetic=True)

    def test_shared_source_decisions_do_not_extend_to_the_header(self):
        entry = dict(sha256='7fd770efff9' + '1'*53, packages=['one', 'two'])
        records = {'one': dict(selected='MIT', terms='MIT'),
                   'two': dict(selected='MIT', terms='MIT AND LicenseRef-W3C-2023')}
        self.assertEqual(delta.portion(b'', entry, records), 'shared-MIT')
        with patch.dict(records['one'], selected='Apache-2.0'), self.assertRaises(ValueError):
            delta.portion(b'', entry, records)
        with patch.dict(entry, sha256='f'*64), self.assertRaises(ValueError):
            delta.portion(b'', entry, records)

    def test_missing_grant_and_changed_excerpt_block_review(self):
        entry = dict(observed=[], sha256=delta.digest(b'original'), packages=['one'], ranges=[dict(package='one')])
        old = dict(members={'source-notices/test': entry, 'license': dict(observed=['MIT'])},
                   packages={'one': dict(terms='MIT')})
        manifest = dict(packages={'one': dict(notices=['license'])})
        with delta.archive(zipped({'source-notices/test': b'original'})) as package, \
                patch.object(delta, 'SHARED_MIT', set()):
            result = delta.excerpts(package, old, manifest)
            self.assertEqual(result['source-notices/test']['credits'], ['license'])
            with patch.dict(entry, sha256='a'*64), self.assertRaisesRegex(ValueError, 'Different source'):
                delta.excerpts(package, old, manifest)
            with patch.dict(manifest['packages']['one'], notices=[]), self.assertRaisesRegex(ValueError, 'permission'):
                delta.excerpts(package, old, manifest)

    def test_cc0_test_code_dedication_does_not_license_the_comment(self):
        key = '6ee66b06fcb' + '1'*53
        entry = dict(sha256=key, packages=['one'])
        records = dict(one=dict(terms='MIT AND CC0-1.0'))
        self.assertEqual(delta.portion(b'below this comment publicdomain/zero/1.0/\n', entry, records),
                         'test-dedication')
        with self.assertRaisesRegex(ValueError, 'scope'):
            delta.portion(b'CC0-1.0', entry, records)

    def test_installer_binding_does_not_accept_a_changed_spdx_or_another_zip(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            portable = folder/'portable.zip'
            portable.write_bytes(b'payload')
            image = folder/'prototype.msi'
            image.write_bytes(b'product')
            digest = delta.digest(image.read_bytes())
            revision = 'a'*40
            raw = zipped({'portable.spdx.json': b'original'})
            rows = {delta.NOTICES: dict(sha256=delta.digest(raw))}
            record = dict(revision=revision, msiSha256=digest, installed=rows,
                          portableSha256=delta.digest(portable.read_bytes()))
            receipt = dict(revision=revision, sha256=digest, repeatedSha256=digest,
                           files={delta.NOTICES: delta.digest(raw)}, archiveSha256=record['portableSha256'])
            (folder/'build.json').write_text(json.dumps(receipt))
            files = [dict(fileName='./bin/' + delta.NOTICES, licenseConcluded=delta.UNKNOWN,
                          checksums=[dict(algorithm='SHA256', checksumValue=delta.digest(raw))])]
            inputs = {'inventory.json': json.dumps(record), 'installer.spdx.json': json.dumps(dict(files=files)),
                      'portable.spdx.json': b'original'}
            companion = folder/'companion.zip'
            companion.write_bytes(zipped(inputs))
            self.assertEqual(delta.check_installer(folder, portable, raw, revision), digest)
            portable.write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'digest'):
                delta.check_installer(folder, portable, raw, revision)
            portable.write_bytes(b'payload')
            companion.write_bytes(zipped({**inputs, 'portable.spdx.json': b'other'}))
            with self.assertRaisesRegex(ValueError, 'SPDX'):
                delta.check_installer(folder, portable, raw, revision)

    def test_ring_header_must_come_from_the_same_file(self):
        parts = delta.notice_portions
        headers = parts.defaultdict(set)
        row = dict(path='example.c', sourceSha256='a'*64)
        entry = dict(sha256='c'*64, ranges=[row])
        headers['b'*64].add(('ISC', 'wrong-file'))
        with self.assertRaisesRegex(ValueError, 'Unmatched ring'):
            parts.ring(entry, headers)
        headers[row['sourceSha256']].add(('Apache-2.0', 'original'))
        treatment, notices = parts.ring(entry, headers)
        self.assertEqual(treatment, 'ring-Apache-2.0')
        self.assertIn('original', notices)
        self.assertNotIn('wrong-file', notices)

    def test_fsf_permission_and_granit_notice_are_both_checked(self):
        audit = delta.notice_portions.AUDIT
        permission = ('Everyone is permitted to copy and distribute verbatim copies of this license document, '
                      'but changing it is not allowed.')
        files = {audit + str(n) + '.md': b'credits' for n in range(17)}
        files.update({audit + p + '-credits.txt': b'credits' for p in ('pxfm', 'vello', 'mingw-w64')})
        grant = 'example grant'
        ref = 'LicenseRef-GranitParserNotice-' + delta.digest(grant.encode())
        lgpl = 'repository/tools/rust-qa/portal-reference/LICENSE.upstream-LGPL-2.1.txt'
        files.update({lgpl: permission, 'crates/granit-parser-2.2.0/LICENSE': grant})
        old = dict(members={name: dict(observed=[]) for name in files})
        manifest = dict(packages={'granit-parser v2.2.0': dict(extractedLicenses={ref: dict(extractedText=grant)})})
        spdx = dict(dataLicense='CC0-1.0', hasExtractedLicensingInfos=[dict(licenseId=ref, extractedText=grant)])
        with delta.archive(zipped(files)) as notices:
            result = delta.documents(notices, old, manifest, spdx)
            self.assertEqual(result['verbatimFSF'], [lgpl])
            with patch.dict(spdx, hasExtractedLicensingInfos=[]), self.assertRaisesRegex(ValueError, 'Granit'):
                delta.documents(notices, old, manifest, spdx)
        files[lgpl] = 'changed permission'
        with delta.archive(zipped(files)) as notices, self.assertRaisesRegex(ValueError, 'FSF'):
            delta.documents(notices, old, manifest, spdx)

    def test_projection_paths_and_embedded_credit_remain_distinct(self):
        parts = delta.notice_portions
        entry = dict(ranges=[dict(path='README.md')])
        with delta.archive(zipped({parts.AUDIT + 'pxfm-credits.txt': b'attribution'})) as notices:
            treatment, files = parts.projected(notices, b'attribution', 'pxfm', entry)
            self.assertEqual(treatment, 'pxfm-credits')
            self.assertIn('repository/LICENSE', files)
            with self.assertRaisesRegex(ValueError, 'pxfm source'):
                parts.projected(notices, b'new terms', 'pxfm', entry)

    def test_unmatched_multi_license_package_does_not_inherit_single_grant(self):
        entry = dict(sha256='a'*64, packages=['example v1'], ranges=[dict(path='README.md')])
        with self.assertRaisesRegex(ValueError, 'Review the excerpt'):
            delta.notice_portions.specific(None, b'MIT', entry, {})
