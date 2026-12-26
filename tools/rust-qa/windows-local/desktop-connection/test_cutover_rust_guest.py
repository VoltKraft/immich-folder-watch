"""Portable checks of the isolated WPF rehearsal. No installer or desktop is started."""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch


class BreakBeforeInstall(Exception):
    pass


def observer(name, area):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name+'.py'))
    module = importlib.util.module_from_spec(spec)
    with patch('runpy.run_path', side_effect=lambda path: {}), patch.dict('sys.modules', winreg=MagicMock()), \
            patch.object(ctypes, 'WinDLL', create=True):
        spec.loader.exec_module(module)
    module.HERE = area
    module.STATE = area/'state'
    return module


class GuestCutover(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.area = Path(temp.name)
        self.enterContext(patch.dict(os.environ, {k: str(self.area/k) for k in (
            'SystemRoot', 'ProgramData', 'ProgramFiles', 'CommonProgramFiles')}))

    def test_ui_requests_only_the_selected_runtime(self):
        ui = observer('cutover_user', self.area)
        ui.DESKTOP['powershell'] = MagicMock()
        ui.previous_sessions = MagicMock(side_effect=BreakBeforeInstall)
        for rust, request in ((True, 'msi-install.request'), (False, 'install-vc-runtime.request')):
            with self.subTest(rust=rust):
                ui.WORK = self.area/str(rust)
                ui.WORK.mkdir()
                spec = dict(installedProfile=True)
                if rust:
                    spec['rustCutover'] = True
                (self.area/'manifest.json').write_text(json.dumps(spec))
                with self.assertRaises(BreakBeforeInstall):
                    ui.trial(None, '1')
                self.assertEqual(list(ui.WORK.iterdir()), [ui.WORK/request])
        (self.area/'manifest.json').write_text('{"rustCutover":true}')
        with self.assertRaisesRegex(ValueError, 'installed-profile'):
            ui.trial(None, '1')

    def test_system_rejects_mixed_inputs_before_install(self):
        system = observer('cutover_system', self.area)
        system.states = MagicMock(side_effect=BreakBeforeInstall)
        system.S.update(wait_file=MagicMock(), protected_result=MagicMock(),
                        observe_ucrt=MagicMock(return_value={'dllSha256': 'x'}))
        (self.area/'successor.msi').touch()
        with self.assertRaises(ValueError):
            system.run(self.area)
        (self.area/'installed-profile').touch()
        for name in ('minor.zip', 'util.nupkg', 'wix.nupkg'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                try:
                    (self.area/name).touch()
                    system.run(self.area)
                finally:
                    (self.area/name).unlink()
        system.S['observe_ucrt'].assert_not_called()
        with self.assertRaises(BreakBeforeInstall):
            system.run(self.area)
        system.S['wait_file'].assert_called_once_with(Path('C:/ifw-ui/msi-install.request'))
        system.S['protected_result'].assert_called_once_with('runtime', {'dllSha256': 'x'}, self.area)

    def test_system_rechecks_worker_event_registration_shortcut_and_runtime(self):
        system = observer('cutover_system', self.area)
        system.STATE.mkdir()
        runtime = {'dllSha256': 'original'}
        (system.STATE/'runtime.json').write_text(json.dumps(runtime))
        system.S.update(observe_ucrt=lambda: runtime, sha=lambda path: path.read_text(),
                        event_provider=MagicMock(return_value={'formatted': None}))
        events = dict(DLL='messages.dll', clients=MagicMock(return_value=[]))
        self.enterContext(patch('runpy.run_path', return_value=events))
        worker = system.SUCCESSOR/'immich-folder-watch-worker.exe'
        build = dict(eventMessages={'name': 'messages.dll'}, files={worker.name: 'worker'})
        resource = Path(os.environ['CommonProgramFiles'])/'Immich Folder Watch/messages.dll'
        self.assertIsNone(system.trial_checks(build, False)['workerPath'])
        system.S['event_provider'].assert_called_once_with(events, resource, None)

        def locate(product, component, sid, context, path, size):
            self.assertEqual((product, component, sid, context), (system.NEW_CODE, system.WORKER_COMPONENT, None, 4))
            path.value = str(worker)
            return 3
        system.MSI.MsiGetComponentPathExW.side_effect = locate
        arp = dict(DisplayName='Immich Folder Watch Rust Successor Trial (x64)', DisplayVersion='3.0.5')
        system.winreg.QueryValueEx.side_effect = lambda key, field: (arp[field], 1)
        events['clients'].return_value = [system.NEW_CODE]
        system.SUCCESSOR.mkdir(parents=True)
        worker.write_text('worker')
        link = Path(os.environ['ProgramData'])/'Microsoft/Windows/Start Menu/Programs'/f'{system.SUCCESSOR.name}.lnk'
        link.parent.mkdir(parents=True)
        link.touch()
        self.assertEqual(system.trial_checks(build, True)['workerPath'], str(worker))
        system.S['event_provider'].assert_called_with(
            events, resource, dict(productCode=system.NEW_CODE, eventMessages=build['eventMessages']))
        for target, key, wrong in ((arp, 'DisplayVersion', '3.0.4'), (runtime, 'dllSha256', 'other'),
                                   (build['files'], worker.name, 'other')):
            with self.subTest(key=key), patch.dict(target, {key: wrong}), self.assertRaises(AssertionError):
                system.trial_checks(build, True)
        events['clients'].return_value = []
        with self.assertRaises(AssertionError):
            system.trial_checks(build, True)
        events['clients'].return_value = [system.NEW_CODE]
        link.unlink()
        with self.assertRaises(AssertionError):
            system.trial_checks(build, True)


if __name__ == '__main__':
    unittest.main()
