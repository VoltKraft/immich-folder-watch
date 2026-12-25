"""Keep a failure active for five minutes and inspect its next native notification request."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gnome_missing_album as mirror
import notification_profiles as session
from gi.repository import GLib


def check(exe, area, output, previous, restart):
    assert Path(os.environ['HOME']).parent == Path(os.environ['XDG_RUNTIME_DIR']).parent == area
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    with ExitStack() as stack:
        session.start_desktop(stack, output)
        service = session.Service()
        stack.callback(service.close)
        owners = [service.bus.get_unique_name()]
        editors, peers, first, traces = [], [], [], []
        for i in range(2):
            profile, media = area/f'profile-{i}', area/f'media-{i}'
            media.mkdir()
            peers.append(mirror.prepare(stack, exe, profile, media, 'external'))
            traces.append(area/f'wayland-{i}.log')
            app = session.child(stack, [exe, '--profile', profile, '--background'], traces[i],
                                dict(os.environ, WAYLAND_DEBUG='client'))
            editors.append(app)
            session.wait(lambda: app.pid in service.items, 'first background folder warning')
            first.append(next(record for pid, *record in service.history if pid == app.pid))
        retained, dismissed = (record[1]['id'] for record in first)
        assert retained != dismissed
        for _, notice in first:
            assert notice['replaces'] == 0 and notice['expires'] == (-1 if previous else 0)
            assert notice['body'].startswith('Synchronization needs attention') and notice['actions'] == ['default', 'Open']
        if restart:
            service.close()
            service = session.Service()
            stack.callback(service.close)
            owners.append(service.bus.get_unique_name())
            assert owners[0] != owners[1]
        else:
            service.bus.emit_signal(None, session.PATH, session.SERVICE, 'NotificationClosed',
                                    GLib.Variant('(uu)', (dismissed, 2)))
            service.bus.flush_sync(None)
        before = len(service.history)
        def repeats():
            assert all(app.poll() is None for app in editors)
            return len(service.history) >= before + 2
        session.wait(repeats, 'both warnings at the next ordinary five-minute interval', seconds=330)
        assert len(service.history) == before + 2
        observed = []
        for i, app in enumerate(editors):
            (pid, at, next_notice), = [rec for rec in service.history[before:] if rec[0] == app.pid]
            delay = at - first[i][0]
            assert 299.8 <= delay < 330 and peers[i].album_reads >= 3, (delay, peers[i].album_reads)
            expected = 0 if previous or restart or i == 1 else retained
            assert next_notice['replaces'] == expected
            if expected:
                assert next_notice['id'] == expected
            elif not restart:
                assert next_notice['id'] != first[i][1]['id']
            assert next_notice['body'] == first[i][1]['body'] and next_notice['expires'] == (-1 if previous else 0)
            observed.append(dict(editor=pid, seconds=round(delay, 3), inventories=peers[i].album_reads,
                                 initial=first[i][1], repeated=next_notice))
        def visible():
            return [i for i, path in enumerate(traces)
                    if 'set_title("Immich Folder Watch")' in path.read_text(errors='replace')]
        assert not visible()
        service.click(observed[0]['repeated'])
        session.wait(lambda: visible() == [0], 'only the first editor opening its current warning')
        for app in editors:
            session.call(service.bus, service.items[app.pid]['client'], session.APP_PATH, session.APP,
                         'ActivateAction', GLib.Variant('(sava{sv})', ('quit', [], {})))
            assert app.wait(timeout=8) == 0
    return dict(desktopSha256=hashlib.sha256(exe.read_bytes()).hexdigest(), previous=previous,
                serviceOwners=owners, warnings=observed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--previous', action='store_true', help='check the 1d00741 request for a new ID at each interval')
    parser.add_argument('--restart-service', action='store_true', help='replace the service between intervals')
    parser.add_argument('--private-session', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    exe, output = args.desktop.resolve(strict=True), args.output.resolve()
    if args.private_session:
        result = check(exe, args.private_session, output, args.previous, args.restart_service)
        (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    else:
        extra = ['--restart-service'] if args.restart_service else []
        session.run_private(__file__, exe, output, args.previous, extra, timeout=395)


if __name__ == '__main__':
    main()
