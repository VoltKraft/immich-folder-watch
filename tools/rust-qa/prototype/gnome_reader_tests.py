"""Controls for the private product screen reader trial."""
import unittest

import gnome_reader as reader


class Speech(unittest.TestCase):
    def setUp(self):
        self.labels = ('Immich API URL entry', 'API key password text', 'Show API key check box')
        self.traversal = [*self.labels[:2], '•', '•', '•', self.labels[2]]
        self.audio = bytes(8192)+b'a'

    def test_requires_ordered_speech_and_masked_keys(self):
        result = reader.verify_speech(self.traversal, self.audio, self.labels)
        self.assertEqual(result['maskedEchoes'], 3)
        for case in (self.traversal[::-1], self.traversal[1:], self.traversal[:3]+self.traversal[4:]):
            with self.assertRaises(ValueError):
                reader.verify_speech(case, self.audio, self.labels)

    def test_plaintext_is_rejected_even_with_mask_echoes(self):
        for word in ('X', 'xy', 'xyz'):
            with self.assertRaises(ValueError):
                reader.verify_speech([*self.traversal[:2], word, *self.traversal[2:]], self.audio, self.labels)

    def test_silence_or_short_audio_is_rejected(self):
        for audio in (b'a', bytes(8193)):
            with self.assertRaises(ValueError):
                reader.verify_speech(self.traversal, audio, self.labels)

    def test_inside_rejects_an_ordinary_host_invocation(self):
        with self.assertRaisesRegex(RuntimeError, 'private namespace'):
            reader.inside()
