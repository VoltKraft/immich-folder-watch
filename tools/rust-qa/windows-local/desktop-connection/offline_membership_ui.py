"""Observe two ordinary editor sessions separated by an offline album change."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import json
import runpy
import sqlite3
import subprocess
import time


def desktop_peer(base):
    class Peer(base):
        def do_GET(self):
            if self.path in ('/api/server/ping', '/api/server-info/ping'):
                return self.reply(200, {'res':'pong'})
            return super().do_GET()

        def permission(self):
            body = self.body()
            invalid = 'not-a-valid-id'
            known = {
                ('POST','/api/albums'): {},
                ('PATCH',f'/api/albums/{invalid}'): {'albumName':'probe'},
                ('DELETE',f'/api/albums/{invalid}'): None,
                ('DELETE','/api/assets'): {'ids':[invalid],'force':False},
                **{(method,f'/api/albums/{invalid}/assets'):{'ids':[invalid]} for method in ('PUT','POST','DELETE')},
                **{(method,'/api/albums/assets'):{'ids':[invalid],'albumId':invalid} for method in ('PUT','POST')},
            }
            request = (self.command, self.path)
            if request == ('POST','/api/assets'):
                boundary = self.headers.get_boundary()
                allowed = boundary and body == f'--{boundary}\r\n\r\n--{boundary}--\r\n'.encode('ascii')
            elif request in known:
                try:
                    allowed = (json.loads(body) if body else None) == known[request]
                except ValueError:
                    allowed = False
            else:
                allowed = False
            (self.server.probes if allowed else self.server.mutations).append(list(request))
            return self.reply(400 if allowed else 403, {})

        def do_POST(self):
            if self.path == '/api/search/metadata':
                return super().do_POST()
            return self.permission()

        do_DELETE = do_PATCH = do_PUT = permission
    return Peer


@contextmanager
def worker_handle(pid):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield lambda: kernel.WaitForSingleObject(handle, 12000) == 0
    finally:
        kernel.CloseHandle(handle)


def trial(editor, root, disc):
    qa = disc/'tools/rust-qa/prototype'
    fixed = runpy.run_path(str(qa/'cold_album_membership.py'))
    ui = runpy.run_path(str(qa/'windows_guest.py'))['run_ps']
    controls = qa/'shipping-handover/windows'
    script = (runpy.run_path(str(qa/'windows_editor.py'))['EDITOR_INPUT'] +
              (controls/'launch_controls.ps1').read_text('ascii') +
              (controls/'missing_album.ps1').read_text('ascii'))
    profile = root/'profile'
    asset, first, second = (fixed[name] for name in ('ASSET','FIRST','SECOND'))

    def session(initial, env):
        app = subprocess.Popen([editor, '--profile', profile], env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            end = time.monotonic()+70
            while time.monotonic()<end:
                if app.poll() is not None:
                    raise RuntimeError(f'The packaged editor exited before a complete scan ({app.returncode}).')
                if initial:
                    ready = all((root/folder/'photo.jpg').exists() for folder in ('first','second'))
                else:
                    ready = not (root/'first/photo.jpg').exists()
                if ready:
                    try:
                        state = fixed['snapshot'](root)
                        if len(state['mappings'])==2 and (initial or state['mappings']['first']['status']==1):
                            break
                    except (AssertionError, sqlite3.OperationalError, FileNotFoundError):
                        pass
                time.sleep(.15)
            else:
                raise TimeoutError('No confirmed downloaded or recovered membership state in the open Windows editor.')
            env = dict(env, IFW_EDITOR_PID=str(app.pid), IFW_EDITOR_EXE=str(editor), IFW_EDITOR_PROFILE=str(profile),
                       IFW_ALBUM_EXPECT='quiet', IFW_ALBUM_REPORT='0 pending', IFW_ALBUM_TITLE='One')
            evidence = ui(script, env=env, timeout=85)
            assert evidence['editorPid']==app.pid and evidence['watcherPid']>0 and evidence['quiet']
            with worker_handle(evidence['watcherPid']) as stopped:
                quit_result = ui(script,env=dict(env,IFW_ALBUM_EXPECT='quit'),timeout=50)
                assert quit_result['editorPid']==app.pid and quit_result['exit']==app.wait(timeout=12)==0 and stopped()
            return dict(evidence,quitExit=quit_result['exit'])
        finally:
            if app.poll() is None:
                app.kill()
                app.wait(timeout=12)

    with fixed['receiver'](desktop_peer(fixed['album']['Peer'])) as peer:
        peer.probes=[]
        _, env = fixed['prepare'](editor.with_name('immich-folder-watch-worker.exe'), root, peer)
        initial = session(True, env)
        before = fixed['snapshot'](root)
        assert before['local'] and before['survivor'] and before['local']['fileId']!=before['survivor']['fileId']
        assert peer.assets[asset]['albums']=={first,second}
        peer.assets[asset]['albums'].remove(first)
        reopened = session(False, env)
        after = fixed['snapshot'](root)
        row = peer.assets[asset]
        assert row['albums']=={second} and not row['trashed'] and row['bytes']==fixed['PHOTO'] and not peer.mutations
        recovered, = (root/'first'/fixed['album']['RECOVERY']).glob('*/photo.jpg')
        return dict(initial=initial,reopened=reopened,before=before,after=after,
                    recoveryRelativePath=str(recovered.relative_to(root/'first')),
                    assetId=asset,memberships=sorted(row['albums']),remoteMutations=peer.mutations,
                    permissionProbes=peer.probes,originalResponses=peer.originals)
