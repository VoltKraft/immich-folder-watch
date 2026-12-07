"""Observe Socket.IO connection history during real album downloads in the GNOME editor."""
import json
import sqlite3
import subprocess
import time
from contextlib import closing

from gnome_logs import invoke, viewer_contents
from gnome_named_mirror import digest, publish
from immich_server import PERMISSIONS, SERVER, create_api_keys, disposable_server, png


CONNECTED = 'Realtime connection established.'
UNAVAILABLE = 'Realtime connection unavailable. Periodic synchronization remains active.'
EVENT = 'Realtime event received.'
DISCONNECTED = 'Realtime connection disconnected.'


class AlbumTrial:
    def __init__(self, stack, exe, profile, media):
        _, self.api = stack.enter_context(disposable_server(low_memory=True))
        self.token, (self.scoped, self.all_access) = create_api_keys(self.api, PERMISSIONS, ['all'])
        self.album = 'Remote album'
        self.album_id = self.api.call('POST', '/albums', {'albumName': self.album},
                                      {'Authorization': 'Bearer ' + self.token})['id']
        self.exe, self.profile, self.media = exe, profile, media
        self.configure('Warning')

    def configure(self, level):
        draft = invoke(self.exe, self.profile, 'describe')
        draft.update(serverUrl=self.api.url, allowInsecureHttp=True,
                     apiKey=self.scoped if level == 'Warning' else self.all_access,
                     batchIntervalSeconds=120,
                     sources=[dict(path=str(self.media), mode='sync', albumName=self.album, extensions=['.png'])])
        draft['logging'].update(level=level, target='journald')
        invoke(self.exe, self.profile, 'save', draft)

    def lines(self):
        history = self.profile / 'active/activity'
        return [line for path in sorted(history.glob('*.log'))
                for line in path.read_text().splitlines() if ' Worker: Realtime ' in line]

    def mappings(self):
        uri = (self.profile/'active/sync-state.db').as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True)) as db:
            return dict(db.execute('SELECT relative_path, asset_id FROM sync_entries'))

    def run(self, app, ui, output, previous):
        records, expected_ids, history = [], {}, []
        prior = []
        for level in ('Warning', 'Information', 'Debug'):
            if records:
                self.configure(level)
                app = ui.relaunch(level + '-editor.log')
            watcher = ui.wait(ui.worker_pid, 'the packaged watcher')
            ui.control('Stop watching', ('button',))
            expected = []
            if level == 'Debug':
                expected.append(('Debug' if previous else 'Information', CONNECTED))
            elif not previous:
                expected.append((level, UNAVAILABLE if level == 'Warning' else CONNECTED))

            def matching(severity, text):
                return [line for line in self.lines()[len(prior):] if f'[{severity}] Worker: {text}' in line]

            for severity, text in expected:
                ui.wait(lambda: matching(severity, text), text, 30)
            donor = self.media.parent / (level + '.png')
            original = png()
            donor.write_bytes(original)
            started = time.monotonic()
            asset = publish(self.api, self.token, self.album_id, donor)
            expected_ids[donor.name] = asset
            received = self.media / donor.name
            ui.wait(lambda: received.exists() and received.read_bytes() == original and self.mappings() == expected_ids,
                    'original bytes and saved asset ID', 35)
            elapsed = time.monotonic() - started
            remote = self.api.call('GET', '/assets/' + asset + '/original',
                                   headers={'x-api-key': self.scoped}, raw=True)
            assert remote == original
            if level == 'Debug' and not previous:
                expected.append(('Debug', EVENT))
            baseline = self.lines()[len(prior):]
            if not expected:
                assert not baseline, baseline
            shown = []
            if expected:
                ui.click('Open logs')
                frame = ui.control('Session log', ('frame',))
                for severity, text in expected:
                    line = ui.wait(lambda: next(iter(matching(severity, text)), None), text)
                    ui.wait(lambda: line in (viewer_contents(frame) or []), 'persisted line in the open viewer')
                    assert not any(key in line for key in (self.scoped, self.all_access, self.token))
                    shown.append(line)
                ui.click('Close log')
            assert ui.worker_pid() == watcher
            ui.click('Quit')
            assert app.wait(timeout=12) == 0
            stopped = []
            if not previous:
                # Immich already ended the scoped subscription. Stopping an
                # active full-key session records one disconnect at Information.
                warnings = matching('Warning', UNAVAILABLE)
                assert len(warnings) == int(level == 'Warning'), warnings
                stopped = matching('Information', DISCONNECTED)
                assert len(stopped) == int(level != 'Warning'), stopped
            records.append(dict(level=level, worker=watcher, desktop=app.pid, assetId=asset, file=donor.name,
                                originalSha256=digest(original), secondsToMapping=round(elapsed, 3),
                                shown=shown, disconnectedAtQuit=stopped))
            history.extend([*shown, *stopped])
            prior = self.lines()
        app = ui.relaunch('restart.log')
        ui.control('Stop watching', ('button',))
        ui.click('Open logs')
        frame = ui.control('Session log', ('frame',))
        ui.wait(lambda: all(s in (viewer_contents(frame) or []) for s in history), 'previous sessions after restart')
        assert self.mappings() == expected_ids
        ui.click('Close log')
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        result = dict(previous=previous, server=self.api.call('GET', '/server/version',
                      headers={'x-api-key': self.scoped}), image=SERVER, results=records, reopenedLines=history,
                      mappings=self.mappings(), gnome=subprocess.check_output(['gnome-shell','--version'], text=True).strip(),
                      executables={p.name:digest(p.read_bytes()) for p in (self.exe, self.exe.with_name('immich-folder-watch-worker'))})
        (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
