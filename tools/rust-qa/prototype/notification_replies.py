"""Read the running editor after invalid, delayed and accepted freedesktop notification replies."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gnome_missing_album as mirror
import notification_profiles as session
from gi.repository import GLib

TITLE = 'Desktop notification could not be sent'
COMPLETED = 'Your requested scan has finished.'


class Replies(session.Service):
    def __init__(self):
        self.posts = []
        super().__init__()

    def receive(self, bus, sender, path, interface, method, arguments, reply):
        if method != 'Notify':
            return super().receive(bus, sender, path, interface, method, arguments, reply)
        _, _, _, _, body, actions, _, _ = arguments.unpack()
        pid, = session.call(bus, session.DAEMON, '/org/freedesktop/DBus', session.DAEMON,
                            'GetConnectionUnixProcessID', GLib.Variant('(s)', (sender,)))
        self.posts.append((pid, body, actions, reply))


def check(exe, area, output, previous):
    import gi
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi

    assert Path(os.environ['HOME']).parent == Path(os.environ['XDG_RUNTIME_DIR']).parent == area
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    profile, media = area/'profile', area/'media'
    media.mkdir()
    with ExitStack() as stack:
        session.start_desktop(stack, output)
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
        service = Replies()
        stack.callback(service.close)
        peer = mirror.prepare(stack, exe, profile, media, 'external')
        peer.albums[mirror.fixture.REMOTE_ALBUM] = mirror.fixture.TITLE
        original = (profile/'active/config.yaml').read_bytes()
        app = session.child(stack, [exe, '--profile', profile], output/'desktop.log')

        def nodes():
            assert app.poll() is None, 'The running editor exited'
            try:
                queue, result = [Atspi.get_desktop(0)], {}
                while queue:
                    item = queue.pop()
                    if item is None:
                        continue
                    item.clear_cache()
                    if item.get_role() == Atspi.Role.APPLICATION and item.get_process_id() != app.pid:
                        continue
                    result[item.get_name()] = item
                    queue.extend(item.get_child_at_index(i) for i in range(item.get_child_count()))
                return result
            except GLib.Error:
                return {}

        def click(label):
            node = session.wait(lambda: nodes().get(label), label)
            assert Atspi.Action.do_action(node, 0), label

        def state(label, failed):
            def matches():
                shown = nodes()
                return label in shown and (TITLE in shown) == failed
            session.wait(matches, f'{label} with delivery failure {failed}')

        def next_post():
            size = len(service.posts)
            click('Scan once')
            session.wait(lambda: len(service.posts) > size, 'a new completion notification')
            pid, body, actions, reply = service.posts[-1]
            assert len(service.posts) == size + 1 and pid == app.pid and body == COMPLETED and not actions
            return reply

        def answer(reply, number):
            reply.return_value(GLib.Variant('(u)', (number,)))
            service.bus.flush_sync(None)

        def settle(seconds):
            until = time.monotonic() + seconds
            session.wait(lambda: time.monotonic() >= until, 'editor update')

        session.wait(lambda: peer.album_reads and 'Inactive' in nodes(), 'a healthy automatic inventory')
        click('Stop watching')
        state('Watching stopped', False)
        answer(next_post(), 0)
        if previous:
            settle(.8)
        state('Scan once', not previous)
        answer(next_post(), 23)
        state('Scan once', False)
        evidence = {'zeroIdReported': not previous, 'acceptedId': 23}
        prior_requests = 0
        if not previous:
            late = next_post()
            start = time.monotonic()
            click('Settings')
            state('Language', False)
            state('Language', True)
            evidence['secondsUntilTimeoutObserved'] = round(time.monotonic() - start, 2)
            click('Folders')
            state('Add folder', True)
            click('Overview')
            state('Scan once', True)
            answer(next_post(), 0)
            settle(.35)
            answer(late, 24)
            settle(.6)
            state('Scan once', True)
            answer(next_post(), 25)
            state('Scan once', False)
            evidence.update(lateIdIgnored=24, finalAcceptedId=25)
            names, = session.call(service.bus, session.DAEMON, '/org/freedesktop/DBus', session.DAEMON,
                                  'ListActivatableNames', None)
            if session.SERVICE not in names:
                prior_requests = len(service.posts)
                service.close()
                click('Scan once')
                state('Scan once', True)
                service = Replies()
                stack.callback(service.close)
                answer(next_post(), 26)
                state('Scan once', False)
                evidence.update(absentServiceReported=True, finalAcceptedId=26)
        assert not list(media.iterdir()) and (profile/'active/config.yaml').read_bytes() == original
        click('Quit')
        assert app.wait(timeout=10) == 0
        return dict(previous=previous, editor=app.pid, desktopSha256=hashlib.sha256(exe.read_bytes()).hexdigest(),
                    completionRequestsReceived=prior_requests + len(service.posts), **evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--previous', action='store_true', help='observe the zero ID on the 49c8737 editor')
    parser.add_argument('--private-session', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    exe, output = args.desktop.resolve(strict=True), args.output.resolve()
    if args.private_session:
        result = check(exe, args.private_session, output, args.previous)
        (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    else:
        session.run_private(__file__, exe, output, args.previous)


if __name__ == '__main__':
    main()
