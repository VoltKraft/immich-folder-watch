"""Observe only the current localized scan in a single accessibility tree."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from gnome_album_poll import read_last_scan
from gnome_offline_album import recovered_scan
from gnome_scan import ScanLabels


EN = '0 uploaded  ·  0 downloaded  ·  0 unchanged  ·  0 pending  ·  0 failed'
DE = '0 hochgeladen  ·  0 heruntergeladen  ·  0 unverändert  ·  0 ausstehend  ·  0 fehlgeschlagen'
UNCHECKED = '  ·  Lokale Fehler, erneute Prüfung ausstehend (1)'


class StaleObject(Exception):
    pass


def label(text):
    return SimpleNamespace(get_role_name=lambda: 'label', get_name=lambda: text)


class ScanReport(unittest.TestCase):
    def test_reopened_album_requires_a_complete_current_scan(self):
        broken = label('old')
        broken.get_role_name = Mock(side_effect=StaleObject)
        report = ScanLabels().worker(unchanged=1)
        heading = label('Last scan')
        ui = SimpleNamespace(access_error=StaleObject, nodes=Mock(side_effect=[
            [heading, broken], [label(report)], [heading, label(EN), label('Activity log'), label(report)],
            [heading, label(report)], AssertionError('editor exited')]))
        for expected in [None, None, None, report]:
            self.assertEqual(recovered_scan(ui), expected)
        with self.assertRaisesRegex(AssertionError, 'editor exited'):
            recovered_scan(ui)

    def test_retry_uses_the_heading_and_value_from_the_new_tree(self):
        broken = label('old')
        broken.get_name = Mock(side_effect=StaleObject)
        de = ScanLabels(german=True)
        report = DE + UNCHECKED
        ui = SimpleNamespace(access_error=StaleObject, nodes=Mock(side_effect=[
            StaleObject, [label('Letzter Durchlauf'), broken], [label(report)],
            [label('Letzter Durchlauf'), label(report)]]))
        for expected in [None, None, None, report]:
            self.assertEqual(read_last_scan(ui, de, de.worker(unchecked=1)), expected)

    def test_different_result_is_never_accepted(self):
        en = ScanLabels()
        ui = SimpleNamespace(access_error=StaleObject, nodes=lambda: [label('Last scan'), label(en.worker(failed=1))])
        self.assertIsNone(read_last_scan(ui, en, en.worker()))

    def test_exact_counts_in_display_order_and_no_invented_counters(self):
        de, en = ScanLabels(german=True), ScanLabels()
        counts = dict(deleted=5, pending=4, failed=6, unchanged=3, downloaded=2, uploaded=1)
        self.assertEqual(de.report(counts), '1 hochgeladen  ·  2 heruntergeladen  ·  3 unverändert  ·  '
                                            '4 ausstehend  ·  5 gelöscht  ·  6 fehlgeschlagen')
        self.assertEqual(en.report(counts), '1 uploaded  ·  2 downloaded  ·  3 unchanged  ·  '
                                            '4 pending  ·  5 deleted  ·  6 failed')
        self.assertEqual(de.report(dict(pending=0, failed=2)), '0 ausstehend  ·  2 fehlgeschlagen')
        self.assertEqual(de.report({}), 'Scanbericht empfangen')
        self.assertEqual(en.report({}), 'Scan report received')
        self.assertEqual(en.worker(unchecked=1), EN+'  ·  Local errors awaiting recheck (1)')
        self.assertEqual(de.worker(unchecked=1), DE+UNCHECKED)

    def test_wrong_language_partial_counts_and_log_entries_do_not_match(self):
        de = ScanLabels(german=True)
        for labels in (['Last scan', DE], ['Letzter Durchlauf', EN], ['Letzter Durchlauf'],
                       ['Letzter Durchlauf', DE.replace('hochgeladen', 'uploaded')],
                       ['Letzter Durchlauf', DE.replace('  ·  ', ' · ')],
                       ['Letzter Durchlauf', '1'+DE], ['Letzter Durchlauf', DE+UNCHECKED],
                       ['Letzter Durchlauf', '0 fehlgeschlagen', DE],
                       ['Aktivitätsprotokoll', 'Letzter Durchlauf', DE]):
            with self.subTest(labels=labels):
                self.assertIsNone(de.match(labels, de.worker()))
        self.assertIsNone(ScanLabels().match(['Letzter Durchlauf', EN], EN))

    def test_localized_recovery_and_quiet_restart(self):
        de = ScanLabels(german=True)
        downloaded = DE.replace('0 heruntergeladen', '1 heruntergeladen')
        restarted = DE.replace('0 unverändert', '1 unverändert')
        for report in (downloaded, restarted):
            labels = ['Inaktiv', 'Letzter Durchlauf', report, 'Aktivitätsprotokoll', EN]
            self.assertEqual(de.match(labels, de.worker(downloaded=1), de.worker(unchanged=1)), report)
            self.assertEqual(de.match(labels, de.worker(unchanged=1)), restarted if report == restarted else None)

    def test_legacy_counts_are_selected_by_packaged_revision_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/'immich-folder-watch'
            revision = exe.with_name('REVISION.txt')
            self.assertEqual(ScanLabels.german_editor(exe).worker(), DE)
            for value in ('fea47882d9e42d8743e26b331e1b099eb1ec18bf', 'e581dd7649281132d55694a34c761c8917df1f6a',
                          '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d', '6fb3f71156456944769cf20107ff49a8e343a022'):
                revision.write_text(value + '\n')
                de = ScanLabels.german_editor(exe)
                self.assertEqual(de.worker(unchecked=1), EN+UNCHECKED)
                self.assertIsNone(de.match(['Last scan', EN], de.worker()))
                self.assertEqual(de.match(['Letzter Durchlauf', EN], de.worker()), EN)
                self.assertIsNone(de.match(['Letzter Durchlauf', DE], de.worker()))
            revision.write_text('fea47882' + '0'*32)
            self.assertEqual(ScanLabels.german_editor(exe).worker(), DE)

    def test_process_exit_is_fatal(self):
        ui = SimpleNamespace(access_error=StaleObject, nodes=Mock(side_effect=AssertionError('App exited')))
        with self.assertRaisesRegex(AssertionError, 'App exited'):
            read_last_scan(ui, ScanLabels(), EN)
