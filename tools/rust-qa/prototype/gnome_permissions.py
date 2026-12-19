"""Native GNOME observations of permission rows for successive private editor drafts."""
import threading
import time

from worker_flow import KEY


def verify_draft(app, peer, url, profile, media, ui, atspi):
    heading = 'Last permission check'
    insecure = 'Allow an unencrypted HTTP connection'
    empty = 'Permissions have not been checked for these settings'
    observations = {}
    cleared = {}

    def checked_inputs():
        return sum(line.startswith('PATCH /api/albums/not-a-valid-id ')
                   for line in peer.http_log.read_text().splitlines())

    def passed_rows():
        def passed():
            return [n.get_name() for n in ui.nodes() if n.get_role_name() == 'label'
                    and n.get_name().endswith(' · Passed')]
        rows = passed()
        if not rows and any(n.get_name() == heading for n in ui.nodes()):
            ui.click(heading)
            rows = passed()
        return rows

    def verify(label):
        before = checked_inputs()
        ui.click(label)
        ui.wait(lambda: checked_inputs() == before + 1, 'all permission probes at the private peer')
        ui.control('Connection check passed', ('label',), prefix=True)
        rows = passed_rows()
        assert 'asset.upload · Passed' in rows, rows
        return rows

    def current_labels():
        return [n.get_name() for n in ui.nodes() if n.get_role_name() == 'label']

    def observe_edit(case, *, accepted=True):
        rows = passed_rows()
        labels = current_labels()
        old_status = any(
            message.startswith(('Immich did not accept', 'Connection check failed', 'Connection check passed'))
            for message in labels)
        observations[case] = {'editAccepted': accepted, 'visiblePassedRows': len(rows),
                              'emptyState': empty in labels, 'previousStatusVisible': old_status}
        cleared[case] = accepted and empty in labels and not rows and not old_status

    def change_during_check(action, status, edit=True):
        entered, resume = threading.Event(), threading.Event()
        peer.permission_gate = entered, resume, status
        before = checked_inputs()
        try:
            ui.click(action)
            assert entered.wait(4), 'The last permission probe did not reach the peer'
            checkbox = ui.control(insecure, ('check box',))
            assert checkbox.get_state_set().contains(atspi.StateType.CHECKED)
            if edit:
                atspi.Action.do_action(checkbox, 0)
                time.sleep(.25)
            changed = not ui.control(insecure, ('check box',)).get_state_set().contains(atspi.StateType.CHECKED)
        finally:
            resume.set()
            peer.permission_gate = None
        ui.wait(lambda: checked_inputs() == before + 1, 'delayed permission probe completed')
        # The last probe has returned. Wait for its process and the desktop receiver to finish.
        ui.wait(lambda: not ui.active_check(), 'desktop checker subprocess exited')
        time.sleep(.35)
        return changed

    ui.type_field('Local folder', str(media))
    ui.type_field('Immich album', '')
    ui.click('Connection')
    ui.type_field('Immich API URL', url)
    ui.type_field('API key', KEY)
    ui.click(insecure)
    ui.click('Save and apply')
    ui.control('Connection verified and configuration applied', ('label',))
    watcher = ui.wait(ui.worker_pid, 'saved watcher')
    stored = (profile / 'active/config.yaml').read_bytes()
    initial = verify('Check saved connection')
    ui.click('Overview')
    ui.click('Connection')
    assert passed_rows() == initial, 'Navigation removed a current permission report'

    accepted = change_during_check('Check saved connection', 200)
    observe_edit('lateSavedSuccess', accepted=accepted)
    if accepted:
        ui.click(insecure)
    ui.click('Folders')
    ui.click('Include subfolders')
    ui.click('Connection')
    verify('Check edited connection')
    ui.click('Folders')
    ui.click('Include subfolders')
    ui.click('Connection')
    assert passed_rows() == initial, 'Unrelated recursion edit removed a current permission report'
    ui.type_field('Immich API URL', url.replace('127.0.0.1', 'localhost'))
    observe_edit('serverUrl')
    before = checked_inputs()
    ui.click('Check edited connection')
    ui.control('Enter the API key for the new server URL on the Connection tab.', ('label',))
    assert checked_inputs() == before and ui.worker_pid() == watcher
    assert (profile / 'active/config.yaml').read_bytes() == stored
    ui.click('Overview')
    ui.control('Monitoring uses the saved settings.', ('label',))
    ui.control(url, ('label',))
    ui.control('Watched folders: 1', ('label',))
    assert url.replace('127.0.0.1', 'localhost') not in current_labels()
    ui.click('Stop watching and reload saved profile')
    ui.control('Monitoring will stay paused after reloading.', ('label',))
    ui.click('Keep editing')
    assert ui.worker_pid() == watcher
    ui.click('Connection')
    assert atspi.Text.get_text(ui.control('Immich API URL', ('entry', 'text')), 0, -1) == url.replace('127.0.0.1', 'localhost')
    ui.type_field('API key', KEY)
    verify('Check edited connection')
    ui.type_field('API key', KEY + '-different')
    observe_edit('replacementKey')
    ui.type_field('API key', KEY)
    verify('Check edited connection')
    ui.click(insecure)
    observe_edit('allowInsecureHttp')
    ui.click(insecure)
    verify('Check edited connection')
    ui.click('Folders')
    ui.type_field('Immich album', 'synthetic')
    ui.click('Connection')
    observe_edit('albumRequirement')
    named_rows = verify('Check edited connection')
    checked_before_rename = checked_inputs()
    ui.click('Folders')
    field = ui.control('Immich album', ('entry', 'text'))
    ui.pointer(field)
    ui.wait(lambda: field.get_state_set().contains(atspi.StateType.FOCUSED), 'album field focus')
    # Appending keeps the album nonempty throughout this rename.
    ui.tap(0xff57)
    ui.tap(ord('2'))
    ui.wait(lambda: atspi.Text.get_text(field, 0, -1) == 'synthetic2', 'renamed album')
    ui.click('Connection')
    assert passed_rows() == named_rows and checked_inputs() == checked_before_rename
    ui.click('Folders')
    ui.select('Synchronization mode', 'Bidirectional sync')
    ui.click('Connection')
    observe_edit('syncRequirement')

    accepted = change_during_check('Check edited connection', 403)
    observe_edit('lateDraftFailure', accepted=accepted)
    if accepted:
        ui.click(insecure)
    change_during_check('Check edited connection', 403, edit=False)
    ui.control('Immich did not accept', ('label',), prefix=True)
    ui.type_field('API key', KEY + '-last-edit')
    observe_edit('priorFailedCheck')
    ui.type_field('API key', KEY)
    assert not change_during_check('Save and apply', 403), 'The UI edited a draft while applying it'
    ui.control('Immich did not accept', ('label',), prefix=True)
    assert ui.worker_pid() == watcher and (profile / 'active/config.yaml').read_bytes() == stored
    ui.click('Overview')
    ui.click('Stop watching')
    ui.control('Watching stopped', ('label',))
    assert ui.worker_pid() is None
    ui.click('Connection')
    assert not change_during_check('Save and apply', 403), 'The paused editor changed a draft while applying it'
    ui.control('Immich did not accept', ('label',), prefix=True)
    ui.click('Settings')
    ui.select('Language', 'Deutsch')
    ui.click('Verbindung')
    if any(line.startswith('Verbindungsprüfung fehlgeschlagen') for line in current_labels()):
        # A rejected Apply still describes this draft. Editing its credential invalidates it.
        ui.type_field('API-Schlüssel', KEY + '-localized-edit')
    cleared['localizedEmptyState'] = 'Berechtigungen für diese Einstellungen noch nicht geprüft' in current_labels()
    assert ui.worker_pid() is None
    assert (profile / 'active/config.yaml').read_bytes() == stored
    ui.click('Beenden')
    ui.click('Verwerfen und beenden')
    assert app.wait(timeout=10) == 0
    return {'previousPermissionRowsCleared': cleared, 'observations': observations, 'checkedControlsBeforeEdit': initial,
            'changedUrlRequiredExplicitKey': True, 'cancelReloadKeptWatcherAndDraft': True,
            'navigationRetainedCurrentReport': True, 'unrelatedEditRetainedReport': True,
            'nonemptyAlbumRenameRetainedReport': True,
            'checksKeptOriginalWatcherUntilExplicitStop': True, 'unchangedSavedConfiguration': True,
            'editingBlockedDuringApplyWhileWatchingAndPaused': True}
