"""Regression cases for byte coverage, composite credits and upstream evidence."""
from io import BytesIO
import tarfile
import unittest

import composite_rights as review


class CompositeRights(unittest.TestCase):
    def setUp(self):
        self.raw = b'A\r\n\r\nB'
        self.first = dict(first=1, last=2, subject='MIT', sha256=review.digest(self.raw[:-1]))
        self.last = dict(first=3, last=3, subject='Apache-2.0', sha256=review.digest(b'B'))

    def test_separator_and_unterminated_suffix_included(self):
        parts = review.decisions(self.raw, [self.first, self.last])['parts']
        self.assertEqual([(p['byteOffset'], p['bytes']) for p in parts], [(0, 5), (5, 1)])

    def test_changed_bytes_unreviewed_or_overlapping_range_rejected(self):
        for raw, spans in [(self.raw.replace(b'\r', b''), [self.first, self.last]),
                           (self.raw, [self.first]), (self.raw, [self.last]),
                           (self.raw, [self.first, self.first, self.last]),
                           (self.raw, [self.first, self.last | dict(subject='unknown')]),
                           (self.raw, [self.first, self.last | dict(last=4)])]:
            with self.subTest(raw=raw, spans=spans), self.assertRaises(ValueError):
                review.decisions(raw, spans)

    def test_type_map_body_alone_cannot_replace_http_credit(self):
        texts = {'http-0.2.8/LICENSE-MIT': b'Copyright (c) 2017 http-rs authors\n\nbody',
                 'http-0.2.8/LICENSE-APACHE': b'Copyright 2017 http-rs authors',
                 'actix-http-3.0.4/LICENSE-APACHE': b'Actix Apache',
                 'actix-http-3.0.4/LICENSE-MIT': b'Actix MIT'}
        files = {review.HTTP + k: texts['http-0.2.8/LICENSE-' + k] for k in ('APACHE', 'MIT')}
        files[review.HASH + 'MIT'] = b'body'
        files[review.HASH + 'APACHE'] = b'Copyright [yyyy] [name of copyright owner]'
        files[review.MAP + 'MIT'] = b'Copyright (c) 2022 Jacob Brown\n\nbody\n---\nbody\n---\nActix MIT'
        files[review.MAP + 'APACHE'] = b'Copyright [yyyy] [name of copyright owner]\r\n---\r\nActix Apache'
        self.assertEqual(review.compare_map(files, texts).keys(), texts.keys())
        for path, old in [(review.HASH + 'MIT', b'body'), (review.HASH + 'APACHE', b'[yyyy]'),
                          (review.HTTP + 'MIT', b'2017 http-rs authors'),
                          (review.MAP + 'MIT', b'Actix'), (review.MAP + 'APACHE', b'[yyyy]')]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                review.compare_map(files | {path: files[path].replace(old, b'')}, texts)

    def test_requires_exactly_one_regular_source_member(self):
        for types in ([], [tarfile.SYMTYPE], [tarfile.REGTYPE, tarfile.REGTYPE]):
            buf = BytesIO()
            with tarfile.open(fileobj=buf, mode='w:gz') as archive:
                for kind in types:
                    entry = tarfile.TarInfo('notice')
                    entry.type = kind
                    archive.addfile(entry)
            with self.subTest(types=types), self.assertRaises(ValueError):
                review.read_crate(buf.getvalue(), {'notice'})
