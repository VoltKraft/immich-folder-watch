"""Synthetic receipt and helper checks. No GNOME desktop or package is launched."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import gnome_release_link as link


class ReleaseLink(unittest.TestCase):
    def setUp(self):
        settings = hashlib.sha256(b'empty test profile').hexdigest()
        revision, files = next(iter(link.PACKAGES.items()))
        self.inputs = dict(revision=revision, files=files.copy(), settings=settings)
        self.result = dict(
            inputs=copy.deepcopy(self.inputs), desktop='GNOME Shell 51.2', protocol='Wayland', interfaces=['lo'],
            label='Open project releases', editorPid=123, beforeClick=0,
            receiverSha256=hashlib.sha256(link.RECEIVER).hexdigest(),
            pointer=dict(buttonBounds=[10, 20, 100, 20],
                         clicks=[dict(point=[60, 30], button=272, state=s) for s in (1, 0)]),
            opens=[dict(parent=123, pid=144, arguments=['https://github.com/VoltKraft/immich-folder-watch/releases'])],
            settingsBefore=settings, settingsAfter=settings, exit=0)

    def test_receipt(self):
        for revision, files in link.PACKAGES.items():
            inputs = dict(self.inputs, revision=revision, files=files.copy())
            link.verify(dict(self.result, inputs=inputs), inputs)

    def test_wrong_package_even_with_matching_receipt(self):
        other = next(k for k in link.PACKAGES if k != self.inputs['revision'])
        for field, value in (('revision', 'f'*40), ('revision', other), ('files', dict(self.inputs['files'], other='0'*64))):
            with self.subTest(field=field), self.assertRaises(ValueError):
                inputs = dict(self.inputs, **{field: value})
                link.verify(dict(self.result, inputs=inputs), inputs)

    def test_wrong_session_action_or_outcome(self):
        call = self.result['opens'][0]
        for key, value in (
            ('desktop', 'other'), ('protocol', 'X11'), ('interfaces', ['lo', 'eth0']),
            ('label', 'Check for updates'), ('beforeClick', 1), ('receiverSha256', '0'*64),
            ('opens', []), ('opens', [call, call]), ('opens', [dict(call, parent=99)]),
            ('opens', [dict(call, arguments=[link.URL, 'extra'])]),
            ('opens', [dict(call, arguments=[link.URL+'/tag/old'])]),
            ('settingsAfter', '0'*64), ('exit', 1),
        ):
            with self.subTest(field=key, value=value), self.assertRaises(ValueError):
                link.verify(dict(self.result, **{key: value}), self.inputs)

    def test_wrong_click(self):
        pointer = self.result['pointer']
        down, up = pointer['clicks']
        for clicks in ([], [down], [up, down], [dict(down, button=273), up], [down, dict(up, point=[0, 0])]):
            with self.subTest(clicks=clicks), self.assertRaises(ValueError):
                link.verify(dict(self.result, pointer=dict(pointer, clicks=clicks)), self.inputs)

    def test_receiver_records_process_and_unchanged_argv(self):
        with tempfile.TemporaryDirectory() as name:
            helper = Path(name)/'xdg-open'
            helper.write_bytes(link.RECEIVER)
            for args in ([link.URL], ['one value', 'two']):
                subprocess.run([sys.executable, '-IB', helper, *args], env={'HOME': name},
                               cwd=name, check=True, timeout=5)
            calls = [json.loads(row) for row in (Path(name)/'opens.jsonl').read_bytes().splitlines()]
            self.assertEqual([x['arguments'] for x in calls], [[link.URL], ['one value', 'two']])
            self.assertTrue(all(x['parent'] == os.getpid() and x['pid'] != os.getpid() for x in calls))


if __name__ == '__main__':
    unittest.main()
