"""Reopen a profile with a foreign journal target in the ordinary Windows x64 editor."""
import argparse
from contextlib import closing
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import re
import runpy
import sqlite3
import subprocess
import tempfile
import threading


HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
NAME = 'journal-target-original.jpg'
FALLBACK = 'System log unavailable. Saved in this profile.'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def history(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        assert db.execute('PRAGMA quick_check').fetchall() == [('ok',)]
        rows = db.execute('SELECT rowid, relative_path, asset_id, file_size, direction, status '
                          'FROM sync_entries ORDER BY rowid').fetchall()
        clock, = db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchall()
        return dict(mappings=[list(row) for row in rows], clock=clock[0])


def external_files(directory):
    return {p.name: sha(p.read_bytes()) for p in directory.glob('*.log')}


def verify(result):
    if 'previous' in result:
        verify_previous(result['previous'])
    stages = result['stages']
    assert [s['phase'] for s in stages] == ['first', 'edit', 'reopen']
    assert all(s['editorExit'] == 0 and s['watcherExit'] and s['observationUser'] == 'ifw-ui' for s in stages)
    assert len({s['editorPid'] for s in stages}) == len({s['watcherPid'] for s in stages}) == 3
    assert stages[1]['selectedTarget'] == stages[2]['selectedTarget'] == 'Windows Event Log'
    assert stages[2]['openedViewer'] == 'Session log' and stages[2]['visibleFallback'].endswith(FALLBACK)
    assert '0 uploaded' in stages[2]['scan'] and '1 unchanged' in stages[2]['scan']
    assert result['yamlBefore'] == result['yamlAfterFirst'] == stages[1]['beforeApplySha256'] == result['backupOriginal']
    assert result['yamlSaved'] == result['yamlReopened'] != result['yamlBefore']
    assert result['savedTarget'] == 'eventLog' and result['transferOrder'] == 'oldestFirst'
    assert result['eventSourcePresent'] is False and result['fallbackMessage'].endswith(FALLBACK)
    assert result['externalAfterApply'] and result['externalAfterApply'] == result['externalReopened']
    assert 'Upload succeeded for ' in result['externalUpload'] and NAME in result['externalUpload']
    first, applied, reopened = result['history']
    assert first == applied == reopened and first['clock']
    row, = first['mappings']
    assert row[1:] == [NAME, 'synthetic-photo-id', result['originalSize'], 0, 0]
    assert result['uploadHashes'] == [result['originalSha256']]


def create_input(profile, media, fixture, port):
    # Write a synthetic legacy input directly, before launching either Windows version.
    media.mkdir()
    raw = json.dumps({
        'immich': {'serverApiUrl': f'http://127.0.0.1:{port}/api',
                   'apiKey': fixture['KEY'], 'allowInsecureHttp': True},
        'logging': {'target': 'journald', 'logDirectory': 'Old log directory'},
        'localization': {'language': 'en'},
        'watch': {'batchIntervalSeconds': 1, 'maxBatchSize': 1,
                  'sources': [{'path': str(media), 'syncMode': 'uploadAll', 'extensions': ['.jpg']}]}
    }).encode()
    (profile/'active/config.yaml').write_bytes(raw)
    (media/NAME).write_bytes(fixture['PHOTO'])
    return raw


def invoke(worker, profile, env, verb):
    run = subprocess.run([worker, '--profile', profile, verb], env=env, capture_output=True,
                         text=True, encoding='utf-8', timeout=30, check=True)
    return json.loads(run.stdout)


def compare_previous(worker, area, env, fixture, peer):
    profile = area/'previous profile'
    invoke(worker, profile, env, 'describe')
    original = create_input(profile, area/'previous inbox', fixture, peer.server_port)
    draft = invoke(worker, profile, env, 'describe')
    scan = invoke(worker, profile, env, 'scan')
    lines = invoke(worker, profile, env, 'logs')['activity']
    line, = [s for s in lines if 'Upload succeeded for ' in s and NAME in s]
    result = dict(revision=worker.with_name('REVISION.txt').read_text().strip(),
                  workerSha256=sha(worker.read_bytes()), displayedTarget=draft['logging']['target'],
                  uploaded=scan['uploaded'], uploadHashes=[sha(p) for p in peer.uploads],
                  originalSha256=sha(fixture['PHOTO']), yamlBefore=sha(original),
                  yamlAfter=sha((profile/'active/config.yaml').read_bytes()), history=history(profile/'active/sync-state.db'),
                  external=external_files(profile/'active'/'Old log directory'), privateUpload=line)
    verify_previous(result)
    return result


def verify_previous(result):
    assert result['displayedTarget'] == 'journald' and result['uploaded'] == 1
    assert result['uploadHashes'] == [result['originalSha256']]
    assert result['yamlBefore'] == result['yamlAfter'] and result['external'] == {}
    assert result['privateUpload'].endswith(FALLBACK) and NAME in result['privateUpload']
    row, = result['history']['mappings']
    assert row[1:3] == [NAME, 'synthetic-photo-id'] and result['history']['clock']


def trial(editor, area, previous):
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Services\EventLog') as logs:
        try:
            key = winreg.OpenKey(logs, r'Immich Folder Watch\Immich Folder Watch')
        except FileNotFoundError:
            pass
        else:
            key.Close()
            raise ValueError('This clean-machine trial requires an unregistered application event source.')
    worker = editor.with_name('immich-folder-watch-worker.exe').resolve(strict=True)
    spec = runpy.run_path(str(PROTO/'worker_flow.py'))
    profile, media = area/'private profile', area/'Synthetic inbox'
    external = profile/'active'/'Old log directory'
    config = profile/'active/config.yaml'
    database = profile/'active/sync-state.db'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(editor),
               IFW_EXTERNAL_LOG=str(external), IFW_PHOTO_NAME=NAME)
    script = area/'observe.ps1'
    script.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
                      + runpy.run_path(str(PROTO/'windows_editor.py'))['EDITOR_INPUT']
                      + (HERE/'launch_controls.ps1').read_text(encoding='ascii')
                      + (HERE/'settings_controls.ps1').read_text(encoding='ascii')
                      + (HERE/'log_target.ps1').read_text(encoding='ascii'), encoding='utf-8-sig')

    def current(verb):
        return invoke(worker, profile, env, verb)

    def observe(phase):
        shell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        run = subprocess.run([shell, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                              '-File', script], env=dict(env, IFW_LOG_PHASE=phase), capture_output=True,
                             text=True, encoding='utf-8', errors='replace', timeout=145)
        if run.returncode:
            raise RuntimeError(f'{phase}: {run.stderr.strip()}')
        return json.loads(run.stdout)

    current('describe')
    with ThreadingHTTPServer(('127.0.0.1', 0), spec['Peer']) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            control = compare_previous(previous, area, env, spec, peer) if previous else None
            initial_requests = len(peer.uploads)
            original = create_input(profile, media, spec, peer.server_port)
            env['IFW_ORIGINAL_YAML_SHA256'] = sha(original)
            assert current('describe')['logging']['target'] == 'eventLog'
            first = observe('first')
            before_edit = sha(config.read_bytes())
            assert before_edit == sha(original) and peer.uploads[initial_requests:] == [spec['PHOTO']]
            assert not list((profile/'backups').glob('settings-*.yaml'))
            states = [history(database)]
            lines = [line for p in external.glob('immich-folder-watch-rust-*.log')
                     for line in p.read_text(encoding='utf-8').splitlines() if 'Upload succeeded for ' in line]
            line, = lines
            assert spec['KEY'] not in line and 'AssetId: synthetic-photo-id' in line and not line.endswith(FALLBACK)
            edit = observe('edit')
            saved_text = config.read_bytes()
            saved = sha(saved_text)
            stored, = re.findall(rb"^  target: '([^']+)'\r?$", saved_text, re.MULTILINE)
            assert stored == b'eventLog'
            state = current('describe')
            assert state['revision'] == saved and state['logging']['logDirectory'] == external.name
            backup = sha((profile/'backups'/f'settings-{before_edit}.yaml').read_bytes())
            states.append(history(database))
            after_apply = external_files(external)
            active_logs = profile/'active/activity'
            earlier = {p.name: p.read_bytes() for p in active_logs.glob('*.log')}
            reopened = observe('reopen')
            states.append(history(database))
            logs = current('logs')
            appended = []
            boundaries = {}
            for path in sorted(active_logs.glob('*.log')):
                content = path.read_bytes()
                before = earlier.get(path.name, b'')
                assert content.startswith(before)
                boundaries[path.name] = dict(before=len(before), after=len(content),
                                             beforeSha256=sha(before), afterSha256=sha(content))
                appended.extend(content[len(before):].decode('utf-8').splitlines())
            warning, = [s for s in appended if s.endswith('Folder monitoring started. ' + FALLBACK)]
            assert warning in logs['activity']
            assert logs['viewer']['target'] == 'activity' and spec['KEY'] not in warning
        finally:
            peer.shutdown()
            thread.join()
    result = dict(sourceRevision=editor.with_name('REVISION.txt').read_text().strip(),
                  architecture=platform.machine(), standardUser=True, windows=platform.version(),
                  sha256={p.name: sha(p.read_bytes()) for p in (editor, worker)},
                  stages=[first, edit, reopened], yamlBefore=sha(original), yamlAfterFirst=before_edit,
                  backupOriginal=backup, yamlSaved=saved, yamlReopened=sha(config.read_bytes()),
                  savedTarget=stored.decode('ascii'), transferOrder=state['transferOrder'],
                  eventSourcePresent=False, fallbackMessage=warning, logBoundaries=boundaries, externalUpload=line,
                  externalAfterApply=after_apply, externalReopened=external_files(external),
                  history=states,
                  originalSize=len(spec['PHOTO']), originalSha256=sha(spec['PHOTO']),
                  uploadHashes=[sha(original) for original in peer.uploads[initial_requests:]])
    if control:
        result['previous'] = control
    verify(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--previous-worker', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != 'Windows' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin():
        parser.error('Run in the unprivileged x64 Windows desktop.')
    with tempfile.TemporaryDirectory(prefix='ifw-foreign-target-') as name:
        result = trial(args.editor.resolve(strict=True), Path(name), args.previous_worker)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
