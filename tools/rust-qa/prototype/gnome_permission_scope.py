"""Compare a denied album.update permission across two ordinary GNOME editor drafts."""
from contextlib import closing
import hashlib
import sqlite3
import threading
import time

from gnome_logs import invoke
from worker_flow import KEY


def verify(app, exe, peer, url, profile, media, ui, mode):
    explained = mode == 'explained'
    checked = {}
    yaml = profile / 'active/config.yaml'
    database = profile / 'active/sync-state.db'
    photo = media / 'optional-permission.jpg'
    content = b'private optional-permission original'
    photo.write_bytes(content)
    resumed = threading.Event()
    resumed.set()
    peer.permission_gate = threading.Event(), resumed, 403

    def denied():
        return sum(line.startswith('PATCH /api/albums/not-a-valid-id 403 ')
                   for line in peer.http_log.read_text().splitlines()) if peer.http_log.exists() else 0

    def labels():
        # Preserve native reading order across the horizontal heading/scope group and
        # its following description. Breadth-first traversal separates these siblings.
        pending = [node for node in ui.nodes() if node.get_role_name() == 'application']
        lines = []
        while pending:
            node = pending.pop()
            if node.get_role_name() == 'label':
                lines.append(node.get_name())
            pending.extend(child for i in reversed(range(node.get_child_count()))
                           if (child := node.get_child_at_index(i)) is not None)
        return lines

    def report(case, required, de=False):
        state = ('Fehlgeschlagen' if de else 'Failed')
        row = f'album.update · {state}'
        passed = ' · Erfolgreich' if de else ' · Passed'
        if required:
            title = 'Verbindungsprüfung fehlgeschlagen' if de else 'Connection check failed'
        elif explained:
            title = 'Verbindungsprüfung mit Warnungen abgeschlossen' if de else 'Connection check passed with warnings'
        else:
            title = 'Verbindungsprüfung erfolgreich' if de else 'Connection check passed'
        if not explained:
            title += ' · API-Schlüssel Erfolgreich' if de else ' · API key Passed'
        summary = ui.control(title, ('label',)).get_name()
        if row not in labels():
            ui.click('Letzte Berechtigungsprüfung' if de else 'Last permission check')
        ui.control(row, ('label',))
        lines = labels()
        passed_rows = [line for line in lines if line.endswith(passed)]
        assert len(set(passed_rows)) == 9, passed_rows
        # The denied row is the last probe. Look next to that row rather than accepting
        # a scope or reason belonging to a different permission earlier in the list.
        following = lines[lines.index(row) + 1:]
        scope = ('Für diese Einstellungen erforderlich' if required else 'Für diese Einstellungen optional') if de else (
            'Required for these settings' if required else 'Optional for these settings')
        reason = ('Dieser API-Schlüssel darf Alben nicht aktualisieren.' if de
                  else 'Update albums is not permitted for this API key.')
        assert (scope in following[:2]) == explained, (scope, following)
        assert (reason in following[:2]) == explained, following
        checked[case] = dict(summary=summary, row=row, passedPermissions=len(set(passed_rows)),
                             scope=scope if explained else None, reason=reason if explained else None)
        if explained:
            if required:
                status = 'Berechtigungen (Fehlgeschlagen)' if de else 'Permissions (Failed)'
                effect = ('Eine erforderliche Berechtigung fehlt oder konnte nicht geprüft werden. '
                          'Diese Einstellungen können nicht übernommen werden.' if de else
                          'A required permission is missing or could not be verified. These settings cannot be applied.')
            else:
                status = 'Berechtigungen (Warnung)' if de else 'Permissions (Warning)'
                effect = ('Diese Einstellungen können übernommen werden. Einige optionale Berechtigungen fehlen '
                          'oder konnten nicht geprüft werden.' if de else
                          'These settings can be applied. Some optional permissions are missing or could not be verified.')
            ui.control(status, ('label',))
            ui.control(effect, ('label',))
            checked[case].update(permissionStatus=status, effect=effect)

    def check_now(button, *args, **kwargs):
        before = denied()
        ui.click(button)
        ui.wait(lambda: denied() > before, 'HTTP 403 on the last permission probe')
        ui.wait(lambda: not ui.active_check(), 'permission checker to exit')
        report(*args, **kwargs)

    def mapping():
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
            return db.execute('SELECT relative_path, asset_id FROM sync_entries').fetchall()

    def assert_saved():
        saved = invoke(exe, profile, 'describe')
        source, = saved['sources']
        assert source['mode'] == 'uploadAll' and not source['albumName'] and source['path'] == str(media)
        return yaml.read_bytes()

    ui.type_field('Local folder', str(media))
    ui.select('Synchronization mode', 'Upload all files')
    ui.type_field('Immich album', '')
    ui.click('Connection')
    ui.type_field('Immich API URL', url)
    ui.type_field('API key', KEY)
    ui.click('Allow an unencrypted HTTP connection')
    check_now('Check edited connection', 'optionalEdited', False)
    before = denied()
    ui.click('Save and apply')
    apply_text = 'Configuration applied with permission warnings' if explained else 'Connection verified and configuration applied'
    ui.control(apply_text, ('label',))
    first_watcher = ui.wait(ui.worker_pid, 'watcher after accepted optional failure')
    ui.wait(lambda: peer.uploads == [content], 'original uploaded with the limited test key')
    expected_mapping = [(photo.name, 'synthetic-photo-id')]
    ui.wait(lambda: mapping() == expected_mapping, 'committed upload mapping')
    assert denied() > before
    stored = assert_saved()
    if explained:
        report('optionalApply', False)
    check_now('Check saved connection', 'optionalSaved', False)
    ui.click('Settings')
    ui.select('Language', 'Deutsch')
    ui.click('Verbindung')
    check_now('Geänderte Verbindung prüfen', 'optionalGerman', False, de=True)
    ui.click('Einstellungen')
    ui.select('Sprache', 'English')

    ui.click('Folders')
    ui.select('Synchronization mode', 'Bidirectional sync')
    ui.type_field('Immich album', 'Required album')
    ui.click('Connection')
    check_now('Check edited connection', 'requiredEdited', True)

    # Release the previous bidirectional result only after the editor has switched to
    # upload-only. A missing album.update is allowed in the new draft.
    entered, finish = threading.Event(), threading.Event()
    peer.permission_gate = entered, finish, 403
    before = denied()
    ui.click('Check edited connection')
    try:
        assert entered.wait(4)
        ui.click('Folders')
        ui.select('Synchronization mode', 'Upload all files')
        ui.click('Connection')
        ui.control('Permissions have not been checked for these settings', ('label',))
    finally:
        finish.set()
        peer.permission_gate = threading.Event(), resumed, 403
    ui.wait(lambda: denied() > before and not ui.active_check(), 'late request for the previous folder mode')
    time.sleep(.35)
    ui.control('Permissions have not been checked for these settings', ('label',))
    current = labels()
    assert not any(line.startswith(('Connection check ', 'album.update · ')) for line in current), current
    check_now('Check edited connection', 'optionalAfterLateRequired', False)

    ui.click('Folders')
    ui.select('Synchronization mode', 'Bidirectional sync')
    ui.click('Settings')
    ui.select('Language', 'Deutsch')
    ui.click('Verbindung')
    check_now('Geänderte Verbindung prüfen', 'requiredGerman', True, de=True)
    before = denied()
    ui.click('Speichern und übernehmen')
    ui.wait(lambda: denied() > before and not ui.active_check(), 'rejected Apply with a named bidirectional folder')
    ui.control('Ungespeicherte Änderungen', ('label',))
    if explained:
        report('requiredApplyGerman', True, de=True)
    assert ui.worker_pid() == first_watcher and assert_saved() == stored
    ui.click('Beenden')
    ui.click('Verwerfen und beenden')
    assert app.wait(timeout=12) == 0
    app = ui.relaunch()
    restarted = ui.wait(ui.worker_pid, 'ordinary restart of the saved, permitted upload-only folder')
    assert restarted != first_watcher
    ui.control('0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed', ('label',))
    ui.click('Connection')
    report('savedAfterRestart', False)
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    assert assert_saved() == stored and mapping() == expected_mapping and photo.read_bytes() == content
    assert peer.uploads == [content] and not peer.assignments
    return dict(mode=mode, checks=checked, optionalApplyMessage=apply_text, lateRequiredFailureCleared=True,
                deniedAlbumUpdateRequests=denied(), requiredApplyPreservedWatcherAndYaml=True,
                savedConfigurationSha256=hashlib.sha256(stored).hexdigest(),
                uploadedOriginals=len(peer.uploads), membershipWrites=len(peer.assignments),
                reopenedMapping=expected_mapping, uploadBytesSha256=hashlib.sha256(content).hexdigest(),
                watcherPids=[first_watcher, restarted])
