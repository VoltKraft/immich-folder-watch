"""Portable controls for the LLVM-MinGW installer evidence."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import application_licenses as review
from test_process_guard import codegen


def encode(data, *, native=False):
    return (json.dumps(data, sort_keys=not native, indent=2) + '\n').encode()


class ApplicationLicenses(unittest.TestCase):
    def setUp(self):
        self.target = review.candidate.APPLICATION_TARGETS['x64']
        self.names = {review.NOTICES, *review.COMPILERS, *map(review.receipt, review.COMPILERS)}
        self.digests = {name: review.digest(name.encode()) for name in self.names}

    def test_scoped_conclusions_and_unchanged_unresolved_files(self):
        rows = {name: dict(SPDXID='SPDXRef-' + str(i), fileName='./bin/' + name,
                           checksums=[dict(algorithm='SHA256', checksumValue=digest)],
                           licenseConcluded=review.UNKNOWN) for i, (name, digest) in enumerate(self.digests.items())}
        package = dict(licenseConcluded=review.UNKNOWN, licenseDeclared=review.UNKNOWN)
        document = dict(packages=[package], files=list(rows.values()), relationships=[])
        proof = dict(sha256=self.digests)
        with patch.dict(self.digests, {review.STARTER: '0' * 64}), self.assertRaises(ValueError):
            review.conclude(document, proof)
        review.conclude(document, proof)
        self.assertEqual(package['licenseDeclared'], review.PROJECT)
        self.assertEqual(package['licenseConcluded'], review.UNKNOWN)
        self.assertEqual(package['licenseInfoFromFiles'], [review.UNKNOWN])
        self.assertEqual(rows[review.STARTER]['licenseConcluded'], review.PROJECT)
        self.assertEqual(rows[review.EDITOR]['licenseInfoInFiles'], ['OFL-1.1'])
        self.assertEqual({name for name, row in rows.items() if row['licenseConcluded'] == review.UNKNOWN},
                         {review.EDITOR, review.WORKER, review.NOTICES})
        for exe in review.COMPILERS:
            row = rows[review.receipt(exe)]
            self.assertEqual(row['licenseConcluded'], 'NONE')
            self.assertIn(dict(spdxElementId=row['SPDXID'], relationshipType='DOCUMENTATION_OF',
                               relatedSpdxElement=rows[exe]['SPDXID']), document['relationships'])

    def test_only_build_facts_qualify_as_generated_records(self):
        units = dict(binary=review.WORKER, units=[dict(package='worker v1')], rootPackage='worker v1',
                     target=self.target, nativeBuildDirectives={'worker v1': ['static=demo']})
        link = dict(inputs={'demo.a': '0'*64}, objects=[], archiveEntriesChecked=1, replaySha256='1'*64,
                    imports={}, linkerSha256='2'*64, stdSha256='3'*64, toolchainSha256='4'*64)
        data = dict(revision='a'*40, target=self.target, compilerUnits=units, gnullvm=link, sha256='1'*64)

        def verify():
            return review.compiler_facts(review.WORKER, encode(data), self.target)

        self.assertEqual(verify()['sha256'], review.digest(encode(data)))
        for section in (data, units, link):
            with patch.dict(section, comment='additional text'), self.assertRaises(ValueError):
                verify()
        with patch.dict(units['nativeBuildDirectives'], {'worker v1': ['license text']}), self.assertRaises(ValueError):
            verify()
        with self.assertRaises(ValueError):
            review.compiler_facts(review.WORKER, b'{"revision":"extra",' + encode(data)[1:], self.target)

    def test_native_starter_receipt_rejects_an_extra_library(self):
        target = review.candidate.TARGETS['x64']
        compiler = codegen(target)
        record = dict(revision='a'*40, target=target, sha256='0'*64, sourceSha256='1'*64, entryPoint='ifw_start',
                      imports=review.starter.IMPORTS, codegen=compiler, rustc=compiler['rustc'],
                      linkerSha256=compiler['linkerSha256'], windowsSdk=compiler['windowsSdk'],
                      sdkImportLibrarySha256={'kernel32.lib': '1'*64, 'user32.lib': '2'*64})
        raw = encode(record, native=True).replace(b'\n', b'\r\n')
        result = review.compiler_facts(review.STARTER, raw, self.target)
        self.assertEqual(result['sha256'], review.digest(raw))
        record['sdkImportLibrarySha256']['shell32.lib'] = '3'*64
        with self.assertRaisesRegex(ValueError, 'starter facts'):
            review.compiler_facts(review.STARTER, encode(record, native=True), self.target)

    def test_renewed_starter_and_cabinet_proof_required_before_inspecting_notices(self):
        files = {n: dict(sha256=h) for n, h in self.digests.items()}
        facts = dict(architecture='x64', revision='a'*40, applicationTarget=self.target)
        with tempfile.TemporaryDirectory() as work, patch.object(review.subprocess, 'check_output') as source, \
                patch.dict(review.starter.SDK_IMAGE_SHA256, {'x64': self.digests[review.STARTER]}):
            portable = Path(work) / 'payload.zip'
            with ZipFile(portable, 'w') as archive:
                for name in self.names:
                    archive.writestr('immich-folder-watch-windows-x64/' + name, name.encode())
            source.return_value = b'changed'
            with self.assertRaisesRegex(ValueError, 'starter'):
                review.inspect(portable, facts, files, '')
            source.return_value = (review.ROOT / review.starter.SOURCE).read_bytes()
            files[review.WORKER]['sha256'] = '0'*64
            with self.assertRaisesRegex(ValueError, 'installed'):
                review.inspect(portable, facts, files, '')

    def test_changed_runtime_grants_cannot_be_substituted(self):
        credits = (review.ROOT/'rust/audit/notices/portable-source-credits.md').read_bytes()
        members = {'repository/rust/audit/notices/portable-source-credits.md': credits}
        components = {'test': dict(source='source', version='1', licenseConcluded='MIT', notices=['notice'])}
        row = dict(SPDXID='SPDXRef-Native-test', name='test', sourceInfo='source', versionInfo='1',
                   licenseConcluded='MIT', licenseComments='See the original notices in notice')
        doc = dict(packages=[row])
        manifest = dict(nativeComponents=components)
        prefix = 'crates/windows_x86_64_gnullvm-0.52.6/'
        stream = io.BytesIO()
        with ZipFile(stream, 'w') as package:
            for name in review.native.LICENSES:
                package.writestr(prefix + name, b'wrong')
            for name, raw in members.items():
                package.writestr(name, raw)
        with ZipFile(stream) as package:
            with self.assertRaisesRegex(ValueError, 'windows-rs'):
                review.runtimes(package, manifest, doc, self.target)
            with patch.object(review.native, 'add', return_value=components):
                self.assertEqual(review.runtimes(package, manifest, doc, self.target), components)
                with patch.dict(row, licenseConcluded='Apache-2.0'), self.assertRaisesRegex(ValueError, 'runtime'):
                    review.runtimes(package, manifest, doc, self.target)
