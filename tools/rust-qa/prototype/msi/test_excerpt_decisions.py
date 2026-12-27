"""Portable controls for the additional archive decisions."""
import json
import unittest

import excerpt_decisions as e


class Excerpts(unittest.TestCase):
    def test_ijg_inclusion(self):
        raw = (e.ROOT/'rust/audit/notices/data-followup.md').read_bytes()
        comment = b'/*\n' + b''.join(raw.splitlines(True)[261:306]) + b'*/\n'
        e.ijg(comment, raw)
        with self.assertRaisesRegex(ValueError, 'IJG'):
            e.ijg(comment.replace(b'product vendor', b'user'), raw)
        with self.assertRaisesRegex(ValueError, 'README'):
            e.ijg(comment, raw.replace(b'CompuServe', b'other'))

    def test_comment_markers_only(self):
        header = b'/* Copyright (c) 2014, Google Inc.\n * Permission to use, copy, modify, and/or distribute'
        e.neon(b'# credit\n# year\n', b'// credit\n// year\n', header)
        with self.assertRaisesRegex(ValueError, 'Google'):
            e.neon(b'# credit\n# year\n', b'// credit\n// other\n', header)

    def test_w3c_requires_full_permission(self):
        raw = (e.ROOT/'rust/audit/notices/portable-source-credits.md').read_bytes()
        short = b''.join(raw.splitlines(True)[765:781])
        full = b''.join(raw.splitlines(True)[747:762])
        e.w3c(short, full, '2023', 'cursor-icon', raw)
        with self.assertRaisesRegex(ValueError, 'W3C'):
            e.w3c(short, full.replace(b'viewable', b'inaccessible'), '2023', 'cursor-icon', raw)

    def test_successor_rechecks_attribution_and_bytes(self):
        def files(revision, key=1):
            manifest = dict(revision=revision, packages={'sample': {'origin': key}}, notices={})
            return {'sample': b'credit', 'manifest.json': json.dumps(manifest).encode()}
        old = files(e.CURRENT)
        new = files('1'*40)
        decisions = [dict(name='sample', origin={'package': 'sample'})]
        result = e.compare_successor(e.rebuild(new), old, decisions)
        self.assertIn('sample', result['offsets'])
        for bad in [old, files('1'*40, 2), dict(new, sample=b'different')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                e.compare_successor(e.rebuild(bad), old, decisions)

    def test_section_union(self):
        terms = {t for value in e.SECTIONS.values() for t in value.split(' AND ')}
        self.assertEqual(terms, set(e.MATH.split(' AND ')))
