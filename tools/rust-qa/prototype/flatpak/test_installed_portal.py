"""Synthetic records only. No desktop, bus or installation."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import installed_portal as qa


def example():
    base = dict(config='0'*64, database=5, grants=0, mappings=0, neighborAccess='hidden')
    return dict(portal=dict(uid=1000, chooserBackend='nautilus', chooserTitle=True, chooserActive=True,
                            rapidDelayMs=80, message=qa.DENIED,
                            responses=[['background', 1], ['background', 0], ['background', 1], ['background', 0],
                                       ['background', 1], ['folder', 1]],
                            permissions=['no', 'yes', 'no', 'yes', 'no'], initial=base,
                            denials=[dict(enabled=on, preserved=True, initiallyVisible=True, visibleAfterPoll=True,
                                          explicitRetry=True, checkedAfterRetry=on) for on in (False, True, False)],
                            afterChooser=base.copy(), restart=base.copy(), initialEditor=4, restartedEditor=8,
                            initialWorker=5, restartedWorker=9, enabled=True, disabled=True, sameWatcher=True,
                            uncheckedAfterRestart=True, chooserCancelled=True, samePath=True, entryAbsent=True,
                            selectionOff=True))


class Portal(unittest.TestCase):
    def test_require_the_service_and_matching_recipient_and_request_path(self):
        response = ('signal time=1.00 sender=:1.42 -> destination=:1.51 serial=6 '
                    'path=/org/freedesktop/portal/desktop/request/1_51/ifw_background_2_0; '
                    'interface=org.freedesktop.portal.Request; member=Response\n   uint32 1\n')
        folder = response.replace('ifw_background_2_0', 'ifw_2')
        self.assertEqual(qa.responses(response+folder, ':1.42'), [['background', 1], ['folder', 1]])
        for before, after in ((':1.42', ':1.43'), (':1.51', ':1.19'), ('1_51', '1_99'),
                              ('ifw_background', 'other'), ('Response', 'Request')):
            with self.subTest(before=before):
                self.assertEqual(qa.responses(response.replace(before, after), ':1.42'), [])

    def test_require_denials_corrected_permission_and_cancel(self):
        good = example()
        qa.validate(good)
        for key in ('denials', 'permissions', 'responses'):
            for index in range(len(good['portal'][key])):
                changed = deepcopy(good)
                changed['portal'][key].pop(index)
                with self.subTest(field=key, index=index), self.assertRaises(AssertionError):
                    qa.validate(changed)
        for key, value in good['portal'].items():
            if value is True:
                with self.subTest(key=key), self.assertRaises(AssertionError):
                    qa.validate(dict(portal=dict(good['portal'], **{key:False})))

    def test_require_the_error_and_retry_across_the_receipt_poll(self):
        for index in range(3):
            for key in example()['portal']['denials'][index]:
                bad = example()
                state = bad['portal']['denials'][index]
                state[key] = not state[key]
                with self.subTest(index=index, key=key), self.assertRaises(AssertionError):
                    qa.validate(bad)

    def test_require_rapid_retry_and_actual_backend(self):
        for key, value in (('uid', 0), ('chooserBackend', 'other'), ('message', 'other'),
                           ('rapidDelayMs', -1), ('rapidDelayMs', 2000)):
            bad = example()
            bad['portal'][key] = value
            with self.subTest(key=key), self.assertRaises(AssertionError):
                qa.validate(bad)

    def test_reject_config_database_or_grant_changes_and_silent_reuse(self):
        for stage in ('initial', 'afterChooser', 'restart'):
            for field in ('config', 'database', 'grants', 'mappings', 'neighborAccess'):
                changed = example()
                changed['portal'][stage][field] = 77
                with self.subTest(stage=stage, field=field), self.assertRaises(AssertionError):
                    qa.validate(changed)
        for key in ('Editor', 'Worker'):
            record = example()
            record['portal']['restarted'+key] = record['portal']['initial'+key]
            with self.subTest(key=key), self.assertRaises(AssertionError):
                qa.validate(record)


if __name__ == '__main__':
    unittest.main()
