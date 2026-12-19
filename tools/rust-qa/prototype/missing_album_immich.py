"""Verify that a missing mirror album and an independent active upload inbox can recover on Immich."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess

from PIL import Image

import immich_server
from gnome_named_mirror import observe_transfers
from large_album_unassign_immich import inventory


def observe(worker, root, api):
    _, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
    headers = {'x-api-key': key}
    profile, mirror, cleanup, inbox = (root / name for name in ('profile', 'mirror', 'cleanup', 'inbox'))
    mirror.mkdir()
    cleanup.mkdir()
    inbox.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(root), XDG_CONFIG_HOME=str(root / 'config'), XDG_DATA_HOME=str(root / 'data'))

    def run(verb, draft=None):
        response = subprocess.run([worker, '--profile', profile, verb], env=env, text=True,
                                  input=json.dumps(draft) if draft is not None else None,
                                  capture_output=True, timeout=60)
        assert key not in response.stdout + response.stderr
        report = json.loads(response.stdout)
        if verb == 'scan':
            assert (response.returncode != 0) == bool(report['failed']) and not report['pending'], report
        else:
            response.check_returncode()
        return report

    def album_ids():
        return [r['id'] for r in api.call('GET', '/albums', headers=headers) if r['albumName'] == 'Camera']

    def mappings():
        database = profile / 'active/sync-state.db'
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
            return {name: (rowid, asset, stamp) for rowid, name, asset, stamp in db.execute(
                'SELECT rowid, relative_path, asset_id, last_synchronized_at_utc FROM sync_entries')}

    with observe_transfers(api) as (url, transfers, _):
        run('save', dict(run('describe'), serverUrl=url, apiKey=key, allowInsecureHttp=True,
                         batchIntervalSeconds=1, sources=[
                             dict(path=str(mirror), mode='sync', albumName='Camera', extensions=['.png']),
                             dict(path=str(cleanup), mode='uploadAll', deleteAfterUpload=True, extensions=['.png']),
                             dict(path=str(inbox), mode='uploadAll', albumName='', extensions=['.png'])]))
        initial = run('scan')
        assert initial['failed'] == 2 and not initial['uploaded'] and not initial['downloaded'], initial
        assert any('local removal deferred' in error for error in initial['errors']), initial
        guidance = initial['syncError']
        assert guidance.startswith("The configured Immich album 'Camera' does not exist."), initial
        assert not transfers and not mappings() and not album_ids()

        inbox_file = inbox / 'independent.png'
        inbox_file.write_bytes(immich_server.png())
        independent = run('scan')
        assert independent['uploaded'] == 1 and independent['syncError'] == guidance, independent
        inbox_rows = mappings()
        assert not album_ids() and inbox_rows.keys() == {inbox_file.name}
        mirror_file = mirror / 'first-mirror.png'
        Image.new('RGB', (12, 12), (40, 100, 160)).save(mirror_file)
        first = run('scan')
        assert first['uploaded'] == 1 and not first['downloaded'], first
        album_id, = album_ids()
        rows = mappings()
        assert len(rows) == 2 and rows[inbox_file.name] == inbox_rows[inbox_file.name]
        assert inventory(api, headers, album_id) == {rows[mirror_file.name][1]}
        assert inventory(api, headers) == {rows[path.name][1] for path in (inbox_file, mirror_file)}
        for path in (inbox_file, mirror_file):
            assert api.call('GET', '/assets/' + rows[path.name][1] + '/original', headers=headers, raw=True) == path.read_bytes()
        assert [(x['method'], x['id'], x['result']) for x in transfers] == [
            ('POST', rows[path.name][1], 'created') for path in (inbox_file, mirror_file)]
        reopened = run('scan')
        assert reopened['syncError'] is None and not reopened['failed'] and reopened['unchanged'] == 2, reopened
        assert len(transfers) == 2 and reopened['lastSuccessfulSync'] == first['lastSuccessfulSync']
        assert rows == mappings() and album_ids() == [album_id]
        return dict(version=api.call('GET', '/server/version', headers=headers), image=immich_server.SERVER,
                    workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), initial=initial,
                    independent=independent, created=first, reopened=reopened, album=album_id,
                    mappings=rows, transfers=transfers)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with immich_server.disposable_server() as (root, api):
        result = observe(args.worker.resolve(strict=True), root, api)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
