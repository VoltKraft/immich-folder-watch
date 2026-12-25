"""Recheck the shipped plain-text credits without downloading archives."""
from hashlib import sha256
import json
from pathlib import Path
import unittest


CREDITS = Path(__file__).resolve().parents[5] / 'rust/audit/notices/rust-runtime-credits.txt'
# Hash of the canonical names and measured file hashes from the 94 entries
# recorded in windows-rust-std.json, excluding the observer's own README.
INDEX = 'f7ff88cc873dd151ad4036d1005fc7ac5df80d6c4d7e044bca63ff2df10930d1'


class RuntimeCreditTests(unittest.TestCase):
    def test_original_grants_and_path_associations(self):
        contents = CREDITS.read_bytes()
        contents.decode('utf-8')
        self.assertNotIn(b'\r', contents)
        _, *blocks = contents.split(b'\n' + b'=' * 76 + b'\n')
        self.assertEqual(len(blocks), 42)
        hashes = {}
        for block in blocks:
            metadata, data = block.split(b'\n' + b'-' * 76 + b'\n\n', 1)
            *paths, marker = metadata.decode().splitlines()
            digest = sha256(data).hexdigest()
            self.assertEqual(marker, 'SHA-256 ' + digest)
            self.assertTrue(paths)
            for path in paths:
                self.assertNotIn(path, hashes)
                hashes[path] = digest
        self.assertEqual(hashes.pop('llvm-3.9.0/compiler-rt/CREDITS.TXT'),
                         'a9901f47a089da41e4690682d00ce4cedaa2baf41fedbe79beee366d43ac2461')
        self.assertEqual(hashes.pop('llvm-3.9.0/compiler-rt/LICENSE.TXT'),
                         '415ec2b15961f8b34859a50af386663f552bb62b9fffd69e8eb676c792ea022e')
        self.assertEqual((len(hashes), len(set(hashes.values()))), (94, 40))
        index = json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(sha256(index).hexdigest(), INDEX)

    def test_previously_missing_credits_and_both_compiler_rt_year_ranges(self):
        data = CREDITS.read_text(encoding='utf-8')
        for line in [
                'Copyright 2015 Andrew Gallant, bluss and Nicolas Koch',
                'Copyright (c) 2019 The Crossbeam Project Developers',
                'Copyright 2016 The rust-dwarf Developers',
                'Copyright (c) 2009-2016 by the contributors listed in CREDITS.TXT',
                'Copyright (c) 2009-2015 by the contributors listed in CREDITS.TXT',
                'Copyright (c) 2016-2018 The gimli Developers',
                'Copyright (c) 2015 The Gimli Developers',
                'Copyright © 1991-2024 Unicode, Inc.']:
            with self.subTest(line=line):
                self.assertIn(line, data)
