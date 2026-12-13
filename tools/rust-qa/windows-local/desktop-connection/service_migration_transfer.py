"""Transfer one new photo with the retired service's folder settings and reopen its mapping."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess


HERE = Path(__file__).resolve().parent
PROTO = HERE if (HERE / 'upload_new_stop.py').is_file() else HERE.parents[1] / 'prototype'
WATCH = runpy.run_path(str(PROTO / 'upload_new_stop.py'))


def original(path, data):
    with path.open('xb') as stream:
        stream.write(data)


def exercise(worker, destination, settings, sample, url, key, verify_remote, *, legacy_photo=None, handover=None):
    argv = [worker, '--profile', destination]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'

    def command(action, draft=None):
        reply = subprocess.run([*argv, action], input=json.dumps(draft) if draft is not None else '',
                               text=True, encoding='utf-8', capture_output=True, timeout=40, env=env)
        if reply.returncode:
            raise RuntimeError(f'{action} failed on the imported profile (exit {reply.returncode})')
        return json.loads(reply.stdout)

    before = command('describe')
    source, = before['sources']
    assert {name: source[name] for name in settings} == settings
    assert source['mode'] == 'uploadNew' and source['albumName'] == 'Legacy Album FromService'
    assert not source['includeSubdirectories'] and before['hasApiKey']
    if legacy_photo is None:
        assert before['serverUrl'] == 'https://127.0.0.1:1/api'
        saved = command('save', dict(before, serverUrl=url, apiKey=key, allowInsecureHttp=True))
        assert saved['sources'] == before['sources'] and saved['serverUrl'] == url
        assert saved['hasApiKey'] and saved['allowInsecureHttp']
    else:
        assert before['serverUrl'] == url and not before['allowInsecureHttp']
        saved = before

    media = Path(source['path'])
    old = media / ('before-transfer.png' if legacy_photo is None else legacy_photo[0])
    ignored = media / 'filtered-FromService.jpeg'
    nested = media / 'service-photo-subfolder'
    photo = media / 'windows-camera.png'
    old_bytes = sample + b'old' if legacy_photo is None else legacy_photo[1]
    if legacy_photo is None:
        original(old, old_bytes)
    else:
        assert old.read_bytes() == old_bytes
    nested.mkdir()
    database = destination / 'active/sync-state.db'

    def snapshot():
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
            row, = db.execute('SELECT relative_path, album_name, asset_id, direction, status, file_size FROM sync_entries')
            clock, = db.execute('SELECT last_successful_sync_utc FROM sync_account_status WHERE last_successful_sync_utc IS NOT NULL')
        assert row[:2] == (photo.name, settings['albumName']) and row[3:] == (0, 0, len(sample))
        assert photo.read_bytes() == sample and old.read_bytes() == old_bytes
        assert ignored.read_bytes() == sample + b'filtered' and (nested / 'child.png').read_bytes() == sample + b'child'
        view = command('describe')
        assert view['sources'] == before['sources'] and view['revision'] == saved['revision']
        assert clock[0] and clock[0] == view['lastSuccessfulSync']
        receipt = dict(assetId=row[2], album=row[1], filename=row[0], sha256=hashlib.sha256(sample).hexdigest(),
                       fileId=photo.stat().st_ino, configRevision=view['revision'], clock=clock[0])
        if legacy_photo is not None:
            receipt.update(serviceFileId=old.stat().st_ino, serverUrl=url)
        return receipt

    receipts = {}
    for phase in ('upload', 'restart'):
        with WATCH['monitoring'](argv, env) as (process, reports):
            initial = WATCH['wait_report'](reports, lambda r: r['unchanged'] >= 1 and not r['pending'], timeout=90)
            assert initial['failed'] == initial['uploaded'] == 0
            if handover:
                handover.opened(phase, process, initial)
            if phase == 'upload':
                original(ignored, sample + b'filtered')
                original(nested / 'child.png', sample + b'child')
                original(photo, sample)
                done = WATCH['wait_report'](reports, lambda r: r['uploaded'] > 0, timeout=90)
                assert done['uploaded'] == 1 and not done['failed']
            assert WATCH['stop'](process) == 0
            if handover:
                handover.stopped(phase, process)
        current = snapshot()
        if phase == 'restart':
            assert current == receipts['upload']
        verify_remote(phase, current)
        receipts[phase] = current
        if handover and phase == 'upload':
            handover.takeover()
            assert snapshot() == current
    if handover:
        receipts['writerHandover'] = handover.evidence
    return receipts


def run(editor, destination, reported_settings, *, peer=None):
    """Run only in the disposable standard account after the ordinary editor has quit."""
    if (os.name != 'nt' or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA'
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or Path(reported_settings['path']) != Path('C:/IFW Service Photos/FromService')):
        raise ValueError('Expected the disposable service upgrade profile.')
    if peer is not None:
        fixture = runpy.run_path(str(HERE/'service_migration_connected.py'))
        return exercise(editor.with_name('immich-folder-watch-worker.exe'), destination, reported_settings,
                        peer.sample, fixture['URL'], None, peer.check,
                        legacy_photo=(fixture['NAME'], fixture['original'](peer.sample)))
    relay = runpy.run_path(str(HERE / 'real_immich_guest.py'))
    handover = None
    if Path('C:/ifw-runtime/service_rdp.ps1').is_file():
        probe = Path('C:/ifw-runtime/prototype-msi/service_rdp_workers.py')
        handover = runpy.run_path(str(probe))['Console'](editor, destination)
    with relay['bridge'](fresh=True) as server:
        def verify(phase, snapshot):
            assert server.exchange(dict(check=phase, snapshot=snapshot)) == {'verified': phase}
        return exercise(editor.with_name('immich-folder-watch-worker.exe'), destination, reported_settings,
                        (HERE / 'sample.png').read_bytes(), f'http://127.0.0.1:{server.server_port}/api',
                        relay['MARKER'], verify, handover=handover)
