"""Host-only package pins for the three standard-console snapshot observers."""
from pathlib import Path
import runpy


REVISION = 'd0e8d92e854256ad7416fcade700aa41049c9293'
PACKAGE = '46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b'
PAIR = {'immich-folder-watch.exe': '9ca34d410d71216da2b5d1726f4ce621577dfbef13825fc96757af8f5befaf83',
        'immich-folder-watch-worker.exe': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342'}


def check_package(revision, package, entries):
    if revision != REVISION:
        control = runpy.run_path(str(Path(__file__).with_name('clock_notifications.py')))
        control['check_package'](revision, package, entries)
        return
    if package != PACKAGE or any(entries.get(name) != expected for name, expected in PAIR.items()):
        raise ValueError('Expected the original d0e8d92e x64 desktop and worker.')
