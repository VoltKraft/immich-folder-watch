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
    def test_retired_inputs_refused_in_source_kits_and_vendors(self):
        audit = ledger.notices
        item = ('inputs/atspi-common-0.13.0.crate', b'original')
        with patch.object(audit.removed, 'ATSPI_CRATE', sha(item[1])), patch.object(audit, 'ZBUS_CRATE', sha(b'old')):
            def check(entries, windows=False):
                with tarfile.open(fileobj=io.BytesIO(tar(entries, 'w')), mode='r|') as kit:
                    audit.check_retired_inputs(kit, windows)
            check([item])
            for extra in [(item[0], b'original'), ('inputs/zbus_xml-5.2.1.crate', b'other'),
                          ('inputs/zbus-lockstep-macros-0.5.2.crate', b'other'), ('renamed.crate', b'old')]:
                with self.assertRaises(ValueError):
                    check([item, extra])
            with self.assertRaisesRegex(ValueError, 'vendor TAR'):
                check([item, ('desktop-vendor.tar', b'changed')], windows=True)

    def test_supplement_needs_original_crate_and_unmodified_ranges(self):
        prefix = ledger.OWNER.replace(' v', '-')
        block = b'Example credit\r\n'
        data = b'intro\n' + block + b'terms'
        crate = tar([(prefix + '/README.md', data)], 'w:gz')
        item = ('inputs/' + prefix + '.crate', crate)
        credit = dict(start=6, bytes=len(block), sha256=sha(block))
        terms = dict(start=len(data) - 5, bytes=5, sha256=sha(b'terms'))
        audit = ledger.notices
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
                audit, ZBUS_CREDIT=credit, ZBUS_TERMS=terms, ZBUS_README=sha(data), ZBUS_CRATE=sha(crate)):
            source = Path(tmp)/'sources.tar'
            source.write_bytes(tar([item], 'w'))
            self.assertEqual(audit.zbus_original(source), {sha(block): block, sha(b'terms'): b'terms'})
            with patch.object(audit, 'ZBUS_CREDIT', dict(credit, start=5)):
                with self.assertRaisesRegex(ValueError, 'README'):
                    audit.zbus_original(source)
            for entries in ([], [item, item], [(item[0], crate + b'x')]):
                source.write_bytes(tar(entries, 'w'))
                with self.assertRaisesRegex(ValueError, 'crate'):
                    audit.zbus_original(source)

    def test_notice_archive_manifest_spdx_and_supplement_are_checked_separately(self):
        name = 'windows-x64'
        manifest = json.dumps(dict(revision=ledger.REVISION, platform=name, packages={}, notices={})).encode()
        spdx = b'{"packages":[]}'
        buffer = io.BytesIO()
        with ZipFile(buffer, 'w') as archive:
            archive.writestr('manifest.json', manifest)
            archive.writestr('portable.spdx.json', spdx)
            archive.writestr('other.txt', b'previously omitted block\n')
        raw = buffer.getvalue()
        pins = dict(noticesSha256=sha(raw), manifestSha256=sha(manifest), spdxSha256=sha(spdx))
        audit = ledger.notices
        texts = {audit.ZBUS_CREDIT['sha256']: b'absent'}

        def check(expected, required=False, target=name):
            ledger.check_target(raw, target, expected, ledger.REVISION, required, texts)

        check(pins)
        for field in pins:
            with self.subTest(field=field), self.assertRaises(ValueError):
                check({**pins, field: 'a'*64})
        with self.assertRaisesRegex(ValueError, 'target'):
            check(pins, target='linux-arm64')
        with self.assertRaisesRegex(ValueError, 'worksheet'):
            check(pins, True)
        receipt = audit.check_zbus({}, {}, name, True, texts)
        check(dict(pins, zbusAcknowledgement=receipt), True)
        texts[audit.ZBUS_CREDIT['sha256']] = b'omitted block'
        with self.assertRaisesRegex(ValueError, 'acknowledgement'):
            check(pins)
        with self.assertRaisesRegex(ValueError, 'acknowledgement'):
            check(dict(pins, zbusAcknowledgement=receipt), True)

    def test_new_package_uses_shipped_evidence_without_a_second_qa_credit(self):
        key, target = ledger.OWNER, 'linux-x64'
        entry = dict(archiveSha256='a'*64, files=1, ranges=2, protocolGrants=0, manifestRowSha256={target: 'b'*64})
        report = dict(openCargo={key: dict(declared='MIT', selected='MIT')},
                      fileReview={key: dict(conclusion='NOASSERTION')})
        inputs = report, dict(cargo={key: entry}), {target: {key: {'desktop': [{}]}}}
        self.assertEqual(ledger.variants(*inputs)[0][0]['qaOnlySupplement'], ledger.SUPPLEMENT)
        rows, _ = ledger.variants(*inputs, required=True)
        self.assertIsNone(rows[0]['qaOnlySupplement'])
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/'private'
            ledger.export(folder, dict(variants=rows), None)
            self.assertEqual({p.name for p in folder.iterdir()}, {'review.tsv', 'ledger.json'})

    def test_both_programs_and_host_units_survive_with_different_features(self):
        triple = 'x86_64-pc-windows-gnullvm'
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
