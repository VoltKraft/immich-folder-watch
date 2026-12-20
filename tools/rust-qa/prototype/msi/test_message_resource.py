"""Portable controls for the single-message resource and the paired installer receipts."""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import candidate
import offline_msi_private
from test_candidate import inputs, REVISION


class EventResource(unittest.TestCase):
    def setUp(self):
        self.builder = candidate.MESSAGE
        self.source = subprocess.check_output(['git', 'show', 'HEAD:' + self.builder['SOURCE']], cwd=candidate.ROOT)

    def test_exact_unicode_record_and_null_header(self):
        raw = self.builder['resource'](self.source)
        self.assertEqual(len(raw), 100)
        self.assertEqual(struct.unpack_from('<IIHHHHIHHII', raw), (0, 32, 65535, 0, 65535, 0, 0, 0, 0, 0, 0))
        self.assertEqual(struct.unpack_from('<IIHHHHIHHII', raw, 32), (36, 32, 65535, 11, 65535, 1, 0, 0, 0x409, 0, 0))
        self.assertEqual(struct.unpack_from('<4I2H', raw, 64), (1, 1, 1, 16, 20, 1))
        self.assertEqual(raw[84:].decode('utf-16-le'), '%1%0\r\n\0\0')

    def test_unreviewed_template_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'original message source'):
            self.builder['resource'](self.source.replace(b'%1%0', b'%2%0'))

    def test_resource_is_the_only_link_input_on_both_targets(self):
        for arch, target in candidate.TARGETS.items():
            self.assertEqual(self.builder['command'](target),
                             ['rust-lld.exe', '-flavor', 'link', '/nologo', '/dll', '/noentry', '/nodefaultlib',
                              '/machine:' + arch, '/timestamp:0', '/manifest:no',
                              '/out:ImmichFolderWatchMessages.dll', 'Messages.res'])

    def test_new_recipe_rejects_stale_sdk_or_modified_resource(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            inputs(folder, 'x64')
            path = folder / 'message-resource/compiler.json'
            record = json.loads(path.read_bytes())
            for key, value in [('tools', {**record['tools'], 'mc.exe': {}}), ('commands', [['rc.exe']]),
                               ('resource', dict(record['resource'], size=99)), ('windowsSdkVersion', '10.0')]:
                path.write_text(json.dumps({**record, key: value}))
                with self.subTest(key=key), tempfile.TemporaryDirectory() as stage, \
                        patch.object(candidate.subprocess, 'check_output', side_effect=[REVISION, 'false', '100']), \
                        self.assertRaisesRegex(ValueError, 'Message resource'):
                    candidate.prepare(folder, Path(stage), 'x64', REVISION)

    def test_rebuild_uses_the_package_checkouts_tool_set(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            inputs(folder, 'x64')
            with patch.object(candidate, 'MESSAGE', {}), self.assertRaisesRegex(ValueError, 'Unexpected message tools'):
                offline_msi_private.rebuild_messages(folder, folder, {})
            (folder / 'message-resource/compiler.json').write_text(json.dumps(dict(
                tools=dict.fromkeys(offline_msi_private.offline.MESSAGE_TOOLS))))
            with self.assertRaisesRegex(ValueError, 'Unexpected message tools'):
                offline_msi_private.rebuild_messages(folder, folder, {})
