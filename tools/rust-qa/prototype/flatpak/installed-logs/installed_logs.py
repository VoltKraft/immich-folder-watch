"""Check an installed Flatpak's journal, saved session and file target on private GNOME."""
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import re
import subprocess
import threading
import time

IDENTIFIER = 'immich-folder-watch-prototype'
STREAM = Path('/run/systemd/journal/stdout')
MANAGER = 'org.freedesktop.FileManager1'
OPEN = 'Open logs'
PORTAL_TRACE = (
    "type='method_return',sender='org.freedesktop.portal.Desktop'",
    "type='signal',interface='org.freedesktop.DBus',member='NameOwnerChanged'",
    "type='error',sender='org.freedesktop.portal.Desktop'",
    "type='signal',interface='org.freedesktop.portal.Request',member='Response'",
)


def check_open(trace, inode, uri):
    """Match the directory FD at the OpenURI portal to the URI passed to Nautilus."""
    # A reply or signal can contain a URI that is missing from the actual call.
    messages = re.split(r'(?m)^(?=(?:method call|method return|error|signal) )', trace)
    calls = [message for message in messages if message.startswith('method call ')]
    assert len(calls) == 2, 'Expected one OpenFile request and one application Open'
    request, launch = calls
    header, *body = request.splitlines()
    assert 'destination=org.freedesktop.portal.Desktop ' in header
    assert header.endswith('interface=org.freedesktop.portal.OpenURI; member=OpenFile')
    fields = [line.strip() for line in body]
    assert f'inode: {inode}' in fields and 'type: directory' in fields
    header, *body = launch.splitlines()
    assert 'destination=org.gnome.Nautilus ' in header
    assert header.endswith('interface=org.freedesktop.Application; member=Open')
    assert [line.strip() for line in body].count(f'string "{uri}"') == 1


def portal_confirmation(trace):
    """Match the OpenFile call, returned request handle and final portal decision."""
    messages = re.split(r'(?m)^(?=(?:method call|method return|error|signal) )', trace)
    calls = [msg for msg in messages if msg.startswith('method call ') and
             'interface=org.freedesktop.portal.OpenURI; member=OpenFile' in msg.splitlines()[0]]
    if len(calls) != 1:
        return None
    header = calls[0].splitlines()[0]
    sender, serial = re.search(r' sender=(\S+) -> destination=org.freedesktop.portal.Desktop serial=(\d+) ', header).groups()
    replies = [msg for msg in messages if msg.startswith('method return ') and
               f' destination={sender} ' in msg.splitlines()[0] and
               re.search(rf' reply_serial={serial}\b', msg.splitlines()[0])]
    if len(replies) != 1:
        return None
    owner = re.search(r' sender=(\S+) ', replies[0]).group(1)
    handle = re.search(r'\n\s*object path "([^"]+)"', replies[0])
    if not handle:
        return None
    request = handle.group(1)
    responses = [msg for msg in messages if msg.startswith('signal ') and
                 f' sender={owner} ' in msg.splitlines()[0] and
                 msg.splitlines()[0].endswith(f' path={request}; interface=org.freedesktop.portal.Request; member=Response')]
    if len(responses) != 1:
        return None
    code = re.search(r'\n\s*uint32 (\d+)\b', responses[0])
    if code:
        assert int(code.group(1)) == 0, 'Portal declined the OpenFile request'
        return request
    return None


def validate(report, message):
    """Keep the saved activity and the native journal result independent."""
    data = report['journal']
    first, second = data['process'], data['reopened']
    target = report['fileManager']
    sessions = (first, second, target['process'])
    assert all(len({session[key] for session in sessions}) == 3 for key in ('editor', 'worker'))
    assert len({session['databaseInode'] for session in sessions}) == 1
    assert data['control'] and data['socket'] and not data['journalDirectoryVisible']
    assert not data['fallback'] and data['activity'].endswith('[Information] Worker: ' + message)
    assert data['entries'] == [dict(MESSAGE='Worker[9] ' + message, PRIORITY='6', _PID=str(first['worker']),
                                    _MACHINE_ID=data['machineId'], SYSLOG_IDENTIFIER=IDENTIFIER)]
    assert not target['before'] and target['after'] == [target['expected']]
    assert Path(target['executable']).name == 'nautilus'
    assert report['uploads'] == 1


def journal(stack):
    """Start a volatile journal in the test namespace before launching any Flatpak process."""
    from gnome_log_target import journal_rows
    from gnome_trial import OUT
    from session import checked_start, check_alive, wait_for

    machine = Path('/etc/machine-id').read_text().strip()
    assert machine == (OUT/'etc/machine-id').read_text().strip()
    for path in ('/run/systemd/journal', '/run/log/journal', '/var/log/journal'):
        assert not Path(path).exists()
    for path in (STREAM.parent, Path('/run/log/journal'), Path('/etc/systemd'), Path('/var/log')):
        path.mkdir(parents=True, exist_ok=True)
    Path('/etc/systemd/journald.conf').write_text(
        '[Journal]\nStorage=volatile\nReadKMsg=no\nForwardToSyslog=no\nForwardToKMsg=no\n'
        'ForwardToConsole=no\nForwardToWall=no\nRateLimitIntervalSec=0\nMaxLevelStore=debug\n')
    directory = Path('/run/log/journal')/machine
    log = OUT/'journald.log'
    daemon = checked_start(stack, ['/usr/lib/systemd/systemd-journald'], log)
    wait_for(lambda: check_alive(daemon, log) or STREAM.is_socket(), 8, 'No private journal socket')
    subprocess.run(['systemd-cat', '-t', 'ifw-journal-control', 'echo', 'private journal ready'],
                   check=True, timeout=5)
    record, = wait_for(lambda: journal_rows(directory, 'ifw-journal-control'), 5, 'No independent journal control')
    assert record['MESSAGE'] == 'private journal ready' and record['_MACHINE_ID'] == machine
    return directory, daemon


def summary(app, uploaded):
    from gnome_trial import control
    from login_profiles import TABS, click

    click('Overview', TABS, app)
    text = rf'{uploaded} uploaded\s+·\s+0 downloaded\s+·\s+{1-uploaded} unchanged\s+·\s+0 pending\s+·\s+0 failed'
    return control(text, ('label',), pattern=True, application=app).get_name()


def activity(app, expected):
    from gnome_logs import viewer_contents
    from gnome_trial import control
    from login_profiles import TABS, click
    from session import wait_for

    click('Connection', TABS, app)
    click(OPEN, ('button',), app)
    frame = control('Session log', ('frame',), application=app)
    wait_for(lambda: (viewer_contents(frame) or []).count(expected) == 1, 10, 'Missing original upload in Session log')
    click('Close log', ('button',), app)


def locations(bus):
    from gi.repository import Gio, GLib

    values, = bus.call_sync(MANAGER, '/org/freedesktop/FileManager1', 'org.freedesktop.DBus.Properties',
                            'Get', GLib.Variant('(ss)', (MANAGER, 'OpenLocations')), None,
                            Gio.DBusCallFlags.NONE, 5000, None).unpack()
    return [value.rstrip('/') for value in values]


def observe_delay(entry, bus, seconds):
    """Measure the requested wait inside the private desktop before opening the directory."""
    if seconds is None:
        return
    assert type(seconds) is int and seconds in (0, 2)
    start = time.monotonic_ns()
    if seconds:
        time.sleep(seconds)
    entry['delayNs'] = time.monotonic_ns() - start
    assert entry['delayNs'] >= seconds * 1_000_000_000
    if seconds:
        entry['afterDelay'] = locations(bus)
        assert not entry['afterDelay'], 'A directory opened before the delayed click'
    entry['settled'] = bool(seconds)


def file_manager(report, bus, build, profile):
    from gi.repository import Gio, GLib
    from gnome_trial import OUT, sha
    from login_profiles import TABS, click, editor, images, worker
    from session import checked_start, check_alive, wait_for
    from worker_flow import KEY

    relative = 'diagnostics from the saved profile'
    draft = worker(profile, 'describe')
    draft['logging'].update(target='file', logDirectory=relative)
    saved = worker(profile, 'save', draft)
    assert saved['logging'] == draft['logging']
    directory = profile/'active'/relative
    uri = directory.as_uri()
    files = [p for p in directory.glob('immich-folder-watch-rust-*.log') if 'Settings saved.' in p.read_text()]
    daily, = files
    assert KEY not in daily.read_text()
    with ExitStack() as stack, editor('file-log', profile, build) as (app, process):
        entry = report['fileManager'] = dict(process=process, summary=summary(app, 0), relative=relative,
                                             expected=uri, file=daily.name, before=locations(bus),
                                             directoryInode=directory.stat().st_ino)
        assert not entry['before']
        log = OUT/'open-uri.log'
        delay = report.get('logsDelaySeconds')
        extra = PORTAL_TRACE if delay is not None else ()
        monitor = checked_start(stack, ['stdbuf', '-oL', 'dbus-monitor', '--session',
                                       "type='method_call',interface='org.freedesktop.portal.OpenURI'",
                                       *extra,
                                       "type='method_call',interface='org.freedesktop.Application',member='Open'"], log)
        wait_for(lambda: check_alive(monitor, log) or 'NameAcquired' in log.read_text(), 5,
                 'Private session bus monitor did not start')
        observe_delay(entry, bus, delay)
        click('Connection', TABS, app)
        click(OPEN, ('button',), app)

        def opened():
            entry['after'] = locations(bus)
            return entry['after'] == [uri]

        wait_for(opened, 25, 'Nautilus did not open the saved log directory')
        wait_for(lambda: check_alive(monitor, log) or uri in log.read_text(), 5,
                 'Missing portal handover to Nautilus')
        check_open(log.read_text(), entry['directoryInode'], uri)
        if delay is not None:
            entry['confirmedRequest'] = wait_for(lambda: portal_confirmation(log.read_text()), 5,
                                                  'Missing matching OpenFile response')
        assert directory.stat().st_ino == entry['directoryInode']
        pid, = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                             'GetConnectionUnixProcessID', GLib.Variant('(s)', (MANAGER,)), None,
                             Gio.DBusCallFlags.NONE, 3000, None).unpack()
        entry.update(pid=pid, executable=os.readlink(f'/proc/{pid}/exe'))
        assert images(profile, build, set(), None) == process
    entry['logSha256'] = sha(daily)


def trial(report, shell, bus):
    from first_profile_start import state
    from gnome_log_target import journal_rows
    from gnome_trial import APP, sha
    from login_profiles import editor, images, worker
    from worker_flow import KEY, PHOTO, Peer

    report['uid'] = os.getuid()
    build = report['first']
    data = Path.home()/'.var/app'/APP/'data'
    profile = data/'Log profile'
    media = data/'Synthetic camera'
    photo = media/'sample.jpg'
    database = profile/'active/sync-state.db'
    with ExitStack() as stack:
        directory, daemon = journal(stack)
        journal_info = report['journal'] = dict(machineId=directory.name, daemon=daemon.pid, control=True)
        peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), Peer))
        peer.uploads = []
        server = threading.Thread(target=peer.serve_forever)
        server.start()
        stack.callback(server.join)
        stack.callback(peer.shutdown)
        draft = worker(profile, 'describe')
        media.mkdir()
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                     batchIntervalSeconds=1, sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
        draft['logging']['target'] = 'journald'
        saved = worker(profile, 'save', draft)
        assert saved['logging']['target'] == 'journald' and state(database) == ([], [])
        photo.write_bytes(PHOTO)
        message = f'Upload succeeded for {photo} (Album: , AssetId: synthetic-photo-id).'

        def transfers():
            return [r for r in journal_rows(directory, IDENTIFIER) if message in r['MESSAGE']]

        with editor('journal', profile, build) as (app, first):
            journal_info.update(process=first, summary=summary(app, 1))
            rows, clocks = state(database)
            row, = rows
            assert row[1:] == (photo.name, 'synthetic-photo-id', len(PHOTO)) and len(clocks) == 1
            assert peer.uploads == [PHOTO]
            root = Path(f"/proc/{first['worker']}/root")
            journal_info.update(socket=(root/STREAM.relative_to('/')).is_socket(),
                                journalDirectoryVisible=(root/directory.relative_to('/')).exists())
            lines = worker(profile, 'describe')['activity']
            line, = [s for s in lines if message in s]
            journal_info.update(activity=line, fallback=line.endswith('System log unavailable. Saved in this profile.'))
            assert KEY not in line
            activity(app, line)
            assert images(profile, build, set(), None) == first
        with editor('reopened', profile, build) as (app, second):
            journal_info.update(reopened=second, reopenedSummary=summary(app, 0))
            activity(app, line)
            assert images(profile, build, set(), None) == second
        records = transfers()
        journal_info.update(count=len(records), entries=[
            {key: record[key] for key in ('MESSAGE', 'PRIORITY', '_PID', '_MACHINE_ID', 'SYSLOG_IDENTIFIER')}
            for record in records])
        assert state(database) == (rows, clocks) and peer.uploads == [PHOTO]
        file_manager(report, bus, build, profile)
        assert shell.poll() is None and daemon.poll() is None and transfers() == records
        assert photo.read_bytes() == PHOTO and state(database) == (rows, clocks) and peer.uploads == [PHOTO]
        report.update(mapping=row, accountClock=clocks, uploads=len(peer.uploads), photoSha256=sha(photo))
        validate(report, message)
