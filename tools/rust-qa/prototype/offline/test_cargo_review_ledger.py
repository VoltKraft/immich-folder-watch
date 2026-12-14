"""Synthetic controls for the private Cargo review export."""
import csv
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import cargo_review_ledger as ledger
from cargo_review_ledger import sha


def tar(entries, mode):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode=mode) as archive:
        for path, content in entries:
            member = tarfile.TarInfo(path)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


class LedgerTests(unittest.TestCase):
    def test_supplement_needs_original_crate_unmodified_range_and_no_overlap(self):
        prefix = ledger.OWNER.replace(' v', '-')
        block = b'Example credit\r\n'
        data = b'intro\n' + block + b'terms'
        crate = tar([(prefix + '/README.md', data)], 'w:gz')
        item = ('inputs/' + prefix + '.crate', crate)
        span = dict(start=len(data) - 5, bytes=5)
        original = dict(sha256=sha(data), ranges=[span])
        review = {ledger.OWNER: dict(archiveSha256=sha(crate), files={'README.md': original},
                                     targets={'linux-x64': None, 'linux-arm64': None})}
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
                ledger, START=6, END=6+len(block), CREDIT=sha(block), README=sha(data), CRATE=sha(crate)):
            source = Path(tmp)/'sources.tar'
            source.write_bytes(tar([item], 'w'))
            self.assertEqual(ledger.acknowledgement(source, review), block)
            with patch.object(ledger, 'CREDIT', sha(block.replace(b'\r', b''))):
                with self.assertRaisesRegex(ValueError, 'README'):
                    ledger.acknowledgement(source, review)
            for entries in ([], [item, item], [(item[0], crate + b'x')]):
                source.write_bytes(tar(entries, 'w'))
                with self.assertRaisesRegex(ValueError, 'crate'):
                    ledger.acknowledgement(source, review)
            source.write_bytes(tar([item], 'w'))
            span['start'] -= 1
            with self.assertRaisesRegex(ValueError, 'coverage'):
                ledger.acknowledgement(source, review)

    def test_notice_archive_manifest_spdx_and_supplement_are_checked_separately(self):
        name = 'linux-x64'
        manifest = json.dumps(dict(revision=ledger.REVISION, platform=name, packages={}, notices={})).encode()
        spdx = b'{"packages":[]}'
        buffer = io.BytesIO()
        with ZipFile(buffer, 'w') as archive:
            archive.writestr('manifest.json', manifest)
            archive.writestr('portable.spdx.json', spdx)
            archive.writestr('other.txt', b'previously omitted block\n')
        raw = buffer.getvalue()
        pins = dict(noticesSha256=sha(raw), manifestSha256=sha(manifest), spdxSha256=sha(spdx))
        ledger.check_target(raw, name, pins, b'absent')
        for field in pins:
            with self.subTest(field=field), self.assertRaises(ValueError):
                ledger.check_target(raw, name, {**pins, field: 'a'*64}, b'absent')
        with self.assertRaisesRegex(ValueError, 'content'):
            ledger.check_target(raw, name, pins, b'omitted block')
        with self.assertRaisesRegex(ValueError, 'target'):
            ledger.check_target(raw, 'linux-arm64', pins, b'absent')

    def test_both_programs_and_host_units_survive_with_different_features(self):
        triple = 'x86_64-pc-windows-msvc'
        desktop, worker = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
        key = 'example v1'
        host = dict(package=key, compiledFor=['host'], features=['a'])
        target = dict(package=key, compiledFor=[triple], features=['b'])
        receipts = {desktop: dict(binary=desktop, target=triple, units=[host, target]),
                    worker: dict(binary=worker, target=triple, units=[target])}
        self.assertEqual(ledger.compiler_roles(receipts, triple, {key}),
                         {key: dict(desktop=[host, target], worker=[target])})
        for records, keys in [({desktop: receipts[desktop]}, {key}), (receipts, set()),
                              (receipts, {key, 'another'}), ({**receipts, worker: receipts[desktop]}, {key})]:
            with self.assertRaises(ValueError):
                ledger.compiler_roles(records, triple, keys)

    def test_join_by_key_and_manifest_preserves_every_target_and_export(self):
        x, y, z = 'linux-x64', 'linux-arm64', 'windows-x64'
        a, b = 'a'*64, 'b'*64
        one, two = 'first v1', 'second v2'
        record = dict(archiveSha256='c'*64, files=1, ranges=1, protocolGrants=0)
        index = dict(cargo={two: dict(record, manifestRowSha256={z: a}),
                            one: dict(record, manifestRowSha256={z: b, x: a, y: a})})
        report = dict(openCargo={k: dict(declared='MIT', selected='MIT') for k in (one, two)},
                      fileReview={k: dict(conclusion='NOASSERTION') for k in (one, two)})
        roles = {x: {one: {'desktop': [{}]}}, y: {one: {'worker': [{}]}},
                 z: {one: {'desktop': [{}]}, two: {'worker': [{}]}}}
        rows, digest = ledger.variants(report, index, roles)
        self.assertEqual([(r['cargo'], sorted(r['units'])) for r in rows], [(one, [y, x]), (one, [z]), (two, [z])])
        lines = f'{one}  {y}  {a}\n{one}  {x}  {a}\n{one}  {z}  {b}\n{two}  {z}  {a}\n'
        self.assertEqual(digest, sha(lines.encode()))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/'private'
            ledger.export(folder, dict(variants=rows), b'example\r\n')
            self.assertEqual((folder/ledger.SUPPLEMENT).read_bytes(), b'example\r\n')
            self.assertEqual(json.loads((folder/'ledger.json').read_bytes())['variants'], rows)
            with (folder/'review.tsv').open(newline='') as stream:
                table = list(csv.DictReader(stream, delimiter='\t'))
            self.assertEqual([r['conclusion'] for r in table], ['NOASSERTION']*3)
            self.assertEqual((table[0][x], table[0][y], table[0][z]), ('desktop', 'worker', ''))
            with self.assertRaises(FileExistsError):
                ledger.export(folder, dict(variants=rows), b'changed')

    def test_changed_worksheet_fails_before_using_any_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'report'
            path.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'worksheet SHA-256'):
                ledger.collect(Path(tmp)/'missing', path)
