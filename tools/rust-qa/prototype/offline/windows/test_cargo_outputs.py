"""Offline controls for the additional d0e8d92e guest files."""
from contextlib import redirect_stderr
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import cargo_outputs as outputs
import guest_vm as vm
import test_guest_vm


class ObservationTests(unittest.TestCase):
    def test_only_the_selected_compiler_guest_can_request_more_files(self):
        opts = ['--windows-iso', 'win.iso', '--compiler-iso', 'media.iso', '--python', 'python.zip',
                '--output', 'unused', '--observe-cargo-outputs']
        with redirect_stderr(io.StringIO()):
            for other in ([], ['--revision', vm.CURRENT_REV], ['--msi-only', outputs.REVISION]):
                with self.assertRaises(SystemExit):
                    vm.arguments(opts + other)
        self.assertTrue(vm.arguments(opts + ['--revision', outputs.REVISION]).observe_cargo_outputs)
        for build in (*vm.BUILDS.values(), *vm.MSI_BUILDS.values()):
            script = vm.session_script('token', build)
            self.assertNotIn('Get-TargetArchiveFiles', script)
            self.assertNotIn('@CARGO_OUTPUTS@', script)
        selected = replace(vm.BUILDS[outputs.REVISION], observe_cargo_outputs=True)
        self.assertIn('Get-TargetArchiveFiles', vm.session_script('token', selected))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.index = {'files': {'some/input.o': {'sha256': 'a' * 64}}}
        with zipfile.ZipFile(self.root / 'coff.zip', 'x') as indexes:
            for role, (name, version, features) in outputs.LIBRARIES.items():
                indexes.writestr(role + '/index.json', json.dumps(self.index))
                unit = dict(package=f'{name} v{version}', targetName=name, kinds=['lib'], features=features,
                            compiledFor=[outputs.TARGET])
                host = dict(unit, compiledFor=['host'], targetName='build-script-build', kinds=['custom-build'])
                compiler = dict(revision=outputs.REVISION, target=outputs.TARGET,
                                compilerUnits=dict(target=outputs.TARGET, units=[host, unit]))
                (self.root / (role + '.json')).write_text(json.dumps(compiler))
                (self.root / (name + '.json')).write_text(json.dumps(dict(features=json.dumps(features))))
                stem = 'ab0123456789cdef'
                path = f'D:/{outputs.TARGET}/release/build/{name}/{stem}/out/lib{name}-{stem}.rlib'
                deps = f'{path}: D:/vendor/{name}-{version}/src/lib.rs\n'
                (self.root / (name + '.d')).write_text(deps.replace('/', '\\'))
                header = b'lib.rmeta/'.ljust(48) + b'4'.ljust(10) + bytes([96, 10])
                (self.root / (name + '.rlib')).write_bytes(b'!<arch>\n' + header + b'data')

    def test_both_target_records_survive_without_a_host_unit_match(self):
        result = outputs.verify(self.root)
        self.assertEqual(len(outputs.FILES), 6)
        for role, name in (('worker', 'libc'), ('desktop', 'presser')):
            self.assertEqual(result[role]['sha256'], vm.SHA(self.root / (name + '.rlib')))
            self.assertEqual(result[role]['members'][0]['name'], 'lib.rmeta')
            self.assertFalse(result[role]['inCoffCapture'])

    def test_original_return_set_is_incomplete_only_for_the_additional_observation(self):
        trial = test_guest_vm.ReadbackTests()
        build = vm.BUILDS[outputs.REVISION]
        source, ref, digest = trial.make_files(self.root, build=build)
        trial.write_indexes(source)
        proof = dict(test_guest_vm.HostedCheckoutTests.proof(), revision=outputs.REVISION)
        (source / 'checkout.json').write_text(json.dumps(proof))
        (source / 'smoke.json').write_text(json.dumps(dict(compilerJobs=1, sourceKit=vm.CANDIDATES[outputs.REVISION]['sources'])))
        build = replace(build, reference=vm.SHA(ref), observe_cargo_outputs=True)
        with self.assertRaisesRegex(RuntimeError, 'before it could return every artifact'):
            trial.exercise(self.root, source, ref, digest, build)
        self.assertTrue((self.root / 'out/returned/coff.zip').exists())

    def test_missing_and_multiple_target_units_are_rejected(self):
        path = self.root / 'worker.json'
        compiler = json.loads(path.read_bytes())
        host, target = compiler['compilerUnits']['units']
        for libraries in ([host], [host, target, target], [host, dict(target, features=[])]):
            compiler['compilerUnits']['units'] = libraries
            path.write_text(json.dumps(compiler))
            with self.assertRaisesRegex(ValueError, 'ambiguous target'):
                outputs.verify(self.root)

    def test_paths_must_identify_the_single_expected_target(self):
        path = self.root / 'presser.d'
        rule = path.read_text()
        for wrong in ('', rule * 2, rule.replace('0.3.1', '0.2.1'), rule.replace(outputs.TARGET, 'host'),
                      rule.replace('ab0123', '000000', 1)):
            path.write_text(wrong)
            with self.assertRaisesRegex(ValueError, 'dep-info'):
                outputs.verify(self.root)

    def test_rejects_missing_metadata_and_wrong_fingerprint(self):
        path = self.root / 'libc.rlib'
        path.write_bytes(b'!<arch>\n')
        with self.assertRaisesRegex(ValueError, 'metadata'):
            outputs.verify(self.root)
        (self.root / 'libc.json').write_text('{"features":"[]"}')
        with self.assertRaisesRegex(ValueError, 'features'):
            outputs.verify(self.root)

    def test_rejects_a_captured_name_or_a_renamed_identical_file(self):
        for key, digest in [('liblibc-0000000000000000.rlib', 'b' * 64), ('other', vm.SHA(self.root / 'libc.rlib'))]:
            with self.assertRaisesRegex(ValueError, 'COFF'):
                outputs.verify_role(self.root, 'worker', {'files': {key: {'sha256': digest}}})
