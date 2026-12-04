"""Upload the shared MP4 from the Windows editor over TLS and a framed local serial connection."""
import argparse
import base64
from contextlib import closing, nullcontext
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time


HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
GUEST = runpy.run_path(str(HERE/'real_immich_guest.py'))
TLS = runpy.run_path(str(HERE/'https_first.py'))['HttpsTrial']
NAME = 'prototype-camera.mp4'
CHUNK = 32768


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class VideoRelay(GUEST['Relay']):
    def do_POST(self):
        if self.path != '/api/assets' or int(self.headers.get('Content-Length', 0)) <= 65536:
            return self.forward()
        try:
            self.stream_video()
        except Exception as error:
            self.server.video_error = f'{type(error).__name__}: {error}'
            self.send_error(502)

    def stream_video(self):
        server = self.server
        size = int(self.headers['Content-Length'])
        assert not server.video_upload and not server.video_error and not self.headers.get('Transfer-Encoding')
        assert server.video_size < size <= min(server.video_size + 65536, 8*1024**2)
        assert self.headers.get('x-api-key') == GUEST['MARKER']
        content_type = self.headers['Content-Type']
        assert content_type.startswith('multipart/form-data; boundary=')
        started = time.monotonic()
        prefix = self.rfile.read(CHUNK)
        assert len(prefix) == CHUNK
        (server.work/'prefix-received').touch()
        assert server.exchange(dict(videoUpload='begin', path=self.path, contentType=content_type,
                                    authenticated=True, length=size)) == {'ready':True}
        until = time.monotonic() + 28
        while not (server.work/'video-visible').exists():
            if time.monotonic() > until:
                raise TimeoutError('No native UI reading during the first upload chunk.')
            time.sleep(.04)
        gated = time.monotonic() - started
        sent, index = 0, 0
        digest = hashlib.sha256()
        while sent < size:
            data = self.rfile.read(min(CHUNK, size-sent)) if sent else prefix
            if len(data) != min(CHUNK, size-sent):
                raise EOFError(f'Upload ended at {sent} of {size} bytes')
            if server.video_slot is None:
                message = dict(videoUpload='chunk', index=index, body=base64.b64encode(data).decode('ascii'))
            else:
                server.video_slot.seek(0)
                if server.video_slot.write(data) != len(data):
                    raise OSError('Incomplete write to the dedicated video test volume')
                server.video_slot.flush()
                os.fsync(server.video_slot.fileno())
                message = dict(videoUpload='slot', index=index, length=len(data), sha256=hashlib.sha256(data).hexdigest())
            ack = server.exchange(message)
            assert ack == {'accepted':index}, (index, ack)
            digest.update(data)
            sent += len(data)
            index += 1
        reply = server.exchange(dict(videoUpload='finish', chunks=index, sha256=digest.hexdigest()))
        response = base64.b64decode(reply['body'], validate=True)
        assert reply['status'] == 201 and len(response) <= 65536
        receipt = json.loads(response)
        assert receipt['id'] and receipt['status'] == 'created'
        server.video_upload.update(bytes=sent, chunks=index, route='usb-slot' if server.video_slot else 'serial',
                                   multipartSha256=digest.hexdigest(), assetId=receipt['id'],
                                   status=201, prefixBytes=len(prefix), observedAfterSeconds=gated,
                                   seconds=time.monotonic()-started)
        server.after_forward('POST', self.path, b'', reply)
        self.send_response(reply['status'])
        self.send_header('Content-Length', str(len(response)))
        self.send_header('Content-Type', reply['contentType'])
        self.end_headers()
        self.wfile.write(response)
        (server.work/'upload-accepted').touch()


def probe(server):
    seconds = []
    for index in range(4):
        body = secrets.token_bytes(CHUNK)
        started = time.monotonic()
        ack = server.exchange(dict(videoProbe=index, body=base64.b64encode(body).decode('ascii')))
        assert ack == {'accepted':index, 'sha256':hashlib.sha256(body).hexdigest()}
        seconds.append(time.monotonic()-started)
    assert server.exchange({'videoProbeSeconds':seconds}) == {'verified':'probe'}
    return seconds


def open_video_slot():
    matches = []
    api = ctypes.windll.kernel32
    for drive in os.listdrives():
        if api.GetDriveTypeW(drive) not in (2, 3):
            continue
        label = ctypes.create_unicode_buffer(261)
        if api.GetVolumeInformationW(drive, label, len(label), None, None, None, None, 0) and label.value == 'IFWVIDBUF':
            matches.append(Path(drive)/'SLOT.BIN')
    if len(matches) != 1 or not matches[0].is_file() or matches[0].stat().st_size != CHUNK:
        raise ValueError('Expected exactly one preallocated 32-KiB video slot on the dedicated FAT test volume.')
    return matches[0].open('r+b', buffering=0)


def snapshot(profile, media, worker, env, digest):
    state = json.loads(subprocess.check_output([worker, '--profile', profile, 'describe'], env=env, timeout=30))
    source, = state['sources']
    assert state['serverUrl'] == env['IFW_TRIAL_URL'] and state['hasApiKey'] and state['allowInsecureHttp'] is False
    assert (source['path'], source['mode'], source['albumName']) == (str(media.parent), 'uploadAll', 'HTTPS Video')
    with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        row, = db.execute('select rowid, * from sync_entries')
        clock, = db.execute('select account_scope,last_successful_sync_utc from sync_account_status')
    row, clock = dict(row), dict(clock)
    st = media.stat()
    assert row['asset_id'] and row['source_path'] == str(media.parent) and row['relative_path'] == NAME
    assert (row['account_scope'], row['album_name'], row['file_size'], row['direction'], row['status']) == (
        clock['account_scope'], 'HTTPS Video', st.st_size, 0, 0)
    assert state['lastSuccessfulSync'] and state['lastSuccessfulSync'] == clock['last_successful_sync_utc']
    assert sha(media) == digest and st.st_ino
    return dict(filename=NAME, album=source['albumName'], mode=source['mode'], assetId=row['asset_id'], fileId=st.st_ino,
                bytes=st.st_size, sha256=digest, mtimeNs=st.st_mtime_ns, clock=state['lastSuccessfulSync'],
                configRevision=state['revision'], row=row, account=clock, allowInsecureHttp=False, serverUrl=state['serverUrl'])


def trial(work, server, spec, editor, worker, sample, tls):
    timings = probe(server)
    inbox = work/'Video inbox'
    local = work/'Local App Data'
    inbox.mkdir()
    local.mkdir()
    profile = local/'immich-folder-watch-prototype'
    staged = work/NAME
    shutil.copyfile(sample, staged)
    digest = spec['files'][NAME]
    assert sha(staged) == digest
    server.work, server.video_size, server.video_upload, server.video_error = work, staged.stat().st_size, {}, None
    assert 2*1024**2 < server.video_size < 8*1024**2
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='localhost,127.0.0.1', LOCALAPPDATA=str(local), IFW_EDITOR_PROFILE=str(profile),
               IFW_EDITOR_EXE=str(editor), IFW_TRIAL_PHOTO=str(inbox/NAME), IFW_STAGED_VIDEO=str(staged),
               IFW_FIRST_FUNCTIONS_ONLY='1', IFW_FIRST_CONTROLS=str(HERE/'first_immich_controls.ps1'),
               IFW_TRIAL_URL=f'https://localhost:{server.server_port}/api', IFW_TRIAL_KEY=GUEST['MARKER'])
    script = work/'observe.ps1'
    controls = runpy.run_path(str(PROTO/'windows_editor.py'))['EDITOR_INPUT']
    script.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
                      + controls + (HERE/'launch_controls.ps1').read_text('ascii')
                      + (HERE/'https_first.ps1').read_text('utf-8') + (HERE/'video_ui.ps1').read_text('utf-8'),
                      encoding='utf-8-sig')
    results = []
    with (open_video_slot() if sum(timings) > 2.1 else nullcontext(None)) as server.video_slot, tls.user_trust(work, env):
        tls.added = [tls.trust('add'), tls.trust('present')]
        for phase in ('upload','restart'):
            child = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                    '-File',script], env=dict(env, IFW_TRIAL_PHASE=phase), capture_output=True,
                                   encoding='utf-8', errors='replace', timeout=225)
            if child.returncode or server.video_error:
                raise RuntimeError(f'{phase} video failed; transport={server.video_error}, UI={child.stderr[-2300:]}')
            ui = json.loads(child.stdout)
            snap = snapshot(profile, inbox/NAME, worker, env, digest)
            assert ui['exit'] == 0 and ui['httpOff'] and ui['clock'].endswith(snap['clock'])
            assert snap['assetId'] == server.video_upload['assetId']
            if phase == 'upload':
                assert ui['active']['filename'] == NAME
            else:
                assert not ui['active'] and results[0]['snapshot'] == snap
                assert all(ui[key] != results[0]['ui'][key] for key in ('editorPid','workerPid'))
            assert server.exchange(dict(check=phase, snapshot=snap)) == {'verified':phase}
            results.append(dict(ui=ui, snapshot=snap))
    assert not tls.alerts and tls.versions and set(tls.versions) <= {'TLSv1.2','TLSv1.3'} and set(tls.hellos) == {'localhost'}
    tls.report['accepted'] = dict(handshakes=len(tls.versions), protocols=sorted(set(tls.versions)),
                                  clientHellos=tls.hellos, requests=len(tls.requests))
    return dict(observations=results, tls=tls.report, videoUpload=server.video_upload, videoProbeSeconds=timings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('USERNAME','').lower() != 'ifw-ui'):
        parser.error('Use the isolated standard x64 Windows desktop.')
    editor = args.editor.resolve(strict=True)
    worker = editor.with_name('immich-folder-watch-worker.exe')
    disc = Path(HERE.anchor)
    spec = json.loads((disc/'manifest.json').read_bytes())
    revision = editor.with_name('REVISION.txt').read_text('ascii').strip()
    digests = {p.name:sha(p) for p in (editor, worker)}
    assert spec['mode'] == 'real-immich-video' and revision == spec['sourceRevision'] and digests == spec['packageExecutables']
    sample = disc/NAME
    assert sha(sample) == spec['files'][NAME]
    tls = TLS(disc,spec)
    def listener(server):
        server.RequestHandlerClass = VideoRelay
        tls.listener(server)
    with GUEST['bridge'](fresh=True, prepare_listener=listener) as server, tempfile.TemporaryDirectory(prefix='ifw-video-') as name:
        result = trial(Path(name).resolve(), server, spec, editor, worker, sample, tls)
    result.update(sourceRevision=revision, packageSha256=spec['packageSha256'], sha256=digests,
                  standardUser=True, architecture=platform.machine())
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
