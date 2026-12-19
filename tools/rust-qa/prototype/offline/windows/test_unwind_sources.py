"""Small offline controls for the libunwind comparison."""
from pathlib import Path
import tempfile
import unittest

import unwind_sources as review


class UnwindProof(unittest.TestCase):
    def test_require_the_whole_object_set_and_exact_hashes(self):
        rows = {name + '.obj': str(i) * 64 for i, name in enumerate(review.SOURCES)}
        objects = [dict(object=name, library='libunwind.a', objectSha256=sha) for name, sha in rows.items()]
        review.compare(rows, objects, 'desktop')
        for change in (objects[:-1], objects + [objects[0]], objects[1:] + [dict(objects[0], objectSha256='f'*64)],
                       objects[1:] + [dict(objects[0], library='other.a')]):
            with self.assertRaises(ValueError):
                review.compare(rows, change, 'worker')

    def test_spdx_markers_alone_are_insufficient(self):
        with tempfile.TemporaryDirectory() as work:
            for name in review.FILES:
                path = Path(work) / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(b'// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception')
            with self.assertRaisesRegex(ValueError, 'Different libunwind inputs'):
                review.sources(Path(work))
            path.write_bytes(b'No declaration')
            with self.assertRaisesRegex(ValueError, 'Review source'):
                review.sources(Path(work))
