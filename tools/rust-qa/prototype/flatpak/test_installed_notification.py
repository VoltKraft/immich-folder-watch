"""Check which notification messages can count as a successful installed action."""
import unittest

from installed_notification import portal_action, portal_request


POST = '''method call time=1 sender=:1.61 -> destination=org.freedesktop.portal.Desktop serial=203 path=/org/freedesktop/portal/desktop; interface=org.freedesktop.portal.Notification; member=AddNotification
   string "sync-1.61"
   array [
      dict entry(
         string "body"
         variant             string "Sync problem"
      )
      dict entry(
         string "default-action"
         variant             string "ifw-open-7"
      )
      dict entry(
         string "title"
         variant             string "Immich Folder Watch"
      )
   ]
'''
SIGNAL = '''signal time=2 sender=:1.54 -> destination=(null destination) serial=181 path=/org/freedesktop/portal/desktop; interface=org.freedesktop.portal.Notification; member=ActionInvoked
   string "sync-1.61"
   string "ifw-open-7"
   array [
   ]
'''


class InstalledNotification(unittest.TestCase):
    def test_require_the_posting_editor_and_the_original_message(self):
        self.assertEqual(portal_request(POST + SIGNAL, ':1.61', 'Sync problem'), ('sync-1.61', 'ifw-open-7'))
        self.assertIsNone(portal_request(POST, ':1.62', 'Sync problem'))
        self.assertIsNone(portal_request(POST, ':1.61', 'Another warning'))
        self.assertIsNone(portal_request(POST.replace('default-action', 'other'), ':1.61', 'Sync problem'))

    def test_require_the_portal_action_on_this_editors_warning(self):
        self.assertTrue(portal_action(SIGNAL, ':1.54', 'sync-1.61', 'ifw-open-7'))
        self.assertIsNone(portal_action(SIGNAL, ':1.55', 'sync-1.61', 'ifw-open-7'))
        self.assertIsNone(portal_action(SIGNAL, ':1.54', 'sync-1.62', 'ifw-open-7'))
        self.assertIsNone(portal_action(SIGNAL.replace('ifw-open-7', 'ifw-open-6'), ':1.54', 'sync-1.61', 'ifw-open-7'))
        self.assertIsNone(portal_action(SIGNAL.replace('portal.Notification', 'impl.portal.Notification'),
                                        ':1.54', 'sync-1.61', 'ifw-open-7'))
