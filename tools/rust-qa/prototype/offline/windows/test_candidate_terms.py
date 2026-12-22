"""Private project scope controls on inert synthetic files."""
import gzip
import io
import json
import tarfile
import lzma
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

import candidate_terms as terms


class CandidateTerms(unittest.TestCase):
    def setUp(self):
        self.original = {'LICENSE.TXT': b'license', 'lib.dll': b'library', 'data.cub': b'database'}
        self.terms = 'tools/rust-qa/prototype/msi/WiX-6.0.2-LICENSE.txt'
        self.workflow = '.github/workflows/rust-candidate-windows.yaml'
        self.rows = [(self.terms, b'license'),
                     (self.workflow, (terms.wix.WIX_SOURCE + terms.wix.WIX_REVISION).encode())]

    def test_inventory_preserves_nontext_and_rejects_renamed_inputs(self):
        inventory = terms.compare(self.rows + [('image', b'\0')], self.original)
        self.assertEqual(inventory['checkedMergeAndValidationFiles'], 2)
        self.assertEqual(list(inventory['nulContainingFiles']), ['image'])
        for value in (b'MZexample', b'library', b'database'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'binary'):
                terms.compare(self.rows + [('unrelated.txt', value)], self.original)

    def test_checks_complete_embedded_copies_in_project_and_expanded_fixtures(self):
        for suffix, pack in [('.bin', bytes), ('.xz', lzma.compress), ('.tar.gz', gzip.compress),
                             ('.zlib', zlib.compress)]:
            name = 'nested' + suffix
            report = terms.compare(self.rows + [(name, pack(b'ordinary'))], self.original)
            if suffix != '.bin':
                self.assertEqual(report['expandedStreams'][name]['bytes'], 8)
            for raw in (b'MZfile', b'prefixlibrarysuffix', b'prefixdatabase'):
                with self.subTest(name=name, raw=raw), self.assertRaisesRegex(ValueError, 'binary'):
                    terms.compare(self.rows + [(name, pack(raw))], self.original)

    def test_rejects_trailing_truncated_invalid_and_oversized_streams(self):
        for name, pack in [('a.xz', lzma.compress), ('a.gz', gzip.compress), ('a.zlib', zlib.compress)]:
            stream = pack(b'ordinary')
            self.assertEqual(terms.expanded(name, stream, limit=8), b'ordinary')
            for raw in (stream + stream, stream[:-1], b'bad', pack(b'oversized')):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'compressed input'):
                    terms.expanded(name, raw, limit=8)

    def test_wrong_terms_missing_reference_and_duplicate_paths(self):
        for rows in [self.rows[:1], self.rows + self.rows, [(self.workflow, b'other'), self.rows[0]],
                     [(self.terms, b'changed'), self.rows[1]]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                terms.compare(rows, self.original)

    def test_microsoft_archive_must_match_before_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'source.tar.gz'
            archive.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'windows-rs archive'):
                terms.microsoft({}, Path(tmp), archive)

    def test_import_sources_require_all_targets_and_the_regeneration_pins(self):
        imports = terms.imports
        pins = dict.fromkeys(imports.TARGETS, 'checked') | imports.EXPECTED
        with tempfile.TemporaryDirectory() as tmp, patch.object(imports, 'selection') as select:
            area = Path(tmp)
            out = area / 'new.tar'
            for bad in (imports.EXPECTED, pins | {'x86_64_gnullvm': 'different'}):
                with self.assertRaisesRegex(ValueError, 'candidate import'):
                    terms.select_sources(bad, area, {}, out)
            select.assert_not_called()
            select.return_value = area / 'trial'
            select.return_value.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'source selection'):
                terms.select_sources(pins, area, {}, out)
            self.assertFalse(out.exists())
            with patch.object(imports, 'SELECTION', imports.sha(b'checked')):
                select.return_value.write_bytes(b'checked')
                digest = terms.select_sources(pins, area, {}, out)
                self.assertEqual(imports.sha(out.read_bytes()), digest)
                with self.assertRaises(FileExistsError):
                    terms.select_sources(pins, area, {}, out)

    def test_worker_keeps_one_import_and_both_notices_for_each_target(self):
        library = 'lib/windows.0.52.0.lib'
        reference = {'license-mit': b'mit', 'license-apache-2.0': b'apache',
                     'crates/targets/aarch64_msvc/' + library: b'import'}
        files = {f'windows_{target}-0.52.6/' + name: reference[name] for target in terms.imports.TARGETS
                 for name in ('license-mit', 'license-apache-2.0')}
        files['windows_aarch64_msvc-0.52.6/' + library] = b'import'

        def inspect(rows):
            stream = io.BytesIO()
            with tarfile.open(fileobj=stream, mode='w') as archive:
                for name, value in rows:
                    info = tarfile.TarInfo(name)
                    info.size = len(value)
                    archive.addfile(info, io.BytesIO(value))
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode='r|') as archive:
                return terms.worker_imports(archive, reference)

        rows = list(files.items())
        self.assertEqual(set(inspect(rows)), set(files))
        for bad in (rows[1:], rows[:-1], rows + rows[:1], rows + [('windows_x86_64_msvc-0.52.6/' + library, b'x')],
                    rows[:-1] + [(rows[-1][0], b'other')]):
            with self.assertRaises(ValueError):
                inspect(bad)

    def test_different_report_revision_or_kit_fails_before_using_the_upstream_archive(self):
        with tempfile.TemporaryDirectory() as work, patch.object(terms.imports, 'references') as read:
            kit, projects = Path(work) / 'kit', Path(work) / 'projects'
            kit.write_bytes(b'changed')
            projects.write_text(json.dumps(dict(revision='a', windowsKitContents=dict(files=500),
                                               windowsKit={'windows-x64-sources.tar': 'original'})))
            pin = terms.imports.inputs.sha(projects)
            for revision, expected in [('a', 'wrong'), ('other', pin), ('a', pin)]:
                with self.assertRaises(ValueError):
                    terms.kit_imports(revision, kit, projects, expected, None, {})
            read.assert_not_called()
