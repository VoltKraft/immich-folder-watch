"""Repeat the 257-photo worker trial with a separate Linux inotify quota."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import immich_server
import large_folder_immich
from native_watch_container import IMAGE


def fixture_network(area, ip):
    project = json.loads((area / 'compose.json').read_bytes())['name']
    assert re.fullmatch('ifw-proto-[0-9a-f]{32}', project)
    network, = json.loads(subprocess.check_output(
        ['docker', 'network', 'inspect', project + '_default']))
    assert network['Internal'] and network['Labels']['com.docker.compose.project'] == project
    server, = (c for c in network['Containers'].values()
               if c['IPv4Address'].split('/')[0] == ip)
    assert server['Name'] == project + '-server-1'
    return network['Id']


def isolated_trial(worker):
    scripts = ('immich_server.py', 'large_folder_immich.py', 'large_folder_deletion.py',
               'large_folder_moves.py', 'sync_flow.py', 'worker_flow.py', 'upload_new_stop.py',
               'native_watch_container.py', Path(__file__).name)
    with tempfile.TemporaryDirectory(prefix='ifw-unlink-') as tmp:
        payload = Path(tmp) / 'trial'
        payload.mkdir()
        payload.chmod(0o755)
        inputs = {}
        for src, name in [(worker, 'worker'), *((HERE / s, s) for s in scripts)]:
            target = payload / name
            shutil.copyfile(src, target)
            target.chmod(0o555 if name == 'worker' else 0o444)
            inputs[name] = hashlib.sha256(target.read_bytes()).hexdigest()
        assert inputs['worker'] == hashlib.sha256(worker.read_bytes()).hexdigest()
        with immich_server.disposable_server(low_memory=True) as (area, peer):
            ip = urlsplit(peer.url).hostname
            network = fixture_network(area, ip)
            raw = subprocess.check_output([
                'docker', 'run', '--rm', '--pull=never', '--network', network, '--read-only',
                '--user', '65532:65532', '--cap-drop=ALL', '--security-opt=no-new-privileges',
                '--log-driver=none', '--pids-limit=96', '--cpus=2', '--memory=512m',
                '--env', 'HOME=/tmp', '--tmpfs', '/tmp:rw,nodev,nosuid,noexec,size=128m,mode=1777',
                '--volume', f'{payload}:/trial:ro,Z', IMAGE, 'timeout', '600',
                'python', '-IB', '/trial/' + Path(__file__).name, '--inside', ip,
            ], timeout=635)
    result = json.loads(raw)
    assert result['workerSha256'] == inputs['worker']
    assert result['checkedOriginals'] == result['uploadedAssets'] == 257
    assert result['trashed'] and result['activeAlbumMembers'] == 256
    return dict(result, observerImage=IMAGE, inputs=inputs, uid=65532)


def inside(ip):
    assert os.geteuid() == 65532 and HERE == Path('/trial')
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        libc = ctypes.CDLL(None, use_errno=True)
        fd = libc.inotify_init1(os.O_CLOEXEC)
        if fd < 0:
            raise OSError(ctypes.get_errno(), 'inotify_init1')
        try:
            if libc.inotify_add_watch(fd, os.fsencode(tmp), 0x100) < 0:  # IN_CREATE
                raise OSError(ctypes.get_errno(), 'inotify_add_watch')
        finally:
            os.close(fd)
        return large_folder_immich.trial(HERE / 'worker', Path(tmp), immich_server.Peer(ip), False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions are required for this comparison')
    if len(sys.argv) == 3 and sys.argv[1] == '--inside':
        print(json.dumps(inside(sys.argv[2])))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('worker', type=Path)
        parser.add_argument('--output', type=Path, required=True)
        args = parser.parse_args()
        if os.path.lexists(args.output):
            parser.error('Choose a new report file')
        result = isolated_trial(args.worker.resolve(strict=True))
        with args.output.open('x') as out:
            print(json.dumps(result, indent=2), file=out)
