"""Private GNOME session cleanup, control roles and worker discovery."""
import errno
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

from unittest.mock import patch

from gnome_desktop import desktop_worker_pids, observe_menu_change, role_matches, temporary_desktop


class TrayLanguage(unittest.TestCase):
    owner = ':1.23'
    menu = '/StatusNotifierItem/Menu'
    interface = 'com.canonical.dbusmenu'

    def observe(self, *, sender=owner, parent=0, signal=2, after=2, before=1,
                labels=('GUI öffnen', 'Neustart', 'Beenden'), enabled=True, emit=True):
        queued = []
        subscribed = []
        selected = []

        def subscribe(*args):
            self.assertEqual(args[:-1], (self.owner, self.interface, 'LayoutUpdated', self.menu, None, 0))
            subscribed.append(args[-1])
            return 17

        def unsubscribe(number):
            self.assertEqual(number, 17)
            subscribed.pop()

        def select(name, value):
            self.assertEqual((name, value), ('Language', 'Deutsch'))
            selected.append(value)
            if emit:
                args = SimpleNamespace(get_type_string=lambda: '(ui)', unpack=lambda: (signal, parent))
                queued.append(lambda: subscribed[0](bus, sender, self.menu, self.interface, 'LayoutUpdated', args))

        def call(name, path, interface, method, params):
            self.assertEqual(name, self.owner)
            if method == 'Get':
                self.assertEqual((path, interface, params), ('/StatusNotifierItem', 'org.freedesktop.DBus.Properties',
                                 ('(ss)', ('org.kde.StatusNotifierItem', 'Menu'))))
                return (self.menu,)
            self.assertEqual((path, interface, method, params), (self.menu, self.interface, 'GetLayout',
                             ('(iias)', (0, 1, ['label', 'enabled', 'visible']))))
            entries = labels if selected else ('Open GUI', 'Restart', 'Quit')
            children = [(i, dict(label=label, visible=True, enabled=enabled or not selected), [])
                        for i, label in enumerate(entries, 1)]
            return after if selected else before, (0, {}, children)

        bus = SimpleNamespace(signal_subscribe=subscribe, signal_unsubscribe=unsubscribe)
        context = SimpleNamespace(pending=lambda: bool(queued), iteration=lambda block: queued.pop(0)())
        glib = SimpleNamespace(Variant=lambda *args: args, MainContext=SimpleNamespace(default=lambda: context))
        gio = SimpleNamespace(DBusSignalFlags=SimpleNamespace(NONE=0))
        try:
            return observe_menu_change(bus, call, self.owner, select, gio, glib)
        finally:
            self.assertFalse(subscribed)

    def test_change_matches_the_emitted_revision_including_wrap(self):
        for before, after in ((1, 2), (2**32 - 1, 0)):
            self.assertEqual(self.observe(before=before, signal=after, after=after),
                             dict(path=self.menu, englishRevision=before, signalRevision=after,
                                  parent=0, germanRevision=after))

    def test_rejects_an_unrelated_signal_or_inconsistent_layout(self):
        for change in (dict(sender=':1.9'), dict(parent=1), dict(signal=1, after=1), dict(after=3),
                       dict(labels=('Open GUI', 'Restart', 'Quit')), dict(enabled=False)):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                self.observe(**change)

    def test_changed_properties_alone_do_not_prove_delivery(self):
        with patch('gnome_desktop.time.monotonic', side_effect=[0, 6]), self.assertRaisesRegex(RuntimeError, 'signal'):
            self.observe(emit=False)


class PrivateDesktopCleanup(unittest.TestCase):
    def test_tracker_write_while_removing_cache_preserves_session_error(self):
        remove = os.rmdir
        writes = []

        def late_write(path, *args, **kwargs):
            if Path(path).name == 'files' and not writes:
                writes.append((cache / '.config.gvariant').write_bytes(b'late'))
            return remove(path, *args, **kwargs)

        with patch('os.rmdir', late_write), self.assertRaisesRegex(ValueError, 'session failed'):
            with temporary_desktop() as work:
                cache = work / 'xdg_cache_home/tracker3/files'
                cache.mkdir(parents=True)
                raise ValueError('session failed')
        self.assertEqual(writes, [4])
        self.assertFalse(work.exists())

    def test_persistent_or_unrelated_cleanup_errors_are_reported(self):
        for path, code, attempts in (('xdg_cache_home', errno.ENOTEMPTY, 6),
                                     ('xdg_cache_home', errno.EACCES, 1),
                                     ('synthetic-profile', errno.ENOTEMPTY, 1)):
            with self.subTest(path=path, code=code), patch('gnome_desktop.time.sleep'):
                with patch('gnome_desktop.tempfile.TemporaryDirectory') as factory:
                    directory = factory.return_value
                    directory.name = '/tmp/ifw-qa-example'
                    directory.cleanup.side_effect = OSError(code, 'test', directory.name + '/' + path)
                    with self.assertRaises(OSError):
                        with temporary_desktop():
                            pass
                    self.assertEqual(directory.cleanup.call_count, attempts)


class NativeControlRoles(unittest.TestCase):
    def test_button_across_atspi_versions(self):
        for role in ('push button', 'button'):
            self.assertTrue(role_matches(role, ('button',)))
            self.assertFalse(role_matches(role, ('toggle button', 'radio button')))
        for role in ('toggle button', 'radio button', 'check box', 'label', 'entry'):
            self.assertFalse(role_matches(role, ('button',)))
            self.assertTrue(role_matches(role, (role,)))


@unittest.skipUnless(sys.platform == 'linux', 'Linux procfs layout')
class DesktopWorkerDiscovery(unittest.TestCase):
    def setUp(self):
        tree = tempfile.TemporaryDirectory()
        self.addCleanup(tree.cleanup)
        self.proc = Path(tree.name)
        self.task = self.proc / '17/task'
        (self.task / '17').mkdir(parents=True)
        self.add_process(20, 17)
        self.add_process(21, 17, command='check')
        self.add_process(22, 17, executable='other')
        self.add_process(23, 170)
        self.add_process(24, 20)
        self.add_process(25, 17, command='watch-extra')
        (self.proc / '26').mkdir()  # Disappeared before reading status.

    def add_process(self, pid, parent, executable='immich-folder-watch-worker', command='watch'):
        path = self.proc / str(pid)
        path.mkdir()
        (path / 'status').write_bytes(b'Name:\t\xff\n' + f'PPid:\t{parent}\n'.encode())
        (path / 'exe').symlink_to(self.proc / executable)
        (path / 'cmdline').write_bytes(f'{executable}\0--profile\0/test\0{command}\0'.encode())

    def test_without_children_requires_exact_parent_executable_and_verb(self):
        self.assertEqual(list(desktop_worker_pids(17, (b'watch',), self.proc)), [20])
        self.assertEqual(list(desktop_worker_pids(17, (b'check',), self.proc)), [21])

    def test_available_children_of_all_threads_take_priority(self):
        (self.task / '17/children').write_text('21 22 25 ')
        (self.task / '18').mkdir()
        (self.task / '18/children').write_text('20 26 ')
        self.add_process(27, 17)
        self.assertEqual(list(desktop_worker_pids(17, (b'watch',), self.proc)), [20])


if __name__ == '__main__':
    unittest.main()
