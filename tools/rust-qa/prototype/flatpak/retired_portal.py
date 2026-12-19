"""Reproduce a denied replacement of the previous Flatpak login after two real imports."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
OUT = Path('/qa')
HOME = Path('/tmp/home')
SYSTEM = Path('/tmp/private-flatpak-system')
INPUT = '4a76091a0064fefde3a1d639f381a8543f01542f491526f804f5d1ee062aed44'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2)+'\n')


def option(login, app, checked, wait_for, report):
    """Wait for a fresh enabled checkbox in this editor before using the action."""
    def ready():
        node = login.control(login.LABEL, ('check box',), application=app)
        assert node.app.bus_name == app
        node.clear_cache()
        flags = node.get_state_set()
        state = login.Atspi.StateType
        enabled = flags.contains(state.ENABLED)
        current = flags.contains(state.CHECKED)
        report['lastOption'] = dict(enabled=enabled, checked=current, expected=checked)
        if enabled and current == checked:
            return node
    return wait_for(ready, 10, 'The login setting did not become available in the requested state')


def validate(report, pins):
    """Only a complete cycle in the pinned candidate counts as acceptance."""
    assert pins['update'] is None and 'updated' not in report
    assert report['passed'] is True and report['stage'] == 'complete'
    origin = report['origin']
    assert origin['policy'] == {'gpg-verify': 'true', 'gpg-verify-summary': 'true'}
    assert origin['original'] == pins['original'] != pins['candidate']['commit'] == origin['candidate']
    assert origin['approvedWorker'] == pins['files']['worker'] == pins['candidate']['files']['bin/immich-folder-watch-worker']
    assert pins['candidate']['bundleSha256'] == pins['files']['candidate.flatpak']
    for service, image in [('org.freedesktop.portal.Desktop', 'xdg-desktop-portal'),
                           ('org.freedesktop.impl.portal.desktop.gnome', 'xdg-desktop-portal-gnome')]:
        assert Path(report['services'][service]['image']).name == image
    for key in ('path', 'yaml', 'tokenHash'):
        assert report['A'][key] != report['B'][key]
    for value in (report['entry'], origin['original'], origin['candidate'], origin['approvedWorker'],
                  pins['files']['upgrade'], pins['files']['candidate.flatpak'],
                  *(report[name][key] for name in ('A', 'B') for key in ('yaml', 'tokenHash'))):
        assert re.fullmatch('[0-9a-f]{64}', value)
    assert report['responses'] == [['background', 1], ['background', 0], ['background', 0]]
    assert report['requests'] == 3 and report['clicks'] == ['deny-B', 'enable-B', 'disable-B']
    assert report['lastOption'] == dict(enabled=True, checked=False, expected=False)
    assert all(report[k] is True for k in (
        'retired', 'errorVisible', 'errorAfterPoll', 'previousStillShown', 'unchangedAfterDenial',
        'originalWatcher', 'explicitRecheck', 'replacedByB', 'disabled'))


def launch():
    """Verify a signed-handover fixture and start the observer in a private desktop."""
    sys.path[:0] = [str(HERE), str(QA/'performance'), str(QA/'portal-dialog')]
    import gnome_trial as desktop
    from flatpak_fixture import SYS_DIRS
    from linux import namespace

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--area', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--handover-sha256', default=INPUT, help='Reviewed signed-direct-01 inputs digest (default bb98cf11)')
    parser.add_argument('--update', type=Path, help='Diagnostic only. Try an ordinary update after the second import.')
    args = parser.parse_args()
    base = args.area.resolve(strict=True)
    artifact = QA.parents[1]/'artifacts/rust'
    handover = base/'checks/signed-direct-01/inputs.json'
    assert digest(handover) == args.handover_sha256
    pin = read(handover)
    assert pin['installedProfileCopy'] is True and pin['signedOriginUpdate'] is True and pin['architecture'] == 'x86_64'
    build = pin['installedFlatpak']
    mounts = {
        'original.flatpak': (artifact/'legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-linux-x64.flatpak', pin['bundle']['sha256']),
        'original.commitmeta': (artifact/'shipping-flatpak-launch/signature/3.0.4.commitmeta', pin['signature']),
        'public-key.asc': (QA.parents[1]/'packaging/flatpak/repository-signing-key.asc', pin['key']),
        'worker': (base/'linux/immich-folder-watch-linux-x64/immich-folder-watch-worker', pin['workerSha256']),
        'upgrade': (base/'checks/host-helper-01/immich-folder-watch-flatpak-upgrade', pin['guardedFlatpakUpdater']),
        'candidate.flatpak': (base/'rust-flatpak-x86_64/immich-folder-watch.flatpak', build['bundleSha256']),
    }
    assert build['ref'] == desktop.REF and build['files']['bin/immich-folder-watch-worker'] == pin['workerSha256']
    update = None
    if args.update:
        update = read(args.update.with_name('build.json'))
        assert update['ref'] == build['ref'] and update['commit'] != build['commit']
        assert update['files']['bin/immich-folder-watch-worker'] == pin['workerSha256']
        mounts['update.flatpak'] = (args.update.resolve(strict=True), update['bundleSha256'])
    for path, sha in mounts.values():
        assert path.resolve(strict=True) == path and digest(path) == sha
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    cmd = namespace(output, QA.parents[0]/'RustCompatibilityOracle/installed/launch', None)
    cmd[cmd.index('--chdir'):] = ['--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_ADMIN', '--cap-add',
                                 'CAP_SETFCAP', '--cap-add', 'CAP_NET_ADMIN', '--dev-bind', '/dev/fuse',
                                 '/dev/fuse', '--tmpfs', '/sys', '--dir', '/var/tmp',
                                 *(v for d in SYS_DIRS for v in ('--dir', d))]
    (output/'etc/passwd').write_text('root:x:0:0:Synthetic user:/tmp/home:/bin/false\n')
    (output/'etc/group').write_text('root:x:0:\n')
    for role, (path, _) in mounts.items():
        cmd.extend(['--ro-bind', str(path), '/'+role])
    for name in ('org.freedesktop.Platform', 'org.freedesktop.Platform.GL.default'):
        location, item = desktop.local_runtime(name)
        expected = pin['glCommit'] if name.endswith('.default') else pin['platform']['commit']
        assert item['commit'] == expected
        cmd.extend(['--ro-bind', str(location), str(SYSTEM/item['ref']/expected)])
    sources = {}
    cmd.extend(['--ro-bind', str(QA), '/drivers', '--ro-bind', str(QA/'portal-dialog'), '/portal-fixture',
                '--ro-bind', str(QA/'instance/flatpak-apphost'), '/apphost-fixture'])
    for path in [Path(__file__), HERE/'gnome_trial.py', HERE/'login_profiles.py', HERE/'installed_portal.py',
                 *(HERE.parent/'shipping-handover'/n for n in ('signed_origin.py', 'guarded_flatpak.py', 'deployment_switch.py'))]:
        target = output/path.name
        target.write_bytes(path.read_bytes())
        sources[path.name] = digest(target)
        cmd.extend(['--ro-bind', str(target), '/drivers/'+str(path.relative_to(QA))])
    write(output/'inputs.json', dict(handover=digest(handover), original=pin['ostree'], candidate=build,
                                    update=update, files={k:v for k,(_,v) in mounts.items()}, sources=sources))
    cmd += ['--unsetenv', 'DISPLAY', '--unsetenv', 'DBUS_SESSION_BUS_ADDRESS', '--dir', '/run/user/0',
            '--setenv', 'FLATPAK_SYSTEM_DIR', str(SYSTEM), '--setenv', 'FLATPAK_USER_DIR', str(HOME/'.local/share/flatpak'),
            '--setenv', 'XDG_RUNTIME_DIR', '/run/user/0', '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME',
            '--setenv', 'XDG_SESSION_TYPE', 'wayland', '--setenv', 'GSETTINGS_BACKEND', 'keyfile',
            '--setenv', 'XDG_DATA_DIRS', '/tmp/home/.local/share/flatpak/exports/share:/usr/local/share:/usr/share',
            '--setenv', 'HTTPS_PROXY', 'http://127.0.0.1:9', '--setenv', 'NO_PROXY', '127.0.0.1,localhost',
            '--chdir', '/tmp', '--', 'dbus-run-session', '--', '/usr/bin/python3', '-IB',
            '/drivers/prototype/flatpak/retired_portal.py', '--inside']
    with (output/'session.log').open('x') as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=300)
    validate(read(output/'result.json'), read(output/'inputs.json'))


def worker(*args, draft=None, portable=False):
    """Use the installed worker for all imports. Only fixture creation uses the portable worker."""
    from gnome_trial import PROGRAM, REF
    prefix = ['/worker'] if portable else ['flatpak', 'run', '--user', '--command='+PROGRAM+'-worker', REF]
    result = subprocess.run([*prefix, *args], input=json.dumps(draft) if draft else None,
                            capture_output=True, text=True, timeout=35)
    if result.returncode:
        # Keep the private profile and API settings out of the evidence.
        if 'not the approved successor' in result.stderr:
            raise RuntimeError('The installed Flatpak worker is not the approved successor.')
        raise RuntimeError('Worker refused the private profile: '+str(result.returncode))
    return json.loads(result.stdout)


def exercise(report, pins, bus):
    """Import A, enable its login, return to .NET, import B and try to replace A."""
    import gnome_trial as desktop
    import login_profiles as login
    import signed_origin as origin
    from guarded_flatpak import ORIGIN_COMMAND
    from observe_apphost import signed_deployment
    from gi.repository import Gio, GLib
    from installed_portal import STORE, DENIED, RETRY, responses
    from session import checked_start, check_alive, wait_for

    app_id, ref = desktop.APP, desktop.REF
    root = HOME/'.var/app'/app_id
    donor, selection = root/'config/immich-folder-watch', root/'config/ifw-portal-login-v2/selection.json'
    media = root/'data/Synthetic camera'
    media.mkdir(mode=0o700, parents=True)
    seed = Path('/tmp/seed')
    draft = worker('--profile', seed, 'describe', portable=True)
    draft.update(serverUrl='http://127.0.0.1:9/api', apiKey='synthetic-portal-check', allowInsecureHttp=True,
                 sources=[dict(path=str(media), mode='uploadAll', extensions=['.png'])])
    worker('--profile', seed, 'save', draft=draft, portable=True)
    yaml = (seed/'active/config.yaml').read_bytes()

    def helper(*args):
        subprocess.run([*ORIGIN_COMMAND[:-1], *args], check=True, stdout=subprocess.DEVNULL, timeout=60)

    def permission(value):
        obj = '/org/freedesktop/impl/portal/PermissionStore'
        def call(method, sig, *args):
            return bus.call_sync(STORE, obj, STORE, method, GLib.Variant(sig, args), None,
                                 Gio.DBusCallFlags.NONE, 4000, None).unpack()
        call('SetPermission', '(sbssas)', 'background', True, 'background', app_id, [value])
        assert call('Lookup', '(ss)', 'background', 'background')[0][app_id] == [value]

    def deployed(build):
        assert desktop.command(['flatpak', '--user', 'info', '--show-commit', ref]) == build['commit']
        return dict(commit=build['commit'], images={name:build['files']['bin/'+name]
                    for name in (desktop.PROGRAM, desktop.PROGRAM+'-worker')})

    def stage(name):
        report['stage'] = name
        write(OUT/'progress.json', report)

    old, candidate = pins['original'], pins['candidate']
    stage('signed-original')
    origin.install_original(old)
    signed_deployment(ref, dict(ostree=old, architecture='x86_64'), report)
    assert origin.policy() == {'gpg-verify':'true', 'gpg-verify-summary':'true'}
    report['origin'] = dict(policy=origin.policy(), fingerprint=origin.fingerprint(), original=old,
                            candidate=candidate['commit'], approvedWorker=pins['files']['worker'])
    donor.mkdir(mode=0o700, parents=True)
    (donor/'sync-state.db').write_bytes((seed/'active/sync-state.db').read_bytes())
    desktop.command(['flatpak', 'build-import-bundle', '--no-update-summary', str(origin.REPO), '/candidate.flatpak'])
    origin.sign_commit(candidate['commit'])

    def switch(generation):
        stage('prepare-'+generation)
        (donor/'config.yaml').write_bytes(yaml+b'\n# synthetic donor '+generation.encode()+b'\n')
        before = digest(donor/'config.yaml')
        origin.select_ref(candidate['commit'])
        origin.publish()
        helper('--prepare-profile-update', '--from-origin')
        helper('--park-profile')
        assert (donor/'config.yaml/ready.json').is_file() and digest(donor/'ifw-retired-config-v1') == before
        build = deployed(candidate)
        stage('import-'+generation)
        proposal = worker('select-profile', '--offer-import')['importOffer']
        assert proposal['preparedFlatpak'] is True and proposal['source'] == str(donor)
        path = Path(proposal['destination'])
        assert path.is_relative_to(root/'data') and not path.exists()
        result = worker('--profile', path, 'import-legacy', donor, '--expect-offer', proposal['token'])
        selected = worker('select-profile')
        assert selected['path'] == str(path) and result['importedProfile']['destination'] == str(path)
        assert digest(path/'active/config.yaml') == before
        token = selected['selection']
        assert len(token) == 64 and int(token,16)
        report[generation] = dict(path=str(path), yaml=before, tokenHash=hashlib.sha256(token.encode()).hexdigest())
        return build, path, token

    build, a, first = switch('A')
    stage('login-A')
    report['services'] = login.portal_processes()
    permission('yes')
    with login.editor('login-A', a, build, token=first) as (app, _):
        login.set_current(app, True)
        entry = login.entry()
        assert read(selection) == [str(a), first]
    stage('return-original')
    helper('--restore-parked-profile', '--original-donor-keep-rust-copy')
    assert digest(donor/'config.yaml') == report['A']['yaml']
    origin.select_ref(old)
    origin.publish()
    desktop.command(['flatpak','--user','update','--noninteractive','--no-related','--no-deps','--commit='+old,ref])
    assert desktop.command(['flatpak','--user','info','--show-commit',ref]) == old
    build, b, second = switch('B')
    stage('retired-login')
    assert first != second and a != b and login.entry() == entry and read(selection) == [str(a), first]
    proof = worker('--profile', b, '--expect-profile', second, 'retired-login-profile')
    assert proof['current'] == dict(path=str(b),selection=second)
    assert proof['previous'] == dict(path=str(a),selection=first)
    report['retired'] = True
    report['entry'] = entry['sha256']
    registered = (selection.stat().st_ino, digest(selection))

    def unchanged():
        return (login.entry() == entry and read(selection) == [str(a), first]
                and (selection.stat().st_ino, digest(selection)) == registered
                and not selection.with_name('selection.next').exists()
                and digest(a/'active/config.yaml') == report['A']['yaml']
                and digest(b/'active/config.yaml') == report['B']['yaml'])

    if pins['update']:
        stage('ordinary-update')
        updated = pins['update']
        desktop.command(['flatpak', 'build-import-bundle', '--no-update-summary', str(origin.REPO), '/update.flatpak'])
        origin.sign_commit(updated['commit'])
        origin.publish()
        desktop.command(['flatpak','--user','update','--noninteractive','--no-related','--no-deps',ref])
        build = deployed(updated)
        report['updated'] = updated['commit']
        try:
            assert worker('select-profile')['selection'] == second
            worker('--profile', b, '--expect-profile', second, 'describe')
        except RuntimeError as error:
            report.update(approvedSuccessorRefused='not the approved successor' in str(error),
                          retainedAfterUpdate=unchanged())
            raise
    stage('login-B')
    with ExitStack() as stack:
        app, owner = stack.enter_context(login.editor('login-B', b, build, token=second))
        def previous():
            for label in ('Previous profile set to start at login', str(a)):
                assert login.control(label, ('label',), application=app).app.bus_name == app
        previous()
        assert not login.checked(app) and unchanged()
        service, = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                                 'GetNameOwner', GLib.Variant('(s)', ('org.freedesktop.portal.Desktop',)),
                                 None, Gio.DBusCallFlags.NONE, 4000, None).unpack()
        trace = Path('/tmp/portal.log')
        monitor = checked_start(stack, ['stdbuf','-oL','dbus-monitor','--session',
                                "type='method_call',interface='org.freedesktop.portal.Background',member='RequestBackground'",
                                "type='signal',interface='org.freedesktop.portal.Request',member='Response'"], trace)
        wait_for(lambda: check_alive(monitor, trace) or 'NameAcquired' in trace.read_text(), 5, 'Missing observer')
        report['clicks'] = []

        def capture():
            text = trace.read_text()
            report['requests'] = text.count('member=RequestBackground\n')
            report['responses'] = responses(text, service)

        def final_state():
            # Run before stopping the observer or closing the editor, including on timeout.
            capture()
            report['entryPresent'] = login.ENTRY.exists()
            report['pendingFile'] = selection.with_name('selection.next').exists()
            report['monitorAlive'] = monitor.poll() is None
            try:
                record = read(selection)
            except (OSError, ValueError):
                report['selected'] = 'unavailable'
            else:
                report['selected'] = ('A' if record == [str(a), first] else 'B' if record == [str(b), second]
                                      else 'off' if record is None else 'pending' if record == 'pending' else 'unknown')
        stack.callback(final_state)

        def click(label, checked):
            stage(label)
            node = option(login, app, checked, wait_for, report)
            assert login.Atspi.Action.do_action(node, 0)
            report['clicks'].append(label)

        def check_response(codes):
            def observed():
                assert monitor.poll() is None
                capture()
                return len(report['responses']) >= len(codes)
            wait_for(observed, 8, 'No background reply')
            assert report['responses'] == [['background', code] for code in codes]
        permission('no')
        click('deny-B', False)
        check_response([1])
        report.update(errorVisible=False, errorAfterPoll=False)
        try:
            assert login.control(DENIED, ('label',), application=app).app.bus_name == app
            report['errorVisible'] = True
            time.sleep(2.5)
            assert login.control(DENIED, ('label',), application=app).app.bus_name == app
            report['errorAfterPoll'] = True
        finally:
            previous()
            report.update(previousStillShown=True, unchangedAfterDenial=unchanged(),
                          originalWatcher=login.images(b,build,set(),second) == owner)
        assert report['unchangedAfterDenial'] and report['originalWatcher']
        login.click(RETRY, ('button',), app)
        option(login, app, False, wait_for, report)
        assert unchanged()
        previous()
        report['explicitRecheck'] = True
        permission('yes')
        click('enable-B', False)
        check_response([1,0])
        option(login, app, True, wait_for, report)
        assert login.entry()['arguments'][4:] == ['--portal-login']
        assert read(selection) == [str(b),second] and login.images(b,build,set(),second) == owner
        report['replacedByB'] = True
        click('disable-B', True)
        check_response([1,0,0])
        option(login, app, False, wait_for, report)
        assert read(selection) is None and not login.ENTRY.exists()
        report['disabled'] = True
    stage('complete')


def inside():
    """Require the isolated test account, loopback and private installation before doing any work."""
    assert (__debug__ and os.getuid()==0 and Path.home()==HOME and not HOME.exists()
            and [name for _,name in socket.if_nameindex()]==['lo'] and not Path('/var/lib/flatpak').exists()
            and os.environ['FLATPAK_SYSTEM_DIR']==str(SYSTEM) and Path(__file__)==Path('/drivers/prototype/flatpak/retired_portal.py'))
    sys.path[:0] = [str(HERE), '/apphost-fixture','/app','/portal-fixture','/driver','/drivers/prototype/shipping-handover']
    import gnome_trial as desktop
    from gi.repository import Gio
    from flatpak_fixture import start_launch_bus, LAUNCH_BUS
    HOME.mkdir()
    Path('/run/user/0').chmod(0o700)
    pins = read(OUT/'inputs.json')
    for name,sha in pins['files'].items():
        assert digest(Path('/')/name) == sha
    for runtime in SYSTEM.glob('runtime/*/x86_64/26.08'):
        one, = runtime.iterdir()
        (runtime/'active').symlink_to(one.name)
    desktop.command(['ostree', '--repo='+str(SYSTEM/'repo'), 'init', '--mode=bare-user-only'])
    report = dict(passed=False, stage='boot')
    try:
        with ExitStack() as stack:
            os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
            desktop.command(['gsettings', 'set', 'org.gnome.desktop.interface', 'toolkit-accessibility', 'true'])
            desktop.start_shell(stack)
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            start_launch_bus(stack,bus)
            os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
            desktop.command(['gdbus','call','--session','--dest','org.a11y.Bus','--object-path','/org/a11y/bus',
                             '--method','org.freedesktop.DBus.Properties.Set','org.a11y.Status','IsEnabled','<true>'])
            exercise(report,pins,bus)
        validate(dict(report, passed=True), pins)
        report['passed'] = True
    finally:
        write(OUT/'result.json',report)


if __name__ == '__main__':
    assert __debug__
    os.umask(0o077)
    inside() if sys.argv[1:] == ['--inside'] else launch()
