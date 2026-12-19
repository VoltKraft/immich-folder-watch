"""Replay the portable editor's bilingual UIA evidence without a Windows desktop."""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest


language = runpy.run_path(str(Path(__file__).with_name('build_language.py')))


def fixture():
    revision = 'ab'*20
    login = dict(session=2, startupTarget=r'C:\ifw-ui\app\immich-folder-watch.exe')
    cases = []
    for pid, (code, selection, title, labels) in enumerate((
            ('eN', 'English', 'Rust prototype version',
             ('Overview', 'Folders', 'Connection', 'Immich API URL', 'API key')),
            ('DE', 'Deutsch', 'Version des Rust-Prototyps',
             ('Übersicht', 'Ordner', 'Verbindung', 'Immich-API-Adresse', 'API-Schlüssel'))), 100):
        profile = 'C:/ifw-ui/language-fixture/' + selection
        header = f'{title}: 0.0.0 ({revision[:12]})'
        trace = []
        for action, index in [('Focus', 0), ('Tab', 1), ('Tab', 2), ('Space', 3),
                              ('Focus', 3), ('Tab', 4), ('Shift+Tab', 3)]:
            row = dict(action=action, name=labels[index], pid=pid, masked=index == 4,
                       kind='ControlType.Button' if index < 3 else 'ControlType.Edit')
            if action != 'Space':
                row['focused'] = True
            trace.append(row)
        cases.append(dict(saved=code, selection=selection, state='Value', profile=profile, editorPid=pid,
                          session=2, consoleSession=2, editor=login['startupTarget'], header=header, before=header, after=header,
                          command='editor' if code == 'eN' else 'editor --profile ' + profile,
                          initialRequests=1, manualRequests=1, requests=['api.github.com:443 none 403']*2,
                          configFileId=pid, unchangedConfigSha256='a'*64, navigation=trace))
    report = dict(revision=revision, cases=cases, executableSha256='b'*64,
                  rows=dict(sync_entries=4, owned_albums=2, sync_account_status=2, sync_timestamp_repairs=1),
                  importDestination=cases[0]['profile'], registeredAfterQuit=cases[0]['profile'],
                  unchangedDonorSha256='a'*64)
    return report, revision, login, 'b'*64


class LanguageNavigation(unittest.TestCase):
    def test_require_the_original_process_localized_names_roles_focus_and_masking(self):
        report, *metadata = fixture()
        language['verify'](report, *metadata)
        changed = deepcopy(report)
        changed['cases'][0]['consoleSession'] = 3
        with self.assertRaises(AssertionError):
            language['verify'](changed, *metadata)
        for index, key, value in [(0, 'pid', 100), (1, 'name', 'Folders'), (2, 'focused', False),
                                  (3, 'action', 'Invoke'), (3, 'kind', 'ControlType.Text'),
                                  (4, 'masked', True), (5, 'masked', False), (5, 'focused', 1),
                                  (5, 'name', 'API key'), (6, 'action', 'Tab')]:
            changed = deepcopy(report)
            changed['cases'][1]['navigation'][index][key] = value
            with self.subTest(index=index, key=key), self.assertRaises(AssertionError):
                language['verify'](changed, *metadata)

    def test_legacy_replay_cannot_silence_a_missing_or_short_keyboard_trial(self):
        report, *metadata = fixture()
        report['cases'][0]['navigation'].pop()
        with self.assertRaises(ValueError):
            language['verify'](report, *metadata)
        with self.assertRaises(AssertionError):
            language['verify'](report, *metadata, legacy=True)
        for case in report['cases']:
            del case['navigation']
            del case['consoleSession']
        with self.assertRaises(KeyError):
            language['verify'](report, *metadata)
        language['verify'](report, *metadata, legacy=True)


if __name__ == '__main__':
    unittest.main()
