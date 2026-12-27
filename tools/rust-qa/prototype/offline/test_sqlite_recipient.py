"""Synthetic archives for the SQLite source and generator checks."""
import hashlib
import io
import unittest
from unittest.mock import patch
import zipfile

import sqlite_recipient as check


def archive(members):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as package:
        for name, data in members.items():
            package.writestr(check.ROOT + name, data)
    return output.getvalue()


class SourceChecks(unittest.TestCase):
    def setUp(self):
        members = {'configure': b'one', 'autosetup/tool': b'two', 'autoconf/test': b'three',
                   'src/core.c': b'four', 'tool/generator': b'five', 'configure.txt': b'six'}
        manifest = b''
        for name, raw in members.items():
            digest = hashlib.sha1 if name == 'src/core.c' else hashlib.sha3_256
            manifest += f'F {name} {digest(raw).hexdigest()}\n'.encode()
        checkin = hashlib.sha3_256(manifest).hexdigest().encode()
        self.enterContext(patch.object(check, 'CHECKIN', checkin))
        members.update({'manifest': manifest + check.TRAILER, 'manifest.uuid': checkin,
                        'manifest.tags': b'release'})
        self.members = members

    def test_exact_configuration_exclusions_and_fossil_digests(self):
        with zipfile.ZipFile(io.BytesIO(archive(self.members))) as full:
            self.assertEqual((6, []), check.verify_manifest(full, False))
            filtered = check.filter_sources(full)
        with zipfile.ZipFile(io.BytesIO(filtered)) as reduced:
            self.assertEqual((3, ['autoconf/test', 'autosetup/tool', 'configure']),
                             check.verify_manifest(reduced, True))
            with self.assertRaisesRegex(ValueError, 'member'):
                check.verify_manifest(reduced, False)

    def test_changed_fossil_inputs_fail(self):
        for name in ('manifest.uuid', 'manifest', 'tool/generator', 'src/core.c', 'extra'):
            data = archive({**self.members, name: b'changed'})
            with self.subTest(name=name), zipfile.ZipFile(io.BytesIO(data)) as package:
                with self.assertRaises(ValueError):
                    check.verify_manifest(package, False)

    def test_unknown_archive_never_runs_generators(self):
        with patch.object(check, 'regenerate') as run:
            with self.assertRaisesRegex(ValueError, 'source ZIP'):
                check.compare(archive(self.members), {})
            with self.assertRaisesRegex(ValueError, 'crate'):
                check.crate_files(b'wrong input')
            run.assert_not_called()

    def test_only_the_expected_metadata_difference_passes(self):
        with zipfile.ZipFile(io.BytesIO(archive(self.members))) as package:
            data = check.filter_sources(package)
        marker = b' with changes in files:\n**\n'
        files = {'sqlite3.c': marker + check.CHECKIN, 'sqlite3.h': check.CHECKIN, 'sqlite3ext.h': b'ext'}
        alternate = check.CHECKIN[:-4] + b'alt1'
        changed = b'**    autoconf/test\n**    autosetup/tool\n**    configure\n'
        self.enterContext(patch.object(check, 'FILTERED', check.sha(data)))
        for suffix in (b'', b'\n'):
            results = (marker + changed + alternate + suffix, alternate, b'ext')
            stdout = ''.join(f'{check.sha(raw)}  {name}\n' for name, raw in zip(check.FILES, results))
            with patch.object(check, 'regenerate', return_value=stdout.encode()):
                if suffix:
                    with self.assertRaisesRegex(ValueError, 'generator output'):
                        check.compare(data, files)
                else:
                    self.assertEqual(['sqlite3ext.h'], check.compare(data, files)['crateMatch'])
        self.assertEqual(marker + check.CHECKIN, files['sqlite3.c'])

    def test_network_isolation_and_inputs(self):
        with patch.object(check.subprocess, 'run') as run:
            check.regenerate(b'input')
        command = run.call_args.args[0]
        self.assertIn('--unshare-all', command)
        self.assertNotIn('--share-net', command)
        self.assertIn('--clearenv', command)
        self.assertNotIn('--bind', command)
        self.assertIn('--ro-bind-data', command)
        self.assertEqual(b'input', run.call_args.kwargs['input'])
        self.assertTrue(run.call_args.kwargs['check'])


if __name__ == '__main__':
    unittest.main()
