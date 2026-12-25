"""Check both local cleanup permissions separately against disposable Immich."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from immich_server import SERVER, create_api_keys, disposable_server, png, watch_reports


VERIFY = ('asset.read', 'asset.download')
MINIMUM = ('asset.upload', *VERIFY)


def trial(worker, previous, root, peer):
    token, keys = create_api_keys(peer, MINIMUM, *[[p for p in MINIMUM if p != denied] for denied in VERIFY])
    headers = {'x-api-key': keys[0]}
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(root), XDG_CONFIG_HOME=str(root / 'config'), XDG_STATE_HOME=str(root / 'state'))

    def run(profile, verb, draft=None, *, success=True, binary=worker):
        proc = subprocess.run([binary, '--profile', profile, verb], env=env, text=True, capture_output=True,
                              input='' if draft is None else json.dumps(draft), timeout=40)
        assert not any(key in proc.stdout + proc.stderr for key in (*keys, token)), verb
        assert (proc.returncode == 0) == success, (profile.name, verb, proc.returncode)
        return json.loads(proc.stdout)

    def check(report, denied, cleanup):
        rows = {r['name']: r for r in report['permissions']}
        assert len(rows) == 10 and rows[denied]['state'] == 'Failed'
        assert {name for name, row in rows.items() if row['required']} == (
            set(MINIMUM) if cleanup else {'asset.upload'})
        assert report['ok'] == (not cleanup)
        assert report['permissionsState'] == ('Failed' if cleanup else 'Warning')
        assert 'not permitted' in rows[denied]['message']

    def originals(name):
        assets = peer.call('POST', '/search/metadata', {'page': 1}, headers)['assets']['items']
        return [a['id'] for a in assets if a['originalFileName'] == name]

    results = []
    for denied, key in zip(VERIFY, keys[1:], strict=True):
        for mode in ('uploadNew', 'uploadAll'):
            name = f'{mode}-{denied}'
            profile, media = root / (name + '-profile'), root / name
            media.mkdir()
            source = dict(path=str(media), mode=mode, extensions=['.png'], albumName='', deleteAfterUpload=False)
            settings = dict(run(profile, 'describe'), serverUrl=peer.url, apiKey=key, allowInsecureHttp=True,
                            maxAttempts=1, batchIntervalSeconds=1, sources=[source])
            check(run(profile, 'apply', settings)['accessCheck'], denied, False)
            path = profile / 'active/config.yaml'
            before = path.read_bytes()
            draft = run(profile, 'describe')
            draft['sources'][0]['deleteAfterUpload'] = True
            for verb in ('inspect-connection', 'check-draft', 'apply'):
                failed = run(profile, verb, draft, success=False)
                check(failed['accessCheck'] if verb == 'apply' else failed, denied, True)
                assert path.read_bytes() == before
            check(run(profile, 'check'), denied, False)
            assert not run(profile, 'describe')['sources'][0]['deleteAfterUpload']
            result = dict(mode=mode, denied=denied, savedSettingsPreserved=True)

            # The older package could apply this draft. Saving offline must
            # also remain possible. Neither path bypasses verification at scan.
            if previous:
                check(run(profile, 'apply', draft, binary=previous)['accessCheck'], denied, False)
            else:
                run(profile, 'save', draft)
            check(run(profile, 'check', success=False), denied, True)
            photo = media / (name + '.png')
            content = png()
            if mode == 'uploadAll':
                photo.write_bytes(content)
                assert not originals(photo.name)
                failed = run(profile, 'scan', success=False, binary=previous or worker)
                assert failed['failed'] == 1 and not failed['uploaded'] and photo.read_bytes() == content
                asset, = originals(photo.name)
                assert peer.call('GET', f'/assets/{asset}/original', headers=headers, raw=True) == content
                if previous:
                    retry = run(profile, 'scan', success=False)
                    assert retry['failed'] == 1 and not retry['uploaded'] and photo.read_bytes() == content
                    assert originals(photo.name) == [asset]

            fixed = dict(run(profile, 'describe'), apiKey=keys[0])
            verified = run(profile, 'apply', fixed)['accessCheck']
            assert verified['ok'] and {r['name'] for r in verified['permissions'] if r['required']} == set(MINIMUM)
            assert run(profile, 'check')['ok']
            if mode == 'uploadAll':
                assert run(profile, 'scan')['uploaded'] == 1 and not photo.exists()
                result['localRetainedUntilVerified'] = True
            else:
                # Only a file created after this watcher's baseline is eligible.
                with watch_reports(worker, profile, env) as live:
                    started, initial = live.get(timeout=15)
                    assert initial and initial['uploaded'] == initial['failed'] == initial['pending'] == 0
                    photo.write_bytes(content)
                    while True:
                        _, report = live.get(timeout=max(.01, started + 30 - time.monotonic()))
                        assert report and not report['failed']
                        if report['uploaded']:
                            assert report['uploaded'] == 1 and not photo.exists()
                            break
                asset, = originals(photo.name)
                result['verifiedNewArrival'] = True
            assert run(profile, 'scan')['uploaded'] == 0 and originals(photo.name) == [asset]
            assert not peer.call('GET', f'/assets/{asset}', headers=headers)['isTrashed']
            assert peer.call('GET', f'/assets/{asset}/original', headers=headers, raw=True) == content
            result['singleActiveOriginalAfterRestart'] = True
            results.append(result)
    return dict(serverImage=SERVER, workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                previousSha256=hashlib.sha256(previous.read_bytes()).hexdigest() if previous else None,
                requiredForCleanup=MINIMUM, cases=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', type=Path)
    args = parser.parse_args()
    with disposable_server(low_memory=True) as (root, peer):
        report = trial(args.worker.resolve(strict=True), args.previous and args.previous.resolve(strict=True), root, peer)
    print(json.dumps(report, indent=2))
