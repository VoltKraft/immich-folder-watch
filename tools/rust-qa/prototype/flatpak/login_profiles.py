"""Compare the GNOME portal's entry with Settings and the worker which opens the profile."""
from contextlib import contextmanager, ExitStack, closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess

import gi
gi.require_version('Atspi', '2.0')
from gi.repository import Atspi, GioUnix, GLib

from gnome_trial import APP, OUT, PROGRAM, REF, bus_names, command, control, install, sha
from session import checked_start, wait_for

LABEL = 'Start in background at login'
CONFIRM = 'Use this profile at login'
ENTRY = Path(os.environ.get('XDG_CONFIG_HOME', Path.home()/'.config'))/'autostart'/(APP+'.desktop')
BODY = b'\xff\xd8new original from the registered Flatpak login\xff\xd9'
TABS = ('button', 'radio button', 'toggle button', 'check box')


def entry():
    obj = GioUnix.DesktopAppInfo.new_from_filename(str(ENTRY))
    assert obj and obj.get_id() == APP+'.desktop'
    ok, args = GLib.shell_parse_argv(obj.get_commandline())
    assert ok
    return dict(arguments=args, sha256=sha(ENTRY), inode=ENTRY.stat().st_ino, contents=ENTRY.read_text())


def send(name, action):
    command(['gdbus', 'call', '--session', '--dest', name, '--object-path', '/io/github/voltkraft/ImmichFolderWatch/Prototype',
             '--method', 'org.freedesktop.Application.ActivateAction', action, '[]', '{}'])


def apps():
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)
    root = Atspi.get_desktop(0)
    return {node.app.bus_name for node in (root.get_child_at_index(i) for i in range(root.get_child_count()))
            if node and node.get_name() == PROGRAM}


def click(name, roles, application):
    assert Atspi.Action.do_action(control(name, roles, application=application), 0), name


def checked(application):
    node = control(LABEL, ('check box',), application=application)
    return node.get_state_set().contains(Atspi.StateType.CHECKED)


def set_current(application, enabled, *, legacy=None, confirm=False):
    if not confirm:
        assert checked(application) != enabled
    click(CONFIRM if confirm else LABEL, ('button',) if confirm else ('check box',), application)
    def ready():
        if checked(application) != enabled:
            return False
        if not enabled:
            return not ENTRY.exists()
        if not ENTRY.is_file():
            return False
        args = entry()['arguments']
        if legacy:
            # Stock GNOME's old command serializes the path without quoting its space.
            return args[4:] == ['--background', '--profile', *str(legacy).split(' ')]
        return args[4:] == ['--portal-login']
    wait_for(ready, 15, 'The requested setting and the actual GNOME login entry did not agree')


def images(profile, build, previous, token):
    def ready():
        names = set(bus_names())-previous
        if len(names) != 1:
            return None
        for worker in Path('/proc').glob('[0-9]*'):
            try:
                if worker.joinpath('exe').readlink() != Path('/app/bin/'+PROGRAM+'-worker'):
                    continue
                args = [os.fsdecode(arg) for arg in (worker/'cmdline').read_bytes().strip(b'\0').split(b'\0')]
                if 'watch' not in args or '--profile' not in args or args[args.index('--profile')+1] != str(profile):
                    continue
                ppid = int(next(line.split()[1] for line in (worker/'status').read_text().splitlines() if line.startswith('PPid:')))
                main = Path('/proc')/str(ppid)
                if main.joinpath('exe').readlink() == Path('/app/bin/'+PROGRAM):
                    return names.pop(), main, worker, args
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
        return None
    name, main, worker, args = wait_for(ready, 22, 'The installed editor did not open the selected watcher')
    assert (main/'root'/str(profile/'active/sync-state.db').lstrip('/')).samefile(profile/'active/sync-state.db')
    for proc, exe in ((main, PROGRAM), (worker, PROGRAM+'-worker')):
        assert sha(proc/'exe') == build['images'][exe]
    assert 'app-commit='+build['commit'] in (main/'root/.flatpak-info').read_text()
    if token:
        assert args[args.index('--expect-profile')+1] == token
    else:
        assert '--expect-profile' not in args
    return dict(name=name, editor=int(main.name), worker=int(worker.name), arguments=args,
                databaseInode=(profile/'active/sync-state.db').stat().st_ino)


def wait_quit(process):
    wait_for(lambda: process['name'] not in bus_names() and not Path(f"/proc/{process['worker']}").exists(),
             10, 'The previous watcher stayed active')


@contextmanager
def editor(label, profile, build, *, token=None, root=OUT):
    prior, accessible = set(bus_names()), apps()
    with ExitStack() as stack:
        cmd = ['flatpak', 'run', '--user', REF]
        if token is None:
            cmd += ['--profile', str(profile)]
        app = checked_start(stack, cmd, root/(label+'.log'))
        process = images(profile, build, prior, token)
        try:
            application, = wait_for(lambda: apps()-accessible, 15, 'The installed editor was not accessible')
            click('Settings', TABS, application)
            yield application, process
        finally:
            send(process['name'], 'quit')
            assert app.wait(timeout=12) == 0
            wait_quit(process)


def rows(profile):
    db = profile/'active/sync-state.db'
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True)) as sql:
        return sql.execute('SELECT rowid,relative_path,asset_id,file_size FROM sync_entries ORDER BY rowid').fetchall()


@contextmanager
def login(profile, build, token=None):
    before = set(bus_names())
    assert not before, 'The retained profile already has an editor'
    info = GioUnix.DesktopAppInfo.new_from_filename(str(ENTRY))
    assert info.launch([], None)
    process = images(profile, build, before, token)
    try:
        yield process
    finally:
        send(process['name'], 'quit')
        wait_quit(process)


def transfer_at_login(profile, build, path, body, *, token=None):
    prior = rows(profile)
    assert not path.exists()
    with login(profile, build, token) as first:
        assert rows(profile) == prior
        with path.open('xb') as photo:
            photo.write(body)
        def committed():
            current = rows(profile)
            if len(current) == len(prior)+1:
                return current
            return None
        current = wait_for(committed, 45, 'The hidden worker did not record its next transfer')
        assert current[:-1] == prior and current[-1][1] == path.name and current[-1][3] == len(body)
    with login(profile, build, token) as second:
        assert first['databaseInode'] == second['databaseInode']
        assert first['editor'] != second['editor'] and first['worker'] != second['worker']
        # Foreground activation must reach the same hidden editor and its completed scan.
        cmd = ['flatpak', 'run', '--user', REF]
        if token is None:
            cmd += ['--profile', str(profile)]
        command(cmd)
        summary = control(r'0 uploaded\s+·\s+0 downloaded\s+·\s+[1-9]\d* unchanged\s+·\s+0 pending\s+·\s+0 failed',
                        ('label',), pattern=True)
        second['reopenedSummary'] = summary.get_name()
        assert images(profile, build, set(), token) == {k:v for k, v in second.items() if k != 'reopenedSummary'}
        assert rows(profile) == current and path.read_bytes() == body
    return dict(first=first, restart=second, previousRows=prior, rows=current, assetId=current[-1][2], originalSha256=sha(path))


def worker(profile, verb, draft=None):
    cmd = ['flatpak', 'run', '--user', '--command='+PROGRAM+'-worker', REF, '--profile', str(profile), verb]
    proc = subprocess.run(cmd, text=True, capture_output=True, timeout=25, input=json.dumps(draft) if draft else None)
    if proc.returncode:
        raise ValueError(f'The private worker refused {verb}: {proc.stderr[-500:]}')
    return json.loads(proc.stdout)


def portal_processes():
    iface = command(['gdbus', 'introspect', '--session', '--dest', 'org.freedesktop.portal.Desktop', '--object-path',
                   '/org/freedesktop/portal/desktop'])
    assert 'org.freedesktop.portal.Background' in iface
    records = {}
    for name in ('org.freedesktop.portal.Desktop', 'org.freedesktop.impl.portal.desktop.gnome'):
        output = command(['gdbus', 'call', '--session', '--dest', 'org.freedesktop.DBus', '--object-path',
                        '/org/freedesktop/DBus', '--method', 'org.freedesktop.DBus.GetConnectionUnixProcessID', name])
        pid = int(output.split()[1].strip(',)'))
        records[name] = dict(pid=pid, image=os.readlink(f'/proc/{pid}/exe'))
    return records


def trial(report, ip):
    from immich_server import Peer, PERMISSIONS, create_api_keys, png
    from gnome_named_mirror import observe_transfers
    data = Path.home()/'.var/app'/APP/'data'
    a, b = (data/(label+' profile') for label in ('First', 'Second'))
    old = report['first']
    api = Peer(ip)
    _, (key,) = create_api_keys(api, PERMISSIONS)
    auth = {'x-api-key': key}
    report['immichVersion'] = api.call('GET', '/server/version', headers=auth)
    report['portalProcesses'] = portal_processes()
    with observe_transfers(api) as (url, transfers, _):
        for profile in (a, b):
            draft = worker(profile, 'describe')
            media = data/(profile.name+' photos')
            media.mkdir()
            draft.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1,
                         sources=[dict(path=str(media), mode='uploadAll', extensions=['.png'])])
            worker(profile, 'save', draft)
        assert not ENTRY.exists()
        for profile, label in ((a, 'first-settings'), (b, 'second-settings')):
            with editor(label, profile, old) as (application, process):
                set_current(application, True, legacy=profile)
                report[label] = dict(process=process, entry=entry())
        if report['mode'] == 'login-control':
            with editor('previous-settings', a, old) as (application, _):
                assert checked(application) and entry()['arguments'][6:] == str(b).split(' ')
                report['staleBeforeDisable'] = dict(displayedEnabled=True, entry=entry())
                set_current(application, False)
                report['afterDisable'] = dict(displayedEnabled=checked(application), entryPresent=ENTRY.exists())
            return

        next_build = report['second'] = install(1, old['commit'])
        old_entry = entry()
        with editor('upgraded-first', a, next_build) as (original_app, first):
            control(CONFIRM, ('button',), application=original_app)
            assert entry() == old_entry
            set_current(original_app, True, confirm=True)
            selected_a = entry()
            with editor('upgraded-second', b, next_build) as (other_app, second):
                set_current(other_app, True)
                selected_b = entry()
                assert selected_a['arguments'] == selected_b['arguments']
                # This old window still displays the result it got for A before B was selected.
                assert checked(original_app)
                click(LABEL, ('check box',), original_app)
                wait_for(lambda: not checked(original_app), 10, 'The stale window did not refresh its selection')
                assert entry() == selected_b and checked(other_app)
                report['staleDisable'] = dict(firstSession=first, secondSession=second, previous=selected_a,
                                             current=selected_b, after=entry())
        with editor('first-restart', a, next_build) as (application, _):
            assert not checked(application) and entry() == selected_b
        path = data/(b.name+' photos')/'selected at login.png'
        other = data/(a.name+' photos')/'other profile.png'
        other.write_bytes(png())
        result = report['background'] = transfer_at_login(b, next_build, path, png())
        assert not rows(a)
        assert api.call('GET', '/assets/'+result['assetId']+'/original', headers=auth, raw=True) == path.read_bytes()
        page = api.call('POST', '/search/metadata', {'page': 1, 'size': 100}, auth)['assets']
        assert [item['id'] for item in page['items']] == [result['assetId']]
        assert len(transfers) == 1 and transfers[0]['name'] == path.name and transfers[0]['sha256'] == sha(path)
        report['transfers'] = transfers
        with editor('owner-disable', b, next_build) as (application, _):
            set_current(application, False)
        assert not ENTRY.exists() and not rows(a)
