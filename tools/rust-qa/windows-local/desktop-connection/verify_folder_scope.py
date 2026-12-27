"""Replay the portable package, NTFS and private Immich evidence without starting a guest."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

import folder_scope as scope
import install
from verify_snapshot_batch import boot, digest, package, read, require


def verify_server(folder, inputs, scan):
    attempt = folder/'immich/attempt-1'
    require(list((folder/'immich').iterdir()) == [attempt], 'Unexpected server attempt.')
    fixture = runpy.run_path(str(install.QA/'immich_server.py'))
    ready = read(attempt/'ready.json')
    server = read(attempt/'server.json')
    project = ready['composeProject']
    require(re.fullmatch('ifw-proto-[0-9a-f]{32}', project)
            and read(attempt/'cleanup.json') == dict(project=project, containers=[], volumes=[], networks=[])
            and ready['serverImage'] == fixture['SERVER']
            and ready['containerLimitsMiB'] == fixture['WINDOWS_FIXTURE_LIMITS_MIB']
            and [ready['version'][k] for k in ('major', 'minor', 'patch')] == [3, 4, 2]
            and ready['sourceRevision'] == inputs['revision'] and ready['packageSha256'] == inputs['packageSha256']
            and ready['hostAvailableBeforeStart'] >= int(4.8*install.GIB) + sum(ready['containerLimitsMiB'].values())*install.MIB
            and server == dict(ready, **{k: server[k] for k in ('uploads', 'checks', 'requests')}),
            'Wrong server, package or cleanup record.')
    for name in (scope.OLD, scope.NEW):
        require(digest(attempt/name) == ready['photos'][name] == inputs['files'][name] == digest(folder/name),
                'Unexpected test original.')
    checks = server['checks']
    require(tuple(checks) == scope.PHASES, 'Missing or repeated server checks.')
    asset = scan['phases']['scan']['snapshot']['rows'][0]['asset_id']
    require(server['uploads'] == [dict(status=201, id=asset)], 'Expected exactly one accepted original.')
    requests = []
    for phase in scope.PHASES:
        check = checks[phase]
        require(check == read(attempt/(phase+'.json')) and check['local'] == scan['phases'][phase]['snapshot'],
                'COM1 and COM3 states differ at ' + phase)
        remote = check['remote']
        calls = remote['requests']
        requests.extend(calls)
        if phase in ('stale', 'reload'):
            require(calls == [], 'The refused or reloaded scan contacted Immich.')
        posts = [status for method, route, status in calls
                 if (method, route) == ('POST', '/api/assets') and 200 <= status < 300]
        require(posts == ([201] if phase == 'scan' else []), 'Wrong upload phase.')
        if phase in ('scan', 'restart'):
            require(remote['assets'] == [dict(id=asset, filename=scope.NEW)] and remote['totalOriginalUploads'] == 1
                    and remote['originalSha256'] == ready['photos'][scope.NEW], 'Different transferred original.')
        else:
            require(not remote['assets'] and remote['totalOriginalUploads'] == 0, 'Unexpected early upload.')
    require(requests == server['requests'], 'Incomplete peer request inventory.')
    return digest(attempt/'server.json')


def verify_session(inputs, result):
    script = scope.session_script((install.HERE/'session.ps1').read_bytes())
    expected = sha256(script).hexdigest()
    require(inputs['folderSessionSha256'] == result['folderSessionSha256'] == expected,
            'The recorded login script differs from the seed or runtime copy.')
    return expected


def verify(folder, archive, receipt, revision, ram):
    require(__debug__, 'Enable observer assertions.')
    pin, hashes = package(archive, receipt)
    require(pin['revision'] == revision, 'Expected the selected revision.')
    scope.check_package(revision, pin['packageSha256'], hashes)
    inputs, stats = boot(folder, scope.MODE, pin, ram)
    expected = {'app/'+key: hashes[key] for key in install.PACKAGE_FILES}
    expected.update({name: sha256(data).hexdigest() for name, data in scope.observer_sources().items()})
    expected.update({name: digest(folder/name) for name in (scope.OLD, scope.NEW)})
    manifest = json.dumps(install.manifest(inputs, inputs['files']), indent=2) + '\n'
    require(inputs['pythonSha256'] == install.bootstrap.PYTHON_SHA and inputs['files'] == expected
            and sha256(manifest.encode()).hexdigest() == inputs['manifestSha256'],
            'Wrong observer disc, photos, Python or application.')
    native = folder/'native-com1-result.json'
    result = read(native)
    session = verify_session(inputs, result)
    require(stats['seedEjected'] is True and stats['productObserverAccepted'] is True
            and not stats.get('observerFailures') and not stats.get('retryInputs')
            and stats['uiResultAccepted'] is True and digest(native) == stats['nativeDesktopSha256']
            and result == read(folder/'result.json'), 'Missing native desktop proof.')
    install.validate_result(inputs, stats['desktop'], result)
    server = verify_server(folder, inputs, result['scanRevision'])
    return dict(pin, guestRamMiB=ram, nativeSha256=digest(native), serverSha256=server, folderSessionSha256=session,
                installationSha256=digest(folder/'installation.json'),
                folderUploads=result['folderDefaultDesktop']['postedSamples'],
                requestsDuringRefusal=0, requestsDuringReload=0, manualUploads=1, repeatUploads=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('folder', 'archive', 'receipt'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('revision')
    parser.add_argument('--ram', type=int, choices=(2048, 3072, 4096), default=2048)
    args = parser.parse_args()
    print(json.dumps(verify(args.folder, args.archive, args.receipt, args.revision, args.ram), indent=2))
