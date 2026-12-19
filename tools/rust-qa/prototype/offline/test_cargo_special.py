"""Small in-memory controls for the additional source and portable comparisons."""
import io
import json
from pathlib import Path
import tarfile
import unittest
from unittest.mock import patch

import cargo_special as audit


class SourceTests(unittest.TestCase):
    def test_refuse_different_worksheet_before_opening_archives(self):
        with patch.object(audit, 'digest', return_value=audit.MANIFEST):
            with patch.object(Path, 'read_bytes', return_value=b'{}'), self.assertRaisesRegex(ValueError, 'worksheet'):
                audit.verify(Path('unused'), Path('sample'))

    def test_refuse_wrong_actions_receipt_or_changed_unit(self):
        with (patch.object(audit, 'digest', return_value=audit.MANIFEST),
              patch.object(Path, 'read_bytes', return_value=b'{}'),
              patch.object(audit, 'WORKSHEET', audit.sha(b'{}')),
              patch.object(audit.ledger, 'collect') as collect):
            collect.return_value = (dict(archives={'altered': {}}), None)
            with self.assertRaisesRegex(ValueError, 'Actions receipts'):
                audit.verify(Path('unused'), Path('sample'))
            rows = [dict(cargo=k, units={}) for k in sorted(audit.KEYS | {audit.PIN})]
            before = audit.sha(audit.reader.canonical({r['cargo']: r for r in rows}))
            rows[0]['units']['linux-x64'] = {'worker': []}
            collect.return_value = (dict(archives={}, variants=rows), None)
            with (patch.object(audit, 'ARCHIVES', audit.sha(b'{}')), patch.object(audit, 'ROWS', before),
                  self.assertRaisesRegex(ValueError, 'compilation units')):
                audit.verify(Path('unused'), Path('sample'))

    def test_wrong_archive_and_missing_member(self):
        with io.BytesIO() as raw:
            with tarfile.open(fileobj=raw, mode='w') as archive:
                item = tarfile.TarInfo('registry/atomic-waker-1.1.2.crate')
                item.size = 3
                archive.addfile(item, io.BytesIO(b'bad'))
            cases = [('atomic-waker v1.1.2', 'Different original archive'), (audit.PIPE, 'Missing original')]
            for key, reason in cases:
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                    raw.seek(0)
                    with (tarfile.open(fileobj=raw, mode='r:') as source,
                          patch.object(audit.tarfile, 'open', return_value=source)):
                        audit.sources(Path('unused'), {key: {'archiveSha256': '0'*64}}, {})

    def test_icu_inheritance_only_in_original_manifest(self):
        data = b'[package]\nname="icu_provider"\nversion.workspace=true\nlicense.workspace=true\n'
        audit.declaration(audit.ICU, 'Cargo.toml.orig', data, 'Unicode-3.0')
        for path, changed in [('Cargo.toml', data), ('Cargo.toml.orig', data.replace(b'true', b'false'))]:
            with self.assertRaisesRegex(ValueError, 'declaration'):
                audit.declaration(audit.ICU, path, changed, 'Unicode-3.0')

    def test_whole_source_lines(self):
        data = b'\n'*3889 + b'x'*72 + b'\n'

        def check(raw):
            return audit.references(audit.ICU, {'src/hello_world.rs': raw})

        self.assertEqual(check(data)[0]['sha256'], audit.sha(data[3889:]))
        for fragment in (data[:-1], data[:-1] + b'x', data[:3888] + b'x' + data[3889:]):
            with self.assertRaisesRegex(ValueError, 'Incomplete original'):
                check(fragment)

    def test_translation_table_has_a_known_gate_and_distinct_literals(self):
        lib = b'#[cfg(feature = "alloc")]\npub mod hello_world;'
        table = b'    const DATA: ... = &[\n' + b''.join(
            b'        ("en", "", "sample %d"),\n' % i for i in range(35)) + b'    ];'

        def check(data, gate=lib):
            return audit.translations({'src/lib.rs': gate, 'src/hello_world.rs': data})

        self.assertEqual(check(table)[-1], b'sample 34')
        for bad in (table[:-1], table.replace(b'sample 34', b'sample 33'), table.replace(b'("en"', b'en'), table*2):
            with self.assertRaises(ValueError):
                check(bad)
        with self.assertRaisesRegex(ValueError, 'gate'):
            check(table, b'pub mod hello_world;')


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.target = 'linux-x64'
        self.binary = 'worker'
        self.image = b'original'
        self.upstream = 'repository/' + audit.SUPPLEMENT
        self.payload = {self.upstream: b'Victor Zverovich', 'direct': b'authored', 'copy': b'authored'}
        self.manifest = dict(revision=audit.REVISION, platform=self.target,
                             programs={self.binary: dict(sha256=audit.sha(self.image))},
                             packages={audit.ZMIJ: dict(notices=[self.upstream, 'direct'])})

    def check(self):
        self.payload['manifest.json'] = json.dumps(self.manifest).encode()
        record = {audit.ZMIJ: dict(units={self.target: {}})}
        texts = {audit.ZMIJ: {self.upstream: b'Victor Zverovich', 'direct': b'authored'}}
        return audit.compare(self.target, self.payload, record, texts, {audit.sha(b'citation'): b'citation'},
                             [b'example'], self.binary, self.image)

    def test_target_and_source_revision_must_agree(self):
        self.manifest['platform'] = 'windows-x64'
        with self.assertRaisesRegex(ValueError, 'worker or target'):
            self.check()
        self.manifest.update(platform=self.target, revision='0'*40)
        with self.assertRaisesRegex(ValueError, 'worker or target'):
            self.check()

    def test_exact_owner_needed_even_for_identical_files(self):
        self.assertEqual(self.check()['noticeOccurrences'], 2)
        for names in ([self.upstream, 'copy'], ['direct', 'direct', self.upstream]):
            self.manifest['packages'][audit.ZMIJ]['notices'] = names
            with self.assertRaisesRegex(ValueError, 'notice ownership'):
                self.check()
        self.manifest['packages'].clear()
        with self.assertRaisesRegex(ValueError, 'owner set'):
            self.check()

    def test_original_and_negative_notice_controls(self):
        self.payload['direct'] = b'changed'
        with self.assertRaisesRegex(ValueError, 'notice ownership'):
            self.check()
        self.payload['direct'] = b'authored'
        for extra in (b'prefix citation suffix', b'Xiang JunBo', b'Dougall Johnson', b'Victor Zverovich'):
            self.payload['another'] = extra
            with self.assertRaisesRegex(ValueError, 'Review'):
                self.check()
        with patch.object(audit, 'NIX_LICENSE', audit.sha(b'authored')):
            del self.payload['another']
            with self.assertRaisesRegex(ValueError, 'nix notice'):
                self.check()

    def test_wrong_worker_or_literal_translation(self):
        self.image += b'example'
        with self.assertRaisesRegex(ValueError, 'worker or target'):
            self.check()
        self.manifest['programs'][self.binary]['sha256'] = audit.sha(self.image)
        with self.assertRaisesRegex(ValueError, 'translation found'):
            self.check()


if __name__ == '__main__':
    unittest.main()
