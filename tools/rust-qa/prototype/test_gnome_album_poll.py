"""A tab switch must not mix two accessibility trees."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from gnome_album_poll import read_last_scan


class StaleObject(Exception):
    pass


def label(text):
    return SimpleNamespace(get_role_name=lambda: 'label', get_name=lambda: text)


class ScanReport(unittest.TestCase):
    def test_retry_uses_the_heading_and_value_from_the_new_tree(self):
        broken = label('old')
        broken.get_name = Mock(side_effect=StaleObject)
        report = '0 uploaded, Lokale Fehler, erneute Prüfung ausstehend (1)'
        ui = SimpleNamespace(access_error=StaleObject, nodes=Mock(side_effect=[
            StaleObject, [label('Last scan'), broken], [label(report)],
            [label('Letzter Durchlauf'), label(report)]]))
        for expected in [None, None, None, report]:
            self.assertEqual(read_last_scan(ui, 'Prüfung ausstehend (1)'), expected)

    def test_different_result_is_never_accepted(self):
        ui = SimpleNamespace(access_error=StaleObject, nodes=lambda: [label('Last scan'), label('1 failed')])
        self.assertIsNone(read_last_scan(ui, '0 failed'))

    def test_process_exit_is_fatal(self):
        ui = SimpleNamespace(access_error=StaleObject, nodes=Mock(side_effect=AssertionError('App exited')))
        with self.assertRaisesRegex(AssertionError, 'App exited'):
            read_last_scan(ui, '0 failed')
