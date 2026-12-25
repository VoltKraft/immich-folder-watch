"""Check the Windows manual scan against an empty, isolated Immich library."""
from hashlib import sha256
import json
from urllib.parse import urlsplit

from folder_scope import MODE, OLD, NEW, PHASES, require
from three_folder_peer import PREFIX, READY, SERVER, forward, line, memory_before_start, private_server, save
from first_launch_peer import main
from real_immich import inventory
from scan_revision import ScanRevision


def exchange(port, stream, api, key, out, receipt):
    origin = urlsplit(api.url)
    scan = ScanRevision(api, key, out, 'fixed', inventory)
    require(tuple(scan.phases) == PHASES, 'Unexpected manual scan scenario.')
    checks, uploads, requests = {}, [], []
    port.sendall(b'IFW-IMMICH HOST-READY\n')
    while len(checks) < len(PHASES):
        frame = line(stream)
        if not frame:
            continue
        require(frame != READY and frame.startswith(PREFIX), 'Expected one uninterrupted Windows observation.')
        message = json.loads(frame[len(PREFIX):])
        if 'check' in message:
            phase = PHASES[len(checks)]
            require(message['check'] == phase, 'Out of order scan observation.')
            snapshot = message['snapshot']
            remote = scan.check(phase, snapshot, uploads, requests)
            if remote['assets']:
                # ScanRevision.check compared the actual downloaded bytes to both PNGs.
                remote['originalSha256'] = receipt['photos'][NEW]
            checks[phase] = dict(local=snapshot, remote=remote)
            save(out/(phase+'.json'), checks[phase])
            if phase == 'restart':
                save(out/'server.json', dict(receipt, checks=checks, requests=requests, uploads=uploads))
            reply = {'verified': phase}
        else:
            reply = forward(origin, key, message, uploads)
            requests.append([message['method'], urlsplit(message['path']).path, reply['status']])
        port.sendall(json.dumps(reply, separators=(',', ':')).encode() + b'\n')
    return True


def attempt(port, stream, sample, inputs, out, *, socket_path):
    require(__debug__ and out.name == 'attempt-1', 'Run one fresh observation with assertions enabled.')
    photos = {OLD: (out.parents[1]/OLD).read_bytes(), NEW: sample}
    hashes = {name: sha256(data).hexdigest() for name, data in photos.items()}
    require(hashes[NEW] != hashes[OLD] and all(hashes[n] == inputs['files'][n] for n in photos),
            'Expected distinct original photos from the current disc.')
    for name, photo in photos.items():
        with (out/name).open('xb') as stream_file:
            stream_file.write(photo)
    available = memory_before_start()
    with private_server(out) as (_, api, project):
        _, (key,) = SERVER['create_api_keys'](api, SERVER['PERMISSIONS'])
        version = api.call('GET', '/server/version', headers={'x-api-key': key})
        require([version[k] for k in ('major', 'minor', 'patch')] == [3, 4, 2] and not inventory(api, key),
                'Expected a fresh Immich 3.4.2 instance.')
        receipt = dict(sourceRevision=inputs['revision'], packageSha256=inputs['packageSha256'],
                       composeProject=project, hostAvailableBeforeStart=available, serverImage=SERVER['SERVER'],
                       version=version, containerLimitsMiB=SERVER['WINDOWS_FIXTURE_LIMITS_MIB'], photos=hashes)
        save(out/'ready.json', receipt)
        return exchange(port, stream, api, key, out, receipt)


if __name__ == '__main__':
    require(__debug__, 'Run without optimization.')
    main(attempt, trials=(MODE,))
