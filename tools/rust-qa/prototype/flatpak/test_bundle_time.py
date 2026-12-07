import hashlib
from pathlib import Path
import tempfile
import unittest

from gi.repository import GLib

from bundle_time import bundle_time


REF = 'app/io.github.voltkraft.immich-folder-watch/x86_64/master'


def full_bundle(ref, inline, timestamp):
    commit = GLib.Variant('(a{sv}aya(say)sstayay)', ({}, b'', [], '', '', 0, bytes(32), bytes(32)))
    checksum = hashlib.sha256(commit.get_data_as_bytes().get_data()).digest()
    fields = [GLib.Variant('a{sv}', {'ref': GLib.Variant('s', ref),
                                    'test-part': GLib.Variant('ay', inline)}),
              GLib.Variant.new_from_bytes(GLib.VariantType.new('t'),
                                          GLib.Bytes.new(timestamp.to_bytes(8, 'big')), True),
              GLib.Variant('ay', b''), GLib.Variant('ay', checksum), commit,
              GLib.Variant('ay', b''), GLib.Variant('a(uayttay)', []), GLib.Variant('a(yaytt)', [])]
    return GLib.Variant.new_tuple(*fields).get_data_as_bytes().get_data(), checksum.hex()


class BundleTime(unittest.TestCase):
    def test_only_the_outer_timestamp_changes_with_different_inline_part_sizes(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'app.flatpak'
            for inline in (b'a' * 13, bytes(947)):
                original, commit = full_bundle(REF, inline, 2**32 + 193)
                expected, _ = full_bundle(REF, inline, 1654321000)
                path.write_bytes(original)
                self.assertEqual(bundle_time(path, REF, expected_commit=commit, timestamp=1654321000),
                                 (commit, 2**32 + 193))
                self.assertEqual(path.read_bytes(), expected)
                self.assertEqual(bundle_time(path, REF), (commit, 1654321000))

    def test_wrong_ref_and_wrong_commit_preserve_the_bundle(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'app.flatpak'
            original, commit = full_bundle(REF, b'', 123456)
            path.write_bytes(original)
            for ref, target in ((REF + '-other', commit), (REF, '0' * 64)):
                with self.assertRaises(ValueError):
                    bundle_time(path, ref, expected_commit=target, timestamp=7)
                self.assertEqual(path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
