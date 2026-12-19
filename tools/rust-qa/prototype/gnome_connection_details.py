"""Read the latest failed and recovered check in the native GNOME Overview."""
import hashlib
import json
import re
import subprocess
import time

import connection_details as details
from gnome_logs import invoke


def verify(app, exe, profile, peer, media, recovered, output, ui, nodes):
    from gi.repository import Atspi, GLib

    def read(reachable):
        try:
            tree = nodes()
            frame = next((item for item in tree if item.get_role_name() == 'frame' and item.get_process_id() == app.pid), None)
            if frame is None:
                return None
            viewport = Atspi.Component.get_extents(frame, Atspi.CoordType.WINDOW)
            names = []
            for item in tree:
                if item.get_role_name() == 'label' and item.get_process_id() == app.pid:
                    bounds = Atspi.Component.get_extents(item, Atspi.CoordType.WINDOW)
                    if (bounds.width > 0 and bounds.height > 0 and viewport.x <= bounds.x
                            and viewport.y <= bounds.y and bounds.x + bounds.width <= viewport.x + viewport.width
                            and bounds.y + bounds.height <= viewport.y + viewport.height):
                        names.append(item.get_name())
        except GLib.Error:
            return None
        if any(secret in name for secret in (details.KEY, details.PRIVATE_BODY) for name in names):
            raise AssertionError('The Overview exposed private connection data')
        status = 'Server erreichbar' if reachable else 'Server nicht erreichbar'
        other = 'Server nicht erreichbar' if reachable else 'Server erreichbar'
        errors = [name for name in names if name.startswith('server-info: ')]
        clock = [match[1] for name in names if (match := re.fullmatch(r'Zuletzt geprüft: (\d\d:\d\d:\d\d)', name))]
        expected = [] if reachable else ['server-info: HTTP 503']
        if status in names and other not in names and errors == expected and len(clock) == 1:
            return dict(status=status, checked=clock[0], errors=errors)
        return None

    def observe(healthy, label):
        state = ui.wait(lambda: read(healthy), label, 50)
        # A check time stays fixed between probes, even while the desktop clock advances.
        time.sleep(2.2)
        if read(healthy) != state:
            raise AssertionError('The Overview did not retain the last completed probe time')
        return state

    pid = ui.wait(ui.worker_pid, 'the ordinary editor watcher')
    ui.click('Übersicht')
    try:
        failed = observe(False, 'the localized failed check before any transfer')
    except RuntimeError:
        ui.snapshot('missingFailedConnection')
        raise
    ui.snapshot('failedConnection')
    recovered.touch()
    healthy = observe(True, 'the recovered connection on the original Overview')
    ui.snapshot('recoveredConnection')
    if ui.worker_pid() != pid:
        raise AssertionError('The original watcher was replaced during recovery')
    ui.click('Beenden')
    if app.wait(timeout=12) != 0:
        raise AssertionError('The ordinary editor did not quit successfully')
    result = details.verify(lambda verb: invoke(exe, profile, verb), profile, peer, media, failed, healthy)
    result.update(sourceRevision=exe.with_name('REVISION.txt').read_text().strip(),
                  gnome=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                  protocol='Wayland', language='de', editorPid=app.pid, watcherPid=pid,
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (exe, exe.with_name('immich-folder-watch-worker'))})
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
