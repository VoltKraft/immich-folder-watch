"""Offline evidence checks for a refused replacement after a second import."""
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from retired_portal import option, validate


class LoginOption(unittest.TestCase):
    def test_wait_for_enabled_expected_state(self):
        state = SimpleNamespace(ENABLED='enabled', CHECKED='checked')
        app = SimpleNamespace(bus_name='B')
        checks = iter([{'checked'}, {'enabled'}, {'enabled', 'checked'}])
        node = SimpleNamespace(app=app, clear_cache=lambda: None,
                               get_state_set=lambda: SimpleNamespace(contains=next(checks).__contains__))
        login = SimpleNamespace(Atspi=SimpleNamespace(StateType=state), LABEL='Login',
                                control=lambda *args, **kwargs: node)
        report = {}

        def wait_for(probe, *_):
            self.assertIsNone(probe())  # Already checked but still busy.
            self.assertIsNone(probe())  # Enabled with the wrong state.
            return probe()

        self.assertIs(option(login, 'B', True, wait_for, report), node)
        self.assertEqual(report['lastOption'], dict(enabled=True, checked=True, expected=True))
        with self.assertRaises(AssertionError):
            option(login, 'A', True, wait_for, report)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.pins = dict(original='a'*64, update=None,
                         candidate=dict(commit='b'*64, files={'bin/immich-folder-watch-worker': 'c'*64},
                                        bundleSha256='d'*64),
                         files={'worker': 'c'*64, 'candidate.flatpak': 'd'*64, 'upgrade': 'e'*64})
        self.report = dict(
            passed=True, stage='complete', retired=True, entry='f'*64,
            origin=dict(original='a'*64, candidate='b'*64, approvedWorker='c'*64,
                        policy={'gpg-verify': 'true', 'gpg-verify-summary': 'true'}),
            A=dict(path='/tmp/A', yaml='1'*64, tokenHash='2'*64),
            B=dict(path='/tmp/B', yaml='3'*64, tokenHash='4'*64),
            services={
                'org.freedesktop.portal.Desktop': dict(image='/usr/libexec/xdg-desktop-portal'),
                'org.freedesktop.impl.portal.desktop.gnome': dict(image='/usr/libexec/xdg-desktop-portal-gnome'),
            },
            responses=[['background', 1], ['background', 0], ['background', 0]],
            requests=3, clicks=['deny-B', 'enable-B', 'disable-B'],
            lastOption=dict(enabled=True, checked=False, expected=False),
            errorVisible=True, errorAfterPoll=True, previousStillShown=True,
            unchangedAfterDenial=True, originalWatcher=True, explicitRecheck=True, replacedByB=True, disabled=True,
        )

    def test_complete_cycle(self):
        validate(self.report, self.pins)

    def test_missing_observation(self):
        for field, value in self.report.items():
            if value is True:
                with self.subTest(field=field), self.assertRaises(AssertionError):
                    validate(dict(self.report, **{field: False}), self.pins)
        with self.assertRaises(AssertionError):
            validate(dict(self.report, stage='deny-B'), self.pins)

    def test_distinct_imports(self):
        for key in ('path', 'yaml', 'tokenHash'):
            b = dict(self.report['B'], **{key: self.report['A'][key]})
            with self.subTest(key=key), self.assertRaises(AssertionError):
                validate(dict(self.report, B=b), self.pins)

    def test_update_cannot_certify_candidate(self):
        with self.assertRaises(AssertionError):
            validate(dict(self.report, updated='5'*64), self.pins)
        with self.assertRaises(AssertionError):
            validate(self.report, dict(self.pins, update={'commit': '5'*64}))

    def test_mismatched_deployment_or_policy(self):
        for key in ('original', 'candidate', 'approvedWorker', 'policy'):
            origin = dict(self.report['origin'], **{key: '6'*64})
            with self.subTest(key=key), self.assertRaises(AssertionError):
                validate(dict(self.report, origin=origin), self.pins)
        pins = deepcopy(self.pins)
        pins['files']['candidate.flatpak'] = '7'*64
        with self.assertRaises(AssertionError):
            validate(self.report, pins)

    def test_wrong_service_or_response_order(self):
        for service in self.report['services']:
            report = deepcopy(self.report)
            report['services'][service]['image'] = '/tmp/fake'
            with self.subTest(service=service), self.assertRaises(AssertionError):
                validate(report, self.pins)
        replies = self.report['responses']
        for observed in (replies[1:], replies[::-1], replies + [replies[0]],
                         [['folder', 1], *replies[1:]], [['background', 0], *replies[1:]]):
            with self.subTest(observed=observed), self.assertRaises(AssertionError):
                validate(dict(self.report, responses=observed), self.pins)

    def test_missed_action_or_unavailable_option(self):
        for change in (dict(requests=2), dict(clicks=['deny-B', 'enable-B']),
                       dict(lastOption=dict(enabled=False, checked=False, expected=False))):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate(dict(self.report, **change), self.pins)


if __name__ == '__main__':
    unittest.main()
