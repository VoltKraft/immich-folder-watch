"""Regression cases for the Windows application link gate. No executable runs."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import gnullvm as build


class CompilerEvidence(unittest.TestCase):
    def setUp(self):
        target = self.target = 'x86_64-pc-windows-gnullvm'
        digest = '1' * 64
        self.image = dict(sha256=digest, imports={'kernel32.dll': ['ExitProcess']})
        units = dict(target=target, binary=build.BINARY['worker'], rootPackage='app',
                     units=[dict(package='app', features=[])], nativeBuildDirectives={})
        archives = {'crt2.o': digest, 'libmsvcrt.a': digest}
        objects = [dict(library=None, object='crt2.o', objectSha256=digest, mappedBytes=16),
                   dict(library='libmsvcrt.a', object='a.o', objectSha256=digest, mappedBytes=8)]
        pin = dict(archives=build.fingerprint(archives), staticObjects=build.fingerprint(objects[::-1]),
                   root='app', directives=build.fingerprint({}), units=build.fingerprint(units['units']),
                   bundled=build.fingerprint([]))
        pins = build.PINS
        self.enterContext(patch.dict(pins['targets'], {'x86_64-worker': pin}))
        self.link = dict(inputs=archives, objects=objects, archiveEntriesChecked=2,
                         replaySha256=digest, imports=deepcopy(self.image['imports']),
                         linkerSha256=build.probe.LLD, toolchainSha256=pins['llvm'], stdSha256=pins['std']['x86_64'])
        self.receipt = dict(compilerUnits=units, gnullvm=self.link, target=target, sha256=digest)

    def verify(self):
        build.validate_link(self.receipt, self.target, self.image)

    def test_loose_startup_object_order_can_change_with_directory(self):
        self.verify()
        self.link['objects'].reverse()
        self.verify()

    def test_reject_unreviewed_libraries_units_and_missing_objects(self):
        self.verify()
        for field, value in [('imports', {}), ('stdSha256', '0' * 64), ('replaySha256', '0' * 64),
                             ('objects', []), ('archiveEntriesChecked', 0),
                             ('inputs', {**self.link['inputs'], 'libforeign.a': '3' * 64}),
                             ('inputs', {**self.link['inputs'], 'start.o': next(iter(build.PINS['excludedX64Objects']))})]:
            with self.subTest(field=field), patch.dict(self.link, {field: value}), self.assertRaises(ValueError):
                self.verify()
        units = self.receipt['compilerUnits']
        for field, value in [('units', []), ('nativeBuildDirectives', {'app': ['static=foreign']}),
                             ('target', self.target.replace('gnullvm', 'msvc'))]:
            with self.subTest(field=field), patch.dict(units, {field: value}), self.assertRaises(ValueError):
                self.verify()
        self.link['objects'][0]['objectSha256'] = next(iter(build.PINS['excludedX64Objects']))
        with self.assertRaisesRegex(ValueError, 'retained object'):
            self.verify()

    def test_reject_truncated_or_empty_cargo_output(self):
        for stream in (b'', json.dumps(dict(reason='build-finished', success=True)).encode()):
            with self.assertRaises(ValueError):
                build.portable_units.from_messages(stream, self.target, build.BINARY['worker'])

    def test_four_reviewed_profiles(self):
        self.assertEqual(len(build.PINS['excludedX64Objects']), 34)
        self.assertEqual(set(build.PINS['targets']), {a + '-' + role for a in build.ARCHES.values()
                                                      for role in build.BINARY})
