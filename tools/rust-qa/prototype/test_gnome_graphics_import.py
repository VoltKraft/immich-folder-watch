"""Confirmed import checks must reject repeated consent and stale profile decisions."""
import unittest

from gnome_graphics_import import decision, single_import


class GraphicsImport(unittest.TestCase):
    def test_only_one_confirmed_child(self):
        offer = dict(destination='/new', source='/old', token='a' * 64)
        args = ['--profile', '/new', 'import-legacy', '/old', '--expect-offer', offer['token']]
        child = [11, 5, args]
        self.assertEqual(single_import([child], 5, offer), 11)
        for rows in ([], [child, child], [[11, 6, args]], [[11, 5, args[:-2]]]):
            with self.assertRaises((ValueError, AssertionError)):
                single_import(rows, 5, offer)

    def test_decision_is_bound_to_returned_identity_and_editor(self):
        selected = dict(path='/new', selection='b' * 64)
        initial = [8, 5, ['select-profile', '--offer-import']]
        committed = [12, 5, ['--profile', '/new', '--expect-profile', selected['selection'], 'select-profile']]
        decision([initial], 5, selected, '/new', True)
        decision([initial, committed], 5, selected, '/new', False)
        for rows, quit_requested in (([initial, committed], True), ([initial], False),
                                     ([initial, [12, 6, committed[2]]], False),
                                     ([initial, initial, committed], False)):
            with self.assertRaises(AssertionError):
                decision(rows, 5, selected, '/new', quit_requested)
        with self.assertRaises(AssertionError):
            decision([initial, committed], 5, dict(selected, selection='c' * 64), '/new', False)
