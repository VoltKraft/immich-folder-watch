import unittest
from unittest.mock import patch

import llvm_review as review


class EvidenceTests(unittest.TestCase):
    def test_aggregate_requires_actual_delivery_of_the_reviewed_x64_notice(self):
        import io
        from zipfile import ZipFile
        path = review.notice_delta.DIVISION
        original = (review.ROOT / path.removeprefix('repository/')).read_bytes()
        record = dict(path=path, sha256=review.digest(original))
        with ZipFile(io.BytesIO(), 'w') as texts:
            texts.writestr('NOTICE.txt', (path + '\n').encode())
            with self.assertRaisesRegex(ValueError, 'selection'):
                review.division_delivery(texts, {'documents': {}}, 'x64', original)
            texts.writestr(path, original)
            result = dict(documents=dict(divisionCredits=record))
            self.assertEqual(review.division_delivery(texts, result, 'x64', original), original)
            with self.assertRaisesRegex(ValueError, 'selection'):
                review.division_delivery(texts, result, 'arm64', original)
            with self.assertRaisesRegex(ValueError, 'evidence'):
                review.division_delivery(texts, result, 'x64', original[:-1])
            with self.assertRaisesRegex(ValueError, 'evidence'):
                review.division_delivery(texts, {'documents': {}}, 'x64', original)

    def test_build_scripts_do_not_hide_target_dependencies(self):
        packages = {name: dict(reviewedTopLevelLicense='MIT', licenseConcluded=review.UNKNOWN)
                    for name in ('shared', 'macro', 'lib')}
        units = [dict(package=name, compiledFor=[context]) for name, context in
                 [('shared', 'host'), ('macro', 'host'), ('shared', 'target'), ('lib', 'target')]]
        result = review.cargo(units, 'target', packages)
        self.assertEqual(result['counts'], dict(both=1, host=1, target=1))
        self.assertEqual(result['counts'], result['unresolved'])
        self.assertEqual(result['inputs']['shared']['sourceChoice'], 'MIT')
        with self.assertRaisesRegex(ValueError, 'target'):
            review.cargo(units, 'another', packages)
        del packages['macro']
        with self.assertRaisesRegex(ValueError, 'Unlisted'):
            review.cargo(units, 'target', packages)

    def test_preassembled_member_requires_byte_identity(self):
        path = 'pregenerated/example.o'
        selection = dict(archSourceCandidates=[], generatedFrom={path: 'source.pl'})
        packages = {'ring v0.17.14': dict(ringTargetSelection=selection, ringSourceInputs={path: 'digest'}),
                    'libsqlite3-sys v0.40.0': dict(retainedNativeInputs={})}
        member = dict(library='libring-example.rlib', object='example.o', objectSha256='digest', mappedBytes=5)
        rows = review.native_objects([member], packages)
        self.assertTrue(rows['example.o']['exactObject'])
        member['objectSha256'] = 'another'
        with self.assertRaisesRegex(ValueError, 'preassembled'):
            review.native_objects([member], packages)

    def test_attribution_search_keeps_years_and_does_not_infer_a_grant(self):
        from io import BytesIO
        from zipfile import ZipFile
        buf = BytesIO()
        with ZipFile(buf, 'w') as bundle:
            bundle.writestr('grant', '// Copyright (c) 2016 Name\nCopyright 2017 Name')
        with ZipFile(BytesIO(), 'w') as notices:
            notices.writestr('credits', 'Example Copyright (c) 2016 Name')
            result = review.credit_lines(notices, buf.getvalue(), ['grant'])
        self.assertEqual(result, {'Copyright (c) 2016 Name': ['credits'], 'Copyright 2017 Name': []})

    def test_only_one_complete_copy_of_the_tray_file(self):
        with patch.object(review, 'TRAY_SHA256', review.digest(b'PNG')):
            self.assertEqual(review.icon(b'xPNG', b'PNG')['offset'], 1)
            for raw in (b'PN', b'PNGPNG'):
                with self.assertRaisesRegex(ValueError, 'tray'):
                    review.icon(raw, b'PNG')

    def test_an_extra_file_or_unsupported_package_decision_stops_review(self):
        def row(name):
            return dict(fileName='./' + name, checksums=[dict(algorithm='SHA256', checksumValue=name)],
                        licenseConcluded=review.UNKNOWN)
        package = dict(row('MSI'), licenseDeclared=review.PROJECT)
        files = [row(n) for n in (review.EDITOR, review.WORKER, review.NOTICES)]
        document = dict(packages=[package], files=files)
        self.assertEqual(len(review.unresolved(document, 'MSI')), 3)
        files.append(files[0])
        with self.assertRaisesRegex(ValueError, 'open files'):
            review.unresolved(document, 'MSI')
        files.pop()
        package['licenseConcluded'] = review.PROJECT
        with self.assertRaisesRegex(ValueError, 'MSI declaration'):
            review.unresolved(document, 'MSI')

    def test_require_all_dated_lines_and_both_historical_llvm_documents(self):
        from io import BytesIO
        from zipfile import ZipFile
        raw = (review.ROOT / review.RUNTIME.removeprefix('repository/')).read_bytes()
        record = review.notice_collections.runtime(raw)
        sources = record['sources'].copy()
        documents = dict(runtimeCredits=dict(path=review.RUNTIME, **record))
        old = BytesIO()
        with ZipFile(old, 'w') as archive:
            for path in ('CREDITS.TXT', 'LICENSE.TXT'):
                key = 'llvm-3.9.0/compiler-rt/' + path
                sha = sources.pop(key)
                text = raw.split(b'SHA-256 ' + sha.encode() + b'\n' + b'-' * 76 + b'\n\n', 1)[1]
                data = text.split(b'\n' + b'=' * 76 + b'\n', 1)[0]
                archive.writestr(path if path == 'CREDITS.TXT' else 'llvm-3.9.0/' + path, data)
        coverage = dict(noLiteralMatch=[], literalMatches={p: [review.RUNTIME] for p in sources})
        with ZipFile(BytesIO(), 'w') as texts:
            texts.writestr(review.RUNTIME, raw)
            args = (texts, dict(notices=sources), coverage, documents, old.getvalue())
            self.assertEqual(review.delivered(*args), raw)
            coverage['literalMatches']['COPYRIGHT'] = ['unrelated.txt']
            with self.assertRaisesRegex(ValueError, 'Rust source credits'):
                review.delivered(*args)
            coverage['literalMatches']['COPYRIGHT'] = [review.RUNTIME]
            sources['COPYRIGHT'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'Rust source credits'):
                review.delivered(*args)

    def test_different_native_objects_stop_the_review(self):
        with self.assertRaisesRegex(ValueError, 'native runtime objects'):
            review.components(None, 'aarch64', {'objects': {}}, {})

    def test_worker_native_sources_cover_exact_members(self):
        members = {'x.o': dict(exactObject=True, memberSha256='same')}
        proof = {'x.o': dict(members['x.o'], sourceIdentity='crate-object')}
        review.worker_sources(members, proof)
        with self.assertRaisesRegex(ValueError, 'member set'):
            review.worker_sources(members, {})
        proof['x.o']['sourceIdentity'] = 'compiled'
        with self.assertRaisesRegex(ValueError, 'Different source'):
            review.worker_sources(members, proof)

    def test_shader_claim_requires_actual_files_and_single_occurrences(self):
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / review.windows_attributions.GUI / 'egui-wgpu-0.37.0'
            (folder / 'src').mkdir(parents=True)
            pins = {}
            for name in ('src/egui.wgsl', 'src/texture_copy.wgsl'):
                (folder / name).write_bytes(name.encode())
                pins[name] = review.digest(name.encode())
            packages = {'egui-wgpu v0.37.0': dict(retainedShaderInputs=pins)}
            with patch.object(review, 'ROOT', Path(work)):
                data = ''.join(pins).encode()
                self.assertEqual(len(review.shaders(data, packages)), 2)
                for other in (data * 2, data[:-1]):
                    with self.assertRaisesRegex(ValueError, 'shader'):
                        review.shaders(other, packages)
