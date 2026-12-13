"""Check private source admission and recursive cleanup on the disposable NTFS desktop."""
from contextlib import ExitStack
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import threading


HERE = Path(__file__).resolve().parent
FILES = ('shipping', 'service', 'recovery', 'stage', 'copy')
SPELLINGS = ('localAlias', 'shippingCase', 'shippingJunction', 'serviceCase', 'serviceJunction',
             'recoveryCase', 'stageCase', 'stageDot', 'stageJunction', 'copyJunction')
DRAFT = ('save', 'check-draft', 'apply')
SAVED = ('scan', 'watch', 'export-for-dotnet')
ORDINARY = b'ordinary: true\n'


def original(name):
    return f'# Synthetic NTFS private fixture {name}\n'.encode()


def verify(report, worker):
    if (report['workerSha256'] != worker or report['refused'] != {n: list(DRAFT) for n in SPELLINGS}
            or report['savedRefused'] != list(SAVED) or report['protectedConnections'] != 0
            or report['settingsUnchanged'] is not True or report['fixturesRemoved'] is not True
            or report['uploads'] != [hashlib.sha256(ORDINARY).hexdigest()]
            or report['siblingRemoved'] is not True or report['scanUploads'] != [1, 0]
            or set(report['private']) != set(FILES)):
        raise ValueError('Incomplete private profile protection or unexpected transfer on NTFS.')
    for name in FILES:
        before, after, digest = report['private'][name]
        if not before or before != after or digest != hashlib.sha256(original(name)).hexdigest():
            raise ValueError(f'Changed private data in {name}.')


class Peer(ThreadingHTTPServer):
    connections = 0
    rejected_key_requests = 0

    def get_request(self):
        connection = super().get_request()
        self.connections += 1
        return connection


def junction(stack, link, target):
    subprocess.run([r'C:\Windows\System32\cmd.exe', '/d', '/c', 'mklink', '/J', link, target],
                   check=True, capture_output=True, timeout=10)
    if not link.is_junction() or not link.samefile(target):
        raise RuntimeError('Expected an NTFS junction to the synthetic location.')
    stack.callback(link.rmdir)
    return link


def fixtures(stack, area, local, common):
    media = area/'media'
    locations = dict(shipping=local/'Immich Folder Watch', service=common/'Immich Folder Watch',
                     recovery=local/'IFW Service 1.6.3 Recovery', stage=media/'IfW-ImPoRt-42-314/active',
                     copy=media/'independent-copy/backups')
    files = {}
    for name, folder in locations.items():
        # Never open an existing donor. Only remove the exact entries this trial created.
        folder.mkdir(parents=name in ('stage', 'copy'))
        if name in ('shipping', 'service', 'recovery'):
            stack.callback(folder.rmdir)
        path = folder/'config.yaml'
        with path.open('xb') as stream:
            stream.write(original(name))
        stack.callback(path.unlink, missing_ok=True)
        files[name] = path
    (locations['copy'].parent/'prototype-v1').touch(exist_ok=False)
    stage = locations['stage'].parent
    spellings = dict(
        localAlias=junction(stack, area/'local', local)/'Immich Folder Watch',
        shippingCase=local/'iMMiCH fOLDER waTCH',
        shippingJunction=junction(stack, area/'donor', locations['shipping']),
        serviceCase=common/'IMMICH folder WATCH',
        serviceJunction=junction(stack, area/'service', locations['service']),
        recoveryCase=local/'ifw SERVICE 1.6.3 recovery',
        stageCase=media/'IFW-IMPORT-42-314/ACTIVE',
        stageDot=media/(stage.name + '.'),
        stageJunction=junction(stack, area/'stage-child', locations['stage']),
        copyJunction=junction(stack, area/'copy-child', locations['copy']))
    for key, path in spellings.items():
        name = 'shipping' if key == 'localAlias' else next(n for n in FILES if key.startswith(n))
        if not path.samefile(stage if key == 'stageDot' else locations[name]):
            raise RuntimeError(f'{key} did not select the same NTFS directory.')
    return media, files, spellings


def exercise(area, worker, env, peer, key, media, files, spellings):
    profile = area/'independent'
    url = f'http://127.0.0.1:{peer.server_port}/api'
    before = {name: path.stat().st_ino for name, path in files.items()}

    def call(action, draft=None, refusal=None):
        result = subprocess.run([worker, '--profile', profile, action], cwd=area, env=env, encoding='utf-8',
                                input=json.dumps(draft) if draft else '', capture_output=True, timeout=30)
        if key in result.stdout + result.stderr:
            raise RuntimeError('Worker printed the synthetic key.')
        if refusal:
            if (result.returncode != 1 or result.stdout or peer.connections
                    or 'separate directories' not in json.loads(result.stderr)['error']):
                raise RuntimeError(f'Expected a refusal before network access at {refusal}/{action}.')
            return action
        if result.returncode:
            raise RuntimeError(f'Unexpected worker exit {result.returncode} during {action}.')
        return json.loads(result.stdout)

    def draft(path):
        source = dict(path=str(path), mode='uploadAll', extensions=['.yaml'],
                      includeSubdirectories=True, deleteAfterUpload=True)
        return dict(initial, serverUrl=url, apiKey=key, allowInsecureHttp=True,
                    batchIntervalSeconds=1, sources=[source])

    initial = call('describe')
    settings = profile/'active/config.yaml'
    untouched = settings.read_bytes()
    refused = {}
    for name, path in spellings.items():
        refused[name] = [call(action, draft(path), name) for action in DRAFT]
        if settings.read_bytes() != untouched:
            raise RuntimeError(f'Refused draft changed settings for {name}.')
    # Simulate settings saved by an older worker before this safety check existed.
    unsafe = json.dumps({
        'immich': dict(serverApiUrl=url, apiKey=key, allowInsecureHttp=True),
        'watch': dict(sources=[dict(path=str(spellings['stageJunction']), syncMode='uploadAll',
                                    extensions=['.yaml'], deleteAfterUpload=True)])}).encode()
    settings.write_bytes(unsafe)
    saved = [call(action, refusal='saved') for action in SAVED]
    if settings.read_bytes() != unsafe:
        raise RuntimeError('Saved source refusal changed the profile.')
    connections = peer.connections
    sibling = media/'ifw-import-42-summer/ordinary.yaml'
    sibling.parent.mkdir()
    (sibling.parent/'prototype-v1').touch()
    sibling.write_bytes(ORDINARY)
    initial = call('describe')
    call('save', draft(media))
    scans = [call('scan'), call('scan')]
    if any(row['failed'] or row['pending'] for row in scans):
        raise RuntimeError('Recursive cleanup failed or remained pending.')
    private = {name: [before[name], path.stat().st_ino, hashlib.sha256(path.read_bytes()).hexdigest()]
               for name, path in files.items()}
    return dict(refused=refused, savedRefused=saved, protectedConnections=connections,
                settingsUnchanged=True, private=private, siblingRemoved=not sibling.exists(),
                scanUploads=[row['uploaded'] for row in scans],
                uploads=[hashlib.sha256(data).hexdigest() for data in peer.uploads])


def trial(area, worker, env):
    work = Path(r'C:\ifw-ui')
    local = Path(r'C:\Users\ifw-ui\AppData\Local')
    common = Path(r'C:\ProgramData')
    if (os.name != 'nt' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or env['COMPUTERNAME'].upper() != 'IFW-DESKTOP-QA' or env['USERNAME'].lower() != 'ifw-ui'
            or area.parent != work or not area.name.startswith('unlink-')
            or worker != work/'app/immich-folder-watch-worker.exe'
            or Path(env['LOCALAPPDATA']) != local or Path(env['PROGRAMDATA']) != common
            or any(path.resolve(strict=True) != path for path in (area, local, common))):
        raise RuntimeError('Expected the disposable standard account and its local NTFS directories.')
    env = {k: v for k, v in env.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    flow = runpy.run_path(str(HERE/'worker_flow.py'))
    with ExitStack() as stack:
        media, files, paths = fixtures(stack, area, local, common)
        peer = stack.enter_context(Peer(('127.0.0.1', 0), flow['Peer']))
        peer.uploads = []
        threading.Thread(target=peer.serve_forever, daemon=True).start()
        stack.callback(peer.shutdown)
        result = exercise(area, worker, env, peer, flow['KEY'], media, files, paths)
    with worker.open('rb') as program:
        result['workerSha256'] = hashlib.file_digest(program, 'sha256').hexdigest()
    result['fixturesRemoved'] = all(not path.exists() for path in files.values())
    return result
