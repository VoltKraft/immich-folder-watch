"""Press Check saved connection on a live Windows editor while its watched folder is detached."""
import argparse
from contextlib import closing
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path, PureWindowsPath
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time


WORKER = 'immich-folder-watch-worker.exe'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def observe(actions, area, command, env):
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          encoding='utf-8', errors='replace') as proc:
        deadline=time.monotonic()+170
        try:
            while time.monotonic()<deadline:
                try:
                    stdout, stderr=proc.communicate(timeout=.15)
                    if proc.returncode:
                        raise RuntimeError(f'Editor observation failed: {stderr.strip()}')
                    return json.loads(stdout)
                except subprocess.TimeoutExpired:
                    for name, operation in actions.items():
                        request, reply=area/(name+'.request'), area/(name+'.done')
                        if request.is_file() and not reply.exists():
                            operation()
                            reply.touch(exist_ok=False)
            raise TimeoutError('No complete saved connection observation from the existing window.')
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()


def desktop(editor, area, disc, volume):
    qa = disc/'tools/rust-qa/prototype'
    flow = runpy.run_path(str(qa/'worker_flow.py'))
    shell = runpy.run_path(str(qa/'windows_editor.py'))['EDITOR_INPUT']
    script = (shell + (qa/'shipping-handover/windows/launch_controls.ps1').read_text('ascii')
              + (disc/'offline_connection_ui.ps1').read_text('ascii'))
    observer = area/'observe.ps1'
    observer.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n" + script, encoding='utf-8-sig')
    ps = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    source = volume.media
    identity = source.stat().st_ino
    profile = area/'profile'; worker = editor.with_name(WORKER)
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', IFW_OFFLINE_AREA=str(area), IFW_EDITOR_PROFILE=str(profile),
               IFW_EDITOR_EXE=str(editor), IFW_OFFLINE_SOURCE=str(source))
    expected = flow['PHOTO']; (area/'expected-photo').write_bytes(expected)

    def invoke(verb, draft=None):
        run = subprocess.run([worker,'--profile',profile,verb], input=json.dumps(draft) if draft else '', env=env,
                             capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
        return json.loads(run.stdout)

    class Peer(flow['Peer']):
        def stage(self):
            return next((s for s in ('reattached','revoked-key','valid-key') if (area/s).is_file()), 'start')

        def do_GET(self):
            if self.stage()=='revoked-key' and self.path=='/api/albums':
                return self.respond(401, {})
            return super().do_GET()

        def respond(self, code, payload):
            self.server.probes.append([self.stage(), self.command, self.path, code,
                                       self.headers.get('x-api-key')==flow['KEY'], source.is_dir()])
            return super().respond(code,payload)

    sessions, snapshots = [], []
    with ThreadingHTTPServer(('127.0.0.1',0),Peer) as peer:
        peer.probes, peer.uploads, peer.rejected_key_requests = [], [], 0
        thread = threading.Thread(target=peer.serve_forever, daemon=True); thread.start()
        try:
            draft = invoke('describe')
            draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                         apiKey=flow['KEY'], batchIntervalSeconds=1, localization=dict(draft['localization'],language='en'),
                         sources=[dict(path=str(source),mode='uploadAll',extensions=['.jpg'])])
            invoke('save',draft)
            saved_source, = invoke('describe')['sources']
            configured = Path(saved_source['path'])
            if configured != source or not configured.samefile(volume.physical_media):
                raise RuntimeError(f'The saved source is not the selected private drive: {configured}')
            access = {'savedPath': str(configured), 'selectedPath': str(source), 'before': configured.is_dir()}

            def detach():
                volume.detach()
                access['whileDetached'] = configured.exists()
                if access['whileDetached']:
                    raise RuntimeError('The source read from the saved profile is still accessible.')

            def reattach():
                volume.reattach()
                access['after'] = configured.samefile(volume.physical_media)
                if not access['after']:
                    raise RuntimeError('The configured source did not return on its private drive.')

            config=profile/'active/config.yaml'; original=digest(config)
            for phase in ('check','restart'):
                try:
                    sessions.append(observe({'detach':detach,'attach':reattach},area,
                                            [ps,'-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',observer],
                                            dict(env,IFW_OFFLINE_PHASE=phase)))
                except RuntimeError as error:
                    events = [entry[:4] for entry in peer.probes if entry[2] in ('/api/albums','/api/server/ping')]
                    raise RuntimeError(f'{error} media={volume.mode} attempts={volume.evidence["attempts"]} '
                                       f'probes={events[-8:]}') from error
                photo=source/'returned.jpg'
                with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro',uri=True)) as db:
                    db.row_factory=sqlite3.Row
                    row,=db.execute('SELECT rowid,source_path,relative_path,asset_id,last_synchronized_at_utc FROM sync_entries').fetchall()
                    clock,=db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchone()
                assert photo.read_bytes()==expected and source.stat().st_ino==identity and digest(config)==original
                assert row['asset_id']=='synthetic-photo-id' and row['relative_path']==photo.name and Path(row['source_path']).samefile(source)
                snapshots.append(dict(row=dict(row),clock=clock,originalSha256=digest(photo),fileId=photo.stat().st_ino))
            assert peer.uploads==[expected] and snapshots[0]==snapshots[1]
            return dict(sessions=sessions,snapshot=snapshots[0],restartSnapshot=snapshots[1],
                        sourceFileId=identity,configSha256=original,probes=peer.probes,uploads=len(peer.uploads),
                        configuredSource=access)
        finally:
            peer.shutdown(); thread.join()


def verify_detached_scans(current, first):
    unavailable = 'configured drive is unavailable'
    replaced = 'configured watch root changed identity'
    forced = {'method': 'remove-private-subst'}

    def scan(owner, report, reason, uploaded, unchanged):
        assert report['watcherPid'] == owner['watcherPid'] and owner['watcherPid'] > 0 and owner['watcherExit'] == 0
        assert report['reason'] == reason and report['failed'] == int(reason is not None)
        assert report['uploaded'] == uploaded and report['unchanged'] == unchanged
        assert report['downloaded'] == report['pending'] == 0
        if reason:
            assert report['periodicOnlySources'] >= 1

    assert len(current['mediaDetach']['attempts']) == 2 and current['mediaDetach']['attempts'][-1] == forced
    scan(current, current['steps']['detachedScan'], unavailable, 0, 0)
    observed = first['detachedScan']
    assert observed['failed'] == 1 and observed['uploaded'] == observed['downloaded'] == observed['pending'] == 0
    trial = current['independentInbox']
    drive, other = trial['mediaDetach'], trial['replacement']
    assert drive['attempts'] == [forced] and other['letter'] == drive['letter']
    assert other['privateLetterReleased'] and other['before'] != drive['before'] and other['before']['fileId'] != '0'
    assert trial['fileBefore'] == trial['fileAfter'] and trial['fileBefore']['fileId'] != '0'
    scan(trial, trial['missing'], unavailable, 1, 0)
    assert len(trial['refusals']) == 2
    for report in trial['refusals']:
        scan(trial, report, replaced, 0, 1)
    scan(trial, trial['recovery'], None, 1, 1)
    assert trial['yamlSha256Before'] == trial['yamlSha256After'] and len(trial['yamlSha256Before']) == 64
    neighbor, returned = trial['mappings']
    media = PureWindowsPath(drive['letter'] + '\\media')
    inbox = PureWindowsPath(neighbor[0])
    assert inbox.is_absolute() and inbox.drive.casefold() != media.drive.casefold() and inbox.name == 'inbox'
    assert neighbor[1:] == ['neighbor.jpg', 'independent-photo-id']
    assert PureWindowsPath(returned[0]) == media and returned[1:] == ['returned.jpg', 'synthetic-photo-id']
    assert trial['uploadsSha256'] == trial['originalsSha256']
    a, b = trial['uploadsSha256']
    assert b == current['uploadSha256'] and len({a, b, trial['replacementSha256']}) == 3
    assert all(len(value) == 64 for value in (a, b, trial['replacementSha256']))


def verify(inputs, result):
    native=result['ui']; first,second=native['sessions']
    previous,current=(result['workers'][k] for k in ('previous','current'))
    old=inputs['connectionControl']
    assert previous['sourceRevision']==old['revision'] and previous['workerSha256']==old['workerSha256']
    assert current['sourceRevision']==inputs['revision'] and current['workerSha256']==result['sha256'][WORKER]
    for key in ('savedValidKey','savedRejectedKey'):
        assert previous['steps'][key]['exit']==1 and previous['steps'][key]['routes']==[]
    for key, status in (('savedValidKey',200), ('savedRejectedKey',401)):
        step = current['steps'][key]
        assert step['exit'] == int(status == 401) and step['report']['ok'] == (status == 200)
        assert step['report']['apiKeyState'] == ('Passed' if status == 200 else 'Failed')
        assert len(step['routes']) == (12 if status == 200 else 2) and all(route[3] for route in step['routes'])
        assert ['GET','/api/albums',status,True] in step['routes']
    verify_detached_scans(current, first)
    assert native['uploads']==current['uploads']==1 and current['watcherExit']==0
    assert current['yamlSha256Before']==current['yamlSha256After'] and len(native['configSha256'])==64
    assert first['success']=='Connection check passed' and first['denied']=='Connection check failed' and first['detachedDuringChecks']
    assert first['exit']==second['exit']==0 and first['editorPid']!=second['editorPid'] and first['watcherPid']!=second['watcherPid']
    assert first['hwnd'] and second['hwnd'] and native['sourceFileId'] and native['snapshot']['fileId']
    for session in (first, second):
        assert '0 uploaded' in session['overview'] and '1 unchanged' in session['overview'] and '0 failed' in session['overview']
    assert native['snapshot']==native['restartSnapshot'] and native['snapshot']['originalSha256']==current['uploadSha256']
    access=native['configuredSource']
    assert access['savedPath'].casefold()==access['selectedPath'].casefold()
    assert access['before'] is True and access['whileDetached'] is False and access['after'] is True
    assert access['savedPath'][:2].casefold()==native['mediaDetach']['letter'].casefold()
    for stage, status in (('valid-key',200),('revoked-key',401)):
        probes=[entry for entry in native['probes'] if entry[0]==stage]
        assert any(p[1:4]==['GET','/api/albums',status] for p in probes)
        assert all(p[4] and not p[5] for p in probes)
    assert result['temporaryProfilesRemoved']
    for observation in (previous, current, native, current['independentInbox']):
        state=observation['mediaDetach']
        assert state['privateLetterReleased'] and state['before']==state['after'] and state['before']['fileId']!='0'
        if observation is current or observation is current['independentInbox']:
            # Candidate worker trials remove the complete test drive deliberately.
            attempts=state['attempts'][:-1]
        else:
            attempts=state['attempts']
        for attempt in attempts:
            assert (attempt=={'method':'rename'} or
                    attempt['method']=='remove-private-subst' and attempt['renameWinError'] in (5,32))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor',type=Path); parser.add_argument('--output',type=Path,required=True); args=parser.parse_args()
    disc=Path(__file__).parent; work=Path(r'C:\ifw-ui')
    if os.name!='nt' or args.editor!=work/'app/immich-folder-watch.exe' or args.output.parent!=work or ctypes.windll.shell32.IsUserAnAdmin():
        parser.error('Use the disposable standard-user desktop.')
    job=json.loads((disc/'manifest.json').read_bytes()); assert job['mode']=='offline-connection'
    worker=args.editor.with_name(WORKER); old=work/'connection-control'/WORKER
    images={p.name:digest(p) for p in (args.editor,worker)}; assert images==job['packageExecutables']
    assert old.with_name('REVISION.txt').read_text().strip()==job['connectionControl']['revision'] and digest(old)==job['connectionControl']['workerSha256']
    with tempfile.TemporaryDirectory(prefix='offline-connection-',dir=work) as name:
        root=Path(name); controls=root/'worker-result.json'
        subprocess.run([sys.executable,'-X','utf8','-IB',disc/'tools/rust-qa/prototype/offline_connection_check.py',worker,
                        '--previous-worker',old,'--output',controls],check=True,timeout=240)
        helper=disc/'tools/rust-qa/prototype/offline_connection_check.py'
        with runpy.run_path(str(helper))['private_source'](root/'private-volume') as volume:
            ui=desktop(args.editor,root,disc,volume)
        ui['mediaDetach']=volume.evidence
        workers=json.loads(controls.read_bytes())
    result=dict(sourceRevision=job['sourceRevision'],packageSha256=job['packageSha256'],sha256=images,architecture=os.environ['PROCESSOR_ARCHITECTURE'],
                standardUser=True,temporaryProfilesRemoved=not root.exists(),ui=ui,workers=workers)
    verify(dict(revision=job['sourceRevision'],connectionControl=job['connectionControl']),result)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
