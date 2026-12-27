"""Portable controls for the private VM producer. Never launch a Windows image."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_STORED

import vm_kit as kit


class VmKitTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.paths = {}
        for role in kit.NAMES:
            path = self.root / role
            path.write_bytes(role.encode())
            self.paths[role] = path
        self.report = dict(programs={role: dict(sha256=kit.sha(path)) for role, path in self.paths.items()})
        self.source = dict(names=kit.NAMES)
        self.output = self.root / 'out.zip'

    def test_feature_evidence_keeps_separate_build_sets(self):
        record = dict(name='example', version='1', featureSets=[[], ['a'], ['a', 'b']])
        rows = kit.transport_rows(dict(packages=[record]))
        self.assertEqual([r['features'] for r in rows], record['featureSets'])
        self.assertEqual([r['name'] for r in rows], ['example'] * 3)

    def test_source_maps_distinguish_git_bytes_crlf_and_real_patch(self):
        original, patched, crlf = {}, {}, {}
        files = set(kit.CRLF) | set(kit.PATCHED) | {'main.rs'}
        for path in files:
            dest = self.root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b'changed\n' if path in kit.PATCHED else b'original\n')
            original[path] = kit.digest(b'original\n')
            if path in kit.PATCHED:
                patched[path] = kit.sha(dest)
            if path in kit.CRLF:
                crlf[path] = kit.digest(b'original\r\n')
        reference = {**original, **crlf}
        with patch.object(kit.subprocess, 'check_output', return_value=b'original\n'):
            self.assertEqual(kit.source_maps(self.root, reference, patched), (original, crlf, patched))
            with self.assertRaisesRegex(ValueError, 'line endings'):
                kit.source_maps(self.root, original, patched)
            (self.root / 'main.rs').write_bytes(b'different')
            with self.assertRaisesRegex(ValueError, 'filtered realtime'):
                kit.source_maps(self.root, reference, patched)

    def test_zip_uses_only_bound_aliases_in_deterministic_order(self):
        other = self.root / 'other.zip'
        kit.write_zip(self.output, self.report, self.source, self.paths)
        kit.write_zip(other, self.report, self.source, dict(reversed(list(self.paths.items()))))
        self.assertEqual(self.output.read_bytes(), other.read_bytes())
        with ZipFile(self.output) as z:
            self.assertEqual(z.namelist(), sorted([*kit.NAMES.values(), 'vm.json', 'source.json']))
            self.assertEqual(z.read('vm.json'), kit.encode(self.report))
            self.assertEqual(z.read('source.json'), kit.encode(self.source))
            for role, name in kit.NAMES.items():
                self.assertEqual(z.read(name), role.encode())
            for info in z.infolist():
                self.assertEqual((info.compress_type, info.date_time), (ZIP_STORED, (1980, 1, 1, 0, 0, 0)))
                self.assertEqual((info.create_system, info.external_attr), (3, 0o100600 << 16))

    def test_reject_swapped_or_missing_roles_and_changed_names(self):
        with self.assertRaisesRegex(ValueError, 'VM tool'):
            kit.write_zip(self.output, self.report, self.source, dict(self.paths, http=self.paths['unit']))
        with self.assertRaisesRegex(ValueError, 'roles'):
            kit.write_zip(self.output, self.report, self.source, {})
        with self.assertRaisesRegex(ValueError, 'aliases'):
            kit.write_zip(self.output, self.report, dict(names=dict(kit.NAMES, endpoint='../x')), self.paths)
        self.assertFalse(self.output.exists())

    def test_reject_one_build_supplying_both_observations(self):
        with self.assertRaisesRegex(ValueError, 'two distinct'):
            kit.receipt(None, None, None, self.root, self.root, None, None, None, None)

    def test_failed_pin_or_second_measurement_leaves_no_output(self):
        with patch.multiple(kit, VM=kit.digest(kit.encode(self.report)), SOURCE=kit.digest(kit.encode(self.source))):
            with self.assertRaisesRegex(ValueError, 'receipt'):
                kit.produce(self.output, self.report, {}, self.paths, self.paths)
            with self.assertRaisesRegex(ValueError, 'VM tool'):
                kit.produce(self.output, self.report, self.source, self.paths, dict(self.paths, worker=self.paths['unit']))
            with self.assertRaisesRegex(ValueError, 'VM ZIP'):
                kit.produce(self.output, self.report, self.source, self.paths, self.paths)
        self.assertFalse(self.output.exists())

    def test_never_replace_existing_archive(self):
        kit.write_zip(self.output, self.report, self.source, self.paths)
        expected = kit.sha(self.output)
        self.output.write_bytes(b'keep')
        with patch.multiple(kit, VM=kit.digest(kit.encode(self.report)), SOURCE=kit.digest(kit.encode(self.source)),
                            ARCHIVE=expected), self.assertRaises(FileExistsError):
            kit.produce(self.output, self.report, self.source, self.paths, self.paths)
        self.assertEqual(self.output.read_bytes(), b'keep')

    def test_transport_checks_the_gnullvm_target_manifest_and_selected_features(self):
        import json
        from types import SimpleNamespace
        manifest = self.root / 'tools/rust-qa/realtime/Cargo.toml'
        manifest.parent.mkdir(parents=True)
        lock = manifest.with_name('Cargo.lock')
        lock.write_bytes(b'package = []')
        package = dict(name='probe', version='1', source=None)
        reference = dict(package, assessmentWorkspaceMember=True, featureSets=[['realtime']])
        graph = dict(target='x86_64-pc-windows-msvc', excludedPackagesOrFeatures=[],
                     lockSha256=kit.sha(lock), packages=[reference])
        selected = kit.transport_rows(graph)
        calls = []

        def observe(cargo, target, packages, selection):
            calls.append((target, list(packages), selection))
            return selected

        ws = SimpleNamespace(http=SimpleNamespace(normal_graph=observe, fingerprint=lambda value: 'sample'))
        with patch.object(kit.subprocess, 'check_output') as metadata:
            metadata.return_value = json.dumps(dict(packages=[dict(package, manifest_path=str(manifest))]))
            self.assertEqual(kit.check_transport(ws, self.root, self.root, graph)['rows'], 1)
            self.assertEqual(calls, [(kit.TARGET, [('probe', '1')], ['--workspace'])])
            self.assertIn(kit.TARGET, metadata.call_args.args[0])
            self.assertIn('--frozen', metadata.call_args.args[0])
            changed = dict(graph, packages=[dict(reference, featureSets=[[]])])
            with self.assertRaisesRegex(ValueError, 'packages or features'):
                kit.check_transport(ws, self.root, self.root, changed)
            metadata.return_value = json.dumps(dict(packages=[dict(package, manifest_path=str(self.root))]))
            with self.assertRaisesRegex(ValueError, 'input path'):
                kit.check_transport(ws, self.root, self.root, graph)
            lock.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'graph or lock'):
                kit.check_transport(ws, self.root, self.root, graph)
