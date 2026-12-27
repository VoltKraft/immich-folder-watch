"""Opt-in watch-child exit, error and manual restart on the same disposable Windows console."""
import argparse
from contextlib import closing
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback


HERE = Path(__file__).resolve().parent
MODE = 'watch-exit'
WORK = Path('C:/ifw-ui')
GUI, WORKER = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
STANDARD = 'c721bf15d63ca0f32307babf3278df71315fd256773c331519cc3cc4e45ec9b0'
SESSION = 'bd6b5acd408d5f4716820e5274939ce221b34d86d99b0846fd72a89e589444fd'
PHOTOS = {'first.jpg': b'\xff\xd8watch-exit first\xff\xd9', 'next.jpg': b'\xff\xd8watch-exit next\xff\xd9'}
IDS = ['synthetic-photo-id', 'after-restart-id']


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_package(revision, package, entries):
    runpy.run_path(str(HERE/'candidate_pair.py'))['check_package'](revision, package, entries)


def stage_session(seed):
    """Pin a separate one-attempt observer on the fresh seed, leaving the snapshot login intact."""
    path = seed/'session.ps1'
    require(not path.is_symlink() and path.stat().st_nlink == 1 and not path.samefile(HERE/'session.ps1')
            and digest(path) == STANDARD, 'Expected a separate standard login copy.')
    entry = b"        'album-names' { 'album_names.py' }\n"
    modes = b"'clock-notifications','album-names','device-recovery','no-tray','ntfs-unchanged','pipe-loss')"
    data = path.read_bytes().replace(entry, entry + b"        'watch-exit' { 'watch_exit.py' }\n")
    data = data.replace(modes, modes[:-1] + b",'watch-exit')")
    require(sha256(data).hexdigest() == SESSION, 'Review the console dispatch before running.')
    path.write_bytes(data)
    require(digest(path) == SESSION, 'Login medium changed.')
    return SESSION


def sources():
    qa = HERE.parents[1]/'prototype'
    files = [Path(__file__), HERE/'watch_exit.ps1', HERE/'candidate_pair.py',
             qa/'worker_flow.py', qa/'windows_editor.py']
    data = {path.name: path.read_bytes() for path in files}
    adapted = runpy.run_path(str(HERE/'clock_notifications.py'))['observer_sources']()
    data['windows_guest.py'] = next(content for name, content in adapted if name == 'windows_guest.py')
    return data


def stage(job):
    files = sources()
    for name, data in files.items():
        with (job/name).open('xb') as stream:
            stream.write(data)
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def identity(row, desktop):
    return (all(type(row[k]) is int and row[k] > 0 for k in ('pid', 'created', 'session'))
            and row['session'] == desktop['session'])


def verify(inputs, desktop, result):
    pair = {name: inputs['files']['app/'+name] for name in (GUI, WORKER)}
    check_package(inputs['revision'], inputs['packageSha256'], pair)
    require(inputs['trial'] == MODE and result['sourceRevision'] == inputs['revision']
            and result['packageSha256'] == inputs['packageSha256'] and result['sha256'] == pair
            and inputs['watchExitSessionSha256'] == result['watchExitSessionSha256'] == SESSION
            and all(inputs['files'].get(name) == sha256(data).hexdigest() for name, data in sources().items()),
            'Wrong application, observer or console script.')
    require('error' not in result and result['standardUser'] is True and result['architecture'] == 'AMD64'
            and result['profilesRemoved'] is True, 'Incomplete offline watch-exit trial.')
    ui = result['ui']
    app, first, second = ui['editor'], ui['first'], ui['second']
    require(identity(app, desktop) and type(app['hwnd']) is int and app['hwnd'] > 0
            and app == ui['atError'] == ui['afterRestart']
            and type(ui['explorer']) is int and ui['explorer'] == desktop['explorer'] and ui['explorer'] > 0,
            'The original editor or Explorer changed.')
    require(all(identity(row, desktop) and row['parent'] == app['pid'] and row['sha256'] == pair[WORKER]
                and row['exactProfile'] is True and row['verb'] == 'watch'
                and row['revision'] == result['yamlBefore'] for row in (first, second))
            and app['created'] <= first['created'] < second['created']
            and len({app['pid'], first['pid'], second['pid'], ui['explorer']}) == 4,
            'Expected two distinct watch children of the original editor.')
    code = ui['unexpectedExit']
    require(type(code) is int and 0 < code < 2**32 and code != 259
            and ui['errorTitle'] == 'Sync error' and ui['start'] == 'Start watching'
            and ui['diagnostic'] in (f'Worker exited with exit code: {code}',
                                     f'Worker exited with exit code: {code:#x}',
                                     f'Worker exited with exit code: {code - 2**32}' if code >= 2**31 else None)
            and isinstance(ui['diagnostic'], str) and ui['stop'] == 'Stop watching'
            and ui['errorCleared'] is True and ui['noAutomaticRestart'] is True
            and all(type(ui[k]) is int and ui[k] == 0 for k in ('watchExit', 'editorExit')),
            'Expected an explicit error, a manual restart and clean Quit.')
    rows = result['committed']
    require(len(rows) == 2 and rows == result['afterQuit'] and rows[:1] == result['beforeExit']
            and all(type(row[0]) is int and type(row[3]) is int for row in rows) and 0 < rows[0][0] < rows[1][0]
            and [row[1:] for row in rows] == [[name, asset, 0] for name, asset in zip(PHOTOS, IDS)]
            and result['uploaded'] == [sha256(body).hexdigest() for body in PHOTOS.values()]
            and result['afterQuitClock'] == result['committedClock']
            and all(isinstance(result[k], str) and result[k] for k in ('beforeClock','committedClock'))
            and result['committedClock'] > result['beforeClock']
            and result['watchStarts'] == 2 and type(result['watchStops']) is int and result['watchStops'] == 1
            and result['yamlBefore'] == result['yamlAfter'] and re.fullmatch('[a-f0-9]{64}', result['yamlBefore']),
            'Unexpected transfer, profile change, unmapped photo, restart or repeated upload.')


def replay(folder, package, receipt, ram):
    sys.path.insert(0, str(HERE))
    import install
    import verify_snapshot_batch as replay
    pin, hashes = replay.package(package, receipt)
    inputs, stats = replay.boot(folder, MODE, pin, ram)
    files = {'app/'+key: hashes[key] for key in install.PACKAGE_FILES}
    files.update({name: sha256(data).hexdigest() for name, data in sources().items()})
    raw = (json.dumps(install.manifest(inputs, inputs['files']), indent=2) + '\n').encode()
    native = folder/'native-com1-result.json'
    result = replay.read(native)
    require(inputs['files'] == files and inputs['pythonSha256'] == install.bootstrap.PYTHON_SHA
            and inputs['manifestSha256'] == sha256(raw).hexdigest() and stats['seedEjected'] is True
            and not stats.get('observerFailures') and not stats.get('retryInputs')
            and stats['productObserverAccepted'] is True and stats['uiResultAccepted'] is True
            and stats['nativeDesktopSha256'] == digest(native) and result == replay.read(folder/'result.json'),
            'Missing native proof, observer or guest receipt.')
    install.validate_result(inputs, stats['desktop'], result)
    return dict(pin, nativeSha256=digest(native), installationSha256=digest(folder/'installation.json'),
                editor=result['ui']['editor']['pid'], unexpectedExit=result['ui']['unexpectedExit'],
                watchers=[result['ui'][k]['pid'] for k in ('first','second')], uploaded=result['uploaded'])


def snapshot(profile):
    with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True, timeout=1)) as db:
        db.execute('BEGIN')
        rows = list(db.execute('SELECT rowid,relative_path,asset_id,status FROM sync_entries ORDER BY rowid'))
        clock, = db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchall()
        return rows, clock[0]


def observe(editor, root, pair):
    flow = runpy.run_path(str(HERE/'worker_flow.py'))
    host = runpy.run_path(str(HERE/'windows_editor.py'))['EDITOR_HOST']
    profile, media = root/'profile', root/'media'
    media.mkdir()
    worker = editor.with_name(WORKER)
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(editor),
               IFW_EXIT_AREA=str(root), IFW_WATCH_HASH=pair[WORKER])

    def invoke(verb, draft=None):
        data = subprocess.run([worker, '--profile', profile, verb], env=env, text=True, encoding='utf-8',
                              input=json.dumps(draft) if draft is not None else '', capture_output=True,
                              check=True, timeout=30)
        return json.loads(data.stdout)

    with ThreadingHTTPServer(('127.0.0.1', 0), flow['Peer']) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        draft = invoke('describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=flow['KEY'], allowInsecureHttp=True,
                     localization=dict(draft['localization'], language='en'), maxBatchSize=1, batchIntervalSeconds=1,
                     sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
        saved = invoke('save', draft)
        config = profile/'active/config.yaml'
        before = digest(config)
        require(before == saved['revision'], 'Unexpected saved settings revision.')
        env['IFW_REVISION'] = before
        script = root/'observe.ps1'
        script.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
                          + host + (HERE/'watch_exit.ps1').read_text('ascii'), encoding='utf-8-sig')
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            with subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                   '-File',script], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as ps:
                def wait(until):
                    end = time.monotonic()+60
                    while ps.poll() is None and time.monotonic()<end:
                        if until():
                            return
                        time.sleep(.15)
                    raise RuntimeError('The desktop did not reach the next transfer barrier.')
                try:
                    observations = []
                    for index, (name, body) in enumerate(PHOTOS.items()):
                        wait(lambda: (root/f'ready-{index}').exists())
                        peer.upload_receipt = {'id': IDS[index]}
                        (media/name).write_bytes(body)
                        def committed():
                            if peer.uploads != list(PHOTOS.values())[:index+1]:
                                return False
                            try:
                                rows, clock = snapshot(profile)
                            except (sqlite3.OperationalError, ValueError):
                                return False
                            expected = [(p, asset, 0) for p, asset in zip(PHOTOS, IDS)]
                            if ([row[1:] for row in rows] != expected[:index+1] or not clock
                                    or observations and clock <= observations[-1][1]):
                                return False
                            observations.append((rows, clock))
                            return True
                        wait(committed)
                        (root/f'committed-{index}').touch(exist_ok=False)
                    stdout, _ = ps.communicate(timeout=50)
                    require(ps.returncode == 0, 'Windows UI observation failed.')
                    ui = json.loads(stdout.decode('utf-8-sig'))
                finally:
                    if ps.poll() is None:
                        (root/'abort').touch()
                        try:
                            ps.communicate(timeout=10)
                        except subprocess.TimeoutExpired:
                            ps.kill()
                            ps.communicate(timeout=5)
        finally:
            peer.shutdown()
            thread.join()
        rows, clock = snapshot(profile)
        lines = invoke('logs')['activity']
        return dict(ui=ui, beforeExit=observations[0][0], beforeClock=observations[0][1],
                    committed=observations[1][0], committedClock=observations[1][1],
                    afterQuit=rows, afterQuitClock=clock, yamlBefore=before, yamlAfter=digest(config),
                    watchStarts=sum('Folder monitoring started.' in line for line in lines),
                    watchStops=sum('Folder monitoring stopped.' in line for line in lines),
                    uploaded=[sha256(body).hexdigest() for body in peer.uploads])


def guest(editor, output):
    require(sys.platform == 'win32' and __debug__ and sys.flags.isolated and editor == WORK/'app'/GUI
            and output == WORK/'result-1.json' and not output.exists(), 'Requires the fresh test VM.')
    runpy.run_path(str(HERE/'windows_guest.py'))['preflight']()
    spec = json.loads((HERE/'manifest.json').read_bytes())
    pair = {name: digest(editor.parent/name) for name in (GUI, WORKER)}
    revision = editor.with_name('REVISION.txt').read_text('ascii').strip()
    require(spec['mode'] == MODE and spec['sourceRevision'] == revision and spec['packageExecutables'] == pair
            and digest(Path('C:/ifw-runtime/session.ps1')) == spec['watchExitSessionSha256'] == SESSION,
            'Expected the pinned program pair and login.')
    check_package(revision, spec['packageSha256'], pair)
    report = dict(standardUser=True, architecture='AMD64', sourceRevision=revision,
                  sha256=pair, packageSha256=spec['packageSha256'], watchExitSessionSha256=SESSION)
    with tempfile.TemporaryDirectory(dir=WORK, prefix='watch-exit-') as name:
        root = Path(name)
        try:
            report.update(observe(editor, root, pair))
        except Exception as error:
            report['error'] = dict(kind=type(error).__name__, stages=sorted(
                p.name for p in root.iterdir() if re.fullmatch(r'(?:ready|committed)-[01]', p.name)),
                frames=[(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(error.__traceback__)[-5:]])
            if (root/'failure').is_file():
                report['error']['line'] = int((root/'failure').read_text('ascii'))
    report['profilesRemoved'] = not root.exists()
    with output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path, nargs='?')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', type=Path, nargs=3, metavar=('EVIDENCE','ZIP','RECEIPT'))
    parser.add_argument('--ram', type=int, default=3072)
    args = parser.parse_args()
    require(__debug__, 'Enable assertions.')
    if args.verify and not args.editor and not args.output:
        print(json.dumps(replay(*args.verify, args.ram), indent=2, sort_keys=True))
    elif not args.verify and args.editor and args.output:
        guest(args.editor, args.output)
    else:
        parser.error('Choose the guest observer or --verify with the package pair.')
