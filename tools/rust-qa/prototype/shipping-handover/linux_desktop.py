"""Private half of linux.py: install, verify, launch, and normally quit the original Flatpak."""
from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
from unittest.mock import patch
import shutil
import subprocess
import sys

sys.path[:0] = ['/apphost-fixture', '/app', '/portal-fixture', '/driver']
from gi.repository import Gio
from flatpak_fixture import LAUNCH_BUS, prepare_runtime, setup_command, start_launch_bus
from observe import quit_footer, window, witness
from observe_apphost import output, signed_deployment
from run import APP, namespaces, save, sha
from session import check_alive, checked_start, private_session, wait_for
from handover import serving_peer, trial


OUT = Path('/qa')


def main():
    pins = json.loads((OUT / 'inputs.json').read_bytes())
    report = dict(completed=False, namespaces=namespaces(), desktopSessions=[])
    try:
        assert os.getuid() == 0 and Path.home() == Path('/tmp/home') and not Path.home().exists()
        assert all(pins['outerNamespaces'][k] != v for k, v in report['namespaces'].items())
        assert sha(Path('/public-key.asc')) == pins['key'] and not Path('/var/lib/flatpak').exists()
        assert not Path('/proc/net/route').read_text().splitlines()[1:]
        os.umask(0o077)
        Path.home().mkdir()
        Path('/run/user/0').chmod(0o700)
        prepare_runtime(pins['platform']['commit'], local_refresh=pins.get('localRuntimeUpdate', False))
        gl = Path('/tmp/private-flatpak-system') / pins['glRef'] / pins['glCommit']
        assert sha(gl / 'metadata') == pins['glMetadata']
        (gl.parent / 'active').symlink_to(gl.name)
        with ExitStack() as services:
            display, report['xserver'] = private_session(services)
            report['launchBus'] = start_launch_bus(services, Gio.bus_get_sync(Gio.BusType.SESSION))
            os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
            if pins.get('signedOriginUpdate'):
                from signed_origin import install_original
                install_original(pins['ostree'])
            elif pins.get('signedOriginSummary'):
                from guarded_flatpak import install_signed_original
                install_signed_original(pins['ostree'])
            elif pins.get('deploymentSwitch') or pins.get('sameProfile') or pins.get('installedFlatpak'):
                import deployment_switch
                deployment_switch.install_original()
            else:
                setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', '--bundle', '/original.flatpak'])
            ref = f'app/{APP}/x86_64/master'
            exe = signed_deployment(ref, pins, report)
            profile = Path.home() / '.var/app' / APP / 'config/immich-folder-watch'
            root = OUT / 'run'
            root.mkdir(mode=0o700)
            @contextmanager
            def launch(location, media, *, installation=None, image=None):
                assert location == profile and media == root / 'media'
                tag = 'desktop-' + str(len(report['desktopSessions']) + 1)
                log = OUT / (tag + '.log')
                command = ['flatpak', 'run', '--user', '--arch=x86_64', '--branch=master', '--filesystem=' + str(media), APP]
                if installation:
                    command = ['env', 'FLATPAK_USER_DIR=' + str(installation), *command]
                with ExitStack() as stack:
                    child = checked_start(stack, command, log)
                    xid = wait_for(lambda: check_alive(child, log) or display.visible(), 30, 'No ordinary shipping editor window')
                    environment = {'FLATPAK_USER_DIR': str(installation)} if installation else {}
                    with patch.dict(os.environ, environment):
                        session = witness(child, window(display, xid), pins, report, OUT, tag)
                    proc = Path('/proc') / str(session['gui']['pid'])
                    assert (proc / 'exe').samefile(image or exe) and sha(proc / 'exe') == report['apphost']
                    state = profile / 'sync-state.db'
                    wait_for(state.is_file, 15, 'The shipping worker did not initialize its database')
                    assert (proc / 'root' / str(state).lstrip('/')).samefile(state)
                    assert (proc / 'root' / str(media).lstrip('/')).samefile(media)
                    report['desktopSessions'].append(session)
                    try:
                        yield display, xid, session
                    finally:
                        check_alive(child, log)
                        if session.pop('useVisibleFooter', False):
                            from retired_yaml import click_footer
                            session['quitFooter'] = click_footer(display, xid, 'Quit')
                        else:
                            session['quitFooter'] = quit_footer(display, xid)
                        session['exit'] = child.wait(timeout=18)
                        assert session['exit'] == 0
                wait_for(lambda: session['instance'] not in output(['flatpak', 'ps', '--columns=instance']).splitlines(),
                         5, 'Flatpak instance survived Quit')
            try:
                if pins.get('legacyReentry'):
                    from legacy_reentry import trial as reentry_trial
                    result = report['legacyReentry'] = {}
                    reentry_trial(root, profile, launch, ref, pins, result)
                elif pins.get('retiredYamlControl'):
                    from retired_yaml import control
                    report['retiredYaml'] = control(root, profile, launch)
                elif pins.get('installedProfileCopy'):
                    from installed_handover import trial as installed_trial
                    result = report['installedProfileCopy'] = {}
                    installed_trial(root, profile, launch, exe, pins, result)
                elif pins.get('installedFlatpak'):
                    from installed_flatpak import trial as installed_trial
                    installed_trial(root, profile, launch, exe, pins, report)
                elif pins.get('sameProfile'):
                    from same_profile import trial as same_profile_trial
                    report['sameProfile'] = same_profile_trial(root, profile, launch, exe, pins, report)
                elif pins.get('deploymentSwitch'):
                    deployment_switch.run(root, profile, launch, exe, pins, report)
                elif pins.get('realtimeHistory'):
                    from realtime_history import trial as realtime_history
                    report['realtimeHistory'] = realtime_history(root, profile, launch)
                elif pins.get('albumPoll'):
                    from album_poll import trial as album_poll
                    report['albumPoll'] = album_poll(root, profile, launch)
                elif pins.get('importProfile'):
                    from import_profile import trial as import_profile
                    report['importProfile'] = import_profile(root, profile, launch, ref, pins)
                elif pins.get('checkpointUid'):
                    from uid_checkpoint import writable_return
                    report['handover'] = writable_return(root, profile, launch, pins)
                else:
                    with serving_peer() as peer:
                        report['handover'] = trial(Path('/worker'), Path('/runtime/dotnet'), Path('/reader/StorageReadback.dll'),
                                                   root, peer, launch, shipping_profile=profile)
                if not pins.get('realtimeHistory'):
                    shutil.copytree(profile, root / 'resumed-profile')
            finally:
                if output(['flatpak', '--user', 'list', '--app', '--columns=ref']):
                    setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', ref])
                assert not output(['flatpak', '--user', 'list', '--app', '--columns=ref'])
        report['completed'] = True
    except Exception as error:
        report['error'] = repr(error)
        raise
    finally:
        save(OUT / 'result.json', report)


if __name__ == '__main__':
    main()
