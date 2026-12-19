"""Controls for the isolated x64 ring source regeneration."""
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import assembly_regeneration as check

GEN = 'crypto/test/asm/first.pl'
OUT = 'pregenerated/first-elf.S'
INPUTS = {GEN: 3, check.XLATE: 4}


class IsolationTests(unittest.TestCase):
    def test_runtime_cannot_supply_extra_paths(self):
        for profile in ('fedora-45', 'debian-13'):
            files = check.runtime_files(profile)
            self.assertEqual({Path(p).name for p in files if p.endswith('.pm')},
                             {'integer.pm', 'strict.pm', 'warnings.pm'})
            with patch.object(check, 'RUNTIME', files):
                self.test_namespace_and_file_allowlist()
        for other in ('/usr', 'debian', ''):
            with self.assertRaisesRegex(ValueError, 'Unknown assembly runtime'):
                check.runtime_files(other)

    def test_namespace_and_file_allowlist(self):
        cmd = check.command('net:[1]', GEN, OUT, INPUTS)
        self.assertEqual(cmd[:5], ['/usr/bin/unshare', '--user', '--map-current-user', '--net', '--'])
        self.assertEqual(cmd[cmd.index('--cap-drop') + 1], 'ALL')
        self.assertEqual([cmd[i+1] for i, v in enumerate(cmd) if v == '--ro-bind'], list(check.RUNTIME))
        self.assertEqual([cmd[i+2] for i, v in enumerate(cmd) if v == '--ro-bind-data'],
                         ['/crate/' + GEN, '/crate/' + check.XLATE])
        self.assertEqual(cmd.count('--tmpfs'), 1)
        self.assertEqual(cmd[cmd.index('--tmpfs') + 1], '/crate/pregenerated')
        for flag in ('--unshare-user', '--disable-userns', '--assert-userns-disabled', '--unshare-pid',
                     '--unshare-ipc', '--unshare-uts', '--clearenv', '--remount-ro', '--die-with-parent'):
            self.assertIn(flag, cmd)
        self.assertFalse(set(cmd) & {'--share-net', '--bind', '--proc', '--dev', '/home', '/proc'})

    def test_rejects_extra_files_and_parent_paths(self):
        for gen, out, paths in [(GEN, OUT, {**INPUTS, OUT: 5}), (GEN, OUT, {GEN: 3}),
                                ('../first.pl', OUT, {'../first.pl': 3, check.XLATE: 4}),
                                (GEN, 'pregenerated/../first-elf.S', INPUTS)]:
            with self.subTest(paths=paths), self.assertRaisesRegex(ValueError, 'isolated source'):
                check.command('net:[1]', gen, out, paths)

    @unittest.skipUnless(os.environ.get('IFW_ASSEMBLY_GUARD') == '1', 'requires unprivileged Linux namespaces')
    def test_refuses_unchanged_network_before_launch(self):
        result = subprocess.run(['/usr/bin/python3', '-ISB', '-c', check.CHECK_NET, os.readlink('/proc/self/ns/net')],
                                cwd='/', env={}, capture_output=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'fresh unprivileged network namespace', result.stderr)

    @unittest.skipUnless(os.environ.get('IFW_ASSEMBLY_GUARD') == '1', 'requires the private generator sandbox')
    def test_disposable_namespace_with_synthetic_input(self):
        script = b'''
use strict;
die if exists $ENV{IFW_ASSEMBLY_GUARD};
die unless $ARGV[0] eq "elf" && !-e $ARGV[1];
die unless -f "/crate/crypto/perlasm/x86_64-xlate.pl";
die if -e "/usr/bin/python3" || -e "/proc/self" || -e "/home" || -e "/etc";
die if open(my $check, ">>", $0);
open(my $output, ">", $ARGV[1]) or die;
print $output "ok";
'''
        self.assertEqual(check.generate(GEN, OUT, {GEN: script, check.XLATE: b'translator'}), b'ok')


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.mapping = {f'pregenerated/source{i}-elf.S': f'crypto/test/asm/g{i%11}.pl' for i in range(12)}
        self.files = {name: name.encode() for name in self.mapping}
        self.files.update({script: b'generator' for script in self.mapping.values()})
        self.files['build.rs'] = b'build'
        self.members = {name: dict(source=dict(path=name, sha256=check.sha(self.files[name])),
                                   extracted=True, textBytes=16, textSections=1, objectSha256='a'*64,
                                   attributionPaths=[script, check.XLATE]) for name, script in self.mapping.items()}
        selected = {check.provenance.portable.TARGET: dict(generatedFrom=self.mapping)}
        stub = patch.object(check.provenance.source_notices, 'ring_targets', return_value=selected)
        stub.start()
        self.addCleanup(stub.stop)

    def test_all_twelve_match_without_normalization(self):
        with patch.object(check, 'generate', side_effect=lambda gen, out, files: files[out]):
            self.assertEqual(check.compare(self.files, self.members).keys(), self.mapping.keys())
        with patch.object(check, 'generate', side_effect=lambda gen, out, files: files[out] + b'\n'):
            with self.assertRaisesRegex(ValueError, 'Different regenerated'):
                check.compare(self.files, self.members)

    def test_absent_duplicate_unused_or_misattributed_units_fail_before_execution(self):
        first = next(iter(self.members))
        rest = {k: v for k, v in self.members.items() if k != first}
        bad_members = [rest, dict(self.members, duplicate=self.members[first])]
        for change in (dict(extracted=False), dict(textBytes=0), dict(attributionPaths=[GEN])):
            bad_members.append({**rest, first: dict(self.members[first], **change)})
        with patch.object(check, 'generate') as run:
            for members in bad_members:
                with self.assertRaises(ValueError):
                    check.compare(self.files, members)
            run.assert_not_called()

    def test_changed_crate_cannot_execute(self):
        forged = dict(packages={'ring': dict(crateSha256='b'*64)})
        with patch.object(check.provenance, 'verify', return_value=forged), patch.object(check, 'generate') as run:
            with self.assertRaisesRegex(ValueError, 'changed ring'):
                check.verify(Path('.'), 'revision', Path('link.zip'), 'pin')
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
