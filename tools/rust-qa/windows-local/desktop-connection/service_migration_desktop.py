"""Standard-user observations for an authenticated installed Rust service successor."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess

HERE = Path(__file__).resolve().parent
FIXTURE = runpy.run_path(str(HERE/'service_migration.py'))


def shell(action, editor, profile):
    binary = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    proc = subprocess.run([binary, '-NoProfile', '-NonInteractive', '-File', HERE/'service_migration_desktop.ps1',
                           action, editor, profile], capture_output=True, timeout=100)
    if proc.returncode:
        raise RuntimeError(f'{action} observer failed: {proc.stderr.decode(errors="replace")[-1600:]}')
    return json.loads(proc.stdout.decode('utf-8-sig'))


def invoke(editor):
    process = subprocess.run([editor, '--migrate-legacy-user'], cwd=editor.parent, capture_output=True, timeout=90)
    assert b'synthetic-key-for-local-test' not in process.stdout + process.stderr
    return dict(exit=process.returncode, stdoutSha256=hashlib.sha256(process.stdout).hexdigest(),
                stderrSha256=hashlib.sha256(process.stderr).hexdigest(),
                diagnostic=process.stderr.decode('utf-8',errors='replace')[-700:].strip())


def candidate(editor, expected, *, recovery=None, peer=None):
    state = FIXTURE['file_state']
    identity = FIXTURE['ps']('identity')
    assert not identity['admin'] and identity['name'].lower().endswith('\\ifw-ui') and identity['explorer']>0
    worker = editor.with_name('immich-folder-watch-worker.exe')
    for binary in (editor, worker):
        assert FIXTURE['digest'](binary) == expected[binary.name]
    local = Path(os.environ['LOCALAPPDATA'])
    wpf = local/'Immich Folder Watch/config.yaml'
    donor = Path(os.environ['ProgramData'])/'Immich Folder Watch/config.yaml'
    registration = local/'immich-folder-watch-imports/installed-profile-v1.json'
    destination = local/'immich-folder-watch-imported'
    assert not (wpf.exists() or wpf.with_name('sync-state.db').exists() or registration.exists() or destination.exists())
    donor_before = state(donor)
    backup_path = local/'IFW Service 1.6.3 Recovery/config.yaml'
    assert donor_before and (recovery is None or recovery==backup_path)
    backup_before = state(backup_path)
    if recovery is not None:
        assert backup_before and donor_before['sha256']==backup_before['sha256']
    else:
        assert backup_before is None and not backup_path.parent.exists()
    wpf.parent.mkdir(exist_ok=True)
    fixture = shell('foreign',editor,destination)['links']
    assert len(fixture) == 1 and fixture[0]['description']=='Independent synthetic shortcut'
    reference_link = Path(fixture[0]['path'])
    before_link = state(reference_link)
    modern = FIXTURE['yaml_bytes']('ExistingUser').replace(b'      includeSubdirectories:', b'      syncMode: sync\r\n      includeSubdirectories:')
    refused = {}
    for name, contents in [('separateWpf', modern), ('sameBytesWithoutState', donor.read_bytes())]:
        wpf.write_bytes(contents)
        before = state(wpf)
        attempt = invoke(editor)
        assert attempt['exit'] != 0 and state(wpf) == before
        assert not wpf.with_name('sync-state.db').exists() and not destination.exists() and not registration.exists()
        assert shell('shortcuts',editor,destination)['links'] == fixture and state(reference_link) == before_link
        refused[name] = dict(before=before, after=state(wpf), result=attempt)
        wpf.unlink()
    migrated = invoke(editor)
    if migrated['exit'] != 0:
        raise RuntimeError(f"The portable or installed editor refused the eligible service profile: {migrated}")
    assert state(wpf)['sha256']==donor_before['sha256'] and not wpf.with_name('sync-state.db').exists()
    original_user_copy = state(wpf)
    assert destination.is_dir() and registration.is_file() and (destination/'active/sync-state.db').is_file()
    selected = subprocess.run([worker,'select-profile'], check=True, capture_output=True, timeout=30)
    choice = json.loads(selected.stdout)
    assert Path(choice['path']) == destination and choice['selection']==FIXTURE['digest'](registration)
    imported = json.loads(registration.read_bytes())
    done = local/'immich-folder-watch-service-migration/login-complete.json'
    assert imported['serviceMigration'] is True and json.loads(done.read_bytes()) == choice
    completed = state(done)
    def description():
        p = subprocess.run([worker,'--profile',destination,'describe'],check=True,capture_output=True,timeout=30)
        body = json.loads(p.stdout)
        assert len(body['sources'])==1
        return {key:body['sources'][0].get(key) for key in ('path','mode','albumName','extensions','includeSubdirectories','excludeDirectories','excludeFileNames')}
    settings = description()
    assert settings['mode']=='uploadNew' and settings['albumName']=='Legacy Album FromService'
    assert Path(settings['path'])==Path('C:/IFW Service Photos/FromService') and not settings['includeSubdirectories']
    assert settings['extensions']==['.jpeg','.png'] and settings['excludeDirectories']==['cache-FromService','**/thumbnails']
    assert settings['excludeFileNames']==['*-FromService.jpeg','Thumbs.db']
    links = shell('shortcuts',editor,destination)['links']
    own = [entry for entry in links if Path(entry['target']) == editor]
    assert len(own)==1 and len(links)==2 and state(reference_link)==before_link and '--autostart' in own[0]['arguments']
    assert str(destination) in own[0]['arguments'] and choice['selection'] in own[0]['arguments']
    def counts():
        db = destination/'active/sync-state.db'
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True) as conn:
            return {t:conn.execute('SELECT count(*) FROM '+t).fetchone()[0]
                    for t in ('sync_entries','sync_account_status','sync_timestamp_repairs','owned_albums')}
    first_counts = counts()
    assert first_counts['sync_entries']==0
    repeat = invoke(editor)
    assert repeat['exit']==0 and choice==json.loads(subprocess.check_output([worker,'select-profile'],timeout=30))
    launches = [shell('launch',editor,destination) for _ in range(2)]
    assert all(v['sid']==identity['sid'] and v['session']==identity['session'] and v['parent']==v['editorPid'] and v['exitCode']==0 for v in launches)
    assert len({v['editorPid'] for v in launches})==len({v['workerPid'] for v in launches})==2
    after_restarts = counts()
    assert description()==settings and after_restarts['sync_entries']==0 and state(donor)==donor_before and state(backup_path)==backup_before
    run_transfer = runpy.run_path(str(HERE/'service_migration_transfer.py'))['run']
    transfer = run_transfer(editor,destination,settings,peer=peer) if peer else run_transfer(editor,destination,settings)
    assert state(donor)==donor_before and state(backup_path)==backup_before and state(wpf)==original_user_copy
    if recovery is None:
        assert not backup_path.parent.exists()
    assert not wpf.with_name('sync-state.db').exists() and state(reference_link)==before_link and state(done)==completed
    return dict(identity=identity,source=donor_before,recovery=backup_before,conflicts=refused,migrated=migrated,repeat=repeat,
                settings=settings,destination=str(destination),selection=choice,serviceMigration=imported['serviceMigration'],
                loginCompletion=completed,shortcut=own[0],foreignShortcut=fixture[0],
                firstCounts=first_counts,afterRestarts=after_restarts,finalCounts=counts(),normalLaunches=launches,transfer=transfer)
