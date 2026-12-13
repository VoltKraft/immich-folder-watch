"""Verify that unchanged rows cannot hide duplicate transfers."""
from copy import deepcopy
import unittest

from gnome_trial import verify_history


class HistoryTests(unittest.TestCase):
    def setUp(self):
        requests, phases = [], {}
        self.report = dict(transfers=requests, phases=phases)
        rows = []
        for i, (phase, name) in enumerate((
                ('initial-grant', 'camera.png'), ('same-grant-control', 'before-edit.png'),
                ('changed-to-direct', 'after-edit.png'), ('direct-reopened', 'after-reopen.png'))):
            requests.append(dict(method='POST', name=name, status=201, id=i, sha256=name))
            rows.append(dict(relative_path=name, rowid=i+1, asset_id=i))
            folder = 'grant' if i < 2 else 'direct'
            phases[phase] = dict(rows=[dict(r, source_path=folder) for r in rows], transferCount=len(requests),
                                 files={name:dict(sha256=name)})

    def test_only_the_new_original_was_sent(self):
        verify_history(self.report)

    def test_repeated_original_or_changed_history(self):
        for field in ('extra-read', 'extra-post', 'wrong-asset', 'wrong-bytes', 'replaced-row'):
            report = deepcopy(self.report)
            final = report['phases']['direct-reopened']
            if field.startswith('extra'):
                report['transfers'].append(dict(method='GET' if field == 'extra-read' else 'POST'))
                final['transferCount'] += 1
            elif field == 'replaced-row':
                final['rows'][0]['rowid'] += 100
            else:
                report['transfers'][-1]['id' if field == 'wrong-asset' else 'sha256'] = 'another'
            with self.subTest(field=field), self.assertRaises(AssertionError):
                verify_history(report)
