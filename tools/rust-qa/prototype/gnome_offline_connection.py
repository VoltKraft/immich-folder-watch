"""Use the saved connection button while a running watcher's source is detached."""
import hashlib
import threading

from gnome_logs import invoke
from worker_flow import KEY, PHOTO


def verify(app, exe, peer, url, profile, media, ui, mode):
    previous = mode == 'offline-folder-control'
    ui.type_field('Local folder', str(media))
    ui.select('Synchronization mode', 'Upload all files')
    ui.type_field('Immich album', '')
    ui.click('Connection')
    ui.type_field('Immich API URL', url)
    ui.type_field('API key', KEY)
    ui.click('Allow an unencrypted HTTP connection')
    ui.click('Save and apply')
    ui.control('Connection verified and configuration applied', ('label',))
    watcher = ui.wait(ui.worker_pid, 'watcher after saving the connection')
    yaml = profile / 'active/config.yaml'
    original = yaml.read_bytes()
    revision = invoke(exe, profile, 'describe')['revision']

    def probes():
        return sum(line.startswith('PATCH /api/albums/not-a-valid-id ')
                   for line in peer.http_log.read_text().splitlines())

    def check(summary):
        first = probes()
        ui.click('Check saved connection')
        ui.wait(lambda: probes() == first + 1, 'last permission probe reached the private server')
        ui.control(summary, ('label',))
        assert ui.worker_pid() == watcher and yaml.read_bytes() == original

    success = 'Connection check passed'
    check(success)
    detached = media.with_name('offline-source')
    media.rename(detached)
    try:
        initial = probes()
        if previous:
            ui.click('Check saved connection')
            ui.control('watch.sources[0].path does not exist: ' + str(media), ('label',))
            assert probes() == initial
        else:
            check(success)
            gate = threading.Event()
            gate.set()
            peer.permission_gate = threading.Event(), gate, 403
            check('Connection check passed with warnings')
            ui.click('Last permission check')
            ui.control('album.update · Failed', ('label',))
            del peer.permission_gate
        offline_probes = probes() - initial
        assert not media.exists() and ui.worker_pid() == watcher and yaml.read_bytes() == original
    finally:
        detached.rename(media)
    check(success)
    (media / 'reattached.jpg').write_bytes(PHOTO)
    ui.wait(lambda: peer.uploads == [PHOTO], 'original sent once by the existing watcher', 40)
    assert ui.worker_pid() == watcher and invoke(exe, profile, 'describe')['revision'] == revision
    ui.click('Quit')
    assert app.wait(timeout=15) == 0
    reopened = ui.relaunch()
    next_watcher = ui.wait(ui.worker_pid, 'watcher after reopening')
    assert next_watcher != watcher
    ui.click('Overview')
    ui.control('0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed', ('label',))
    ui.click('Quit')
    assert reopened.wait(timeout=15) == 0 and peer.uploads == [PHOTO] and yaml.read_bytes() == original
    return dict(previous=previous, permissionProbesWhileDetached=offline_probes,
                revision=revision, watcher=watcher, reopenedWatcher=next_watcher,
                uploadsAfterReattachment=[hashlib.sha256(body).hexdigest() for body in peer.uploads])
