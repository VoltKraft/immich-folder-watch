"""Hold both startup workers while the Linux editor has no display."""
import argparse
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time


STUB = r'''#!/usr/bin/python3 -I
from pathlib import Path
import json
import os
import sys
import time

root = Path.cwd()
action = sys.argv[-1]
if action == 'select-profile':
    (root/'editor.pid').write_text(str(os.getppid()))
    print(json.dumps({'path': str(root/'profile'), 'selection': None}))
    sys.exit(0)
assert action in ('describe', 'updates')
(root/(action + '.pid')).write_text(str(os.getpid()))
(root/action).write_text(str(os.getppid()))
deadline = time.monotonic() + 8
while not (root/(action + '.release')).exists():
    assert time.monotonic() < deadline
    time.sleep(0.01)
(root/(action + '.done')).write_text(str(os.getppid()))
print('{}')
'''


def verify(binary, first, last):
    with tempfile.TemporaryDirectory(prefix='ifw-startup-exit-') as name:
        work = Path(name)
        editor = work/'immich-folder-watch'
        shutil.copyfile(binary, editor)
        editor.chmod(0o700)
        worker = work/'immich-folder-watch-worker'
        worker.write_text(STUB)
        worker.chmod(0o700)
        (work/'profile').mkdir(mode=0o700)
        env = dict(PATH='/usr/bin:/bin', HOME=name, TMPDIR=name, XDG_RUNTIME_DIR=name, XDG_DATA_DIRS=name)

        def wait_for(marker):
            deadline = time.monotonic() + 5
            while not (work/marker).is_file():
                if time.monotonic() >= deadline:
                    raise AssertionError('Missing worker marker ' + marker)
                time.sleep(0.01)

        # Bound the entire private session even if the editor never drains.
        command = ['timeout', '--kill-after=2s', '15s', 'dbus-run-session', '--',
                   str(editor), '--profile', str(work/'profile')]
        with (work/'log').open('wb') as log:
            with subprocess.Popen(command, cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT) as app:
                try:
                    for action in (first, last):
                        wait_for(action)
                    # The done marker precedes process exit. Wait for the
                    # actual first child before testing the second one.
                    child = os.pidfd_open(int((work/(first + '.pid')).read_text()))
                    try:
                        (work/(first + '.release')).touch()
                        if not select.select([child], [], [], 5)[0]:
                            raise AssertionError('The released worker did not exit')
                    finally:
                        os.close(child)
                    held = app.poll() is None
                finally:
                    for action in (first, last):
                        (work/(action + '.release')).touch()
                    code = app.wait(timeout=10)
        wait_for(last + '.done')
        parent = (work/'editor.pid').read_text()
        assert held and all((work/(action + suffix)).read_text() == parent
                            for action in (first, last) for suffix in ('', '.done')), (
            'The editor exited before the startup workers finished')
        assert code == 1 and b'WinitEventLoop' in (work/'log').read_bytes()
        print('Held', last, 'until release, then observed the original window failure and exit 1')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    args = parser.parse_args()
    verify(args.editor, 'describe', 'updates')
    verify(args.editor, 'updates', 'describe')
