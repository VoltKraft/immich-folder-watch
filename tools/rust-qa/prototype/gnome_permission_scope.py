"""Compare one denied permission across two ordinary GNOME editor drafts."""
from contextlib import closing
import hashlib
import sqlite3
import threading
import time

from gnome_logs import invoke
from worker_flow import KEY


PROBES = {
    'cleanup-read': ('asset.read', 'POST', '/api/search/metadata',
                     'Read assets is not permitted for this API key.', 'Dieser API-Schlüssel darf Dateien nicht lesen.'),
    'cleanup-download': ('asset.download', 'GET', '/api/assets/not-a-valid-id/original',
                         'Download assets is not permitted for this API key.', 'Dieser API-Schlüssel darf Dateien nicht herunterladen.'),
    'album': ('album.update', 'PATCH', '/api/albums/not-a-valid-id',
              'Update albums is not permitted for this API key.', 'Dieser API-Schlüssel darf Alben nicht aktualisieren.'),
}


def verify(app, exe, peer, url, profile, media, ui, mode):
    cleanup = mode in ('cleanup-read', 'cleanup-download')
    explained = cleanup or mode == 'explained'
    permission, method, path, reason_en, reason_de = PROBES[mode if cleanup else 'album']
    peer.permission_probe = method, path
    checkbox = 'Permanently delete local files after verified upload'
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
        return sum(line == f'{method} {path} 403 {len(KEY)} True'
                   for line in peer.http_log.read_text().splitlines()) if peer.http_log.exists() else 0

    def labels():
        from gi.repository import GLib

        def read():
            try:
                return ordered_labels()
            except GLib.Error:
                # AT-SPI may invalidate a node between enumeration and
                # reading its role. Repeat only this read, never the action.
                return None

        return ui.wait(read, 'permission labels in reading order')

    def ordered_labels():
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
        row = f'{permission} · {state}'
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
        # Match the explanation adjacent to this row, including a denial mid-list.
        following = lines[lines.index(row) + 1:]
        scope = ('Für diese Einstellungen erforderlich' if required else 'Für diese Einstellungen optional') if de else (
            'Required for these settings' if required else 'Optional for these settings')
        reason = reason_de if de else reason_en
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
        ui.wait(lambda: denied() > before, f'HTTP 403 for {permission}')
        ui.wait(lambda: not ui.active_check(), 'permission checker to exit')
        report(*args, **kwargs)

    def mapping():
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
            return db.execute('SELECT relative_path, asset_id FROM sync_entries').fetchall()

    def assert_saved():
        saved = invoke(exe, profile, 'describe')
        source, = saved['sources']
        assert source['mode'] == 'uploadAll' and not source['albumName'] and source['path'] == str(media)
        if cleanup:
            assert source['deleteAfterUpload'] is False
        return yaml.read_bytes()

    def set_required(required):
        ui.click('Folders')
        if cleanup:
            assert ui.checked(checkbox) != required
            ui.click(checkbox)
            ui.wait(lambda: ui.checked(checkbox) == required, 'changed local deletion setting')
        else:
            ui.select('Synchronization mode', 'Bidirectional sync' if required else 'Upload all files')

    def optional_german():
        ui.click('Settings')
        ui.select('Language', 'Deutsch')
        ui.click('Verbindung')
        check_now('Geänderte Verbindung prüfen', 'optionalGerman', False, de=True)
        ui.click('Einstellungen')
        ui.select('Sprache', 'English')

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
    if not cleanup:
        optional_german()
    set_required(True)
    if not cleanup:
        ui.type_field('Immich album', 'Required album')
    ui.click('Connection')
    if cleanup:
        ui.control('Permissions have not been checked for these settings', ('label',))
    check_now('Check edited connection', 'requiredEdited', True)
    if cleanup:
        # The checkbox is still the only difference from the saved profile.
        check_now('Save and apply', 'requiredApply', True)
        ui.control('Unsaved changes', ('label',))
        assert ui.worker_pid() == first_watcher and assert_saved() == stored
        assert mapping() == expected_mapping and photo.read_bytes() == content

    # Release the previous denial only after the permission has become optional again.
    entered, finish = threading.Event(), threading.Event()
    peer.permission_gate = entered, finish, 403
    before = denied()
    ui.click('Check edited connection')
    try:
        assert entered.wait(4)
        set_required(False)
        ui.click('Connection')
        ui.control('Permissions have not been checked for these settings', ('label',))
    finally:
        finish.set()
        peer.permission_gate = threading.Event(), resumed, 403
    ui.wait(lambda: denied() > before and not ui.active_check(), 'late request for the previous draft')
    time.sleep(.35)
    ui.control('Permissions have not been checked for these settings', ('label',))
    current = labels()
    assert not any(line.startswith(('Connection check ', permission + ' · ')) for line in current), current
    check_now('Check edited connection', 'optionalAfterLateRequired', False)

    if cleanup:
        optional_german()
    set_required(True)
    ui.click('Settings')
    ui.select('Language', 'Deutsch')
    ui.click('Verbindung')
    check_now('Geänderte Verbindung prüfen', 'requiredGerman', True, de=True)
    before = denied()
    ui.click('Speichern und übernehmen')
    ui.wait(lambda: denied() > before and not ui.active_check(), f'rejected Apply requiring {permission}')
    ui.control('Ungespeicherte Änderungen', ('label',))
    if explained:
        report('requiredApplyGerman', True, de=True)
    assert ui.worker_pid() == first_watcher and assert_saved() == stored
    assert mapping() == expected_mapping and photo.read_bytes() == content
    ui.click('Beenden')
    ui.click('Verwerfen und beenden')
    assert app.wait(timeout=12) == 0
    before_restart = denied()
    app = ui.relaunch()
    restarted = ui.wait(ui.worker_pid, 'ordinary restart of the saved, permitted upload-only folder')
    assert restarted != first_watcher
    ui.control('0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed', ('label',))
    ui.click('Connection')
    report('savedAfterRestart', False)
    if cleanup:
        assert denied() > before_restart
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    assert assert_saved() == stored and mapping() == expected_mapping and photo.read_bytes() == content
    assert peer.uploads == [content] and not peer.assignments
    result = dict(mode=mode, checks=checked, optionalApplyMessage=apply_text, lateRequiredFailureCleared=True,
                  requiredApplyPreservedWatcherAndYaml=True,
                  savedConfigurationSha256=hashlib.sha256(stored).hexdigest(),
                  uploadedOriginals=len(peer.uploads), membershipWrites=len(peer.assignments),
                  reopenedMapping=expected_mapping, uploadBytesSha256=hashlib.sha256(content).hexdigest(),
                  watcherPids=[first_watcher, restarted])
    if cleanup:
        refusals = [line for line in peer.http_log.read_text().splitlines() if ' 403 ' in line]
        assert len(refusals) == denied() > 0, refusals
        result.update(deniedPermission=permission, deniedProbe=f'{method} {path}', deniedRequests=len(refusals),
                      cleanupOnlyEdit=True, savedDeleteAfterUpload=False, modeAfterRestart='uploadAll')
    else:
        result['deniedAlbumUpdateRequests'] = denied()
    return result
