"""Inert controls for WiX native dependency comparisons."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_helper_headers as review


class HeaderTests(unittest.TestCase):
    def test_require_exact_target_and_known_roots(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            work, llvm = root / 'work', root / 'tool'
            work.mkdir()
            llvm.mkdir()
            dep = work / 'unit.d'
            (work / 'unit.cpp').touch()
            (llvm / 'api.h').touch()
            (root / 'extra.h').touch()
            dep.write_text('unit.o: unit.cpp ' + chr(92) + '\n ../tool/api.h')
            self.assertEqual(review.dependencies(dep, work, llvm), ['native/unit.cpp', 'tool/api.h'])
            for row in ('other.o: unit.cpp', 'unit.o: ', 'unit.o: ../extra.h'):
                dep.write_text(row)
                with self.assertRaises(ValueError):
                    review.dependencies(dep, work, llvm)

    def test_only_omitted_header_can_disappear(self):
        before = dict(unit=dict(object='object', inputs=['tool/' + review.OMIT, 'tool/' + review.FORWARD]))
        after = dict(unit=dict(object='object', inputs=['tool/' + review.FORWARD]))
        review.compare(before, after)
        for different in (before, {}, dict(unit=dict(object='other', inputs=after['unit']['inputs'])),
                          dict(unit=dict(object='object', inputs=[]))):
            with self.assertRaisesRegex(ValueError, 'object or dependency'):
                review.compare(before, different)

    def test_refuse_source_or_tool_changes_before_extraction(self):
        with (TemporaryDirectory() as tmp, patch.object(review.sys, 'platform', 'linux'),
              patch.object(review.platform, 'machine', return_value='x86_64'),
              patch.object(review.subprocess, 'run') as run):
            root = Path(tmp)
            (root / 'recipe.json').write_bytes(b'{}')
            pins = root / 'SHA256SUMS'
            pins.write_text(review.build.digest(root / 'recipe.json') + '  recipe.json\n')
            with self.assertRaisesRegex(ValueError, 'editable tree'):
                review.review(root, pins)
            with patch.object(review, 'TREE', review.build.digest(pins)):
                with self.assertRaisesRegex(ValueError, 'LLVM-MinGW'):
                    review.review(root, pins)
            run.assert_not_called()
