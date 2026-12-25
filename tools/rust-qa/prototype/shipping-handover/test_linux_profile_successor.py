"""Check signed Flatpak update pairs without launching a desktop."""
import hashlib
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


with patch.object(sys, 'path', sys.path.copy()), patch.dict(sys.modules):
    check = runpy.run_path(str(Path(__file__).with_name('linux.py')))['check_profile_successor']


class ProfileSuccessor(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.bundle = Path(area.name) / 'candidate.flatpak'
        self.bundle.write_bytes(b'synthetic bundle')
        self.first = dict(ref='app/io.github.voltkraft.immich-folder-watch/x86_64/master',
                          commit='ac8ccf2a752e779aa55ffe673819f4ec432fbf973376ae5d8670d8eae2e6bbc3')
        self.next = dict(ref=self.first['ref'], bundleSha256=hashlib.sha256(self.bundle.read_bytes()).hexdigest(),
                         commit='ee46eaa196816c2f83b6e885f4fa977eb2f5fb8724f0e976ce4f07edb227da8f')

    def test_exact_package_pair(self):
        check(self.first, self.next, self.bundle)

    def test_reject_other_commits_and_ref(self):
        def changed(commit):
            return commit[:-1] + ('1' if commit.endswith('0') else '0')

        for first, later in (
                (self.next, dict(self.first, bundleSha256=self.next['bundleSha256'])),
                (dict(self.first, commit=changed(self.first['commit'])), self.next),
                (self.first, dict(self.next, commit=changed(self.next['commit']))),
                (self.first, dict(self.next, ref=self.next['ref'] + '-other'))):
            with self.subTest(first=first, later=later), self.assertRaises(ValueError):
                check(first, later, self.bundle)

    def test_reject_changed_bundle(self):
        self.bundle.write_bytes(b'changed bundle')
        with self.assertRaises(ValueError):
            check(self.first, self.next, self.bundle)


class HiddenEditorSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first = dict(ref=self.next['ref'], commit=self.next['commit'])
        self.next['commit'] = "e7898ae7d0f69f21fd3a1251bfa9a5f02e5a306f3ec9714ba86778e1c716f106"

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit="ac8ccf2a752e779aa55ffe673819f4ec432fbf973376ae5d8670d8eae2e6bbc3")
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class EditorDisconnectSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = 'e7898ae7d0f69f21fd3a1251bfa9a5f02e5a306f3ec9714ba86778e1c716f106'
        self.next['commit'] = '9a985807fcd626d972c688535b8723ca984dcbca1eb491076e41d104b6d313cf'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='ee46eaa196816c2f83b6e885f4fa977eb2f5fb8724f0e976ce4f07edb227da8f')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class SessionMonitorSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = '9a985807fcd626d972c688535b8723ca984dcbca1eb491076e41d104b6d313cf'
        self.next['commit'] = '4faffd4eb8c92d4def38bd8705bfcbdf3f83b134f7e880df5cc5095afb60dbeb'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='e7898ae7d0f69f21fd3a1251bfa9a5f02e5a306f3ec9714ba86778e1c716f106')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class DirectoryRecheckSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = '4faffd4eb8c92d4def38bd8705bfcbdf3f83b134f7e880df5cc5095afb60dbeb'
        self.next['commit'] = 'e39ff2ddedce3e6ba6d02ca5f2b001bc2ac415c9e6baa0b726b39c7e08c41a95'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='9a985807fcd626d972c688535b8723ca984dcbca1eb491076e41d104b6d313cf')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class ApplicationPathsSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = 'e39ff2ddedce3e6ba6d02ca5f2b001bc2ac415c9e6baa0b726b39c7e08c41a95'
        self.next['commit'] = '6671ea4a7897c008d5042012cdb26e3a433c07161678554157064219a34c4d8a'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='4faffd4eb8c92d4def38bd8705bfcbdf3f83b134f7e880df5cc5095afb60dbeb')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class StopSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = '6671ea4a7897c008d5042012cdb26e3a433c07161678554157064219a34c4d8a'
        self.next['commit'] = '4f720ee5a9c50303e6d61eb1405742ecf6320ace86689e44dbd1fad234d77e40'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='e39ff2ddedce3e6ba6d02ca5f2b001bc2ac415c9e6baa0b726b39c7e08c41a95')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class PairedSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = '4f720ee5a9c50303e6d61eb1405742ecf6320ace86689e44dbd1fad234d77e40'
        self.next['commit'] = 'bed94374e30a3d6f2e53f377af2d7b76ea0d03339c3aa6a4b081db79ad4d9336'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='6671ea4a7897c008d5042012cdb26e3a433c07161678554157064219a34c4d8a')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class RuntimeCreditSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = 'bed94374e30a3d6f2e53f377af2d7b76ea0d03339c3aa6a4b081db79ad4d9336'
        self.next['commit'] = '8faf1dfbd9dcb11eda6fd788934e51421f541d90614862d181b9a7120d5d5297'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='4f720ee5a9c50303e6d61eb1405742ecf6320ace86689e44dbd1fad234d77e40')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class DivisionCreditSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = '8faf1dfbd9dcb11eda6fd788934e51421f541d90614862d181b9a7120d5d5297'
        self.next['commit'] = 'c0b60abe71e410e2433f87d92bdb0c9f811e955f10a5de2367b7e50222f9ccaa'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='bed94374e30a3d6f2e53f377af2d7b76ea0d03339c3aa6a4b081db79ad4d9336')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class DatabaseSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = 'c0b60abe71e410e2433f87d92bdb0c9f811e955f10a5de2367b7e50222f9ccaa'
        self.next['commit'] = '3acf0ed84af66de63734c80fca007be3fd62a200550e62caab6dd791140ee67b'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='8faf1dfbd9dcb11eda6fd788934e51421f541d90614862d181b9a7120d5d5297')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


class NamedSuccessor(ProfileSuccessor):
    def setUp(self):
        super().setUp()
        self.first['commit'] = '3acf0ed84af66de63734c80fca007be3fd62a200550e62caab6dd791140ee67b'
        self.next['commit'] = '36d76b91576309fd4e709c0d754842abf15066a47c7577555ac3d181da532525'

    def test_reject_skipped_predecessor(self):
        earlier = dict(self.first, commit='c0b60abe71e410e2433f87d92bdb0c9f811e955f10a5de2367b7e50222f9ccaa')
        with self.assertRaises(ValueError):
            check(earlier, self.next, self.bundle)


if __name__ == '__main__':
    unittest.main()
