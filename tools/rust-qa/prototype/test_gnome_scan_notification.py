"""Synthetic GNOME bus traces only. No desktop, worker or network required."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from gnome_scan_notification import (
    BODY, COMPLETED, ScanLabels, check_posts, notice, paused_report, posted, still_writing,
)


EN = 'scan ended with pending or failed files'
DE = 'Der Scan endete mit ausstehenden oder fehlgeschlagenen Dateiübertragungen.'


def overview(*labels):
    def label(value):
        return SimpleNamespace(get_role_name=lambda: 'label', get_name=lambda: value)
    return SimpleNamespace(nodes=lambda: map(label, labels), access_error=RuntimeError)


class PausedDiagnostic(unittest.TestCase):
    def test_selected_language_requires_its_own_heading_reason_and_pending_summary(self):
        for language, heading, reason, scan in [
                (ScanLabels(), 'Sync error', EN, 'Last scan'),
                (ScanLabels(True), 'Synchronisationsfehler', DE, 'Letzter Durchlauf'),
                (ScanLabels(), 'Sync error', EN, 'Last scan')]:
            counts = language.worker(pending=1)
            ui = overview(EN, heading, reason, scan, counts, 'Activity log', EN)
            self.assertEqual(paused_report(ui, language), dict(heading=heading, reason=reason, report=counts))

    def test_only_the_two_exact_old_revisions_keep_the_english_diagnostic(self):
        for revision, reason, count in [
                ('fea47882d9e42d8743e26b331e1b099eb1ec18bf', EN, '1 pending'),
                ('f6f4ace62809893b0fc46ecdb1e3546f495e6058', EN, '1 ausstehend'),
                ('f6f4ace62809893b0fc46ecdb1e3546f495e6059', DE, '1 ausstehend'),
                ('fea47882', DE, '1 ausstehend'), (None, DE, '1 ausstehend')]:
            with self.subTest(revision=revision):
                language = ScanLabels(True, revision)
                def read(text):
                    return paused_report(overview('Synchronisationsfehler', text, 'Letzter Durchlauf',
                                                  language.worker(pending=1)), language)
                self.assertIn(count, read(reason)['report'])
                self.assertIsNone(read(DE if reason == EN else EN))

    def test_never_accepts_the_footer_activity_log_or_partial_tree(self):
        language = ScanLabels(True)
        heading, scan, counts = 'Synchronisationsfehler', 'Letzter Durchlauf', language.worker(pending=1)
        for labels in [(DE,), (heading,), ('Sync error', DE, scan, counts),
                       (heading, EN, DE, scan, counts), ('Aktivitätsprotokoll', heading, DE, scan, counts),
                       (heading, DE, 'Activity log', scan, counts), (heading, DE, scan, language.worker()),
                       (scan, counts, heading, DE), (DE, heading, EN, scan, counts, 'Aktivitätsprotokoll', DE)]:
            with self.subTest(labels=labels):
                self.assertIsNone(paused_report(overview(*labels), language))
        ui = overview()
        def stale():
            raise RuntimeError('retired AT-SPI object')
        ui.nodes = stale
        self.assertIsNone(paused_report(ui, language))


def notify(body, sender=':1.42'):
    actions = '      string "default"\n      string "Open"\n' if body == BODY else ''
    return (f'method call time=1.500 sender={sender} -> destination=org.freedesktop.Notifications '
            'serial=51 path=/org/freedesktop/Notifications; interface=org.freedesktop.Notifications; member=Notify\n'
            '   string "Immich Folder Watch"\n   uint32 0\n   string "folder-pictures"\n'
            f'   string "Immich Folder Watch"\n   string "{body}"\n'
            f'   array [\n{actions}   ]\n   array [\n   ]\n   int32 -1\n')


class ScanNotifications(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.log = Path(area.name) / 'notifications.log'

    def trace(self, *bodies):
        self.log.write_text(''.join(notify(body) for body in bodies))
        return posted(self.log, ':1.42')

    def test_completed_before_failure_is_only_valid_for_the_control(self):
        events = self.trace(COMPLETED, BODY)
        with self.assertRaises(AssertionError):
            check_posts(events)
        self.assertEqual(check_posts(events, control=True), dict(completed=1, failed=1))
        control = self.trace(COMPLETED, BODY, COMPLETED)
        self.assertEqual(check_posts(control, control=True, recovered=True), dict(completed=2, failed=1))

    def test_missing_duplicate_reversed_or_late_deliveries_fail(self):
        for bodies in [(), (COMPLETED,), (BODY, BODY), (BODY, COMPLETED)]:
            with self.subTest(pending=bodies), self.assertRaises(AssertionError):
                check_posts(self.trace(*bodies))
        for bodies in [(BODY,), (COMPLETED, BODY), (BODY, COMPLETED, COMPLETED), (BODY, COMPLETED, BODY)]:
            with self.subTest(recovery=bodies), self.assertRaises(AssertionError):
                check_posts(self.trace(*bodies), recovered=True)

    def test_only_complete_calls_from_the_editor_and_after_each_click(self):
        media = self.log.parent / 'media'
        ui = SimpleNamespace(sender_pid=lambda name: 7 if name == ':1.42' else 8)
        self.log.write_text(notify(COMPLETED, ':1.420') + notify(BODY))
        offset = self.log.stat().st_size
        self.assertEqual(check_posts(posted(self.log, ':1.42')), dict(completed=0, failed=1))
        self.assertIsNone(notice(self.log, COMPLETED, 7, media, ui, offset))
        with self.log.open('a') as trace:
            trace.write(notify(COMPLETED).split('   int32')[0])
        self.assertIsNone(notice(self.log, COMPLETED, 7, media, ui, offset))
        with self.log.open('a') as trace:
            trace.write('   int32 -1\n')
        self.assertEqual(notice(self.log, COMPLETED, 7, media, ui, offset)['editorPid'], 7)
        with self.assertRaises(AssertionError):
            notice(self.log, COMPLETED, 8, media, ui, offset)
        self.assertEqual(check_posts(posted(self.log, ':1.42'), recovered=True), dict(completed=1, failed=1))

    def test_synthetic_writer_never_overwrites_an_existing_original(self):
        photo = self.log.parent / 'still-writing.jpg'
        photo.write_bytes(b'other original')
        with self.assertRaises(FileExistsError), still_writing(photo):
            self.fail('unexpected replacement')
        self.assertEqual(photo.read_bytes(), b'other original')


if __name__ == '__main__':
    unittest.main()
