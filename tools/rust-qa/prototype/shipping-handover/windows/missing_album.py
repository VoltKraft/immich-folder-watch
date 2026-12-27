"""Observe the missing named album in the actual Windows Overview, including both recovery routes."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
QA = HERE if (HERE / 'windows_editor.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(QA))
import missing_named_album as fixture
import windows_editor
import windows_guest

def wait_for(predicate, description):
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.15)
    raise TimeoutError(description)


def snapshot(profile, media):
    uri = (profile / 'active/sync-state.db').as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(row) for row in db.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]
    files = {}
    for path in media.iterdir():
        stat = path.stat()
        files[path.name] = dict(fileId=stat.st_ino, createdNs=stat.st_birthtime_ns, modifiedNs=stat.st_mtime_ns,
                                sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    _, clock = fixture.albums.state(profile)
    return dict(rows=rows, files=files, lastSuccessfulSync=clock)


def trial(gui, worker, area, case, control):
    profile, media = area / 'profile', area / 'photos'
    media.mkdir(parents=True)
    lang = 'de' if case == 'local' else 'en'
    body = (windows_editor.EDITOR_INPUT + (HERE / 'launch_controls.ps1').read_text('ascii')
            + (HERE / 'missing_album.ps1').read_text('ascii'))

    def command(verb, draft=None):
        proc = subprocess.run([worker, '--profile', profile, verb], input=json.dumps(draft) if draft else '',
                              capture_output=True, encoding='utf-8', timeout=30, check=True)
        return json.loads(proc.stdout)

    @contextmanager
    def desktop():
        app = subprocess.Popen([gui, '--profile', profile], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        def ui(expect, report_contains=''):
            env = dict(os.environ, IFW_EDITOR_EXE=str(gui), IFW_EDITOR_PROFILE=str(profile),
                       IFW_EDITOR_PID=str(app.pid), IFW_ALBUM_EXPECT=expect, IFW_ALBUM_TITLE=fixture.TITLE,
                       IFW_ALBUM_LANGUAGE=lang, IFW_ALBUM_PREVIOUS=str(int(control)), IFW_ALBUM_REPORT=report_contains)
            shown = windows_guest.run_ps(body, env=env, timeout=85)
            if expect == 'hint':
                assert shown['hint'] == (fixture.GERMAN if lang == 'de' else fixture.ENGLISH), shown
            return shown
        try:
            yield ui
            assert ui('quit')['exit'] == app.wait(timeout=12) == 0
        finally:
            if app.poll() is None:
                app.kill()
                app.wait(timeout=12)

    with fixture.albums.running_peer(fixture.Peer) as peer:
        fixture.initialize(peer)
        draft = fixture.albums.settings(command('describe'), media, peer, fixture.TITLE)
        draft['localization']['language'] = lang
        command('save', draft)
        config = (profile / 'active/config.yaml').read_bytes()
        def receipts():
            return dict(originals=list(peer.originals), mutations=list(peer.mutations), created=list(peer.created))
        with desktop() as ui:
            wait_for(lambda: peer.album_reads > 0, 'Initial album lookup')
            states = {'empty': ui('quiet' if control else 'hint')}
            assert states['empty']['counts']['failed'] == (0 if control else 1), states['empty']
            assert snapshot(profile, media) == dict(rows=[], files={}, lastSuccessfulSync=None)
            assert not peer.originals and not peer.mutations and not peer.created and not peer.assets, receipts()
            if control:
                return dict(language=lang, states=states, receipts=receipts())
            if case == 'remote':
                name, asset, album = fixture.REMOTE_NAME, fixture.REMOTE_ID, fixture.REMOTE_ALBUM
                fixture.publish(peer)
            else:
                name, asset, album = fixture.LOCAL_NAME, fixture.LOCAL_ID, fixture.CREATED_ALBUM
                (media / name).write_bytes(fixture.LOCAL_BYTES)
            wait_for(lambda: (media / name).is_file() and peer.assets.get(asset, {}).get('album') == album
                     and fixture.albums.state(profile)[0].get(name, [None, None])[1] == asset, 'Original in album and SQLite')
            states['recovered'] = ui('quiet')
            settled = snapshot(profile, media)
            assert len(settled['rows']) == len(settled['files']) == 1 and settled['lastSuccessfulSync']
            assert settled['rows'][0]['asset_id'] == asset and settled['rows'][0]['relative_path'] == name
            assert settled['files'][name]['fileId'] and (media / name).read_bytes() == peer.assets[asset]['bytes']
            transfers = receipts()
            if case == 'remote':
                assert transfers == dict(originals=[asset], mutations=[], created=[])
                before = peer.album_reads
                fixture.hide(peer)
                wait_for(lambda: peer.album_reads > before, 'Existing watcher rereads the missing album')
                states['disappeared'] = ui('hint')
                assert snapshot(profile, media) == settled and receipts() == transfers
            else:
                assert transfers['created'] == [album] and not transfers['originals']
                assert transfers['mutations'] == [
                    ['POST', name, hashlib.sha256(fixture.LOCAL_BYTES).hexdigest()], ['CREATE', fixture.TITLE],
                    ['PUT', f'/api/albums/{album}/assets', {'ids': [asset]}]], transfers
            assert all((state['window'], state['editorPid'], state['watcherPid']) ==
                       (states['empty']['window'], states['empty']['editorPid'], states['empty']['watcherPid'])
                       for state in states.values())
        reads = peer.album_reads
        with desktop() as ui:
            wait_for(lambda: peer.album_reads > reads, 'Fresh watcher rereads the album list')
            states['restarted'] = ui('hint') if case == 'remote' else ui('quiet', '1 unchanged')
            assert states['restarted']['editorPid'] != states['empty']['editorPid']
            assert states['restarted']['watcherPid'] != states['empty']['watcherPid']
            assert snapshot(profile, media) == settled and receipts() == transfers
            if case == 'remote':
                fixture.publish(peer)
                states['restored'] = ui('quiet', '1 unchanged')
                assert states['restored']['watcherPid'] == states['restarted']['watcherPid']
            healthy = states.get('restored', states['restarted'])['counts']
            assert healthy['unchanged'] == 1 and healthy['failed'] == 0, healthy
        assert snapshot(profile, media) == settled and receipts() == transfers
        assert (profile / 'active/config.yaml').read_bytes() == config
        assert peer.assets[asset]['album'] == album and not peer.assets[asset]['trashed']
        return dict(language=lang, states=states, receipts=transfers, preserved=settled, album=album, asset=asset)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expect-silent', action='store_true', help='Exercise the empty folder with the older package')
    args = parser.parse_args()
    gui, worker = (path.resolve(strict=True) for path in (args.desktop, args.worker))
    if worker != gui.with_name('immich-folder-watch-worker.exe'):
        parser.error('Select the paired portable Windows desktop and worker')
    result = dict(preflight=windows_guest.preflight(), executableSha256={
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (gui, worker)})
    with tempfile.TemporaryDirectory(prefix='ifw-missing-album-') as name:
        for case in ('remote', 'local'):
            result[case] = trial(gui, worker, Path(name) / case, case, args.expect_silent)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
