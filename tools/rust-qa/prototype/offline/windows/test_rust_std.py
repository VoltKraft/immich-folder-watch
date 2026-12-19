from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import rust_std as std


def bundle(entries):
    data = BytesIO()
    with ZipFile(data, 'w') as archive:
        for name, value in entries.items():
            archive.writestr(name, value)
    return data.getvalue()


class StandardLibraryTests(unittest.TestCase):
    def setUp(self):
        self.target = 'x86_64-pc-windows-gnullvm'
        self.revision = 'a' * 40
        self.libraries = {'lib' + key + '-001.rlib': std.sha(key.encode()) for key in std.LIBRARIES}
        self.inputs = {**self.libraries, 'libcfg_if-002.rlib': 'b' * 64}
        self.libraries['libtest-unused.rlib'] = 'c' * 64

    def receipt(self, binary, image=b'example'):
        link = dict(stdSha256=std.PINS['x86_64'], replaySha256=std.sha(image), inputs=self.inputs)
        return dict(compilerUnits=dict(target=self.target, binary=binary), target=self.target,
                    revision=self.revision, gnullvm=link, sha256=std.sha(image))

    def test_in_tree_link_grant_needs_the_annotation_and_exact_source_set(self):
        from unittest.mock import patch
        rule = b'[[annotations]]\npath = ["library/**"]\nprecedence = "override"\n' \
               b'SPDX-License-Identifier = "MIT OR Apache-2.0"\nSPDX-FileCopyrightText = "Rust"'
        files = {path: path.encode() for path in std.WINDOWS_LINK}
        hashes = {path: std.sha(data) for path, data in files.items()}
        with patch.object(std, 'WINDOWS_LINK', hashes), patch.object(std, 'REUSE', std.sha(rule)):
            self.assertEqual(std.windows_link(files, rule)['selected'], 'MIT')
            with self.assertRaisesRegex(ValueError, 'REUSE'):
                std.windows_link(files, rule + b' ')
            for changed in ('windows_link/src/lib.rs', 'windows_link/LICENSE'):
                with self.assertRaisesRegex(ValueError, 'sources'):
                    std.windows_link({**files, changed: b'new'}, rule)

    def test_equal_crate_names_do_not_replace_the_target_component_digest(self):
        row = self.receipt('app.exe')

        def select():
            return std.link_inputs(row, self.target, 'app.exe', self.libraries)

        self.assertEqual(select()['cfg-if'], 'libcfg_if-001.rlib')
        self.inputs['libcfg_if-001.rlib'] = self.inputs['libcfg_if-002.rlib']
        with self.assertRaisesRegex(ValueError, 'Wrong Rust target library'):
            select()
        self.inputs.pop('libcfg_if-001.rlib')
        with self.assertRaisesRegex(ValueError, 'all 20'):
            select()

    def test_an_extra_target_library_or_swapped_std_archive_requires_review(self):
        row = self.receipt('app.exe')
        row['gnullvm']['stdSha256'] = std.PINS['aarch64']
        with self.assertRaisesRegex(ValueError, 'Wrong Rust target'):
            std.link_inputs(row, self.target, 'app.exe', self.libraries)
        self.inputs.update(self.libraries)
        with self.assertRaisesRegex(ValueError, 'Unexpected library'):
            std.link_inputs(self.receipt('app.exe'), self.target, 'app.exe', self.libraries)

    def test_bad_archive_is_rejected_before_decompression(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'x86_64.tar.xz'
            path.write_bytes(b'wrong input')
            with self.assertRaisesRegex(ValueError, 'Wrong Rust archive'):
                std.target_files(path, self.target)

    def test_literal_matches_and_explicit_version_paths_are_distinct(self):
        first, second = 'library/vendor/a-1/LICENSE', 'library/vendor/b-1/LICENSE'
        entries = {first: b'grant one', second: b'grant two', 'COPYRIGHT': b'other'}
        data = bundle({'crates/a-1/LICENSE': b'grant one', 'crates/b-2/LICENSE': b'prefix grant two suffix'})
        result = std.coverage(data, entries)
        self.assertEqual(result['exactVersionedCargoFiles'], [first])
        self.assertEqual(result['literalMatches'][second], ['crates/b-2/LICENSE'])
        self.assertEqual(result['noLiteralMatch'], ['COPYRIGHT'])
        self.assertEqual(std.supplement(entries), std.supplement(dict(reversed(entries.items()))))

    def test_compiler_and_payload_must_bind_the_same_two_images_and_receipts(self):
        files = {'REVISION.txt': (self.revision + '\n').encode(), 'third-party-notices.zip': b'reviewed'}
        compiler = {}
        for role, name, record in [('desktop', 'immich-folder-watch', 'compiler.json'),
                                   ('worker', 'immich-folder-watch-worker', 'build.json')]:
            prefix = 'prototype-' + role + '/'
            image = name + '.exe'
            files[image] = compiler[prefix + image] = role.encode()
            receipt = json.dumps(self.receipt(image, role.encode())).encode()
            files[name + '-compiler.json'] = compiler[prefix + record] = receipt
        files['SHA256SUMS'] = ''.join(std.sha(data) + '  ' + name + '\n' for name, data in files.items()).encode()
        app = bundle({'immich-folder-watch-windows-x64/' + name: data for name, data in files.items()})

        def compare():
            with ZipFile(BytesIO(bundle(compiler))) as archive:
                return std.programs(app, 'x64', self.revision, self.libraries, archive)

        self.assertEqual(set(compare()[0]), {'desktop', 'worker'})
        compiler['prototype-worker/build.json'] += b' '
        with self.assertRaisesRegex(ValueError, 'Different compiler archive'):
            compare()
