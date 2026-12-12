"""Compare ordinary Windows transfer records with the bytes and IDs in an isolated Immich album."""
from collections import Counter
from contextlib import closing
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sqlite3
import subprocess
from uuid import UUID

HERE = Path(__file__).resolve().parent
ALBUMS = ('Camera East', 'Camera West')
INCOMING = 'incoming.png'
OUTGOING = 'outgoing.png'
REFUSED = 'refused.png'


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ServerTrial:
    def __init__(self, api, key, out, publish):
        self.api = api
        self.headers = {'x-api-key': key}
        self.out = out
        self.albums, self.remotes = {}, {}
        for name in ALBUMS:
            album = api.call('POST', '/albums', {'albumName': name}, self.headers)['id']
            folder = out / name
            folder.mkdir()
            self.albums[name] = album
            self.remotes[name] = publish(api, key, folder / INCOMING, album)

    def check(self, phase, snapshot, uploads, requests):
        expected = {}
        for i, name in enumerate(ALBUMS):
            entries = snapshot[name]
            assert set(entries) == {INCOMING, OUTGOING}
            assert entries[INCOMING]['assetId'] == self.remotes[name]
            expected[entries[INCOMING]['assetId']] = self.out / name / INCOMING
            expected[entries[OUTGOING]['assetId']] = self.out / f'log-local-{i}.png'
            members = self.api.call('POST', '/search/metadata', {'albumIds': [self.albums[name]], 'page': 1}, self.headers)['assets']
            assert members.get('nextPage') is None
            ids = {v['assetId'] for v in entries.values()}
            if phase == 'log-refusal' and i == 0:
                refused = [v for v in members['items'] if v['originalFileName'] == REFUSED]
                assert len(refused) == 1
                ids.add(refused[0]['id'])
                expected[refused[0]['id']] = self.out / 'log-refused.png'
            assert {v['id'] for v in members['items']} == ids
            assert all(v['sha256'] == digest(expected[v['assetId']].read_bytes()) for v in entries.values())
        originals = {}
        for asset, path in expected.items():
            raw = self.api.call('GET', f'/assets/{asset}/original', headers=self.headers, raw=True)
            assert raw == path.read_bytes()
            originals[asset] = digest(raw)
        library = self.api.call('POST', '/search/metadata', {'page': 1, 'size': 100}, self.headers)['assets']
        assert library.get('nextPage') is None and {v['id'] for v in library['items']} == set(originals)
        assert len(set(originals.values())) == len(originals) == (5 if phase == 'log-refusal' else 4)
        assert {u['id'] for u in uploads} == set(originals) - set(self.remotes.values())
        assert len(uploads) == len(originals)-2 and all(u['status'] == 201 for u in uploads)
        for asset in self.remotes.values():
            assert requests.count(['GET', f'/api/assets/{asset}/original', 200]) == 1
        return dict(originals=originals, albums=self.albums, uploads=list(uploads))


def guest_trial(work, profile, server, spec, env, win, describe):
    import sys
    sys.path.insert(0, str(HERE))
    from accepted_clock import clear_mapping_refusal, set_mapping_refusal

    worker = work / win['WORKER']
    db = profile / 'active/sync-state.db'
    private = profile / 'active/activity'
    external = work / 'Transfer log files'
    roots = {n: work / n for n in ALBUMS}
    for i, root in enumerate(roots.values()):
        root.mkdir()
        shutil.copyfile(HERE / f'log-local-{i}.png', root / OUTGOING)
    expected_records = spec['transferLogs'] == 'fixed'
    script = (runpy.run_path(str(HERE/'windows_editor.py'))['EDITOR_HOST']
              + (HERE/'launch_controls.ps1').read_text('ascii') + (HERE/'transfer_logs.ps1').read_text('ascii'))
    def command(action, payload=None):
        p = subprocess.run([worker, '--profile', profile, action], input=json.dumps(payload) if payload else None,
                           capture_output=True, encoding='utf-8', timeout=30, check=True)
        return json.loads(p.stdout)
    def save(target):
        draft = describe()
        command('save', dict(draft, serverUrl=env['IFW_TRIAL_URL'], apiKey=env['IFW_TRIAL_KEY'], allowInsecureHttp=True,
                    maxAttempts=1, batchIntervalSeconds=1, fileReadyTimeoutSeconds=2,
                    localization=dict(draft['localization'], language='en'),
                    logging=dict(draft['logging'], target=target, logDirectory=str(external), level='Information'),
                    sources=[dict(path=str(root), mode='sync', albumName=n, extensions=['.png']) for n,root in roots.items()]))
    def launch(phase, lines=()):
        return win['run_ps'](script, env=dict(env, IFW_LOG_PHASE=phase, IFW_LOG_LINES=json.dumps(lines),
                            IFW_PRIVATE_ACTIVITY=str(private),
                            IFW_REFUSED_LOCAL=str(roots[ALBUMS[0]]/REFUSED), IFW_REFUSED_DVD=str(HERE/'log-refused.png')), timeout=110)
    def snapshot():
        groups = {name:{} for name in ALBUMS}
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True)) as cx:
            rows = cx.execute('SELECT source_path, relative_path, asset_id, album_name, direction, status FROM sync_entries').fetchall()
        assert len(rows) == 4
        for folder, name, asset, album, direction, status in rows:
            p = roots[album] / name
            assert Path(folder) == roots[album] and direction == int(name == INCOMING) and status == 0
            groups[album][name] = dict(assetId=str(UUID(asset)), path=str(p), direction=direction,
                                       fileId=p.stat().st_ino, sha256=digest(p.read_bytes()))
        assert all(set(files)=={INCOMING,OUTGOING} for files in groups.values())
        assert len({r['fileId'] for files in groups.values() for r in files.values()})==4
        return groups
    def messages(snap):
        result=[]
        for album, items in snap.items():
            for name, row in items.items():
                message = (f"Downloaded asset {row['assetId']} to {row['path']}." if name == INCOMING else
                           f"Upload succeeded for {row['path']} (Album: {album}, AssetId: {row['assetId']}).")
                result.append('[Information] Worker: '+message)
        return result
    def lines_at(folder):
        return [s for p in sorted(folder.glob('*.log')) for s in p.read_text(encoding='utf-8').splitlines()]
    def file_evidence(folder):
        return [dict(name=p.name, sha256=digest(p.read_bytes()), fileId=p.stat().st_ino,
                     successes=len(success(p.read_text(encoding='utf-8').splitlines()))) for p in sorted(folder.glob('*.log'))]
    def success(lines):
        return [s for s in lines if ' Worker: Upload succeeded for ' in s or ' Worker: Downloaded asset ' in s]
    def check_lines(snap):
        disk = lines_at(private)
        totals = [m.groups() for s in disk if (m := re.search(r'Scan finished\. Uploaded (\d+), downloaded (\d+),', s))]
        assert [sum(map(int, col)) for col in zip(*totals)] == [2, 2], totals
        visible = success(disk)
        expected = messages(snap) if expected_records else []
        assert sorted(s[s.index('[Information]'): ] for s in visible) == sorted(expected)
        assert Counter(success(lines_at(external))) == Counter(visible)
        assert Counter(success(command('logs')['activity'])) == Counter(visible)
        return visible

    save('file')
    first = launch('first')
    snap = snapshot()
    clock = describe()['lastSuccessfulSync']
    assert clock
    initial = check_lines(snap)
    assert server.exchange(dict(check='log-first',snapshot=snap)) == {'verified':'log-first'}
    save('eventLog')
    assert command('logs')['viewer']['target'] == 'activity'
    summary = next(s for s in reversed(lines_at(private)) if re.search(r'Scan finished\. Uploaded [1-9]|downloaded [1-9]', s))
    reopened = launch('reopen', initial or [summary])
    assert reopened['observedLogs'] == (initial or [summary])
    assert snapshot() == snap and describe()['lastSuccessfulSync'] == clock and check_lines(snap) == initial
    assert server.exchange(dict(check='log-restart',snapshot=snap)) == {'verified':'log-restart'}
    save('file')
    cut = {}
    def refuse(method, path, body, response):
        if method == 'POST' and path == '/api/assets' and b'filename="refused.png"' in body:
            assert response['status'] == 201 and not cut
            set_mapping_refusal(db)
            cut['assetId'] = json.loads(base64.b64decode(response['body']))['id']
    server.after_forward = refuse
    try:
        failed = launch('refusal')
    finally:
        server.after_forward = None
        if cut:
            clear_mapping_refusal(db)
    assert cut and failed['summary'].endswith('1 failed') and snapshot() == snap and describe()['lastSuccessfulSync'] == clock
    disk = lines_at(private)
    assert any('unsupported v1 table layout' in s and REFUSED in s for s in disk)
    assert check_lines(snap) == initial
    assert server.exchange(dict(check='log-refusal',snapshot=snap)) == {'verified':'log-refusal'}
    assert len({v['pid'] for v in (first,reopened,failed)}) == 3
    assert env['IFW_TRIAL_KEY'] not in '\n'.join(lines_at(private)+lines_at(external))
    return dict(transferLogs=spec['transferLogs'],files=snap,first=first,reopened=reopened,failed=failed,
                savedSuccessLines=initial,refusedAssetId=cut['assetId'],failureLogged=True,redacted=True,clock=clock,
                privateLogs=file_evidence(private),externalLogs=file_evidence(external))
