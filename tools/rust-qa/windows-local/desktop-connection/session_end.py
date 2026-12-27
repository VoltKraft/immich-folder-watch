"""Bind the real console sign-out to the pending upload and its recovery in a later login."""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy


HERE = Path(__file__).resolve().parent
MODE = 'session-end'
PINS = runpy.run_path(str(HERE/'candidate_pair.py'))
REVISIONS = (PINS['DISCONNECT'], PINS['SESSION_MONITOR'], PINS['DIRECTORY_RECHECK'],
             PINS['STOP_CONTROL'], PINS['STOP_FIX'], PINS['PREVIOUS_MSVC'], PINS['FIRST_MINGW'],
             PINS['RUNTIME_CREDITS'], PINS['DIVISION'], PINS['TEXT'], PINS['REVISION'], PINS['LOCAL_RECOVERY'],
             PINS['QUEUED_EDIT'], PINS['COMMIT_EDIT'], PINS['MAPPING_EDIT'], PINS['INCOMPLETE_EDIT'],
             PINS['BATCH_EDIT'], PINS['PARENT_EDIT'], PINS['CLOSE_EDIT'], PINS['NTFS_EDIT'], PINS['WAL_EDIT'],
             PINS['SEPARATION_EDIT'], PINS['HANDOFF_EDIT'], PINS['PUBLICATION_EDIT'], PINS['RUST_2862'],
             PINS['RUST_2930'])
GUI, WORKER = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
# Replay each archived console disc only with its original three package lists.
RUST_2862_SOURCES = {
    'candidate_pair.py': 'd9363aa01f698641006da12e187f9e231fe4ccef233862faa7a021cf355c664c',
    'session_end.py': '71d5da847554da2054f7d7c0bffafbbe6ac494d9ec0464cd4cfe91d261d4ff9f',
    'session_end.ps1': '462814503d4369a854ef40047cba410c6d37c67410907e1ae17554e2d1ee1055',
}
HANDOFF_SOURCES = {
    'candidate_pair.py': '96474142e883d35e0ede4935b31d52d47a70b2d0b9e477c284c3f8b3a25e1484',
    'session_end.py': 'dd4ac1b352e12faca06f16f5213f113bef77e6f0a1cd6649212de49bf5a3ffc0',
    'session_end.ps1': '1b7a5dfa681095d671f9ce0b38fac01ae334d2c038cdf79cd3fe33040bf24fc5',
}
PARENT_SOURCES = {
    'candidate_pair.py': 'f170856660dd8630df3a9a9553d79f5f657cfb71c3bfa3c9474405d92d4df039',
    'session_end.py': 'cc041cdebdf0259c8559072e4550c56a77b425d431cbd9f046e0b143b469c243',
    'session_end.ps1': '3731dfb68ec640e0172f0e83939f87922d0efcb1a5c47440a7e7b327494b82a1',
}
BATCH_SOURCES = {
    'candidate_pair.py': 'dee4db5e5cbd8e1a135a7c3a4cc1a4401f16b1a7b1a2d395fd329d31cb1b5bb3',
    'session_end.py': '4044e6986d91ed586a7e1f3f72bb3d3317176720912e4d1934f20804933670fc',
    'session_end.ps1': '1e340aea9850fce87e1f075c08dea05414c093d79e9021329a05221cac7123dc',
}


def permission_source():
    return HERE.parents[1]/'prototype/shipping-handover/windows/product_ime.py'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_package(revision, package, entries):
    require(revision in REVISIONS, 'Expected a reviewed Windows session control.')
    PINS['check_package'](revision, package, entries)


def observer_sources():
    pipe = runpy.run_path(str(HERE/'pipe_loss.py'))
    files = pipe['observer_sources']()
    del files['pipe_loss.py']
    files['product_ime.py'] = permission_source().read_bytes()
    for name in ('candidate_pair.py', 'session_end.py', 'session_end_guest.py', 'session_end.ps1', 'no_tray.ps1'):
        files[name] = (HERE/name).read_bytes()
    return files


def stage(job):
    files = observer_sources()
    for name, data in files.items():
        with (job/name).open('xb') as stream:
            stream.write(data)
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def reviewed_hashes(revision, package, files):
    expected = {name: sha256(data).hexdigest() for name, data in observer_sources().items()}
    archived = {(PINS['RUST_2862'], PINS['RUST_2862_PACKAGE']): RUST_2862_SOURCES,
                (PINS['HANDOFF_EDIT'], PINS['HANDOFF_PACKAGE']): HANDOFF_SOURCES,
                (PINS['PARENT_EDIT'], PINS['PARENT_PACKAGE']): PARENT_SOURCES,
                (PINS['BATCH_EDIT'], PINS['BATCH_PACKAGE']): BATCH_SOURCES}.get((revision, package))
    if archived and all(files.get(name) == digest for name, digest in archived.items()):
        expected.update(archived)
    return expected


def encode(record):
    return json.dumps(record, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def positive(*values):
    return all(type(value) is int and value > 0 for value in values)


def verify(inputs, desktop, result):
    pair = {name: inputs['files']['app/'+name] for name in (GUI, WORKER)}
    check_package(inputs['revision'], inputs['packageSha256'], pair)
    require(inputs['trial'] == MODE and result['sourceRevision'] == inputs['revision'] and result['sha256'] == pair
            and result['packageSha256'] == inputs['packageSha256'] and result['standardUser'] is True
            and result['architecture'] == 'AMD64' and result['profilesRemoved'] is True and 'error' not in result,
            'Incomplete package or guest identity.')
    expected = reviewed_hashes(inputs['revision'], inputs['packageSha256'], inputs['files'])
    require(all(inputs['files'].get(name) == digest for name, digest in expected.items()), 'Changed session observer.')
    held = result['held']
    permissions = runpy.run_path(str(permission_source()))
    for login in (held, result):
        permissions['verify_peer'](login['access'])
    require(sha256(encode(held)).hexdigest() == result['heldSha256'] and held['revision'] == inputs['revision']
            and held['login'] == result['firstLogin'], 'Different first login or acceptance receipt.')
    first, second = result['firstLogin'], result['secondLogin']
    require(all(first[k] == desktop[k] for k in ('sid', 'session', 'explorer'))
            and first['sid'] == second['sid'] and re.fullmatch(r'S-1-5-21-(?:[0-9]+-){3}[0-9]+', first['sid'])
            and first['logonId'] != second['logonId'] and first['explorerStarted'] < second['explorerStarted'],
            'Expected another login of the same account.')
    ordinary = runpy.run_path(str(HERE.parents[1]/'windows-desktop/win32.py'))['ordinary_console']
    for login, app in ((first, held['app']), (second, result['restarted'])):
        require(positive(login['session'], login['explorer'], login['explorerStarted'])
                and re.fullmatch('[a-f0-9]{64}', login['logonId']) and login['beforeProcesses'] == []
                and ordinary(login['console'], 'Default') and login['console']['session'] == login['session'],
                'Expected a clean, unlocked console.')
        require(positive(app['editor'], app['worker'], app['hwnd'], app['editorStarted'], app['workerStarted'])
                and len({login['explorer'], app['editor'], app['worker']}) == 3
                and login['explorerStarted'] <= app['editorStarted'] <= app['workerStarted']
                and app['parent'] == app['editor'] and app['session'] == login['session']
                and app['profileMatched'] is True and app['visibleQuit'] == 'Quit',
                'Expected a single visible editor and its original watcher.')
    cut = result['signOut']
    require(positive(cut['commandPid'], held['port']) and held['port'] <= 65535
            and cut['heldSha256'] == result['heldSha256'] and cut['openAfterRequest'] is True
            and cut['worker'] == held['app']['worker'] and cut['editor'] == held['app']['editor']
            and cut['workerStarted'] == held['app']['workerStarted']
            and held['app']['workerStarted'] < second['explorerStarted']
            and result['restoredPort'] == held['port'] and result['processesAfterQuit'] == []
            and type(result['quitExit']) is int and result['quitExit'] == 0,
            'The original upload must be open at sign-out and the new desktop must quit cleanly.')
    probe = runpy.run_path(str(HERE/'pipe_loss.py'))['load_probe'](HERE.parents[1]/'prototype')
    names = (probe['FIRST'], probe['LATE'])
    def original(name):
        return sha256(probe['FILES'][name]).hexdigest()
    def check_file(state, name):
        require(state['sha256'] == original(name) and state['size'] == len(probe['FILES'][name])
                and positive(state['fileId'], state['created'], state['written'], state['changed'])
                and state['links'] == 1 and state['readOnly'] is True, 'Changed NTFS original.')
    check_file(held['file'], names[0])
    check_file(result['late'], names[1])
    require(result['late']['fileId'] != held['file']['fileId']
            and held['file'] == result['beforeRestart'] == result['afterQuit'] == result['afterScan']
            and result['late'] == result['lateAfterScan']
            and re.fullmatch('[a-f0-9]{64}', held['config']) and held['config'] == result['configBefore']
            == result['configAfter'], 'File or configuration changed across logins.')
    require(held['db'] == result['beforeDb'] == dict(rows=[], clocks=[]), 'Unexpected unacknowledged mapping.')
    expected = []
    for name, outcome in ((names[0], 'accepted'), (names[0], 'duplicate'), (names[1], 'created')):
        expected.append(dict(name=name, sha256=original(name), id=probe['IDS'][name], result=outcome))
    require(held['posts'] == expected[:1] and result['posts'] == expected and result['scanPosts'] == []
            and result['scan'] == dict(uploaded=0, failed=0, downloaded=0, pending=0, unchanged=2),
            'Missing or repeated original.')
    rows = [[index, name, probe['IDS'][name], len(probe['FILES'][name]), 0, 0]
            for index, name in enumerate(names, 1)]
    for key, count in (('recovered', 1), ('afterQuitDb', 2), ('afterScanDb', 2)):
        record = result[key]
        require(record['rows'] == rows[:count] and len(record['clocks']) == 1
                and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', record['clocks'][0]),
                'Different row, upload identity or missing account time.')
