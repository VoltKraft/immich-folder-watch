"""Read the current download error on GNOME and restore space without restarting the watcher."""
import json
from pathlib import Path
import subprocess

import download_free_space as fixture


def verify(exe, work, output, previous, launch, click, nodes, worker_pid, wait, stale_node):
    worker = exe.with_name('immich-folder-watch-worker')
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name: fixture.digest(p) for p in (exe, worker)},
                  gnome=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(), cases={})

    def overview(language):
        try:
            labels = [node.get_name() for node in nodes() if node.get_role_name() == 'label']
        except stale_node:
            return []
        history = 'Aktivitätsprotokoll' if language == 'de' else 'Activity log'
        return labels[:labels.index(history)] if history in labels else []

    for language in ('en', 'de'):
        home = work / language
        home.mkdir()
        media = home / 'media'
        with fixture.small_volume(media) as volume, fixture.serve() as peer:
            fixture.prepare(worker, home, media, peer, language)
            profile = home / 'profile'
            config = profile / 'active/config.yaml'
            original_config = fixture.digest(config)
            database = config.with_name('sync-state.db')
            german = language == 'de'
            error_label = 'Synchronisationsfehler' if german else 'Sync error'
            quit_button = 'Beenden' if german else 'Quit'
            expected = fixture.OLD if previous else (fixture.GERMAN if german else fixture.ENGLISH_GUIDANCE)
            expected = str(media / fixture.NAME) + ': ' + expected

            def failed():
                shown = overview(language)
                return shown if error_label in shown and expected in shown else None

            def healthy(unchanged=False):
                shown = overview(language)
                if error_label in shown or ('Inaktiv' if german else 'Inactive') not in shown:
                    return None
                heading = 'Letzter Durchlauf' if german else 'Last scan'
                if heading not in shown:
                    return None
                index = shown.index(heading) + 1
                summary = shown[index] if index < len(shown) else ''
                # Another scheduled scan can replace the one-transfer summary before AT-SPI reads it.
                counts = ('1 unchanged',) if unchanged else ('1 downloaded', '1 unchanged')
                return shown if '0 failed' in summary and any(n in summary for n in counts) else None

            app = launch(profile, 'reserve-' + language + '.log')
            editor = app.pid
            watcher = wait(worker_pid, 'initial editor watcher')
            assert Path(f'/proc/{watcher}/exe').samefile(worker)
            failure = wait(failed, 'download failure in current Overview', 45)
            low = volume.info()
            empty = fixture.snapshot(database, media)
            fixture.verify_empty(empty)
            assert peer.bodies and low['freeBytes'] < fixture.RESERVE and worker_pid() == watcher
            refused = list(peer.bodies)
            restored = volume.grow()
            completed = wait(healthy, 'automatic download after freeing space', 55)
            assert worker_pid() == watcher and app.pid == editor and app.poll() is None
            saved = fixture.snapshot(database, media)
            fixture.verify_saved(saved)
            assert len(peer.bodies) == len(refused) + 1 and not peer.mutations
            before_restart = list(peer.bodies)
            click(quit_button)
            assert app.wait(timeout=15) == 0
            queries = len(peer.events)
            app = launch(profile, 'reserve-reopened-' + language + '.log')
            reopened_watcher = wait(worker_pid, 'restarted editor watcher')
            assert reopened_watcher != watcher and editor != app.pid
            assert Path(f'/proc/{reopened_watcher}/exe').samefile(worker)
            reopened = wait(lambda: healthy(True), 'unchanged original in the restarted editor', 45)
            assert ('list', 'one') in peer.events[queries:]
            click(quit_button)
            assert app.wait(timeout=15) == 0
            after = fixture.snapshot(database, media)
            fixture.verify_saved(after)
            assert after == saved and peer.bodies == before_restart
            assert fixture.digest(config) == original_config and not peer.mutations and not peer.uploads and not peer.trash
            result['cases'][language] = dict(low=low, increased=restored, refused=refused, stateAfterFailure=empty,
                    originalReplies=before_restart, stateAfterRestart=after, repeatDownloads=0,
                    editorPids=[editor, app.pid], watcherPids=[watcher, reopened_watcher],
                    failure=failure, recovered=completed, reopened=reopened)
    (output/'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')


def retry_trial(exe, work, output, previous, launch, click, nodes, worker_pid, wait, stale_node):
    from contextlib import contextmanager
    import re
    import reserve_retry

    worker = exe.with_name('immich-folder-watch-worker')
    sessions = []
    @contextmanager
    def start(profile, db, phase):
        app = launch(profile, 'spaced-' + phase + '.log')
        watcher = wait(worker_pid, 'the reserve trial watcher')
        assert Path(f'/proc/{watcher}/exe').samefile(worker)
        sessions.append(dict(editorPid=app.pid, watcherPid=watcher))

        def observe():
            assert app.poll() is None and worker_pid() == watcher
            try:
                labels = [node.get_name() for node in nodes() if node.get_role_name() == 'label']
            except stale_node:
                return {}
            if 'Activity log' not in labels:
                return {}
            current = labels[:labels.index('Activity log')]
            error = None
            if 'Sync error' in current:
                index = current.index('Sync error') + 1
                if index < len(current):
                    error = current[index]
            sample = dict(syncError=error, overview=current)
            if 'Last scan' in current:
                index = current.index('Last scan') + 1
                if index < len(current):
                    sample.update({k:int(n) for n,k in
                                   re.findall(r'(\d+) (uploaded|downloaded|unchanged|pending|failed)', current[index])})
            return sample

        try:
            yield watcher, observe
        finally:
            click('Quit')
            assert app.wait(timeout=15) == 0

    area = work/'reserve-pacing'
    area.mkdir()
    evidence = reserve_retry.trial(worker, area, previous=previous, start=start)
    assert len(sessions) == 2 and sessions[0]['editorPid'] != sessions[1]['editorPid']
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name: fixture.digest(p) for p in (exe, worker)},
                  gnome=subprocess.check_output(['gnome-shell','--version'],text=True).strip(),
                  sessions=sessions, trial=evidence)
    (output/'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
