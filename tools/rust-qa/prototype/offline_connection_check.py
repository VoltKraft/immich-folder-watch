"""Check saved Immich access while a watched directory is temporarily disconnected."""
import argparse
from contextlib import closing, contextmanager
import ctypes
from ctypes import wintypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
import threading


WATCH = runpy.run_path(str(Path(__file__).with_name('upload_new_stop.py')))
FLOW = WATCH['flow']
SIGNED = {'ImmichFolderWatch.Core.dll': '22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03',
          'ImmichFolderWatch.Immich.dll': '86230005a8a22b6c344fb596f4e98713635678cb1b584610ae371a03afe77c08',
          'ImmichFolderWatch.App.Shared.dll': '4787464c2b9619b7b09b1d61740c76b9862edfb1153a64e85c8779eab303ada8'}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class Peer(FLOW['Peer']):
    def do_GET(self):
        if self.server.revoked and self.path == '/api/albums':
            return self.respond(401, {})
        return super().do_GET()

    def respond(self, code, payload):
        self.server.calls.append([self.command, self.path, code, self.headers.get('x-api-key') == FLOW['KEY']])
        return super().respond(code, payload)


def shipping_reader(sdk, package, directory):
    """Call the connection action from the signed Linux desktop with the worker's saved YAML."""
    assert all(digest(package / name) == sha for name, sha in SIGNED.items())
    directory.mkdir()
    for child in package.iterdir():
        (directory / child.name).symlink_to(child)
    source = directory / 'SavedConnection.cs'
    source.write_text('''
using System;
using System.Text.Json;
using System.Threading;
using ImmichFolderWatch.App.Shared.Services;
using ImmichFolderWatch.Core.Configuration;
var cfg = new AppConfigLoader().LoadForEditing(args[0]);
var result = await new ConfigVerificationRunner().CheckImmichAccessAsync(cfg, args[0], CancellationToken.None);
Console.WriteLine(JsonSerializer.Serialize(new {url=result.UrlState.ToString(), key=result.ApiKeyState.ToString(),
    permissions=result.PermissionsState.ToString(), count=result.PermissionResults.Count}));
''', encoding='utf-8')
    binary = directory / 'SavedConnection.dll'
    refs = sorted(sdk.glob('packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/*.dll')) + [package / name for name in SIGNED]
    subprocess.run([sdk / 'dotnet', sdk / 'sdk/10.0.401/Roslyn/bincore/csc.dll', '-nologo', '-nostdlib', '-target:exe',
                    '-out:' + str(binary), *['-reference:' + str(p) for p in refs], source], check=True, timeout=30)
    return [sdk / 'dotnet', 'exec', '--runtimeconfig', directory / 'immich-folder-watch.runtimeconfig.json',
            '--depsfile', directory / 'immich-folder-watch.deps.json', binary]


def drive_identity(path):
    info=path.stat()
    return dict(device=str(info.st_dev),fileId=str(info.st_ino))


class Source:
    def __init__(self, base):
        self.base=base.resolve(strict=True)
        self.api=ctypes.WinDLL('kernel32',use_last_error=True)
        self.api.QueryDosDeviceW.argtypes=[wintypes.LPCWSTR,wintypes.LPWSTR,wintypes.DWORD]
        self.api.QueryDosDeviceW.restype=wintypes.DWORD
        self.api.DefineDosDeviceW.argtypes=[wintypes.DWORD,wintypes.LPCWSTR,wintypes.LPCWSTR]
        self.api.DefineDosDeviceW.restype=wintypes.BOOL
        self.target='\\??\\'+str(self.base)
        self.letter=next((c+':' for c in 'YXWVUTSRQPONMLKJIHG' if self.device(c+':') is None),None)
        if self.letter is None:raise RuntimeError('No unassigned test drive letter.')
        self.media=Path(self.letter+'\\media')
        self.physical_media=self.base/'media'
        self.parked=self.base/'detached'
        self.mode=None
        self.evidence=dict(letter=self.letter,before=drive_identity(self.base/'media'),attempts=[])

    def device(self, letter):
        value=ctypes.create_unicode_buffer(32768)
        if self.api.QueryDosDeviceW(letter,value,len(value)):
            return value.value
        error=ctypes.get_last_error()
        if error==2:return None
        raise ctypes.WinError(error)

    def mount(self):
        if self.device(self.letter) is not None:raise RuntimeError('The test drive letter is occupied.')
        subst=Path(os.environ['SystemRoot'])/'System32/subst.exe'
        subprocess.run([subst,self.letter,self.base],check=True,capture_output=True,timeout=10)
        if (self.device(self.letter) or '').casefold()!=self.target.casefold() or not self.media.samefile(self.base/'media'):
            raise RuntimeError('The new drive does not resolve to the private test directory.')

    def unmount(self):
        current=self.device(self.letter)
        if current is None:return
        if current.casefold()!=self.target.casefold():raise RuntimeError('The test drive was independently reassigned.')
        # Remove only this exact SUBST target even if the drive is reassigned
        # between the check and the Win32 call. Other drive definitions survive.
        if not self.api.DefineDosDeviceW(1|2|4|8,self.letter,current):raise ctypes.WinError(ctypes.get_last_error())
        if self.device(self.letter) is not None:raise RuntimeError('The private test drive remained mounted.')

    def detach(self):
        if self.mode is not None:raise RuntimeError('The source has already been detached.')
        attempt={}
        try:
            self.physical_media.rename(self.parked)
            self.mode='rename'
        except PermissionError as error:
            if error.winerror not in (5,32):raise
            attempt['renameWinError']=error.winerror
            self.unmount()
            self.mode='remove-private-subst'
            assert drive_identity(self.base/'media')==self.evidence['before']
        assert not self.media.exists()
        self.evidence['method']=self.mode
        self.evidence['attempts'].append(dict(attempt,method=self.mode))

    def reattach(self):
        if self.mode=='rename':self.parked.rename(self.physical_media)
        elif self.mode=='remove-private-subst':self.mount()
        else:raise RuntimeError('The source was not detached.')
        self.mode=None
        self.evidence['after']=drive_identity(self.media)
        assert self.evidence['after']==self.evidence['before']


@contextmanager
def private_source(base):
    if os.name!='nt':raise RuntimeError('The drive trial requires Windows.')
    base.mkdir(parents=True); (base/'media').mkdir()
    source=Source(base)
    try:
        source.mount()
        yield source
    finally:
        if source.mode=='rename':source.reattach()
        source.unmount()
        source.evidence['privateLetterReleased']=source.device(source.letter) is None


def scenario(worker, root, server, *, old, reader, volume=None):
    media, parked = root / 'media', root / 'detached'
    if volume is None:
        media.mkdir(parents=True)
        detach = lambda: media.rename(parked)
        reattach = lambda: parked.rename(media)
    else:
        media, detach, reattach = volume.media, volume.detach, volume.reattach
    profile = root / 'profile'
    config = profile / 'active/config.yaml'
    argv = [worker, '--profile', profile]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(root), LOCALAPPDATA=str(root / 'local'), NO_PROXY='127.0.0.1',
               XDG_CONFIG_HOME=str(root / 'config'), XDG_DATA_HOME=str(root / 'data'), XDG_STATE_HOME=str(root / 'state'))
    steps = {}

    def run(name, args, draft=None):
        start = len(server.calls)
        child = subprocess.run(args, env=env, input=json.dumps(draft) if draft is not None else '',
                               capture_output=True, text=True, encoding='utf-8', timeout=30)
        assert FLOW['KEY'] not in child.stdout + child.stderr
        calls = server.calls[start:]
        if name is not None:
            steps[name] = dict(exit=child.returncode, routes=calls, stderr=child.stderr.strip())
        return child, calls

    def state(action, draft=None):
        child, _ = run(None, [*argv, action], draft)
        assert child.returncode == 0, child.stderr
        return json.loads(child.stdout)

    initial = state('describe')
    api = f'http://127.0.0.1:{server.server_port}/api'
    saved = state('save', dict(initial, serverUrl=api, apiKey=FLOW['KEY'], allowInsecureHttp=True, batchIntervalSeconds=1,
                               sources=[dict(mode='uploadAll', albumName='', path=str(media), extensions=['.jpg'])]))
    original = digest(config)
    current_check = [*argv, 'check', '--expect-revision', saved['revision']]

    def checked(name, args, *, denied=False, draft=None):
        child, routes = run(name, args, draft)
        assert child.returncode == int(denied) and digest(config) == original, (name, child.stderr)
        report = json.loads(child.stdout)
        assert report['ok'] == (not denied) and report['url'] == 'Passed'
        assert report['apiKeyState'] == ('Failed' if denied else 'Passed')
        expected = 'NotChecked' if denied else 'Passed'
        assert report['permissionsState'] == expected and len({r['name'] for r in report['permissions']}) == 10
        assert all(r['state'] == expected for r in report['permissions']) and len(routes) == (2 if denied else 12)
        assert all(authenticated for _, _, _, authenticated in routes)
        if denied:
            assert routes[-1][:3] == ['GET', '/api/albums', 401] and 'rejected' in report['apiKeyMessage']
        steps[name]['report'] = report
        return report, routes

    def refused(name, args, fragment, draft=None):
        child, calls = run(name, args, draft)
        assert child.returncode == 1 and not child.stdout and fragment in child.stderr, (name, child.stdout, child.stderr)
        assert not calls and digest(config) == original

    def signed(name, reference):
        if reader:
            child, calls = run(name, [*reader, config])
            assert child.returncode == 0 and digest(config) == original, child.stderr
            report = json.loads(child.stdout)
            rust, routes = reference
            assert report == dict(url=rust['url'], key=rust['apiKeyState'], permissions=rust['permissionsState'], count=10)
            assert calls == routes
            steps[name]['report'] = report

    # Without a watcher these failures must reach validation of the missing source.
    detach()
    for verb in ('apply', 'scan'):
        refused(verb + 'WhileDetached', [*argv, verb], 'does not exist', saved if verb == 'apply' else None)
    reattach()
    uploads_before = len(server.uploads)
    with WATCH['monitoring'](argv, env) as (watcher, reports):
        WATCH['wait_report'](reports, lambda r: r.get('failed') == 0)
        connected = checked('savedWithFolder', current_check)
        detach()
        refused('staleRevision', [*argv,'check','--expect-revision',initial['revision']], 'Reload')
        for denied in (False, True):
            server.revoked = denied
            label = 'RejectedKey' if denied else 'ValidKey'
            inspected = checked('inspect' + label, [*argv,'inspect-connection'], draft=saved, denied=denied)
            if not denied:
                assert inspected == connected
            if old:
                missing = ('could not resolve the configured directory'
                           if volume is not None and volume.mode == 'remove-private-subst' else 'does not exist')
                refused('saved' + label, current_check, missing)
            else:
                assert checked('saved' + label, current_check, denied=denied) == inspected
            signed('shipping' + label, inspected)
        server.revoked = False
        assert watcher.poll() is None
        reattach()
        assert checked('savedAfterReattach', current_check) == connected
        (media / 'new.jpg').write_bytes(FLOW['PHOTO'])
        transfer = WATCH['wait_report'](reports, lambda r: r.get('uploaded') == 1, timeout=45)
        assert transfer['failed'] == 0 and watcher.poll() is None and WATCH['stop'](watcher) == 0
    assert digest(config) == original and server.uploads[uploads_before:] == [FLOW['PHOTO']]
    with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
        assert db.execute('SELECT relative_path,asset_id FROM sync_entries').fetchall() == [('new.jpg', 'synthetic-photo-id')]
    revision = worker.with_name('REVISION.txt')
    return dict(workerSha256=digest(worker), sourceRevision=revision.read_text().strip() if revision.exists() else None,
                oldBehavior=old, steps=steps, yamlSha256Before=original, yamlSha256After=digest(config),
                watcherPid=watcher.pid, watcherExit=watcher.returncode, uploadSha256=digest(media / 'new.jpg'),
                uploads=len(server.uploads)-uploads_before, mappedAsset='synthetic-photo-id')


def run_scenario(worker, root, server, *, old, reader):
    if os.name != 'nt':
        return scenario(worker, root, server, old=old, reader=reader)
    with private_source(root/'private-volume') as volume:
        result = scenario(worker, root, server, old=old, reader=reader, volume=volume)
    result['mediaDetach'] = volume.evidence
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument('--expect-old', action='store_true', help='expect the saved connection check to reject the missing folder')
    comparison.add_argument('--previous-worker', type=Path, help='also run the comparison with the previous package')
    parser.add_argument('--sdk', type=Path, help='optional .NET 10.0.401 SDK for the signed Flatpak comparison')
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('Supply --sdk and --signed-package together')
    with tempfile.TemporaryDirectory(prefix='ifw-check-folder-') as name, ThreadingHTTPServer(('127.0.0.1',0),Peer) as server:
        root = Path(name).resolve()
        server.calls, server.uploads, server.rejected_key_requests, server.revoked = [], [], 0, False
        reader = shipping_reader(args.sdk.resolve(), args.signed_package.resolve(), root / 'reader') if args.sdk else None
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            result = {'current': run_scenario(args.worker.resolve(strict=True), root / 'current', server, old=args.expect_old, reader=reader)}
            if args.previous_worker:
                result['previous'] = run_scenario(args.previous_worker.resolve(strict=True), root / 'previous', server, old=True, reader=None)
        finally:
            server.shutdown()
            thread.join()
    if reader:
        result['signedFlatpakAssemblies'] = SIGNED
    text = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(text, encoding='utf-8')
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
