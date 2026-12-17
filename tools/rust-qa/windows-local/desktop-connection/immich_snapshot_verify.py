"""Replay a Windows Immich batch against its original package, COM1 and COM3 evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

import https_disc
import install
import snapshot_batch as batch
import video_slot
from verify_snapshot_batch import control, digest, extra_inventory, read, require, verify_batch


WINDOWS = install.QA/'shipping-handover/windows'
FIRST = WINDOWS/'first_launch_peer.py'
ALBUM = 'album-selection'
HTTPS = 'real-immich-https'
VIDEO = 'real-immich-video'
TLS = (HTTPS, VIDEO)
PEERS = {'real-immich': FIRST, ALBUM: install.HERE/'album_selection_peer.py',
         HTTPS: FIRST, VIDEO: install.HERE/'video_peer.py'}
OFFLINE = (*batch.PRESEAL, batch.ntfs.MODE)
CONTROLS = install.REPO/'artifacts/rust/prototype'
CLIP = 'prototype-camera.mp4'
# Original 150-frame testsrc2 clip shared with the native GNOME trial.
CLIP_SHA = 'dd62d79a4caacd040f98ff4d4c28ebc79d0ee66fa305f6d72765b33e2d8e59d4'
CLIP_BYTES = 6078464
SERVER = runpy.run_path(str(install.QA/'immich_server.py'))
CAPS = SERVER['WINDOWS_FIXTURE_LIMITS_MIB']
PROJECT = r'ifw-proto-[0-9a-f]{32}'


def arguments(parser):
    for name in ('package', 'receipt', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('trials', nargs='+', choices=(*PEERS, *OFFLINE))
    parser.add_argument('--controls', type=Path, default=CONTROLS)
    parser.add_argument('--upload-new-ntfs-inputs', dest='ntfs_inputs', type=Path, nargs=2, metavar=('KIT', 'RECEIPT'))
    parser.add_argument('--ram', type=int, choices=(2048, 3072, 4096), default=3072)
    parser.add_argument('--video', type=Path, help='shared GNOME testsrc2 clip beside its video.json')


def check_trials(trials, video, controls=CONTROLS, ntfs_inputs=None):
    require(__debug__, 'Python assertions are required for native and peer checks.')
    require(len(set(trials)) == len(trials) and set(trials) & PEERS.keys()
            and set(trials) <= set(OFFLINE) | PEERS.keys(),
            'Select distinct standard-user Immich observations.')
    offline = [t for t in trials if t in OFFLINE]
    if offline or ntfs_inputs is not None:
        batch.check_trials(offline, controls, ntfs_inputs)
    require((VIDEO in trials) == (video is not None), 'Supply --video only for the video trial.')
    if video is not None:
        require(video.name == CLIP and not video.is_symlink() and video.stat().st_size == CLIP_BYTES
                and digest(video) == CLIP_SHA, 'Expected the original synthetic GNOME clip.')
        report = read(video.with_name('video.json'))
        require(report['name'] == CLIP and report['bytes'] == video.stat().st_size
                and report['sha256'] == CLIP_SHA and report['allFramesDecoded'] is True,
                'Invalid shared clip receipt.')


def sources(trial):
    paths = {PEERS[trial], FIRST, WINDOWS/'real_immich.py', install.QA/'immich_server.py'}
    if trial == ALBUM:
        paths.update((install.HERE/'three_folder_peer.py', install.QA/'gnome_album_selection.py',
                      install.QA/'gnome_named_mirror.py'))
    if trial in TLS:
        paths.add(install.HERE/'https_disc.py')
    if trial == VIDEO:
        paths.update((install.HERE/'video_slot.py', install.QA/'video_sample.py'))
    return {str(path.relative_to(install.REPO)): digest(path) for path in sorted(paths)}


def inventory(folder, inputs, hashes, video):
    trial, files = inputs['trial'], inputs['files']
    require(set(inputs) == {'revision', 'packageSha256', 'trial', 'files', 'isoSha256', 'pythonSha256',
                            'nativeImports', 'manifestSha256', 'observerDiscSha256'},
            'Unexpected provisioning options.')
    expected = {'app/'+key: hashes[key] for key in install.PACKAGE_FILES}
    scripts = [install.QA/name for name in install.IMMICH_FILES]
    if trial == ALBUM:
        scripts.extend((WINDOWS/'album_selection.py', WINDOWS/'album_selection.ps1'))
    if trial in TLS:
        scripts.extend((WINDOWS/'https_first.py', WINDOWS/'https_first.ps1',
                        install.QA.parent/'config-validation/apply-connection/windows-trust.ps1'))
        for name in https_disc.TLS_FILES:
            require(re.fullmatch('[a-f0-9]{64}', files[name]) and not (folder/name).exists(),
                    'Invalid TLS digest or retained test key material.')
            expected[name] = files[name]
    if trial == VIDEO:
        scripts.extend((WINDOWS/'video_guest.py', WINDOWS/'video_ui.ps1'))
        require(read(folder/'video.json') == read(video.with_name('video.json')), 'Different video metadata.')
        expected[CLIP] = CLIP_SHA
        expected['video.json'] = digest(folder/'video.json')
    else:
        expected['sample.png'] = digest(folder/'sample.png')
        if trial == HTTPS:
            require((folder/'sample.png').read_bytes() == SERVER['https_first_png'](), 'Different HTTPS original.')
    expected.update({str(path.relative_to(install.REPO)): digest(path) for path in scripts})
    manifest = json.dumps(install.manifest(inputs, files), indent=2) + '\n'
    require(files == expected and hashlib.sha256(manifest.encode()).hexdigest() == inputs['manifestSha256'],
            'Different staged observer inventory or manifest.')


def verify_album(attempt, ready, server, result):
    fixture = ready['fixture']
    photo = attempt/'shared-photo.png'
    require(fixture == result['fixture'] and digest(photo) == fixture['sha256']
            and photo.stat().st_size == result['checks']['initial']['file']['bytes']
            and not server['uploads'], 'Different donor or unexpected upload.')
    members = {key: [[fixture['assetId'], fixture['filename']]] for key in ('library', *fixture['albums'].values())}
    reads = 0
    for phase, count in (('initial', 1), ('applied', 2), ('restart', 2)):
        current = server['checks'][phase]
        require(current == dict(result['checks'][phase]['host'], memberships=members, albumReads=current['albumReads'])
                and current['originalReads'] == count and current['albumReads'] > reads,
                'Album read, membership or restart differs from the original guest observation.')
        reads = current['albumReads']
    requests = server['requests']
    require(sorted(requests) == sorted([r['method'], r['path'], r['status']] for r in result['requests'])
            and requests.count(['GET', '/api/assets/'+fixture['assetId']+'/original', 200]) == 2
            and all(method == 'GET' or (method, path) == ('POST', '/api/search/metadata')
                    or not 200 <= status < 300 for method, path, status in requests),
            'Missing original read or unexpected library change.')


def verify_stream(attempt, child, result, upload):
    probe = read(attempt/'probe.json')
    times = result['videoProbeSeconds']
    route = 'usb-slot' if sum(times) > 2.1 else 'serial'
    slot = child['videoSlot']
    require(probe['durations'] == times and len(times) == len(probe['sha256']) == 4
            and all(0 < t < 120 for t in times) and probe['route'] == route
            and probe['slot'] == (slot if route == 'usb-slot' else None)
            and probe['chunkBytes'] == slot['bytes'] == video_slot.CHUNK
            and slot['imageBytes'] == video_slot.IMAGE_BYTES, 'Different video transport probe.')
    guest = result['videoUpload']
    size = guest['bytes']
    require(upload == read(attempt/'stream.json') and upload['route'] == guest['route'] == route
            and upload['result'] == 'created' and upload['filename'] == CLIP and upload['sha256'] == CLIP_SHA
            and upload['id'] == guest['assetId'] and upload['status'] == guest['status'] == 201
            and upload['bytes'] == CLIP_BYTES and upload['bytes'] < size <= upload['bytes'] + 65536
            and upload['multipartBytes'] == size and upload['multipartSha256'] == guest['multipartSha256']
            and upload['frames'] == guest['chunks'] == (size + video_slot.CHUNK - 1)//video_slot.CHUNK,
            'Video stream differs from the measured Windows upload.')


def verify_upload(attempt, inputs, child, ready, server, result):
    trial = inputs['trial']
    checks = server['checks']
    asset = checks['upload']['remote']
    upload, = server['uploads']
    original = CLIP if trial == VIDEO else 'sample.png'
    length = CLIP_BYTES if trial == VIDEO else (attempt.parents[1]/original).stat().st_size
    require(ready['sampleSha256'] == inputs['files'][original] == asset['sha256']
            and ready['containerLimitsMiB'] == CAPS and asset['assetCount'] == 1
            and asset['members'] == [upload['id']] and asset['albumId'] and asset['originalBytes'] == length
            and upload['status'] in (200, 201), 'Different server original, album or upload.')
    for phase, observation in zip(('upload', 'restart'), result['observations'], strict=True):
        check = checks[phase]
        snapshot = observation['snapshot']
        require(check['remote'] == asset and check['uploads'] == 1 and check['local'] == snapshot
                and snapshot['assetId'] == asset['assetId'] == upload['id']
                and snapshot['album'] == asset['albumName'], 'Server and Windows snapshots differ.')
    requests = server['requests']
    posts = [i for i, (method, path, status) in enumerate(requests)
             if (method, path) == ('POST', '/api/assets') and 200 <= status < 300]
    require(len(posts) == 1 and requests[posts[0]][2] == upload['status']
            and posts[0] < checks['upload']['requests'] < checks['restart']['requests'] == len(requests),
            'Expected one successful upload before the restart.')
    if trial in TLS:
        tls = result['tls']
        require(ready['rootDerSha256'] == tls['rootDerSha256'] == inputs['files']['qa-root.der']
                and ready['leafPemSha256'] == tls['leafPemSha256'] == inputs['files']['qa-server.pem']
                and tls['accepted']['handshakes'] and tls['accepted']['requests'] == len(requests)
                and all(tls['trust'][k] is True for k in ('absentBefore', 'presentAfterAdd', 'absentAfterCleanup')),
                'TLS trust or request evidence changed.')
    if trial == HTTPS:
        require(checks['untrusted'] == dict(requests=0, uploads=0, assets=[]), 'Untrusted transfer.')
    if trial == VIDEO:
        require(asset['type'] == 'VIDEO', 'Expected a video original.')
        verify_stream(attempt, child, result, upload)


def evidence(folder, inputs, child):
    trial = inputs['trial']
    attempt = folder/'immich/attempt-1'
    require(list((folder/'immich').iterdir()) == [attempt] and not child.get('observerFailures')
            and not child.get('retryInputs'), 'Expected exactly one fresh Immich session.')
    ready, server = read(attempt/'ready.json'), read(attempt/'server.json')
    project = ready['composeProject']
    version = ready['server' if trial == ALBUM else 'version']
    require(re.fullmatch(PROJECT, project) and ready['serverImage'] == SERVER['SERVER']
            and [version[k] for k in ('major', 'minor', 'patch')] == [3, 4, 2]
            and ready['sourceRevision'] == inputs['revision'] and ready['packageSha256'] == inputs['packageSha256']
            and ready['hostAvailableBeforeStart'] >= int(4.8*install.GIB) + sum(CAPS.values())*install.MIB
            and server == dict(ready, **{k: server[k] for k in ('uploads', 'checks', 'requests')})
            and read(attempt/'cleanup.json') == dict(project=project, containers=[], volumes=[], networks=[]),
            'Unconfirmed Immich revision, reserve or cleanup.')
    phases = ('initial', 'applied', 'restart') if trial == ALBUM else ('upload', 'restart')
    if trial == HTTPS:
        phases = ('untrusted', *phases)
    require(server['checks'] == {phase: read(attempt/(phase+'.json')) for phase in phases},
            'Server phase receipts differ.')
    result = read(folder/'native-com1-result.json')
    if trial == ALBUM:
        verify_album(attempt, ready, server, result)
    else:
        verify_upload(attempt, inputs, child, ready, server, result)
    names = {'ready.json', 'server.json', 'cleanup.json', *(p+'.json' for p in phases)}
    if trial == ALBUM:
        names.add('shared-photo.png')
    if trial == VIDEO:
        names.update(('stream.json', 'probe.json', 'stream-progress.jsonl'))
    require({p.name for p in attempt.iterdir()} == names, 'Unexpected or missing peer files.')
    return dict(project=project, receipts={name: digest(attempt/name) for name in sorted(names)})


def verify(package, receipt, output, trials, *, ram=3072, video=None, controls=CONTROLS, ntfs_inputs=None):
    check_trials(trials, video, controls, ntfs_inputs)
    seed = {name: digest(install.HERE/name) for name in ('provision.ps1', 'session.ps1', 'clear-logon.ps1')}
    seed['finish.ps1'] = digest(install.CORE/'finish.ps1')
    seed['python.zip'] = install.bootstrap.PYTHON_SHA
    require(read(output/'inputs.json')['files'] == seed, 'Different standard-user provisioning.')
    projects = set()
    roots = set()

    def compare(folder, inputs, child, pin, hashes):
        if inputs['trial'] in OFFLINE:
            require('peer' not in child, 'Unexpected server on an offline desktop.')
            previous = control(inputs, controls, pin)
            extra_inventory(inputs, child, pin, hashes, ntfs_inputs)
            return dict(controlRevision=previous)
        inventory(folder, inputs, hashes, video)
        observed = evidence(folder, inputs, child)
        require(child['peer'] == dict(observed, sources=sources(inputs['trial']), exit=0)
                and observed['project'] not in projects, 'Changed or reused Immich peer.')
        projects.add(observed['project'])
        if inputs['trial'] in TLS:
            root = inputs['files']['qa-root.der']
            require(root not in roots, 'The guests shared a trust root.')
            roots.add(root)
        return dict(project=observed['project'], serverSha256=observed['receipts']['server.json'])

    return verify_batch(package, receipt, output, trials, ram, compare)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    print(json.dumps(verify(**vars(parser.parse_args())), separators=(',', ':')))
