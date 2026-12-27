"""Small synthetic cross-run, architecture, acquisition and log checks."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import linux_source_receipts as review


class LinuxReceipts(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = 'rust-linux-inputs-x86_64'
        self.revision = 'b' * 40
        self.row = dict(revision=self.revision, run_number='35', run_id='205', name=self.source,
                        digest='sha256:' + 'c'*64, artifact_id='7', created_utc='start', expires_utc='end')
        self.entry = dict(id=7, name=self.source + '-' + self.revision, digest=self.row['digest'],
                          size_in_bytes=3, created_at='start', expires_at='end',
                          workflow_run=dict(head_sha=self.revision, head_branch='rewrite/rust',
                                            repository_id=review.receipt.REPOSITORY,
                                            head_repository_id=review.receipt.REPOSITORY, id=205))
        (self.home / (self.entry['name'] + '.zip')).write_bytes(b'zip')

    def test_equal_names_do_not_bind_a_different_run(self):
        with patch.object(review, 'references', return_value=({'7'}, set())):
            def check(entries):
                return review.records([self.row], entries, self.home)

            result = check([self.entry])
            self.assertEqual(result[205, 'x64'][self.source]['number'], 35)
            for change in (dict(id=8), dict(size_in_bytes=4), dict(expires_at='other'),
                           dict(workflow_run={**self.entry['workflow_run'], 'id': 204}),
                           dict(digest='sha256:' + 'f'*64)):
                with self.subTest(change), self.assertRaises(ValueError):
                    check([{**self.entry, **change}])
            with self.assertRaises(ValueError):
                check([self.entry, self.entry])

    def test_acquisitions_must_match_each_lock_and_projection(self):
        pins = {'reviewed/example.crate': 'a'*64, 'assets/font.ttf': 'b'*64}
        short = {Path(key).name: value for key, value in pins.items()}
        inputs = dict(names=2, filesSha256=review.project.digest(review.project.encoded(short)))
        with patch.object(review.donors, 'pins', return_value=({}, pins)):
            review.pins(self.revision, inputs)
            with self.assertRaises(ValueError):
                review.pins(self.revision, dict(inputs, filesSha256='0'*64))
            pins['other/example.crate'] = 'a'*64
            with self.assertRaises(ValueError):
                review.pins(self.revision, inputs)

    def test_logged_products_and_original_upload_order(self):
        instant = '2026-12-01T10:00:00.1234567Z '
        for arch in ('arm64', 'x64'):
            label = review.coverage.LABELS['linux'][arch]
            names = [review.coverage.LINUX_KITS[arch], 'rust-portable-' + label, 'rust-flatpak-' + label]
            if arch == 'x64':
                names.append('desktop-consumer-linux-x64')
            group = {name: dict(number=35, sha256=str(i)*64) for i, name in enumerate(names)}
            values = [g['sha256'] for g in group.values()]
            if arch == 'x64':
                values.append('9'*64)
            hashes = {f'part{i}': str(i)*64 for i in range(6)}
            job = dict(run_id=205, number=35, name=f'build (runner, linux-{arch}, {label})', conclusion='success',
                       lines=[instant + sha + '  ' + name for name, sha in hashes.items()],
                       digests=[instant + 'SHA256 digest of uploaded artifact is ' + sha for sha in values])
            if arch == 'x64':
                hashes['job-notebook'] = 'f'*64
            review.match_log(job, group, arch, hashes, {205: '9'*64})
            for key, value in [('number', 34), ('conclusion', 'failure'), ('name', 'another target'),
                               ('lines', job['lines'][:-1]), ('lines', [job['lines'][0]]*6),
                               ('digests', job['digests'][::-1]), ('digests', job['digests'][:-1])]:
                with self.subTest(arch=arch, key=key), self.assertRaises(ValueError):
                    review.match_log({**job, key: value}, group, arch, hashes, {205: '9'*64})
