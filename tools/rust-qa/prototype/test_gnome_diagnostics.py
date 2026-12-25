import tempfile
import unittest
from pathlib import Path

from gnome_diagnostics import diagnostics


class DiagnosticPrivacy(unittest.TestCase):
    def test_only_known_locations_and_constant_labels(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / 'private-session.log').write_text(
                '  File "/tmp/sensitive/gnome_desktop.py", line 203, in sensitive\n'
                '  File "/tmp/sensitive/gnome_three_modes.py", line 91, in sensitive\n'
                '  File "/app/key.py", line 9, in private\n'
                'AssertionError: API key sensitive\n'
                'cannot open display: sensitive\n')
            (folder / 'session.log').symlink_to('private-session.log')
            (folder / 'worker.log').write_text('bwrap: sensitive')
            self.assertEqual(list(diagnostics(folder)), [
                ('private-session.log', ['assertion failed', 'display unavailable', 'gnome_desktop.py line 203',
                                         'gnome_three_modes.py line 91'])
            ])


if __name__ == '__main__':
    unittest.main()
