"""Private regression against the four authenticated pre-supplement notice archives."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import portable_sbom as portable

REVISION = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
INVENTORY = portable.ROOT / 'artifacts/rust/combined-profile/runs/candidate/inventory.json'


@unittest.skipUnless(os.environ.get('IFW_CREDIT_REPLAY'), 'Requires authenticated 07e3a7ef packages')
class ReplayCredits(unittest.TestCase):
    def test_notice_archives(self):
        with patch.object(sys, 'path', [str(Path(__file__).parent / 'offline'), *sys.path]):
            import cargo_link_evidence as links
            import notice_inventory as inventory

        archive, _ = inventory.originals(Path(os.environ['IFW_CREDIT_REPLAY']) / 'verified.json', REVISION)
        for platform in sorted(portable.TARGETS):
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as work:
                _, files = links.portable(archive, platform, REVISION)
                original = files.pop(inventory.NOTICE)
                stage = Path(work)
                for name, data in files.items():
                    self.assertEqual(Path(name).name, name)
                    (stage / name).write_bytes(data)
                historical = stage / inventory.NOTICE
                portable.create(stage, platform, REVISION, INVENTORY, historical)
                self.assertEqual(portable.sbom.sha(historical.read_bytes()), portable.sbom.sha(original))
                # Simulate only the two new notice inputs. Never replace candidate evidence.
                blob = portable.sbom.blob

                def overlay(revision, filename):
                    if filename in (portable.FORMAT_SOURCE, portable.CREDIT_FILE):
                        return (portable.ROOT / filename).read_bytes()
                    return blob(revision, filename)

                simulated = stage / 'simulation.zip'
                with patch.object(portable.sbom, 'blob', side_effect=overlay):
                    portable.create(stage, platform, REVISION, INVENTORY, simulated)
                self.compare(inventory.members(original), inventory.members(simulated.read_bytes()), platform)

    def compare(self, old, new, platform):
        linux = platform.startswith('linux-')
        self.assertNotIn(b'Copyright (c) 2017 Sean McArthur', b''.join(old.values()))
        self.assertNotIn(portable.CREDIT_PATH, old)
        self.assertEqual(new.pop(portable.CREDIT_PATH), (portable.ROOT / portable.CREDIT_FILE).read_bytes())
        guide = new.pop('NOTICE.txt')
        self.assertIn(portable.CREDIT_PATH.encode(), guide)
        self.assertEqual(portable.LGPL_PATH.encode() in guide, linux)
        self.assertNotIn(b'KWin blur', old.pop('NOTICE.txt'))
        manifest = json.loads(new.pop('manifest.json'))
        sections = manifest.pop('additionalSourceCredits')
        self.assertEqual(sections['path'], portable.CREDIT_PATH)
        self.assertEqual(len(sections['sections']), 40 if linux else 31)
        self.assertEqual(manifest['notices'].pop(portable.CREDIT_PATH), portable.CREDIT_SHA)
        self.assertEqual(manifest, json.loads(old.pop('manifest.json')))
        current = json.loads(new.pop('portable.spdx.json'))
        prior = json.loads(old.pop('portable.spdx.json'))
        self.assertNotEqual(current.pop('documentNamespace'), prior.pop('documentNamespace'))
        expected = {portable.sbom.ident('Cargo', key): section for key, section in sections['sections'].items()}
        for entry in current['packages']:
            if entry['SPDXID'] in expected:
                section = expected.pop(entry['SPDXID'])
                self.assertIn(portable.CREDIT_PATH + ', section ' + section, entry.pop('licenseComments'))
        self.assertFalse(expected)
        self.assertEqual(current, prior)
        self.assertEqual(new, old)
