"""Verify the fresh Windows desktop and optional paired GNOME editor on private Immich."""
import argparse
from contextlib import ExitStack, closing, contextmanager
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import runpy
import signal
import socket
import time
from urllib.parse import urlsplit

from real_immich import PROTO, SERVER, forward, inventory, mirror_inventory, verify


READY = b'IFW-IMMICH READY'
PREFIX = b'IFW-IMMICH '
FRAME_LIMIT = 100000


def save(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')


def line(stream):
    raw = stream.readline(FRAME_LIMIT + 1)
    if not raw:
        raise EOFError('The guest disconnected before its inventory checks were complete.')
    if len(raw) > FRAME_LIMIT or not raw.endswith(b'\n'):
        raise ValueError('Invalid serial frame length.')
    return raw.rstrip(b'\r\n')


@contextmanager
def ready_server(sample, inputs, out):
    # Keep the existing desktop supervisor's reserve even at the container limits.
    caps = SERVER['WINDOWS_FIXTURE_LIMITS_MIB']
    required = int(4.8 * 1024**3) + sum(caps.values()) * 1024**2
    if inputs['trial'] == 'paired-desktops':
        required += 1024**3  # Separate GNOME session beside the guest and the private server.
    deadline = time.monotonic() + 90
    while True:
        available = int(next(row.split()[1] for row in Path('/proc/meminfo').read_text().splitlines()
                             if row.startswith('MemAvailable:'))) * 1024
        if available >= required:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError(f'Host has {available} bytes available and the fixture needs {required}.')
        time.sleep(1)

    with SERVER['disposable_server'](low_memory=True) as (work, api):
        _, (key,) = SERVER['create_api_keys'](api, SERVER['PERMISSIONS'])
        version = api.call('GET', '/server/version', headers={'x-api-key': key})
        assert [version[name] for name in ('major', 'minor', 'patch')] == [3, 4, 2]
        assert not inventory(api, key)
        receipt = dict(sourceRevision=inputs['revision'], packageSha256=inputs['packageSha256'],
                       sampleSha256=hashlib.sha256(sample).hexdigest(),
                       composeProject=json.loads((work/'compose.json').read_bytes())['name'],
                       serverImage=SERVER['SERVER'], version=version, containerLimitsMiB=caps,
                       hostAvailableBeforeStart=available)
        if inputs['trial'] in ('real-immich-https', 'real-immich-video') or 'service-connected.json' in inputs['files']:
            receipt['rootDerSha256'] = inputs['files']['qa-root.der']
            receipt['leafPemSha256'] = inputs['files']['qa-server.pem']
        save(out / 'ready.json', receipt)
        yield api, key, receipt


def attempt(port, stream, sample, inputs, out, *, socket_path):
    https = inputs['trial'] == 'real-immich-https'
    album = 'Legacy Album FromService' if inputs['trial'] == 'prototype-msi' else 'Windows Camera'
    connected = None
    if 'service-connected.json' in inputs['files']:
        from service_migration_connected_peer import ServiceAlbum
        assert inputs['trial'] == 'prototype-msi' and 'service-successor.json' in inputs['msiBuildInputs']
        connected = ServiceAlbum(sample)
    final_phase = 'complete' if connected is not None and inputs.get('serviceProfileGuards') else 'restart'
    with ready_server(sample, inputs, out) as (api, key, receipt):
        port.sendall(b'IFW-IMMICH HOST-READY\n')
        origin = urlsplit(api.url)
        uploads, requests, checks = [], [], {}
        while True:
            frame = line(stream)
            if not frame:
                continue
            if frame == READY:
                # Another observer attempt gets its own empty library and fresh account.
                save(out / 'interrupted.json', dict(requests=requests, uploads=uploads, checks=checks))
                return False
            if not frame.startswith(PREFIX):
                raise ValueError('Unexpected frame from the Windows test port.')
            msg = json.loads(frame[len(PREFIX):])
            if https and msg == {'check': 'untrusted'}:
                assets = inventory(api, key)
                assert not (checks or requests or uploads or assets), 'The refused TLS session reached the test account.'
                checks['untrusted'] = dict(requests=0, uploads=0, assets=assets)
                save(out / 'untrusted.json', checks['untrusted'])
                reply = {'verified': 'untrusted'}
            elif final_phase == 'complete' and msg == {'check': 'complete'}:
                # The repair trial opens the ordinary desktop again after its first
                # restart. Re-read the same two originals and album from Immich.
                earlier = {phase: checks[phase] for phase in ('service-old', 'upload')}
                remote = connected.verify(api, key, earlier, 'restart', checks['restart']['local'], uploads)
                assert remote == checks['restart']['remote'] and len(uploads) == 2
                save(out / 'server.json', dict(receipt, checks=checks, uploads=uploads, requests=requests,
                                                final=dict(remote=remote, uploads=len(uploads))))
                reply = {'verified': 'complete'}
            elif connected is not None and 'check' in msg:
                phase, snapshot = msg['check'], msg['snapshot']
                remote = connected.verify(api, key, checks, phase, snapshot, uploads)
                checks[phase] = dict(remote=remote, local=snapshot, requests=len(requests), uploads=len(uploads))
                save(out / (phase + '.json'), checks[phase])
                if phase == final_phase:
                    save(out / 'server.json', dict(receipt, checks=checks, uploads=uploads, requests=requests))
                reply = {'verified': phase}
            elif 'check' in msg:
                phase = 'restart' if 'upload' in checks else 'upload'
                assert msg['check'] == phase
                assert not https or 'untrusted' in checks
                snapshot = msg['snapshot']
                remote = verify(api, key, sample, snapshot, album_name=album)
                assert len(uploads) == 1 and uploads[0]['status'] in (200, 201)
                assert uploads[0]['id'] == remote['assetId']
                assert snapshot['fileId'] and snapshot['clock'] and snapshot['configRevision']
                checks[phase] = dict(remote=remote, local=snapshot, requests=len(requests), uploads=len(uploads))
                save(out / (phase + '.json'), checks[phase])
                if phase == 'restart':
                    assert remote == checks['upload']['remote'] and snapshot == checks['upload']['local']
                    save(out / 'server.json', dict(receipt, checks=checks, uploads=uploads, requests=requests))
                reply = {'verified': phase}
            else:
                before = len(uploads)
                reply = forward(origin, key, msg, uploads)
                requests.append([msg['method'], urlsplit(msg['path']).path, reply['status']])
                if connected is not None and msg['method'] == 'POST' and msg['path'] == '/api/assets':
                    with (out / 'asset-posts.jsonl').open('a', encoding='utf-8') as log:
                        json.dump(dict(request=len(requests), status=reply['status'],
                                       fileSubmitted=len(uploads) > before), log)
                        log.write('\n')
            port.sendall(json.dumps(reply, separators=(',', ':')).encode() + b'\n')
            if reply == {'verified': final_phase}:
                return True


def paired_attempt(port, stream, sample, inputs, out, *, socket_path, desktop, photos, paired):
    """Keep the Windows relay and GNOME editor on the same disposable library for one attempt."""
    for name, data in photos.items():
        (out/name).write_bytes(data)
    with ExitStack() as stack:
        api, key, receipt = stack.enter_context(ready_server(sample, inputs, out))
        pair = paired['PairedDesktop'](stack, desktop, out, inputs['revision'])
        port.sendall(b'IFW-IMMICH HOST-READY\n')
        origin = urlsplit(api.url)
        requests, uploads, checks = [], [], {}
        remote_asset = None
        phases = ('upload', 'restart', 'mirror', 'mirror-restart')
        while True:
            frame = line(stream)
            if not frame:
                continue
            if frame == READY:
                save(out / 'interrupted.json', dict(requests=requests, uploads=uploads, checks=checks))
                return False
            if not frame.startswith(PREFIX):
                raise ValueError('Unexpected frame from the paired Windows desktop.')
            msg = json.loads(frame[len(PREFIX):])
            if msg == {'publishRemote': True}:
                assert list(checks) == list(phases[:2]) and remote_asset is None
                remote_asset = pair.publish(paired['check_host_reserve'])
                reply = {'assetId': remote_asset}
            elif 'check' in msg:
                phase = phases[len(checks)]
                assert msg['check'] == phase
                snapshot = msg['snapshot']
                if phase in ('upload', 'restart'):
                    remote = verify(api, key, sample, snapshot)
                    assert len(uploads) == 1 and uploads[0]['id'] == remote['assetId']
                    if phase == 'upload':
                        pair.start(api, key, remote)
                    else:
                        assert remote == checks['upload']['remote'] and snapshot == checks['upload']['local']
                else:
                    assert remote_asset
                    remote = mirror_inventory(api, key, out, checks['restart']['remote'], remote_asset, snapshot)
                checks[phase] = dict(remote=remote, local=snapshot, requests=len(requests), uploads=len(uploads))
                save(out / (phase + '.json'), checks[phase])
                if phase == 'mirror-restart':
                    assert remote == checks['mirror']['remote'] and snapshot == checks['mirror']['local']
                    restart = paired['verify_requests'](checks, requests, uploads)
                    gnome = pair.finish(remote)
                    save(out / 'server.json', dict(receipt, checks=checks, uploads=uploads, requests=requests,
                                                   windowsMirrorRestart=restart, gnome=gnome))
                reply = {'verified': phase}
            else:
                reply = forward(origin, key, msg, uploads)
                requests.append([msg['method'], urlsplit(msg['path']).path, reply['status']])
            port.sendall(json.dumps(reply, separators=(',', ':')).encode() + b'\n')
            if reply == {'verified': 'mirror-restart'}:
                return True


def main(observer=attempt, *, trials=('real-immich', 'real-immich-https', 'prototype-msi')):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('socket', type=Path)
    parser.add_argument('sample', type=Path, help='the sealed synthetic original next to the VM inputs.json')
    parser.add_argument('output', type=Path, help='new evidence directory')
    if observer is attempt:
        parser.add_argument('--paired-gnome', type=Path, help='same-revision Linux x64 desktop for paired-desktops')
    args = parser.parse_args()
    os.umask(0o077)
    sample = args.sample.read_bytes()
    inputs = json.loads(args.sample.with_name('inputs.json').read_bytes())
    if getattr(args, 'paired_gnome', None):
        if inputs['trial'] != 'paired-desktops' or args.sample.name != 'sample.png':
            parser.error('Use --paired-gnome only with sample.png from a paired-desktops guest.')
        trials = ('paired-desktops',)
        paired = runpy.run_path(str(PROTO/'paired_desktops.py'))
        paired['linux_pair'](args.paired_gnome, inputs['revision'])
        photos = paired['photos'](args.sample.parent, inputs)
        observer = partial(paired_attempt, desktop=args.paired_gnome, photos=photos, paired=paired)
    if inputs['trial'] not in trials:
        parser.error('Select the peer for the current desktop trial. Paired desktops require --paired-gnome.')
    if inputs['trial'] == 'prototype-msi':
        modes = {'service-successor.json', 'service-portable.json'}
        assert len(modes.intersection(inputs['msiBuildInputs'])) == 1
    assert hashlib.sha256(sample).hexdigest() == inputs['files'][args.sample.name]
    args.output.mkdir(exist_ok=False)

    def terminate(_signal, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, terminate)
    with closing(socket.socket(socket.AF_UNIX)) as port:
        port.settimeout(35 * 60)
        socket_path = args.socket.resolve(strict=True)
        port.connect(str(socket_path))
        with port.makefile('rb') as stream:
            while line(stream) != READY:
                pass  # Firmware can write boot messages before the guest owns its serial port.
            port.settimeout(600)
            for number in range(1, 5):
                out = args.output / f'attempt-{number}'
                out.mkdir()
                if observer(port, stream, sample, inputs, out, socket_path=socket_path):
                    # The guest supervisor writes its own result after our final reply.
                    # A retry requested there must start with an empty server as well.
                    try:
                        while line(stream) != READY:
                            pass
                    except EOFError:
                        return
    raise RuntimeError('No Windows observer attempt completed both independent server checks.')


if __name__ == '__main__':
    main()
