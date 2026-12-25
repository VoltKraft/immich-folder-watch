import unittest

from windows_attributions import inputs


class WindowsAttributions(unittest.TestCase):
    def test_module_selection(self):
        icu = b'output: /vendor/icu_provider-2.4.0/src/lib.rs'
        self.assertEqual(inputs(icu, 'icu_provider')['paths'], ['src/lib.rs'])
        with self.assertRaisesRegex(ValueError, 'ShareAlike'):
            inputs(icu + b' /vendor/icu_provider-2.4.0/src/hello_world.rs', 'icu_provider')
        with self.assertRaisesRegex(ValueError, 'Unexpected'):
            inputs(icu.replace(b'2.4.0', b'2.3.0'), 'icu_provider')

    def test_document_and_platform_checks(self):
        for name, crate, excluded in [('arboard', b'arboard-3.7.0', b'src/platform/linux/x11.rs'),
                                      ('winit', b'winit-0.30.13', b'docs/res/keyboard_left_shift_key.svg')]:
            root = b' /reviewed/' + crate + b'/'
            rule = b'out:' + root + b'src/lib.rs' + root + b'src/platform/windows.rs'
            self.assertEqual(len(inputs(rule, name)['paths']), 2)
            with self.assertRaisesRegex(ValueError, 'ShareAlike'):
                inputs(rule + root + excluded, name)
