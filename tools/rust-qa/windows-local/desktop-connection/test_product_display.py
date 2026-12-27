"""Portable controls for the two-monitor Windows editor observation."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
display = runpy.run_path(str(HERE/'product_display.py'))
client = runpy.run_path(str(HERE/'product_display_client.py'))
guest = runpy.run_path(str(HERE/'product_display_guest.py'))
SDL = [dict(width=1600, height=1000, density=1, contentScale=1),
       dict(width=1280, height=800, density=2, contentScale=1)]


def evidence():
    exe = {'immich-folder-watch.exe':'a'*64, 'immich-folder-watch-worker.exe':'b'*64}
    template = (HERE.parents[3]/display['FIXTURE']).read_bytes()
    files = {'app/'+k:v for k,v in exe.items()}
    files['defaults.written.yaml'] = sha256(template).hexdigest()
    inputs = dict(trial='product-display', revision='f'*40, files=files)
    desktop = dict(session=1, explorer=11, sid='S-test', rdpCertificateSha256='c'*64,
                   displayClient=dict(certificateSha256='c'*64, monitors=2, sdl=deepcopy(SDL)))
    monitors = [dict(handle='0x12', bounds=[0,0,1600,1000], work=[0,0,1600,962], primary=True, dpi=96),
                dict(handle='0x14', bounds=[1600,0,4160,1600], work=[1600,0,4160,1500], primary=False, dpi=192)]
    frames = []
    before, after = 'mmmmmmmm', 'iiiiiiii'
    for m in monitors:
        scale = m['dpi']//96
        x = m['work'][0]+100
        rect = [x+40,190,x+40+730*scale,190+25*scale]
        field = dict(pid=77, hwnd=239, session=2, name='Immich API URL', role='ControlType.Edit', owned=True,
                     focusedBefore=True, focusedAfter=True, before=before, after=after, rect=rect,
                     crop=[rect[0]+2,192,rect[2]-2,rect[3]-2], beforeSha256='d'*64, afterSha256='e'*64,
                     pixels=300*scale*scale, columns=60*scale, rows=12*scale)
        frames.append(dict(pid=77, hwnd=239, session=2, foreground=True, visible=True, iconic=False,
                           perMonitorV2=True, cloaked=0, monitor=m['handle'], dpi=m['dpi'],
                           outer=[x-6,70,x+820*scale+6,110+630*scale], client=[x,100,x+820*scale,100+630*scale],
                           field=field))
        before, after = after, before
    remote = dict(sid='S-test', admin=False, session=2, console=1, protocol=2, state=0, explorer=15,
                  pid=77, hwnd=239, sha256=dict(exe), revision='f'*40, activeInput=True, frames=frames,
                  monitors=monitors, monitorsAfter=deepcopy(monitors), quitExit=0, profileRemoved=True,
                  configUnchanged=True, configSha256=sha256(template.replace(b'language: auto', b'language: en')).hexdigest())
    return inputs, desktop, dict(console=1, architecture='AMD64', standardUser=True, sourceRevision='f'*40,
                                 sha256=dict(exe), remote=remote)


class ProductDisplay(unittest.TestCase):
    def test_require_the_same_window_text_and_physical_scaling(self):
        verify = display['verify']
        args = evidence()
        verify(*args)
        for subpath, new in [
                (['session'],1), (['protocol'],0), (['admin'],True), (['activeInput'],False),
                (['configUnchanged'],False), (['quitExit'],1), (['profileRemoved'],False), (['sha256'],{}),
                (['frames',1,'hwnd'],240), (['frames',1,'pid'],99), (['frames',1,'dpi'],96),
                (['frames',1,'monitor'],'0x12'), (['frames',1,'perMonitorV2'],False),
                (['frames',1,'visible'],False), (['frames',1,'foreground'],False), (['frames',1,'cloaked'],1),
                (['frames',1,'client',3],1180), (['frames',0,'field','focusedBefore'],False),
                (['frames',1,'field','before'],'mmmmmmmm'), (['frames',1,'field','focusedAfter'],False),
                (['frames',1,'field','hwnd'],888), (['frames',1,'field','rect',0],0),
                (['frames',1,'field','rect',3],300), (['frames',1,'field','columns'],2),
                (['frames',1,'field','pixels'],0), (['frames',0,'field','afterSha256'],'d'*64),
                (['monitorsAfter',0,'dpi'],144), (['monitors',0,'bounds',2],1599),
                (['monitors',1,'handle'],'0x12')]:
            changed = deepcopy(args)
            target = changed[2]['remote']
            for key in subpath[:-1]:
                target = target[key]
            target[subpath[-1]] = new
            with self.subTest(path=subpath), self.assertRaises(ValueError):
                verify(*changed)

    def test_require_the_measured_client_and_listener(self):
        for key, value in [('monitors',1), ('certificateSha256','d'*64), ('sdl',SDL[:1]),
                           ('sdl',[SDL[0],SDL[0]])]:
            inputs, desktop, result = evidence()
            desktop['displayClient'][key] = value
            with self.assertRaises(ValueError):
                display['verify'](inputs,desktop,result)
        self.assertIsNone(display['failure_before_shutdown'](None, False, False))
        self.assertTrue(display['failure_before_shutdown'](0,False,False))
        self.assertTrue(display['failure_before_shutdown'](None,True,False))

    def test_private_primary_and_no_inherited_desktop(self):
        self.assertEqual(client['connectors']('Monitor Meta-3 2560x1600\nMonitor Meta-2 1600x1000'),
                         ('Meta-2','Meta-3'))
        for invalid in ('Monitor eDP-1 1600x1000', 'Monitor Meta-1 1600x1000',
                        'Monitor Meta-1 1600x1000 Meta-2 Meta-3'):
            with self.assertRaises(ValueError):
                client['connectors'](invalid)
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)/'private'
            env = client['isolated_environment'](home)
            self.assertEqual(env['HOME'], str(home))
            self.assertEqual(env['GSETTINGS_BACKEND'], 'memory')
            self.assertNotIn('DISPLAY',env)
            self.assertNotIn('DBUS_SESSION_BUS_ADDRESS',env)
            self.assertNotIn('SSH_AUTH_SOCK',env)
            for k,v in env.items():
                if k.startswith('XDG_'):
                    self.assertEqual(Path(v).parent,home)

    def test_only_the_pinned_restricted_client_and_owned_rule(self):
        monitor = Mock()
        desktop = dict(rdpCertificateSha256='ab'*32)
        with tempfile.TemporaryDirectory() as temp, \
                patch.dict(client['client'].__wrapped__.__globals__, topology=Mock(return_value=({'HOME':temp},SDL)),
                           RDP={'forward': Mock(return_value=48484)}), \
                patch.object(subprocess, 'Popen') as launch:
            proc = launch.return_value.__enter__.return_value
            proc.poll.return_value = None
            with self.assertRaisesRegex(RuntimeError,'synthetic'):
                with client['client'](monitor, Path(temp), desktop, 'Synthetic123') as child:
                    self.assertIs(child,proc)
                    proc.stdin.write.assert_called_once_with(b'Synthetic123\n')
                    self.assertNotIn('Synthetic123',str(launch.call_args))
                    self.assertEqual(launch.call_args.args[0], ['sdl-freerdp','/v:127.0.0.1:48484',
                                     '/u:ifw-ui','/d:IFW-DESKTOP-QA','/from-stdin:force',
                                     '/cert:fingerprint:sha256:'+'ab'*32, '-sdl-connection-dialog',
                                     '-clipboard','/multimon','/f','/tune:FreeRDP_HasMonitorAttributes:true',
                                     '+dynamic-resolution'])
                    raise RuntimeError('synthetic')
            proc.terminate.assert_called_once()
            monitor.call.assert_called_once_with('human-monitor-command',
                {'command-line':'hostfwd_remove ifwrdp tcp:127.0.0.1:48484'})
            with self.assertRaises(ValueError):
                with client['client'](monitor, Path(temp), dict(rdpCertificateSha256='tofu'), 'Synthetic123'):
                    self.fail('unexpected client launch')

    def test_complete_fixed_media(self):
        with tempfile.TemporaryDirectory() as temp:
            job = Path(temp)
            files = display['stage'](job)
            self.assertEqual(set(files), {'product_display.py','product_display_ui.ps1','product_display_guest.py',
                             'win32.py','topology.py','defaults.written.yaml','windows_editor.py',
                             'launch_controls.ps1','settings_controls.ps1'})
            self.assertEqual(files,{f.name:sha256(f.read_bytes()).hexdigest() for f in job.iterdir()})
            guest['ui_script'](job)

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local parser')
    def test_staged_scripts_parse(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            display['stage'](folder)
            for code in (guest['ui_script'](folder), (HERE/'product_display_peer.ps1').read_text(encoding='ascii')):
                result = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command',
                                         '$tokens=$null;$errors=$null;'
                                         '$null=[Management.Automation.Language.Parser]::ParseInput('
                                         '[Console]::In.ReadToEnd(),[ref]$tokens,[ref]$errors);'
                                         'if($errors){$errors|ForEach-Object {$_.Message};exit 1}'],
                                        input=code, capture_output=True, timeout=15, encoding='utf-8')
                self.assertEqual(result.returncode, 0, result.stdout+result.stderr)


if __name__ == '__main__':
    unittest.main()
