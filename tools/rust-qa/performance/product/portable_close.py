"""Exercise a portable pair on a private Xwayland display without recording a package budget."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import time

NAME = 'immich-folder-watch'
EDITOR = Path('/portable') / NAME
WORKER = EDITOR.with_name(NAME + '-worker')


def launch(editor, worker, out, *, bundle=None):
    import compare as host
    os.umask(0o077)
    pins, mounts = host.inputs(host.DEFAULT if bundle is None else bundle.resolve(strict=True))
    pins['portable'] = {NAME: host.sha(editor), WORKER.name: host.sha(worker)}
    if bundle is not None:
        host.require(all(pins['candidate']['files']['bin/'+name] == digest
                         for name, digest in pins['portable'].items()), 'Portable pair differs from selected package')
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    host.save(out / 'inputs.json', pins)
    # The portable HTTP adapter also initializes system trust on loopback.
    # This namespace has a private /etc and no distribution runtime.
    trust = Path('/etc/ssl/certs/ca-certificates.crt').resolve(strict=True)
    mounts.append((trust, '/etc/ssl/certs/ca-certificates.crt'))
    command = host.session_command(out, mounts + [(editor, EDITOR), (worker, WORKER)])
    command[-1] = '/driver/product/portable_close.py'
    with (out / 'session.log').open('xb') as log:
        subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=160)
    result = json.loads((out / 'result.json').read_bytes())
    host.require(result['portable'] == pins['portable'] and result['normalQuit']
                 and result['cycles'] == 24 and result['rapidCloses'] == 12,
                 'Incomplete portable close trial')
    print(json.dumps(result))


def trial():
    import desktop as d
    pins = json.loads((d.OUT / 'inputs.json').read_bytes())
    result = {'portable': {p.name: d.sha(p) for p in (EDITOR, WORKER)}, 'cycles': 0}
    d.require(result['portable'] == pins['portable'], 'Portable pair changed')
    with ExitStack() as stack:
        session = d.desktop(stack, pins, result)
        profile = d.HOME / 'private'
        media = d.HOME / 'camera'
        media.mkdir()
        def worker(verb, draft=None):
            cmd = [WORKER, '--profile', profile, verb]
            return json.loads(subprocess.run(cmd, input=json.dumps(draft) if draft else '', text=True,
                                            capture_output=True, timeout=30, check=True).stdout)
        source = dict(path=str(media), mode='uploadNew', includeSubdirectories=True, extensions=['.jpg'])
        saved = worker('save', dict(worker('describe'), sources=[source], apiKey=d.KEY, allowInsecureHttp=True,
                            serverUrl=f'http://127.0.0.1:{session.peer.server_port}/api', batchIntervalSeconds=1))
        d.require(saved['hasApiKey'] and saved['sources'][0]['mode'] == 'uploadNew', 'Incomplete profile')
        env = dict(os.environ)
        env.pop('WAYLAND_DISPLAY', None)
        env['SSL_CERT_FILE'] = '/etc/ssl/certs/ca-certificates.crt'
        class Client:
            alive = d.Product.alive
            probe = d.Product.probe
            call = d.Product.call
            show = d.Product.show
            quit = d.Product.quit
        client = Client()
        client.session, client.worker, client.log = session, None, d.OUT / 'portable.log'
        client.process = client.child = d.checked_start(stack, [EDITOR, '--profile', profile], client.log, env=env)
        xid = d.wait_for(lambda: client.probe(session.display.visible), 25, 'No editor')
        pid = client.child.pid
        d.require(d.window(session.display, xid)['xserverClientPid'] == pid, 'Wrong X11 client')
        def watcher():
            for child in Path('/proc').glob('[0-9]*/exe'):
                try:
                    if (child.samefile(WORKER) and int((child.parent/'stat').read_text().rsplit(')', 1)[1].split()[1]) == pid
                            and b'watch' in (child.parent/'cmdline').read_bytes().split(b'\0')):
                        return child.parent
                except (FileNotFoundError, ProcessLookupError):
                    continue
        client.worker = d.wait_for(watcher, 15, 'No watcher')
        def registered():
            return next((s.split()[1] for s in d.WATCH.read_text().splitlines()
                         if s.startswith('REGISTERED io.github.voltkraft.ImmichFolderWatch.Prototype.p')), None)
        client.name = d.wait_for(registered, 12, 'Missing tray registration')
        time.sleep(1)
        def reopen(wait_for_damage):
            d.action(client, session.display, False)
            session.display.drain()
            time.sleep(.025)
            d.action(client, session.display, True)
            if wait_for_damage:
                d.wait_for(session.display.drain, 4, 'No new damage on reopen')
            d.require(session.display.visible() == xid and watcher() == client.worker, 'Editor or watcher replaced')

        for _ in range(24):
            reopen(True)
            result['cycles'] += 1
            time.sleep(.025)
        # Exercise Close during remap without waiting for the first paint.
        # On the following Open the retained window must still draw.
        result['rapidCloses'] = 0
        for _ in range(12):
            reopen(False)
            time.sleep(.025)
            reopen(True)
            result['rapidCloses'] += 1
            time.sleep(.025)
        client.quit()
        d.require(not client.worker.exists() and not session.peer.uploads, 'Watcher or unexpected transfer')
    d.save(d.OUT / 'result.json', dict(result, normalQuit=True))


if __name__ == '__main__':
    if Path(__file__) == Path('/driver/product/portable_close.py') and len(sys.argv) == 1:
        trial()
    else:
        import argparse
        parser = argparse.ArgumentParser(description=__doc__)
        for key in ('editor', 'worker', 'output'):
            parser.add_argument(key, type=Path)
        parser.add_argument('--bundle', type=Path, help='Require both images to match this pinned Flatpak')
        args = parser.parse_args()
        launch(args.editor.resolve(strict=True), args.worker.resolve(strict=True), args.output.resolve(), bundle=args.bundle)
